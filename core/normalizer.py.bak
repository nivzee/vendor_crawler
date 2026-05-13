import re
import unicodedata
from difflib import SequenceMatcher


GENERIC_NAMES = {
    "bia",
    "beer",
    "liquor",
    "cigar",
    "rượu",
    "thuốc lá",
}


GOOD_NAME_TERMS = [
    "thiết bị", "dụng cụ", "inox", "bếp", "kitchen", "buffet", "hotel", "restaurant",
    "nhà hàng", "khách sạn", "bia", "beer", "rượu", "liquor", "wine",
    "distributor", "supplier", "wholesaler", "nhà phân phối", "đại lý",
]


BAD_NAME_TERMS = [
    "karaoke",
    "pickleball",
    "xe máy",
    "asphalt",
    "sơn",
    "tạp hóa",
    "hàu",
    "sữa chua",
    "bạt nhựa",
    "spa",
    "gym",
    "trà sữa",
    "sonasea",
]


GOOD_CATEGORY_TERMS = [
    "thiết bị", "dụng cụ", "nội thất", "kitchen", "restaurant supply", "hotel supply",
    "distributor", "wholesaler", "store", "supplier", "hóa chất", "chemical", "phụ kiện",
    "beer", "bia", "liquor", "wine",
]


BAD_CATEGORY_TERMS = [
    "restaurant", "cafe", "coffee shop", "quán ăn", "nhà hàng",
    "gym", "spa", "karaoke", "massage", "xe máy", "hotel", "resort",
]


def normalize_text(value):
    if not value:
        return None

    value = str(value).strip().lower()
    value = unicodedata.normalize("NFC", value)
    value = re.sub(r"\s+", " ", value)

    return value


def normalize_phone(value):
    if not value:
        return None

    digits = re.sub(r"\D+", "", str(value))

    if digits.startswith("84") and len(digits) >= 10:
        digits = "0" + digits[2:]

    return digits or None


def normalize_vendor_name(value):
    value = normalize_text(value)

    if not value:
        return None

    noise_words = [
        "công ty tnhh",
        "công ty cổ phần",
        "cty tnhh",
        "ctcp",
        "cửa hàng",
    ]

    for word in noise_words:
        value = value.replace(word, "")

    value = re.sub(r"\s+", " ", value).strip()

    return value or None


def is_generic_vendor_name(value):
    if not value:
        return True

    value = normalize_text(value)

    if value in GENERIC_NAMES:
        return True

    if len(value) <= 3:
        return True

    return False


def similarity(a, b):
    if not a or not b:
        return 0

    return SequenceMatcher(None, a, b).ratio()


def contains_terms(text, terms):
    text = normalize_text(text) or ""

    for term in terms:
        if term in text:
            return True

    return False


def relevance_score(
    raw_name=None,
    raw_category=None,
    keyword=None,
):
    score = 0

    raw_name = normalize_text(raw_name) or ""
    raw_category = normalize_text(raw_category) or ""
    keyword = normalize_text(keyword) or ""

    # GOOD NAME TERMS
    for term in GOOD_NAME_TERMS:
        if term in raw_name:
            score += 15

    # BAD NAME TERMS
    for term in BAD_NAME_TERMS:
        if term in raw_name:
            score -= 40

    # GOOD CATEGORY TERMS
    for term in GOOD_CATEGORY_TERMS:
        if term in raw_category:
            score += 20

    # BAD CATEGORY TERMS
    for term in BAD_CATEGORY_TERMS:
        if term in raw_category:
            score -= 50

    # keyword overlap
    keyword_tokens = set(keyword.split())
    name_tokens = set(raw_name.split())

    overlap = keyword_tokens.intersection(name_tokens)

    score += len(overlap) * 5

    return score


def score_vendor(
    raw_name=None,
    raw_phone=None,
    raw_address=None,
    raw_website=None,
    raw_category=None,
    keyword=None,
):
    score = 0

    if raw_name:
        score += 20

    if raw_phone:
        score += 20

    if raw_address:
        score += 10

    if raw_website:
        score += 10

    score += relevance_score(
        raw_name=raw_name,
        raw_category=raw_category,
        keyword=keyword,
    )

    return max(0, min(score, 100))
