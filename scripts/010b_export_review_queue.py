from openpyxl.worksheet.datavalidation import DataValidation
from datetime import datetime

import pandas as pd
from sqlalchemy import text

from core.db import engine


def main():

    sql = text("""
        SELECT
            id,
            name,
            website,
            email,
            phone,
            category,
            vendor_type,
            supplier_probability,
            buyer_probability,
            final_decision_score,
            final_decision,
            quality_score,
            status,

            CASE
                WHEN supplier_probability >= 0.7
                     AND buyer_probability >= 0.7
                THEN 'needs_review_conflict'

                WHEN supplier_probability = 0
                     AND buyer_probability = 0
                THEN 'unknown_entity'

                WHEN final_decision = 'review_required'
                THEN 'manual_review'

                ELSE 'check'
            END AS suggested_action,

            '' AS manual_decision,
            '' AS manual_note

        FROM core.vendors

        WHERE
            review_required = TRUE
            OR (
                supplier_probability >= 0.7
                AND buyer_probability >= 0.7
            )

        ORDER BY
            ABS(final_decision_score),
            quality_score DESC,
            id DESC
    """)

    df = pd.read_sql(sql, engine)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    output = f"data/review_queue_{ts}.xlsx"

    with pd.ExcelWriter(output, engine="openpyxl") as writer:

        df.to_excel(writer, index=False, sheet_name="review_queue")

        workbook = writer.book
        ws = writer.sheets["review_queue"]

        dropdown = DataValidation(
            type="list",
            formula1='"keep_supplier,reject,needs_more_info,preferred_supplier,blacklist"',
            allow_blank=True,
        )

        ws.add_data_validation(dropdown)

        manual_decision_col = None

        for idx, cell in enumerate(ws[1], start=1):

            if cell.value == "manual_decision":
                manual_decision_col = idx
                break

        if manual_decision_col:

            col_letter = ws.cell(
                row=1,
                column=manual_decision_col
            ).column_letter

            dropdown_range = f"{col_letter}2:{col_letter}5000"

            dropdown.add(dropdown_range)

    print(f"Exported: {output}")
    print(f"Rows: {len(df)}")

    print(df.head(20).to_string(index=False))


if __name__ == "__main__":
    main()
