from core.db import SessionLocal
from core.models import VendorCandidate
from core.normalizer import normalize_text, is_generic_vendor_name


SUPPLIER_TERMS = [
    "supplier", "manufacturer", "factory", "wholesaler", "distributor",
    "nhà cung cấp", "nhà phân phối", "đại lý", "tổng kho", "kho",
    "công ty", "cty", "tnhh", "sản xuất", "xưởng", "nhà máy",
    "thiết bị", "vật tư", "nội thất", "hóa chất", "dụng cụ",
]

BUYER_TERMS = [
    "hotel", "resort", "villa", "homestay", "restaurant", "cafe",
    "khách sạn", "khu nghỉ dưỡng", "nhà hàng", "quán", "bar",
    "wyndham", "sonasea", "harbor city",
]

GENERIC_LOCATION_TERMS = [
    "vân đồn", "van don", "quảng ninh", "quang ninh",
    "hạ long", "ha long", "hải phòng", "hai phong",
    "móng cái", "mong cai", "hà nội", "ha noi",
]

BAD_TERMS = ["karaoke", "spa", "gym", "pickleball", "xe máy"]


def contains_any(text, terms):
    text = normalize_text(text) or ""
    return any(term in text for term in terms)


def classify_candidate(c):
    name = normalize_text(c.name) or ""
    normalized_name = normalize_text(c.normalized_name) or ""
    address = normalize_text(c.address) or ""
    keyword = normalize_text(c.product_keyword) or ""
    website = normalize_text(c.website) or ""

    full_text = " ".join([name, normalized_name, address, keyword, website])

    has_phone = bool(c.phone)
    has_website = bool(c.website)
    generic = is_generic_vendor_name(normalized_name)

    supplier_signal = contains_any(full_text, SUPPLIER_TERMS)
    buyer_signal = contains_any(full_text, BUYER_TERMS)
    location_only = normalized_name in GENERIC_LOCATION_TERMS
    bad_signal = contains_any(full_text, BAD_TERMS)

    supplier_probability = 0.0
    buyer_probability = 0.0
    quality_score = 0.0
    entity_type = "unknown"
    reject_reason = None

    if has_phone:
        quality_score += 20
    if has_website:
        quality_score += 15
    if address:
        quality_score += 10

    if supplier_signal:
        quality_score += 35
        supplier_probability += 0.55

    if has_phone and supplier_signal:
        supplier_probability += 0.20

    if has_website and supplier_signal:
        supplier_probability += 0.15

    if buyer_signal:
        buyer_probability += 0.70
        quality_score -= 35

    if location_only:
        buyer_probability += 0.40
        quality_score -= 60

    if generic:
        quality_score -= 40

    if bad_signal:
        quality_score -= 30

    if buyer_probability >= 0.60:
        entity_type = "buyer_entity"
        reject_reason = "buyer_entity"
    elif location_only:
        entity_type = "generic_location"
        reject_reason = "generic_location"
    elif generic:
        entity_type = "generic_name"
        reject_reason = "generic_name"
    elif supplier_probability >= 0.55:
        entity_type = "supplier"
    elif has_phone and address:
        entity_type = "possible_supplier"
    else:
        entity_type = "unknown"

    quality_score = max(0, min(100, quality_score))
    supplier_probability = max(0, min(1, supplier_probability))
    buyer_probability = max(0, min(1, buyer_probability))

    if reject_reason:
        new_status = "rejected"
    elif quality_score >= 60 and supplier_probability >= 0.55:
        new_status = "approved"
    elif quality_score >= 35:
        new_status = "reviewed"
    else:
        new_status = "new"

    return {
        "entity_type": entity_type,
        "quality_score": quality_score,
        "supplier_probability": supplier_probability,
        "buyer_probability": buyer_probability,
        "reject_reason": reject_reason,
        "review_priority": int(quality_score),
        "has_phone": has_phone,
        "has_website": has_website,
        "is_generic_name": generic,
        "status": new_status,
    }


def main():
    db = SessionLocal()
    rows = db.query(VendorCandidate).all()

    updated = 0

    for c in rows:
        result = classify_candidate(c)

        c.entity_type = result["entity_type"]
        c.quality_score = result["quality_score"]
        c.supplier_probability = result["supplier_probability"]
        c.buyer_probability = result["buyer_probability"]
        c.reject_reason = result["reject_reason"]
        c.review_priority = result["review_priority"]
        c.has_phone = result["has_phone"]
        c.has_website = result["has_website"]
        c.is_generic_name = result["is_generic_name"]

        if c.status in ("new", "reviewed", "rejected"):
            c.status = result["status"]

        updated += 1

    db.commit()
    db.close()

    print("DONE")
    print(f"Scored: {updated}")


if __name__ == "__main__":
    main()
