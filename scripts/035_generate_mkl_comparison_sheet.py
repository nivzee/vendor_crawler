from pathlib import Path

import pandas as pd
from sqlalchemy import text

from core.db import engine


OUTPUT_FILE = "data/outputs/MASTER_MKL_NEW.xlsx"


def build_vendor_column(vendor_name, suffix):
    return f"{vendor_name} {suffix}"


def main():

    with engine.begin() as conn:

        rows = conn.execute(text("""
            SELECT
                ig.name AS item_group,

                i.item_code,
                i.item_name,
                i.unit,

                v.name AS vendor_name,

                vi.vendor_item_name,

                nql.quoted_price,
                nql.quoted_unit,

                nql.mapping_status,
                nql.mapping_type,

                nql.warning,
                nql.recommendation_score

            FROM core.normalized_quote_lines nql

            JOIN core.items i
                ON i.id = nql.item_id

            LEFT JOIN core.item_groups ig
                ON ig.id = i.item_group_id

            JOIN core.vendors v
                ON v.id = nql.vendor_id

            JOIN core.vendor_items vi
                ON vi.id = nql.vendor_item_id

            ORDER BY
                i.item_code,
                nql.recommendation_score DESC
        """)).fetchall()

    if not rows:
        print("No data")
        return

    item_map = {}

    for r in rows:

        key = r.item_code

        if key not in item_map:

            item_map[key] = {
                "Item Group": r.item_group,
                "Item Code": r.item_code,
                "Item Name": r.item_name,
                "Unit": r.unit,

                "_best_score": -1,
                "Recommended Vendor": None,
                "Recommended Price": None,
                "Warning": None,
            }

        row = item_map[key]

        # =========================
        # VENDOR COLUMNS
        # =========================

        price_col = build_vendor_column(
            r.vendor_name,
            "Price"
        )

        product_col = build_vendor_column(
            r.vendor_name,
            "Product"
        )

        mapping_col = build_vendor_column(
            r.vendor_name,
            "Mapping"
        )

        warning_col = build_vendor_column(
            r.vendor_name,
            "Warning"
        )

        row[price_col] = r.quoted_price

        row[product_col] = r.vendor_item_name

        row[mapping_col] = (
            f"{r.mapping_status} / {r.mapping_type}"
        )

        row[warning_col] = r.warning

        # =========================
        # BEST RECOMMENDATION
        # =========================

        score = r.recommendation_score or 0

        if score > row["_best_score"]:

            row["_best_score"] = score

            row["Recommended Vendor"] = r.vendor_name

            row["Recommended Price"] = r.quoted_price

            row["Warning"] = r.warning

    final_rows = []

    for _, r in item_map.items():

        r.pop("_best_score", None)

        final_rows.append(r)

    df = pd.DataFrame(final_rows)

    df = df.sort_values(
        by=[
            "Item Group",
            "Item Code",
        ]
    )

    Path("data/outputs").mkdir(
        parents=True,
        exist_ok=True,
    )

    with pd.ExcelWriter(
        OUTPUT_FILE,
        engine="openpyxl"
    ) as writer:

        df.to_excel(
            writer,
            sheet_name="Comparison",
            index=False,
        )

    print("MKL EXPORT OK")
    print("Output:", OUTPUT_FILE)
    print("Rows:", len(df))


if __name__ == "__main__":
    main()
