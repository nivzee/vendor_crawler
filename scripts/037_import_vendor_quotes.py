import argparse
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from core.db import engine


def clean_text(v):
    if pd.isna(v):
        return None

    return str(v).strip()


def parse_price(v):

    if pd.isna(v):
        return None

    s = str(v)

    s = (
        s.replace(",", "")
         .replace(" ", "")
         .replace("VND", "")
         .replace("vnd", "")
    )

    try:
        return float(s)
    except:
        return None


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--file", required=True)
    parser.add_argument("--vendor-id", required=True, type=int)

    parser.add_argument(
        "--sheet",
        default="Tên nhà cung cấp",
    )

    parser.add_argument(
        "--header-row",
        default=6,
        type=int,
    )

    args = parser.parse_args()

    file_path = Path(args.file)

    df = pd.read_excel(
        file_path,
        sheet_name=args.sheet,
        header=args.header_row - 1,
    )

    inserted = 0

    with engine.begin() as conn:

        for _, row in df.iterrows():

            article_name = clean_text(
                row.get("Article Name")
            )

            unit = clean_text(
                row.get("Unit")
            )

            price = parse_price(
                row.get("Unit Price\n(Vnd-Ex VAT)")
            )

            if not article_name:
                continue

            vendor_item = conn.execute(text("""
                SELECT
                    id
                FROM core.vendor_items
                WHERE vendor_id = :vendor_id
                  AND LOWER(vendor_item_name)
                      = LOWER(:name)
                LIMIT 1
            """), {
                "vendor_id": args.vendor_id,
                "name": article_name,
            }).fetchone()

            if not vendor_item:
                continue

            conn.execute(text("""
                INSERT INTO core.vendor_quotes
                (
                    vendor_id,
                    vendor_item_id,

                    quote_file,

                    quoted_price,
                    quoted_unit
                )
                VALUES
                (
                    :vendor_id,
                    :vendor_item_id,

                    :quote_file,

                    :quoted_price,
                    :quoted_unit
                )
            """), {
                "vendor_id": args.vendor_id,
                "vendor_item_id": vendor_item.id,

                "quote_file": file_path.name,

                "quoted_price": price,
                "quoted_unit": unit,
            })

            inserted += 1

    print("VENDOR QUOTE IMPORT OK")
    print("Inserted:", inserted)


if __name__ == "__main__":
    main()
