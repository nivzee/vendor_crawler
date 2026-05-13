import argparse
import re
import sys
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from core.db import engine


def norm(x):
    if x is None or pd.isna(x):
        return None
    x = str(x).strip().lower()
    x = re.sub(r"\s+", " ", x)
    return x or None


def clean_code(x):
    if x is None or pd.isna(x):
        return None
    s = str(x).strip()
    if not s:
        return None
    if s.endswith(".0"):
        s = s[:-2]
    return s


def clean_price(x):
    if pd.isna(x):
        return None
    s = str(x)
    s = re.sub(r"[^\d.,]", "", s)
    if "," in s:
        s = s.replace(",", "")
    return float(s) if s else None


def clean_qty(x):
    if pd.isna(x):
        return None
    s = re.sub(r"[^\d.]", "", str(x))
    return float(s) if s else None


def generate_item_code(conn, item_group_code=None):
    if item_group_code:
        seq_name = f"item_code_seq_{item_group_code}"
        conn.execute(text(f"""
            CREATE SEQUENCE IF NOT EXISTS core.{seq_name}
            START 1;
        """))
        n = conn.execute(text(f"SELECT nextval('core.{seq_name}')")).scalar()
        return f"{item_group_code}{int(n):03d}"

    conn.execute(text("""
        CREATE SEQUENCE IF NOT EXISTS core.item_code_seq_unknown
        START 1;
    """))
    n = conn.execute(text("SELECT nextval('core.item_code_seq_unknown')")).scalar()
    return f"{int(n):09d}"


def ensure_item_alias_table(conn):
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS core.item_aliases (
            id SERIAL PRIMARY KEY,
            item_id INTEGER REFERENCES core.items(id) ON DELETE CASCADE,
            vendor_id INTEGER REFERENCES core.vendors(id),
            alias_code TEXT,
            alias_name TEXT,
            normalized_alias TEXT,
            alias_type TEXT DEFAULT 'vendor_item_code',
            source TEXT,
            created_at TIMESTAMP DEFAULT NOW()
        );
    """))

    conn.execute(text("""
        CREATE UNIQUE INDEX IF NOT EXISTS uq_item_alias_vendor_code
        ON core.item_aliases(vendor_id, alias_code)
        WHERE vendor_id IS NOT NULL AND alias_code IS NOT NULL;
    """))

    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_item_aliases_normalized_alias
        ON core.item_aliases(normalized_alias);
    """))


def ensure_vendor(conn, vendor_name):
    normalized = norm(vendor_name)

    row = conn.execute(text("""
        SELECT id
        FROM core.vendors
        WHERE normalized_name = :normalized
        LIMIT 1
    """), {"normalized": normalized}).fetchone()

    if row:
        return row.id

    return conn.execute(text("""
        INSERT INTO core.vendors (name, normalized_name, status)
        VALUES (:name, :normalized, 'active')
        RETURNING id
    """), {
        "name": vendor_name,
        "normalized": normalized,
    }).scalar()

def ensure_vendor_item(
    conn,
    vendor_id,
    vendor_item_name,
    vendor_unit=None,
    raw_note=None,
):

    normalized_name = norm(vendor_item_name)

    row = conn.execute(text("""
        SELECT id
        FROM core.vendor_items
        WHERE vendor_id = :vendor_id
          AND normalized_vendor_item_name = :normalized_name
        LIMIT 1
    """), {
        "vendor_id": vendor_id,
        "normalized_name": normalized_name,
    }).fetchone()

    if row:
        return row.id

    return conn.execute(text("""
        INSERT INTO core.vendor_items
        (
            vendor_id,
            vendor_item_name,
            normalized_vendor_item_name,
            vendor_unit,
            raw_note
        )
        VALUES
        (
            :vendor_id,
            :vendor_item_name,
            :normalized_vendor_item_name,
            :vendor_unit,
            :raw_note
        )
        RETURNING id
    """), {
        "vendor_id": vendor_id,
        "vendor_item_name": vendor_item_name,
        "normalized_vendor_item_name": normalized_name,
        "vendor_unit": vendor_unit,
        "raw_note": raw_note,
    }).scalar()

