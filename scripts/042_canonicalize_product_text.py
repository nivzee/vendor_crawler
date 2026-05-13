import re

from sqlalchemy import text

from core.db import engine


REPLACEMENTS = {

    # typo
    "botle": "bottle",
    "dijion": "dijon",

    # units
    " gr ": " g ",
    " ml ": "ml ",
    " kg ": "kg ",
    " l ": "l ",

    # punctuation / spacing
    "(": " ",
    ")": " ",
    "[": " ",
    "]": " ",
    ",": " ",
    "/": " ",

}


def canonicalize(text_value):

    if not text_value:
        return None

    s = str(text_value).lower()

    # normalize spaces
    s = re.sub(r"\s+", " ", s)

    # replacements
    for old, new in REPLACEMENTS.items():
        s = s.replace(old, new)

    # normalize unit spacing
    s = re.sub(r"(\d+)\s*ml", r"\1ml", s)
    s = re.sub(r"(\d+)\s*g", r"\1g", s)
    s = re.sub(r"(\d+)\s*kg", r"\1kg", s)
    s = re.sub(r"(\d+)\s*l", r"\1l", s)

    # remove duplicate spaces
    s = re.sub(r"\s+", " ", s)

    return s.strip()


def main():

    with engine.begin() as conn:

        # =========================
        # core.items
        # =========================

        items = conn.execute(text("""
            SELECT id, item_name
            FROM core.items
        """)).fetchall()

        for r in items:

            normalized = canonicalize(r.item_name)

            conn.execute(text("""
                UPDATE core.items
                SET normalized_name = :normalized
                WHERE id = :id
            """), {
                "id": r.id,
                "normalized": normalized,
            })

        # =========================
        # core.vendor_items
        # =========================

        vendor_items = conn.execute(text("""
            SELECT id, vendor_item_name
            FROM core.vendor_items
        """)).fetchall()

        for r in vendor_items:

            normalized = canonicalize(
                r.vendor_item_name
            )

            conn.execute(text("""
                UPDATE core.vendor_items
                SET normalized_vendor_item_name = :normalized
                WHERE id = :id
            """), {
                "id": r.id,
                "normalized": normalized,
            })

    print("CANONICALIZATION OK")


if __name__ == "__main__":
    main()
