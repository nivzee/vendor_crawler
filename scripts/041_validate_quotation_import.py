import argparse

from sqlalchemy import text

from core.db import engine


def create_warning(
    conn,
    priority,
    note,
):

    conn.execute(text("""
        INSERT INTO core.review_tasks
        (
            task_type,
            entity_type,
            priority,
            status,
            note
        )
        VALUES
        (
            'quotation_validation',
            'rfq_quote_line',
            :priority,
            'open',
            :note
        )
    """), {
        "priority": priority,
        "note": note,
    })


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--vendor", required=False)

    args = parser.parse_args()

    with engine.begin() as conn:

        # =========================
        # MISSING PRICE
        # =========================

        rows = conn.execute(text("""
            SELECT
                q.id,
                v.name,
                q.raw_item_name
            FROM core.rfq_quote_lines q
            JOIN core.vendors v
                ON v.id = q.vendor_id
            WHERE q.unit_price IS NULL
        """)).fetchall()

        for r in rows:

            create_warning(
                conn,
                priority="high",
                note=(
                    f"Missing price | "
                    f"vendor={r.name} | "
                    f"item={r.raw_item_name}"
                )
            )

        # =========================
        # NEGATIVE PRICE
        # =========================

        rows = conn.execute(text("""
            SELECT
                q.id,
                v.name,
                q.raw_item_name,
                q.unit_price
            FROM core.rfq_quote_lines q
            JOIN core.vendors v
                ON v.id = q.vendor_id
            WHERE q.unit_price < 0
        """)).fetchall()

        for r in rows:

            create_warning(
                conn,
                priority="high",
                note=(
                    f"Negative price | "
                    f"vendor={r.name} | "
                    f"item={r.raw_item_name} | "
                    f"price={r.unit_price}"
                )
            )

        # =========================
        # UNKNOWN ITEM
        # =========================

        rows = conn.execute(text("""
            SELECT
                q.id,
                v.name,
                q.raw_item_code,
                q.raw_item_name
            FROM core.rfq_quote_lines q
            JOIN core.vendors v
                ON v.id = q.vendor_id
            WHERE q.item_id IS NULL
        """)).fetchall()

        for r in rows:

            create_warning(
                conn,
                priority="high",
                note=(
                    f"Unknown item | "
                    f"vendor={r.name} | "
                    f"code={r.raw_item_code} | "
                    f"name={r.raw_item_name}"
                )
            )

        # =========================
        # DUPLICATED ITEM
        # =========================

        rows = conn.execute(text("""
            SELECT
                v.name,
                q.item_id,
                COUNT(*) AS cnt
            FROM core.rfq_quote_lines q
            JOIN core.vendors v
                ON v.id = q.vendor_id
            WHERE q.item_id IS NOT NULL
            GROUP BY
                v.name,
                q.item_id
            HAVING COUNT(*) > 1
        """)).fetchall()

        for r in rows:

            create_warning(
                conn,
                priority="normal",
                note=(
                    f"Duplicated quotation item | "
                    f"vendor={r.name} | "
                    f"item_id={r.item_id} | "
                    f"count={r.cnt}"
                )
            )

    print("VALIDATION OK")


if __name__ == "__main__":
    main()
