import argparse

from sqlalchemy import text

from core.db import engine


VALID_STATUSES = [
    "approved",
    "approved_substitute",
    "approved_pack_equivalent",
    "rejected",
]


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mapping-id",
        type=int,
        required=True,
    )

    parser.add_argument(
        "--status",
        required=True,
        choices=VALID_STATUSES,
    )

    parser.add_argument(
        "--note",
        default=None,
    )

    args = parser.parse_args()

    with engine.begin() as conn:

        mapping = conn.execute(text("""
            SELECT
                id,
                mapping_type,
                confidence
            FROM core.item_vendor_mappings
            WHERE id = :id
            LIMIT 1
        """), {
            "id": args.mapping_id
        }).fetchone()

        if not mapping:
            raise ValueError("Mapping not found")

        conn.execute(text("""
            UPDATE core.item_vendor_mappings
            SET
                status = :status,
                updated_at = NOW(),
                rule_reason = CONCAT(
                    COALESCE(rule_reason, ''),
                    CASE
                        WHEN :note IS NOT NULL
                        THEN ' | review_note=' || :note
                        ELSE ''
                    END
                )
            WHERE id = :id
        """), {
            "id": args.mapping_id,
            "status": args.status,
            "note": args.note,
        })

        conn.execute(text("""
            INSERT INTO core.mapping_knowledge
            (
                item_normalized_name,
                vendor_item_normalized_name,
                approved_mapping_type,
                approved_status,
                review_note,
                updated_at
            )
            SELECT
                i.normalized_name,
                vi.normalized_vendor_item_name,
                m.mapping_type,
                :status,
                :note,
                NOW()
            FROM core.item_vendor_mappings m
            JOIN core.items i
                ON i.id = m.item_id
            JOIN core.vendor_items vi
                ON vi.id = m.vendor_item_id
            WHERE m.id = :id
            ON CONFLICT (
                item_normalized_name,
                vendor_item_normalized_name
            )
            DO UPDATE SET
                approved_mapping_type = EXCLUDED.approved_mapping_type,
                approved_status = EXCLUDED.approved_status,
                review_note = EXCLUDED.review_note,
                updated_at = NOW()
        """), {
            "id": args.mapping_id,
            "status": args.status,
            "note": args.note,
        })

        conn.execute(text("""
            UPDATE core.review_tasks
            SET
                status = 'resolved',
                resolved_at = NOW()
            WHERE task_type = 'mapping_review'
              AND entity_type = 'item_vendor_mapping'
              AND entity_id = :id
        """), {
            "id": args.mapping_id
        })

        print("MAPPING REVIEW RESOLVED")
        print("Mapping ID :", args.mapping_id)
        print("New status :", args.status)


if __name__ == "__main__":
    main()
