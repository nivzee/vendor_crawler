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
# PATTERNS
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
    vendor_item_id,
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
        FROM core.vendor_item_attributes
        WHERE vendor_item_id = :vendor_item_id
          AND attribute_type_id = :attribute_type_id
          AND normalized_value = :normalized_value
        LIMIT 1
    """), {
        "vendor_item_id": vendor_item_id,
        "attribute_type_id": attr_type.id,
        "normalized_value": norm(value),
    }).fetchone()

    if exists:
        return

    conn.execute(text("""
        INSERT INTO core.vendor_item_attributes
        (
            vendor_item_id,
            attribute_type_id,
            attribute_value,
            normalized_value,
            confidence
        )
        VALUES
        (
            :vendor_item_id,
            :attribute_type_id,
            :attribute_value,
            :normalized_value,
            :confidence
        )
    """), {
        "vendor_item_id": vendor_item_id,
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

        vendor_items = conn.execute(text("""
            SELECT
                id,
                vendor_item_name
            FROM core.vendor_items
            ORDER BY id
        """)).fetchall()

        total = 0

        for item in vendor_items:

            name = item.vendor_item_name or ""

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

        print("VENDOR ATTRIBUTE EXTRACTION OK")
        print("Attributes inserted:", total)


if __name__ == "__main__":
    main()

