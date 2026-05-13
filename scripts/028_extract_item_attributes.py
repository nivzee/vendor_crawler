import re

from sqlalchemy import text

from core.db import engine


# =========================
# NORMALIZE
# =========================
def norm(x):
    if not x:
        return None

    return str(x).strip().lower()


# =========================
# REGEX PATTERNS
# =========================
PATTERNS = {
    "alcohol_percent": [
        r"(\d{1,2}(?:\.\d+)?)\s*%",
        r"alc\.?\s*(\d{1,2}(?:\.\d+)?)",
    ],

    "volume": [
        r"(\d+(?:\.\d+)?)\s*(ml|l)\b",
    ],

    "weight": [
        r"(\d+(?:\.\d+)?)\s*(kg|g|gr)\b",
    ],
}


# =========================
# INSERT ATTRIBUTE
# =========================
def insert_attribute(
    conn,
    item_id,
    attr_code,
    value,
    confidence=1,
):
    attr_type = conn.execute(text("""
        SELECT id
        FROM core.attribute_types
        WHERE code = :code
        LIMIT 1
    """), {
        "code": attr_code
    }).fetchone()

    if not attr_type:
        return

    exists = conn.execute(text("""
        SELECT id
        FROM core.item_attributes
        WHERE item_id = :item_id
          AND attribute_type_id = :attribute_type_id
          AND normalized_value = :normalized_value
        LIMIT 1
    """), {
        "item_id": item_id,
        "attribute_type_id": attr_type.id,
        "normalized_value": norm(value),
    }).fetchone()

    if exists:
        return

    conn.execute(text("""
        INSERT INTO core.item_attributes
        (
            item_id,
            attribute_type_id,
            attribute_value,
            normalized_value,
            confidence
        )
        VALUES
        (
            :item_id,
            :attribute_type_id,
            :attribute_value,
            :normalized_value,
            :confidence
        )
    """), {
        "item_id": item_id,
        "attribute_type_id": attr_type.id,
        "attribute_value": value,
        "normalized_value": norm(value),
        "confidence": confidence,
    })


# =========================
# MAIN
# =========================
def main():

    with engine.begin() as conn:

        items = conn.execute(text("""
            SELECT id, item_code, item_name
            FROM core.items
            ORDER BY id
        """)).fetchall()

        total = 0

        for item in items:

            name = item.item_name or ""

            # =========================
            # ALCOHOL %
            # =========================
            for pattern in PATTERNS["alcohol_percent"]:

                matches = re.findall(
                    pattern,
                    name,
                    flags=re.IGNORECASE
                )

                for m in matches:

                    if isinstance(m, tuple):
                        value = m[0] + "%"
                    else:
                        value = str(m) + "%"

                    insert_attribute(
                        conn,
                        item.id,
                        "alcohol_percent",
                        value,
                    )

                    total += 1

            # =========================
            # VOLUME
            # =========================
            for pattern in PATTERNS["volume"]:

                matches = re.findall(
                    pattern,
                    name,
                    flags=re.IGNORECASE
                )

                for m in matches:

                    value = f"{m[0]}{m[1]}"

                    insert_attribute(
                        conn,
                        item.id,
                        "volume",
                        value,
                    )

                    total += 1

            # =========================
            # WEIGHT
            # =========================
            for pattern in PATTERNS["weight"]:

                matches = re.findall(
                    pattern,
                    name,
                    flags=re.IGNORECASE
                )

                for m in matches:

                    value = f"{m[0]}{m[1]}"

                    insert_attribute(
                        conn,
                        item.id,
                        "weight",
                        value,
                    )

                    total += 1

        print("ATTRIBUTE EXTRACTION OK")
        print("Attributes inserted:", total)


if __name__ == "__main__":
    main()
