from sqlalchemy import text

from core.db import engine


def main():

    with engine.begin() as conn:

        mappings = conn.execute(text("""
            SELECT
                m.id,
                m.item_id,
                m.vendor_item_id,
                m.mapping_type,
                m.confidence,
                m.rule_reason,
                i.item_name,
                vi.vendor_item_name
            FROM core.item_vendor_mappings m
            JOIN core.items i
                ON i.id = m.item_id
            JOIN core.vendor_items vi
                ON vi.id = m.vendor_item_id
        """)).fetchall()

        inserted = 0

        for m in mappings:

            reasons = []

            # =========================
            # LOW CONFIDENCE
            # =========================
            if m.confidence < 0.7:
                reasons.append("low_confidence")

            # =========================
            # DIFFERENT ATTRIBUTES
            # =========================
            if m.rule_reason:

                rr = m.rule_reason.lower()

                if "different_volume" in rr:
                    reasons.append("different_volume")

                if "different_weight" in rr:
                    reasons.append("different_weight")

                if "different_alcohol_percent" in rr:
                    reasons.append("different_alcohol_percent")

            # =========================
            # MANUAL REVIEW
            # =========================
            if m.mapping_type == "manual_review":
                reasons.append("manual_review")

            if not reasons:
                continue

            exists = conn.execute(text("""
                SELECT id
                FROM core.review_tasks
                WHERE task_type = 'mapping_review'
                  AND entity_type = 'item_vendor_mapping'
                  AND entity_id = :entity_id
                LIMIT 1
            """), {
                "entity_id": m.id
            }).fetchone()

            if exists:
                continue

            note = (
                f"{m.item_name} <-> "
                f"{m.vendor_item_name} | "
                f"{', '.join(reasons)}"
            )

            conn.execute(text("""
                INSERT INTO core.review_tasks
                (
                    task_type,
                    entity_type,
                    entity_id,
                    priority,
                    status,
                    note
                )
                VALUES
                (
                    'mapping_review',
                    'item_vendor_mapping',
                    :entity_id,
                    :priority,
                    'open',
                    :note
                )
            """), {
                "entity_id": m.id,
                "priority": (
                    "high"
                    if m.confidence < 0.5
                    else "normal"
                ),
                "note": note,
            })

            inserted += 1

        print("REVIEW TASK GENERATION OK")
        print("Tasks inserted:", inserted)


if __name__ == "__main__":
    main()