def ensure_campaign(conn, campaign_name, period, source_file):
    row = conn.execute(text("""
        SELECT id
        FROM core.rfq_campaigns
        WHERE name = :name
        LIMIT 1
    """), {"name": campaign_name}).fetchone()

    if row:
        return row.id

    return conn.execute(text("""
        INSERT INTO core.rfq_campaigns
            (name, period, source_file, status)
        VALUES
            (:name, :period, :source_file, 'quoted')
        RETURNING id
    """), {
        "name": campaign_name,
        "period": period,
        "source_file": source_file,
    }).scalar()


def find_item_by_vendor_alias(conn, vendor_id, alias_code):
    alias_code = clean_code(alias_code)
    if not alias_code:
        return None

    row = conn.execute(text("""
        SELECT item_id
        FROM core.item_aliases
        WHERE vendor_id = :vendor_id
          AND alias_code = :alias_code
        LIMIT 1
    """), {
        "vendor_id": vendor_id,
        "alias_code": alias_code,
    }).fetchone()

    return row.item_id if row else None


def upsert_item_alias(conn, item_id, vendor_id, alias_code, alias_name):
    alias_code = clean_code(alias_code)
    if not alias_code:
        return

    conn.execute(text("""
        INSERT INTO core.item_aliases
            (
                item_id,
                vendor_id,
                alias_code,
                alias_name,
                normalized_alias,
                alias_type,
                source
            )
        VALUES
            (
                :item_id,
                :vendor_id,
                :alias_code,
                :alias_name,
                :normalized_alias,
                'vendor_item_code',
                'vendor_quotation'
            )
        ON CONFLICT (vendor_id, alias_code)
        WHERE vendor_id IS NOT NULL AND alias_code IS NOT NULL
        DO UPDATE SET
            item_id = EXCLUDED.item_id,
            alias_name = EXCLUDED.alias_name,
            normalized_alias = EXCLUDED.normalized_alias
    """), {
        "item_id": item_id,
        "vendor_id": vendor_id,
        "alias_code": alias_code,
        "alias_name": str(alias_name).strip() if alias_name is not None and not pd.isna(alias_name) else None,
        "normalized_alias": norm(alias_name),
    })


def get_or_create_item(conn, vendor_id, vendor_item_code, item_name, unit):
    normalized_name = norm(item_name)
    vendor_item_code = clean_code(vendor_item_code)

    # 1. Match vendor alias first
    alias_item_id = find_item_by_vendor_alias(conn, vendor_id, vendor_item_code)
    if alias_item_id:
        return alias_item_id

    # 2. If vendor code equals our official item_code, require name match
    by_code = None
    if vendor_item_code:
        by_code = conn.execute(text("""
            SELECT id, item_code, item_name
            FROM core.items
            WHERE item_code = :item_code
            LIMIT 1
        """), {"item_code": vendor_item_code}).fetchone()

    if by_code:
        if norm(by_code.item_name) != normalized_name:
            raise ValueError(
                f"ITEM MISMATCH: official code '{vendor_item_code}' exists as "
                f"'{by_code.item_name}', but quotation has '{item_name}'"
            )
        upsert_item_alias(conn, by_code.id, vendor_id, vendor_item_code, item_name)
        return by_code.id

    # 3. Match by normalized item name
    by_name = conn.execute(text("""
        SELECT id, item_code, item_name
        FROM core.items
        WHERE normalized_name = :normalized_name
        LIMIT 1
    """), {"normalized_name": normalized_name}).fetchone()

    if by_name:
        upsert_item_alias(conn, by_name.id, vendor_id, vendor_item_code, item_name)
        return by_name.id

    # 4. New item: generate our own official code, then save vendor alias
    new_code = generate_item_code(conn, item_group_code=None)

    item_id = conn.execute(text("""
        INSERT INTO core.items
            (item_code, item_name, normalized_name, unit, status)
        VALUES
            (:item_code, :item_name, :normalized_name, :unit, 'active')
        RETURNING id
    """), {
        "item_code": new_code,
        "item_name": str(item_name).strip(),
        "normalized_name": normalized_name,
        "unit": None if pd.isna(unit) else str(unit).strip(),
    }).scalar()

    upsert_item_alias(conn, item_id, vendor_id, vendor_item_code, item_name)

    return item_id


