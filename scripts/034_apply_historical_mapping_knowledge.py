from sqlalchemy import text

from core.db import engine


APPROVED_STATUSES = [
    "approved",
    "approved_substitute",
    "approved_pack_equivalent",
]


def main():

    with engine.begin() as conn:

        historical = conn.execute(text("""
            SELECT
                i.normalized_name AS item_norm,
                vi.normalized_vendor_item_name AS vendor_norm,
                m.status,
                m.mapping_type

            FROM core.item_vendor_mappings m

            JOIN core.items i
                ON i.id = m.item_id

            JOIN core.vendor_items vi
                ON vi.id = m.vendor_item_id

            WHERE m.status = ANY(:statuses)
        """), {
            "statuses": APPROVED_STATUSES
        }).fetchall()

        history_map = {}

        for h in historical:

            key = (
                h.item_norm,
                h.vendor_norm,
            )

            history_map[key] = {
                "status": h.status,
                "mapping_type": h.mapping_type,
            }

        pending = conn.execute(text("""
            SELECT
                m.id,
                i.normalized_name AS item_norm,
                vi.normalized_vendor_item_name AS vendor_norm

            FROM core.item_vendor_mappings m

            JOIN core.items i
                ON i.id = m.item_id

            JOIN core.vendor_items vi
                ON vi.id = m.vendor_item_id

            WHERE m.status = 'auto_suggested'
        """)).fetchall()

        updated = 0

        for p in pending:

            key = (
                p.item_norm,
                p.vendor_norm,
            )

            if key not in history_map:
                continue

            hist = history_map[key]

            conn.execute(text("""
                UPDATE core.item_vendor_mappings
                SET
                    status = :status,
                    mapping_type = :mapping_type,
                    updated_at = NOW(),
                    rule_reason = CONCAT(
                        COALESCE(rule_reason, ''),
                        ' | historical_auto_approved'
                    )
                WHERE id = :id
            """), {
                "id": p.id,
                "status": hist["status"],
                "mapping_type": hist["mapping_type"],
            })

            conn.execute(text("""
                UPDATE core.review_tasks
                SET
                    status = 'resolved',
                    resolved_at = NOW(),
                    note = CONCAT(
                        COALESCE(note, ''),
                        ' | auto resolved from historical knowledge'
                    )
                WHERE task_type = 'mapping_review'
                  AND entity_type = 'item_vendor_mapping'
                  AND entity_id = :id
            """), {
                "id": p.id
            })

            updated += 1

        print("HISTORICAL KNOWLEDGE APPLIED")
        print("Mappings auto-approved:", updated)


if __name__ == "__main__":
    main()
