from sqlalchemy import text

from core.db import engine


VALID_STATUSES = [
    "approved",
    "approved_substitute",
    "approved_pack_equivalent",
    "auto_suggested",
]


def build_warning(mapping_status, mapping_type):

    warnings = []

    if mapping_status == "approved_pack_equivalent":
        warnings.append("different_pack_size")

    if mapping_status == "approved_substitute":
        warnings.append("substitute_item")

    if mapping_type == "same_item_different_pack":
        warnings.append("review_pack_conversion")

    if mapping_type == "manual_review":
        warnings.append("manual_review")

    return ", ".join(warnings)


def build_score(mapping_status, mapping_type, confidence):

    score = confidence or 0

    if mapping_status == "approved":
        score += 0.3

    elif mapping_status == "approved_pack_equivalent":
        score += 0.2

    elif mapping_status == "approved_substitute":
        score += 0.1

    if mapping_type == "exact_match":
        score += 0.2

    return round(min(score, 1.0), 2)


def main():

    with engine.begin() as conn:

        conn.execute(text("""
            TRUNCATE TABLE
                core.normalized_quote_lines
            RESTART IDENTITY;
        """))

        rows = conn.execute(text("""
            SELECT
                m.id AS mapping_id,

                m.mapping_type,
                m.confidence,
                m.status AS mapping_status,

                i.id AS item_id,

                vi.id AS vendor_item_id,
                vi.vendor_id,

                vi.vendor_unit,
                
                q.unit_price,
                q.unit AS quoted_unit

            FROM core.item_vendor_mappings m

            JOIN core.items i
                ON i.id = m.item_id

            JOIN core.vendor_items vi
                ON vi.id = m.vendor_item_id

            JOIN core.rfq_quote_lines q
                ON q.vendor_item_id = vi.id

   AND q.item_id = i.id

            WHERE m.status = ANY(:statuses)
        """), {
            "statuses": VALID_STATUSES
        }).fetchall()

        inserted = 0

        for r in rows:

            warning = build_warning(
                r.mapping_status,
                r.mapping_type,
            )

            recommendation_score = build_score(
                r.mapping_status,
                r.mapping_type,
                float(r.confidence or 0),
            )

            conn.execute(text("""
                INSERT INTO core.normalized_quote_lines
                (
                    item_id,
                    vendor_id,
                    vendor_item_id,
                    mapping_id,

                    quoted_unit,

                    quoted_price,
                    normalized_price,

                    mapping_status,
                    mapping_type,

                    warning,

                    recommendation_score
                )
                VALUES
                (
                    :item_id,
                    :vendor_id,
                    :vendor_item_id,
                    :mapping_id,

                    :quoted_unit,

                    :quoted_price,
                    :normalized_price,

                    :mapping_status,
                    :mapping_type,

                    :warning,

                    :recommendation_score
                )
            """), {
                "item_id": r.item_id,
                "vendor_id": r.vendor_id,
                "vendor_item_id": r.vendor_item_id,
                "mapping_id": r.mapping_id,


                "quoted_unit": r.quoted_unit,

                "quoted_price": r.unit_price,
                "normalized_price": r.unit_price,

                "mapping_status": r.mapping_status,
                "mapping_type": r.mapping_type,

                "warning": warning,

                "recommendation_score": recommendation_score,
            })

            inserted += 1

        print("NORMALIZED QUOTE LINES OK")
        print("Inserted:", inserted)


if __name__ == "__main__":
    main()