def ensure_rfq_item(conn, campaign_id, item_id, qty, unit):
    row = conn.execute(text("""
        SELECT id
        FROM core.rfq_items
        WHERE campaign_id = :campaign_id
          AND item_id = :item_id
        LIMIT 1
    """), {
        "campaign_id": campaign_id,
        "item_id": item_id,
    }).fetchone()

    if row:
        return row.id

    return conn.execute(text("""
        INSERT INTO core.rfq_items
            (campaign_id, item_id, requested_qty, unit)
        VALUES
            (:campaign_id, :item_id, :qty, :unit)
        RETURNING id
    """), {
        "campaign_id": campaign_id,
        "item_id": item_id,
        "qty": qty,
        "unit": None if unit is None or pd.isna(unit) else str(unit).strip(),
    }).scalar()


def pick_col(df, options):
    cols = {norm(c): c for c in df.columns}
    for opt in options:
        if norm(opt) in cols:
            return cols[norm(opt)]
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", required=True)
    parser.add_argument("--vendor", required=True)
    parser.add_argument("--period", required=True)
    parser.add_argument("--campaign", required=True)
    parser.add_argument("--sheet", default=None)
    parser.add_argument("--header-row", type=int, default=1)
    parser.add_argument("--skip-missing-price", action="store_true")
    args = parser.parse_args()

    path = Path(args.file)
    if not path.exists():
        raise FileNotFoundError(path)

    xls = pd.ExcelFile(path)

    if args.sheet is None:
        if len(xls.sheet_names) == 1:
            sheet_to_read = xls.sheet_names[0]
        else:
            raise ValueError(
                f"File has multiple sheets: {xls.sheet_names}. Please specify --sheet."
            )
    else:
        sheet_to_read = args.sheet

    df = pd.read_excel(
        path,
        sheet_name=sheet_to_read,
        header=args.header_row - 1,
    )

    col_code = pick_col(df, [
        "item_code", "Item code", "Item Code", "code",
        "Article Code", "ArticleCode", "Vendor Item Code",
        "Product Code", "SKU", "Mã hàng", "Mã SP"
    ])

    col_name = pick_col(df, [
        "item_name", "Items Name", "Item Name", "name",
        "Article Name", "ArticleName", "Item", "Product Name",
        "Tên hàng", "Tên sản phẩm"
    ])

    col_unit = pick_col(df, [
        "unit", "Unit", "ĐVT"
    ])

    col_qty = pick_col(df, [
        "qty", "Qty", "quantity", "Quantity", "Quantities", "SL"
    ])

    col_price = pick_col(df, [
        "unit_price", "price", "Price", "Unit Price", "Đơn giá",
        "Unit Price\n(Vnd-Ex VAT)",
        "Unit Price (Vnd-Ex VAT)"
    ])

    col_note = pick_col(df, [
        "note", "Note", "Ghi chú", "Note\nGhi chú"
    ])

    col_vendor = pick_col(df, [
        "vendor", "Vendor", "vendor_name", "Vendor Name",
        "supplier", "Supplier", "supplier_name", "Supplier Name",
        "Suppliers", "Nhà cung cấp", "NCC"
    ])

    col_vendor_product = pick_col(df, [
        "Thông tin sản phẩm từ NCC",
        "Vendor Product",
        "Vendor Item",
        "Vendor Product Name",
        "Supplier Product",
    ])

    required = {
        "item_name": col_name,
        "unit_price": col_price,
    }

    missing = [k for k, v in required.items() if not v]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    inserted = 0
    skipped = 0

    with engine.begin() as conn:
        #ensure_item_alias_table(conn)

        campaign_id = ensure_campaign(
            conn,
            args.campaign,
            args.period,
            str(path),
        )

        for idx, row in df.iterrows():
            item_name = row.get(col_name)
            if pd.isna(item_name) or not str(item_name).strip():
                skipped += 1
                continue

            item_code = row.get(col_code) if col_code else None
            unit = row.get(col_unit) if col_unit else None
            qty = clean_qty(row.get(col_qty)) if col_qty else None
            price = clean_price(row.get(col_price))
            note = row.get(col_note) if col_note else None

            vendor_name_in_row = None
            if col_vendor:
                raw_vendor = row.get(col_vendor)
                if not pd.isna(raw_vendor) and str(raw_vendor).strip():
                    vendor_name_in_row = str(raw_vendor).strip()

            effective_vendor_name = vendor_name_in_row or args.vendor
            vendor_id = ensure_vendor(conn, effective_vendor_name)
            vendor_product_name = None

            if col_vendor_product:
                raw_vendor_product = row.get(col_vendor_product)

                if not pd.isna(raw_vendor_product):
                    vendor_product_name = str(raw_vendor_product).strip()

            if not vendor_product_name:
                vendor_product_name = str(item_name).strip()

            vendor_item_id = ensure_vendor_item(
                conn,
                vendor_id=vendor_id,
                vendor_item_name=vendor_product_name,
                vendor_unit=None if pd.isna(unit) else str(unit).strip(),
                raw_note=None if note is None or pd.isna(note) else str(note),
            )

            if price is None:
                if args.skip_missing_price:
                    print(
                        f"SKIP row {idx + args.header_row + 1}: "
                        f"missing price for '{item_name}'"
                    )
                    skipped += 1
                    continue

                raise ValueError(
                    f"Row {idx + args.header_row + 1}: "
                    f"missing price for item '{item_name}'"
                )

            item_id = None
            rfq_item_id = None
            unresolved_reason = None

            try:
                item_id = get_or_create_item(
                    conn,
                    vendor_id=vendor_id,
                    vendor_item_code=item_code,
                    item_name=item_name,
                    unit=unit,
                )

                rfq_item_id = ensure_rfq_item(
                    conn,
                    campaign_id=campaign_id,
                    item_id=item_id,
                    qty=qty,
                    unit=unit,
                )

            except Exception as e:
                unresolved_reason = str(e)

                conn.execute(text("""
                    INSERT INTO core.review_tasks
                    (
                        task_type,
                        entity_type,
                        entity_id,
                        priority,
                        status,
                        note
                    )
                    VALUES
                    (
                        'unresolved_item',
                        'rfq_quote_line',
                        NULL,
                        'high',
                        'open',
                        :note
                    )
                """), {
                    "note": (
                        f"Unresolved item from quotation: "
                        f"code={item_code}, name={item_name}, "
                        f"vendor_product={vendor_product_name}, "
                        f"reason={unresolved_reason}"
                    )
                })

            conn.execute(text("""
                INSERT INTO core.rfq_quote_lines
                    (
                        campaign_id,
                        rfq_item_id,
                        item_id,
                        vendor_id,
                        vendor_item_id,
                        vendor_name_raw,
                        quoted_qty,
                        unit,
                        unit_price,
                        currency,
                        note,
                        source_file,
                        source_sheet,
                        raw_item_code,
                        raw_item_name,
                        unresolved_reason
                    )
                VALUES
                    (
                        :campaign_id,
                        :rfq_item_id,
                        :item_id,
                        :vendor_id,
                        :vendor_item_id,
                        :vendor_name_raw,
                        :quoted_qty,
                        :unit,
                        :unit_price,
                        'VND',
                        :note,
                        :source_file,
                        :source_sheet,
                        :raw_item_code,
                        :raw_item_name,
                        :unresolved_reason
                    )
            """), {
                "campaign_id": campaign_id,
                "rfq_item_id": rfq_item_id,
                "item_id": item_id,
                "vendor_id": vendor_id,
                "vendor_item_id": vendor_item_id,
                "vendor_name_raw": effective_vendor_name,
                "quoted_qty": qty,
                "unit": None if unit is None or pd.isna(unit) else str(unit).strip(),
                "unit_price": price,
                "note": None if note is None or pd.isna(note) else str(note),
                "source_file": str(path),
                "source_sheet": str(sheet_to_read),
                "raw_item_code": None if item_code is None or pd.isna(item_code) else str(item_code),
                "raw_item_name": str(item_name).strip(),
                "unresolved_reason": unresolved_reason,
            })

            inserted += 1

    print("IMPORT OK")
    print(f"Default vendor: {args.vendor}")
    print(f"Period: {args.period}")
    print(f"Sheet: {sheet_to_read}")
    print(f"Rows inserted: {inserted}")
    print(f"Rows skipped: {skipped}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("IMPORT FAILED - FULL BATCH ROLLED BACK")
        print(e)
        sys.exit(1)
