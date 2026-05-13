import argparse
import json

import pandas as pd
from sqlalchemy import text

from core.db import engine
from difflib import SequenceMatcher


def clean(v):
    if pd.isna(v):
        return None

    return str(v).strip()


def parse_price(v):

    if pd.isna(v):
        return None

    s = (
        str(v)
        .replace(",", "")
        .replace(" ", "")
        .replace("VND", "")
        .replace("vnd", "")
    )

    try:
        return float(s)
    except:
        return None


def norm(x):
    if x is None:
        return None

    return str(x).strip().lower()

def similarity(a, b):
    if not a or not b:
        return 0

    return SequenceMatcher(
        None,
        str(a).lower(),
        str(b).lower()
    ).ratio()


def find_item_semantic(conn, item_code, item_name):
    normalized = norm(item_name)

    # 1. item_code exact match
    if item_code:
        row = conn.execute(text("""
            SELECT id, 'code_match' AS reason, 1.0 AS confidence
            FROM core.items
            WHERE item_code = :item_code
            LIMIT 1
        """), {
            "item_code": item_code
        }).fetchone()

        if row:
            return row.id, row.reason, float(row.confidence)

    # 2. normalized name exact match
    if normalized:
        row = conn.execute(text("""
            SELECT id, 'exact_name_match' AS reason, 1.0 AS confidence
            FROM core.items
            WHERE normalized_name = :normalized
            LIMIT 1
        """), {
            "normalized": normalized
        }).fetchone()

        if row:
            return row.id, row.reason, float(row.confidence)

    # 3. alias exact match
    if normalized:
        row = conn.execute(text("""
            SELECT
                item_id AS id,
                'alias_match' AS reason,
                0.95 AS confidence
            FROM core.item_aliases
            WHERE normalized_alias = :normalized
            LIMIT 1
        """), {
            "normalized": normalized
        }).fetchone()

        if row:
            return row.id, row.reason, float(row.confidence)

    # 4. fuzzy match candidate
    candidates = conn.execute(text("""
        SELECT id, item_name, normalized_name
        FROM core.items
        WHERE normalized_name IS NOT NULL
        LIMIT 5000
    """)).fetchall()

    best = None
    best_score = 0

    for c in candidates:
        score = similarity(normalized, c.normalized_name)

        if score > best_score:
            best_score = score
            best = c

    if best and best_score >= 0.92:
        return best.id, "fuzzy_name_match", round(best_score, 2)

    return None, "unresolved_item", 0


def get_or_create_vendor_item(
    conn,
    vendor_id,
    vendor_item_name,
    vendor_unit,
):

    normalized = norm(vendor_item_name)

    row = conn.execute(text("""
        SELECT id
        FROM core.vendor_items
        WHERE vendor_id = :vendor_id
          AND normalized_vendor_item_name = :normalized
        LIMIT 1
    """), {
        "vendor_id": vendor_id,
        "normalized": normalized,
    }).fetchone()

    if row:
        return row.id

    return conn.execute(text("""
        INSERT INTO core.vendor_items
        (
            vendor_id,
            vendor_item_name,
            normalized_vendor_item_name,
            vendor_unit
        )
        VALUES
        (
            :vendor_id,
            :vendor_item_name,
            :normalized,
            :vendor_unit
        )
        RETURNING id
    """), {
        "vendor_id": vendor_id,
        "vendor_item_name": vendor_item_name,
        "normalized": normalized,
        "vendor_unit": vendor_unit,
    }).scalar()


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--file", required=True)
    parser.add_argument("--vendor", required=True)
    parser.add_argument("--profile-name", default="default")

    args = parser.parse_args()

    with engine.begin() as conn:

        profile = conn.execute(text("""
            SELECT
                p.*,
                v.id AS vendor_id
            FROM core.quotation_import_profiles p
            JOIN core.vendors v
                ON v.id = p.vendor_id
            WHERE v.name = :vendor
              AND p.profile_name = :profile_name
            LIMIT 1
        """), {
            "vendor": args.vendor,
            "profile_name": args.profile_name,
        }).fetchone()

        if not profile:
            raise ValueError("Profile not found")

        column_map = profile.column_map

        if isinstance(column_map, str):
            column_map = json.loads(column_map)

        df = pd.read_excel(
            args.file,
            sheet_name=profile.sheet_name,
            header=profile.header_row - 1,
        )

        inserted = 0

        for _, row in df.iterrows():

            item_code = clean(
                row.get(
                    column_map.get("item_code")
                )
            )

            item_name = clean(
                row.get(
                    column_map.get("item_name")
                )
            )

            unit = clean(
                row.get(
                    column_map.get("unit")
                )
            )

            price = parse_price(
                row.get(
                    column_map.get("unit_price")
                )
            )

            vendor_product_name = clean(
                row.get(
                    column_map.get(
                        "vendor_product_name"
                    )
                )
            )

            note = clean(
                row.get(
                    column_map.get("note")
                )
            )

            if not item_name:
                continue

            if not vendor_product_name:
                vendor_product_name = item_name

            vendor_item_id = get_or_create_vendor_item(
                conn,
                vendor_id=profile.vendor_id,
                vendor_item_name=vendor_product_name,
                vendor_unit=unit,
            )

            item_id, resolve_reason, resolve_confidence = find_item_semantic(
                conn,
                item_code=item_code,
                item_name=item_name,
            )

            unresolved_reason = None

            if not item_id:
                unresolved_reason = (
                    f"Unresolved item | "
                    f"code={item_code} | "
                    f"name={item_name} | "
                    f"reason={resolve_reason}"
                )

            conn.execute(text("""
                INSERT INTO core.rfq_quote_lines
                (
                    item_id,
                    vendor_id,
                    vendor_item_id,

                    raw_item_code,
                    raw_item_name,

                    unit,
                    unit_price,

                    note,

                    unresolved_reason,

                    item_resolve_reason,
                    item_resolve_confidence,
                )
                VALUES
                (
                    :item_id,
                    :vendor_id,
                    :vendor_item_id,

                    :raw_item_code,
                    :raw_item_name,

                    :unit,
                    :unit_price,

                    :note,

                    :unresolved_reason
                    :item_resolve_reason,
                    :item_resolve_confidence,
                )
            """), {
                "item_id": item_id,
                "vendor_id": profile.vendor_id,
                "vendor_item_id": vendor_item_id,

                "raw_item_code": item_code,
                "raw_item_name": item_name,

                "unit": unit,
                "unit_price": price,

                "note": note,

                "unresolved_reason": unresolved_reason,

                "item_resolve_reason": resolve_reason,
                "item_resolve_confidence": resolve_confidence,
            })

            inserted += 1

    print("PROFILE IMPORT OK")
    print("Inserted:", inserted)


if __name__ == "__main__":
    main()
