import argparse
from pathlib import Path
from datetime import datetime
import pandas as pd
from sqlalchemy import text
from core.db import engine


def previous_period(period: str):
    y, m = map(int, period.split("-"))
    if m == 1:
        return f"{y-1}-12"
    return f"{y}-{m-1:02d}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--campaign", required=True)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    out_dir = Path("data/exports")
    out_dir.mkdir(parents=True, exist_ok=True)

    with engine.begin() as conn:
        campaign = conn.execute(text("""
            SELECT id, name, period
            FROM core.rfq_campaigns
            WHERE name = :name
            LIMIT 1
        """), {"name": args.campaign}).fetchone()

        if not campaign:
            raise ValueError(f"Campaign not found: {args.campaign}")

        current_period = campaign.period
        prev_period = previous_period(current_period)

        rows = pd.read_sql(text("""
            SELECT
                i.id AS item_id,
                NULL AS item_group,
                i.item_code,
                i.item_name,
                COALESCE(i.unit, q.unit) AS unit,

                q.unit_price,
                v.name AS vendor_name,

                prev.approved_qty AS prev_qty,
                prev.approved_unit_price AS prev_price,
                pv.name AS prev_supplier,

                curr.approved_unit_price AS curr_price,
                cv.name AS curr_supplier

            FROM core.rfq_quote_lines q

            JOIN core.items i
              ON i.id = q.item_id

            JOIN core.vendors v
              ON v.id = q.vendor_id

            LEFT JOIN core.approved_prices prev
              ON prev.item_id = i.id
             AND prev.period = :prev_period

            LEFT JOIN core.vendors pv
              ON pv.id = prev.vendor_id

            LEFT JOIN core.approved_prices curr
              ON curr.item_id = i.id
             AND curr.period = :current_period

            LEFT JOIN core.vendors cv
              ON cv.id = curr.vendor_id

            WHERE q.campaign_id = :campaign_id
              AND q.unit_price IS NOT NULL
        """), conn, params={
            "campaign_id": campaign.id,
            "prev_period": prev_period,
            "current_period": current_period,
        })

    if rows.empty:
        raise ValueError("No quotation data found")

    vendor_prices = (
        rows.groupby(["item_id", "vendor_name"], as_index=False)["unit_price"]
        .min()
        .pivot(index="item_id", columns="vendor_name", values="unit_price")
        .reset_index()
    )

    base = (
        rows.sort_values(["item_id", "unit_price"])
        .drop_duplicates("item_id")
        [[
            "item_id",
            "item_group",
            "item_code",
            "item_name",
            "unit",
            "prev_qty",
            "prev_price",
            "prev_supplier",
            "curr_price",
            "curr_supplier",
        ]]
    )

    df = base.merge(vendor_prices, on="item_id", how="left")

    vendor_cols = [
        c for c in df.columns
        if c not in [
            "item_id", "item_group", "item_code", "item_name", "unit",
            "prev_qty", "prev_price", "prev_supplier",
            "curr_price", "curr_supplier",
        ]
    ]

    df.insert(1, "No.", range(1, len(df) + 1))

    df["Different"] = df["curr_price"] - df["prev_price"]
    df["Note/ Chú ý"] = ""

    df["Amount previous"] = df["prev_qty"] * df["prev_price"]
    df["Estimate Amount current"] = df["prev_qty"] * df["curr_price"]
    df["Different Amount"] = df["Estimate Amount current"] - df["Amount previous"]
    df["%"] = df["Different Amount"] / df["Amount previous"]
    df["Ghi chú"] = ""

    final_cols = [
        "item_group",
        "No.",
        "item_code",
        "item_name",
        "unit",
        "prev_qty",
        "prev_price",
        "prev_supplier",
        "curr_price",
        "curr_supplier",
        "Different",
        *vendor_cols,
        "Note/ Chú ý",
        "Amount previous",
        "Estimate Amount current",
        "Different Amount",
        "%",
        "Ghi chú",
    ]

    df = df[final_cols]

    rename = {
        "item_group": "Item Group",
        "item_code": "Item code",
        "item_name": "Items Name",
        "unit": "Unit",
        "prev_qty": f"Qty {prev_period}",
        "prev_price": f"Price {prev_period}",
        "prev_supplier": f"Supplier {prev_period}",
        "curr_price": f"Price {current_period}",
        "curr_supplier": f"Supplier {current_period}",
        "Amount previous": f"Amount in {prev_period}",
        "Estimate Amount current": f"Estimate Amount in {current_period}",
    }

    df = df.rename(columns=rename)

    output = args.output
    if not output:
        safe_name = campaign.name.replace(" ", "_").replace("/", "_")
        output = out_dir / f"{safe_name}_MKL_v2.xlsx"
    else:
        output = Path(output)

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="MKL")

        ws = writer.book["MKL"]
        ws.freeze_panes = "A2"

        for cell in ws[1]:
            cell.font = cell.font.copy(bold=True)
            cell.alignment = cell.alignment.copy(wrap_text=True)

        for col in ws.columns:
            col_letter = col[0].column_letter
            max_len = max(len(str(c.value)) if c.value is not None else 0 for c in col)
            ws.column_dimensions[col_letter].width = min(max_len + 2, 28)

        price_headers = [
            h for h in df.columns
            if "Price" in h
            or "Amount" in h
            or h in vendor_cols
            or h == "Different"
        ]

        header_map = {cell.value: cell.column_letter for cell in ws[1]}

        for h in price_headers:
            col_letter = header_map.get(h)
            if col_letter:
                for cell in ws[col_letter][1:]:
                    cell.number_format = '#,##0'

        if "%" in header_map:
            col_letter = header_map["%"]
            for cell in ws[col_letter][1:]:
                cell.number_format = '0.00%'

    print("EXPORT MKL V2 OK")
    print(f"Campaign: {campaign.name}")
    print(f"Period: {current_period}")
    print(f"Previous period: {prev_period}")
    print(f"Rows: {len(df)}")
    print(f"File: {output}")


if __name__ == "__main__":
    main()
