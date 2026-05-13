from sqlalchemy import text

from core.db import engine
from core.normalizer import normalize_text

from core.domain_rules import (
    SUPPLIER_DOMAIN_PATTERNS,
    BUYER_DOMAIN_PATTERNS,
    SUPPLIER_NAME_PATTERNS,
    BUYER_NAME_PATTERNS,
    OVERRIDE_SUPPLIER_PATTERNS,
)


def has_any(text, patterns):
    text = normalize_text(text) or ""

    return any(
        normalize_text(p) in text
        for p in patterns
    )


def classify(vendor):

    text = " ".join([
        vendor["name"] or "",
        vendor["website"] or "",
        vendor["facebook_url"] or "",
        vendor["email"] or "",
    ])

    supplier_signal = (
        has_any(text, SUPPLIER_DOMAIN_PATTERNS)
        or has_any(text, SUPPLIER_NAME_PATTERNS)
    )

    buyer_signal = (
        has_any(text, BUYER_DOMAIN_PATTERNS)
        or has_any(text, BUYER_NAME_PATTERNS)
    )

    override_supplier = has_any(
        text,
        OVERRIDE_SUPPLIER_PATTERNS
    )

    if override_supplier:
        return {
            "vendor_type": "supplier",
            "quality_score": 90,
            "supplier_probability": 0.90,
            "buyer_probability": 0.10,
            "status": "active",
        }

    if supplier_signal and not buyer_signal:
        return {
            "vendor_type": "supplier",
            "quality_score": 85,
            "supplier_probability": 0.85,
            "buyer_probability": 0.10,
            "status": "active",
        }

    if buyer_signal and not supplier_signal:
        return {
            "vendor_type": "buyer_entity",
            "quality_score": 20,
            "supplier_probability": 0.10,
            "buyer_probability": 0.90,
            "status": "rejected_by_website",
        }

    return None


def main():

    sql = text("""
        SELECT
            id,
            name,
            website,
            facebook_url,
            email,
            vendor_type,
            status
        FROM core.vendors
        WHERE website IS NOT NULL
    """)

    with engine.begin() as conn:
        vendors = conn.execute(sql).mappings().all()

    updated = 0
    supplier_count = 0
    buyer_count = 0

    for v in vendors:

        result = classify(v)

        if not result:
            continue

        update_sql = text("""
            UPDATE core.vendors
            SET
                vendor_type = :vendor_type,
                quality_score = GREATEST(quality_score, :quality_score),
                supplier_probability = GREATEST(supplier_probability, :supplier_probability),
                buyer_probability = GREATEST(buyer_probability, :buyer_probability),
                status = :status
            WHERE id = :vendor_id
        """)

        with engine.begin() as conn:
            conn.execute(update_sql, {
                "vendor_id": v["id"],
                **result,
            })

        updated += 1

        if result["vendor_type"] == "supplier":
            supplier_count += 1
            print(f"[SUPPLIER] {v['name']}")

        else:
            buyer_count += 1
            print(f"[BUYER] {v['name']}")

    print("\nDONE")
    print("Updated:", updated)
    print("Supplier:", supplier_count)
    print("Buyer:", buyer_count)


if __name__ == "__main__":
    main()
