import json

from core.db import SessionLocal
from core.models import Vendor
from core.normalizer import normalize_text


with open("config/category_rules.json", "r", encoding="utf-8") as f:
    CATEGORY_RULES = json.load(f)


GLOBAL_KEEP_TERMS = [
    "supplier",
    "manufacturer",
    "factory",
    "industrial",
    "công ty",
    "tnhh",
    "jsc",
    "joint stock",
    "công nghiệp",
    "thiết bị",
    "distributor",
]

GLOBAL_REJECT_TERMS = [
    "hotel",
    "resort",
    "villa",
    "homestay",
    "restaurant",
    "buffet",
    "bbq",
    "cafe",
    "coffee",
    "bar",
    "karaoke",
    "wedding",
    "palace",
    "swimming pool",
    "bể bơi",
]


def has_any(text, terms):
    return any(t in text for t in terms)


def get_category_terms(category):
    if not category:
        return [], []

    rules = CATEGORY_RULES.get(category)

    if not rules:
        return [], []

    return (
        [normalize_text(x) for x in rules.get("keep_terms", [])],
        [normalize_text(x) for x in rules.get("reject_terms", [])],
    )


def score_vendor(v):
    name = normalize_text(v.name) or ""
    address = normalize_text(v.address) or ""
    category = normalize_text(v.category) or ""
    website = normalize_text(v.website) or ""

    text = " ".join([name, address, category, website])

    category_keep, category_reject = get_category_terms(v.category)

    quality = 0
    supplier_prob = 0.0
    buyer_prob = 0.0

    vendor_type = "unknown"
    reject_reason = None

    if v.phone:
        quality += 20

    if v.website:
        quality += 15

    if v.address:
        quality += 10

    if has_any(text, GLOBAL_KEEP_TERMS):
        quality += 20
        supplier_prob += 0.35

    if has_any(text, category_keep):
        quality += 30
        supplier_prob += 0.40

    if has_any(text, GLOBAL_REJECT_TERMS):
        quality -= 35
        buyer_prob += 0.55

    if has_any(text, category_reject):
        quality -= 40
        buyer_prob += 0.35

    quality = max(0, min(100, quality))
    supplier_prob = max(0, min(1, supplier_prob))
    buyer_prob = max(0, min(1, buyer_prob))

    if buyer_prob >= 0.70 and supplier_prob < 0.55:
        vendor_type = "buyer_entity"
        reject_reason = "buyer_entity"

    elif supplier_prob >= 0.55:
        vendor_type = "supplier"

    elif v.phone and v.address:
        vendor_type = "possible_supplier"

    else:
        vendor_type = "unknown"

    return vendor_type, quality, supplier_prob, buyer_prob, reject_reason


def main():
    db = SessionLocal()

    vendors = db.query(Vendor).all()

    updated = 0
    rejected = 0
    kept = 0

    for v in vendors:

        vendor_type, quality, supplier_prob, buyer_prob, reject_reason = score_vendor(v)

        v.vendor_type = vendor_type
        v.quality_score = quality
        v.supplier_probability = supplier_prob
        v.buyer_probability = buyer_prob
        v.reject_reason = reject_reason

        if reject_reason and not v.is_verified:
            v.status = "rejected_by_rule"
            rejected += 1

        else:
            if v.status == "rejected_by_rule":
                v.status = "active"

            kept += 1

        updated += 1

    db.commit()
    db.close()

    print("DONE")
    print(f"Updated: {updated}")
    print(f"Kept: {kept}")
    print(f"Rejected by rule: {rejected}")


if __name__ == "__main__":
    main()
