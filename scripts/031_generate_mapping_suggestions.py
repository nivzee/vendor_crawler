from difflib import SequenceMatcher

from sqlalchemy import text

from core.db import engine


def similarity(a, b):
    if not a or not b:
        return 0

    return SequenceMatcher(
        None,
        a.lower(),
        b.lower()
    ).ratio()


def load_item_attributes(conn):
    rows = conn.execute(text("""
        SELECT
            ia.item_id,
            at.code,
            ia.normalized_value
        FROM core.item_attributes ia
        JOIN core.attribute_types at
            ON at.id = ia.attribute_type_id
    """)).fetchall()

    data = {}

    for r in rows:
        data.setdefault(r.item_id, {})
        data[r.item_id].setdefault(r.code, set())
        data[r.item_id][r.code].add(r.normalized_value)

    return data


def load_vendor_attributes(conn):
    rows = conn.execute(text("""
        SELECT
            via.vendor_item_id,
            at.code,
            via.normalized_value
        FROM core.vendor_item_attributes via
        JOIN core.attribute_types at
            ON at.id = via.attribute_type_id
    """)).fetchall()

    data = {}

    for r in rows:
        data.setdefault(r.vendor_item_id, {})
        data[r.vendor_item_id].setdefault(r.code, set())
        data[r.vendor_item_id][r.code].add(r.normalized_value)

    return data


def main():
    with engine.begin() as conn:
        item_attrs = load_item_attributes(conn)
        vendor_attrs = load_vendor_attributes(conn)

        items = conn.execute(text("""
            SELECT
                id,
                item_code,
                item_name,
                normalized_name
            FROM core.items
        """)).fetchall()

        vendor_items = conn.execute(text("""
            SELECT
                id,
                vendor_id,
                vendor_item_name,
                normalized_vendor_item_name
            FROM core.vendor_items
        """)).fetchall()

        inserted = 0

        for vi in vendor_items:
            for item in items:
                score = 0
                reasons = []

                # =========================
                # NAME MATCHING
                # =========================
                if (
                    item.normalized_name
                    and vi.normalized_vendor_item_name
                    and item.normalized_name == vi.normalized_vendor_item_name
                ):
                    score += 0.8
                    reasons.append("exact_name_match")

                else:
                    sim = similarity(
                        item.normalized_name,
                        vi.normalized_vendor_item_name
                    )

                    if sim >= 0.90:
                        score += 0.5
                        reasons.append("high_name_similarity")

                    elif sim >= 0.75:
                        score += 0.3
                        reasons.append("partial_name_similarity")

                # =========================
                # ATTRIBUTE MATCHING
                # =========================
                i_attrs = item_attrs.get(item.id, {})
                v_attrs = vendor_attrs.get(vi.id, {})

                for attr_code in [
                    "volume",
                    "weight",
                    "alcohol_percent",
                ]:
                    i_values = i_attrs.get(attr_code, set())
                    v_values = v_attrs.get(attr_code, set())

                    if not i_values or not v_values:
                        continue

                    if i_values.intersection(v_values):
                        score += 0.2
                        reasons.append(f"same_{attr_code}")
                    else:
                        score -= 0.1
                        reasons.append(f"different_{attr_code}")

                # remove duplicate reasons
                reasons = list(dict.fromkeys(reasons))
                reason_text = " ".join(reasons).lower()

                # =========================
                # CLASSIFY
                # =========================
                mapping_type = None

                if "exact_name_match" in reason_text:
                    mapping_type = "exact_match"

                elif (
                    (
                        "high_name_similarity" in reason_text
                        or "exact_name_match" in reason_text
                    )
                    and (
                        "different_weight" in reason_text
                        or "different_volume" in reason_text
                    )
                ):
                    mapping_type = "same_item_different_pack"

                elif (
                    "partial_name_similarity" in reason_text
                    and score >= 0.4
                ):
                    mapping_type = "possible_substitute"

                elif score >= 0.5:
                    mapping_type = "possible_match"

                elif score >= 0.3:
                    mapping_type = "manual_review"

                if not mapping_type:
                    continue

                exists = conn.execute(text("""
                    SELECT id
                    FROM core.item_vendor_mappings
                    WHERE item_id = :item_id
                      AND vendor_item_id = :vendor_item_id
                    LIMIT 1
                """), {
                    "item_id": item.id,
                    "vendor_item_id": vi.id,
                }).fetchone()

                if exists:
                    continue

                conn.execute(text("""
                    INSERT INTO core.item_vendor_mappings
                    (
                        item_id,
                        vendor_item_id,
                        mapping_type,
                        confidence,
                        rule_reason,
                        status
                    )
                    VALUES
                    (
                        :item_id,
                        :vendor_item_id,
                        :mapping_type,
                        :confidence,
                        :rule_reason,
                        'auto_suggested'
                    )
                """), {
                    "item_id": item.id,
                    "vendor_item_id": vi.id,
                    "mapping_type": mapping_type,
                    "confidence": min(round(score, 2), 1.0),
                    "rule_reason": ", ".join(reasons),
                })

                inserted += 1

        print("MAPPING SUGGESTIONS OK")
        print("Mappings inserted:", inserted)


if __name__ == "__main__":
    main()
