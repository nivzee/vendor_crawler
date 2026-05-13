from core.normalizer import normalize_text


SUPPLIER_PATTERNS = [
    "thiết bị", "dụng cụ", "equipment", "supply", "supplies",
    "phân phối", "nhà phân phối", "distributor",
    "xưởng", "factory", "manufacturer",
    "showroom", "tổng kho", "kho",
    "công ty", "tnhh", "jsc", "joint stock",
    "sản xuất", "inox", "industrial", "công nghiệp",
]

BUYER_PATTERNS = [
    "restaurant", "nhà hàng", "bbq", "buffet chay",
    "yakiniku", "hotpot", "lẩu", "sushi",
    "coffee", "cafe", "bar",
    "hotel", "khách sạn", "resort", "villa",
    "wedding", "palace", "tiệc cưới",
    "swimming pool", "bể bơi", "hồ bơi",
]

OVERRIDE_KEEP_PATTERNS = [
    "thiết bị buffet",
    "dụng cụ buffet",
    "nồi hâm buffet",
    "khay hâm buffet",
    "thiết bị bể bơi",
    "thiết bị hồ bơi",
    "dụng cụ pha chế",
    "barista supplies",
    "glass co",
    "chai lọ thủy tinh",
    "ly thủy tinh",
    "xưởng in ly",
    "thiết bị bếp",
    "bếp công nghiệp",
    "hóa chất",
    "nội thất",
]

OVERRIDE_REJECT_PATTERNS = [
    "buffet chay",
    "bbq buffet",
    "nhà hàng",
    "seafood restaurant",
    "wedding and convention",
    "trung tâm hội nghị",
    "khách sạn",
    "hotel",
    "resort",
]


def has_any(text, patterns):
    text = normalize_text(text) or ""
    return any((normalize_text(p) or "") in text for p in patterns)


def classify_business_entity(name=None, category=None, address=None, website=None, phone=None):
    text = " ".join([
        normalize_text(name) or "",
        normalize_text(category) or "",
        normalize_text(address) or "",
        normalize_text(website) or "",
    ])

    supplier_signal = has_any(text, SUPPLIER_PATTERNS)
    buyer_signal = has_any(text, BUYER_PATTERNS)
    override_keep = has_any(text, OVERRIDE_KEEP_PATTERNS)
    override_reject = has_any(text, OVERRIDE_REJECT_PATTERNS)

    supplier_probability = 0.0
    buyer_probability = 0.0
    quality_score = 0.0
    vendor_type = "unknown"
    reject_reason = None

    if phone:
        quality_score += 20
    if address:
        quality_score += 10
    if website:
        quality_score += 15

    if supplier_signal:
        supplier_probability += 0.45
        quality_score += 25

    if override_keep:
        supplier_probability += 0.40
        quality_score += 35
        buyer_probability = max(0, buyer_probability - 0.30)

    if buyer_signal:
        buyer_probability += 0.55
        quality_score -= 30

    if override_reject and not override_keep:
        buyer_probability += 0.35
        quality_score -= 30

    quality_score = max(0, min(100, quality_score))
    supplier_probability = max(0, min(1, supplier_probability))
    buyer_probability = max(0, min(1, buyer_probability))

    if buyer_probability >= 0.70 and supplier_probability < 0.55:
        vendor_type = "buyer_entity"
        reject_reason = "buyer_entity"
    elif supplier_probability >= 0.55:
        vendor_type = "supplier"
    elif phone and address:
        vendor_type = "possible_supplier"
    else:
        vendor_type = "unknown"

    return {
        "vendor_type": vendor_type,
        "quality_score": quality_score,
        "supplier_probability": supplier_probability,
        "buyer_probability": buyer_probability,
        "reject_reason": reject_reason,
        "supplier_signal": supplier_signal,
        "buyer_signal": buyer_signal,
        "override_keep": override_keep,
        "override_reject": override_reject,
    }
