import argparse
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from core.db import engine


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

        rows = pd.read_sql(text("""
            SELECT
                i.item_code,
                i.item_name,
                i.unit AS item_unit,
                q.unit AS quote_unit,
                q.unit_price,
                v.name AS vendor_name,

                r.recommended_price,
                rv.name AS recommended_vendor,

                a.approved_unit_price,
                av.name AS approved_vendor,
                a.approval_status,
                a.approval_note

            FROM core.rfq_quote_lines q

            JOIN core.items i
              ON i.id = q.item_id

            JOIN core.vendors v
              ON v.id = q.vendor_id

            LEFT JOIN core.rfq_recommendations r
              ON r.campaign_id = q.campaign_id
             AND r.item_id = q.item_id

            LEFT JOIN core.vendors rv
              ON rv.id = r.recommended_vendor_id

            LEFT JOIN core.approved_prices a
              ON a.campaign_id = q.campaign_id
             AND a.item_id = q.item_id

            LEFT JOIN core.vendors av
              ON av.id = a.vendor_id

            WHERE q.campaign_id = :campaign_id
              AND q.unit_price IS NOT NULL
        """), conn, params={"campaign_id": campaign.id})

    if rows.empty:
        raise ValueError("No quote lines found for this campaign")

    # one price per item/vendor: lowest if duplicate
    vendor_prices = (
        rows
        .groupby(["item_code", "vendor_name"], as_index=False)["unit_price"]
        .min()
        .pivot(index="item_code", columns="vendor_name", values="unit_price")
        .reset_index()
    )

    base = (
        rows
        .sort_values(["item_code", "unit_price"])
        .drop_duplicates("item_code")
        [[
            "item_code",
            "item_name",
            "item_unit",
            "quote_unit",
            "recommended_price",
            "recommended_vendor",
            "approved_unit_price",
            "approved_vendor",
            "approval_status",
            "approval_note",
        ]]
    )

    mkl = base.merge(vendor_prices, on="item_code", how="left")

    vendor_cols = [
        c for c in mkl.columns
        if c not in [
            "item_code",
            "item_name",
            "item_unit",
            "quote_unit",
            "recommended_price",
            "recommended_vendor",
            "approved_unit_price",
            "approved_vendor",
            "approval_status",
            "approval_note",
        ]
    ]

    final_cols = [
        "item_code",
        "item_name",
        "item_unit",
        "quote_unit",
        *vendor_cols,
        "recommended_price",
        "recommended_vendor",
        "approved_unit_price",
        "approved_vendor",
        "approval_status",
        "approval_note",
    ]

    mkl = mkl[final_cols]

    output = args.output
    if not output:
        safe_name = campaign.name.replace(" ", "_").replace("/", "_")
        output = out_dir / f"{safe_name}_comparison.xlsx"
    else:
        output = Path(output)

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        mkl.to_excel(writer, index=False, sheet_name="MKL Comparison")

        ws = writer.book["MKL Comparison"]
        ws.freeze_panes = "A2"

        for cell in ws[1]:
            cell.font = cell.font.copy(bold=True)

        for col in ws.columns:
            max_len = 0
            col_letter = col[0].column_letter
            for cell in col:
                value = "" if cell.value is None else str(cell.value)
                max_len = max(max_len, len(value))
            ws.column_dimensions[col_letter].width = min(max_len + 2, 35)

        price_cols = vendor_cols + [
            "recommended_price",
            "approved_unit_price",
        ]

        header_map = {
            cell.value: cell.column_letter
            for cell in ws[1]
        }

        for col_name in price_cols:
            col_letter = header_map.get(col_name)
            if not col_letter:
                continue
            for cell in ws[col_letter][1:]:
                cell.number_format = '#,##0'

    print("EXPORT OK")
    print(f"Campaign: {campaign.name}")
    print(f"Period: {campaign.period}")
    print(f"Rows: {len(mkl)}")
    print(f"File: {output}")


if __name__ == "__main__":
    main()
