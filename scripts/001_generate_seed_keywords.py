import csv


OUTPUT_FILE = "data/seed_products_generated.csv"


BRANDS = {
    "beer": [
        "Heineken",
        "Tiger",
        "Tsingtao",
        "Chang beer",
        "Corona beer",
        "Peroni",
        "Hạ Long beer",
    ],
    "liquor": [
        "rượu ba kích",
        "rượu men lá",
        "rượu sâm ngọc linh",
        "rượu mầm",
    ],
    "tobacco": [
        "Marlboro",
        "555 cigarette",
        "Dunhill",
        "Kent cigarette",
    ],
    "cigar": [
        "Cohiba",
        "Montecristo",
        "Romeo y Julieta",
        "Partagas",
        "Trinidad",
        "Bolivar",
    ],
}


CITIES = [
    "Vân Đồn",
    "Quảng Ninh",
    "Hạ Long",
    "Hải Phòng",
    "Hà Nội",
    "TP HCM",
]


INTENTS = [
    "đại lý",
    "nhà phân phối",
    "wholesaler",
    "supplier",
]


def build_keywords():
    rows = []

    for product_group, brands in BRANDS.items():
        for brand in brands:
            for city in CITIES:
                for intent in INTENTS:
                    rows.append({
                        "product_group": product_group,
                        "keyword": f"{intent} {brand} {city}",
                    })

    return rows


def main():
    rows = build_keywords()

    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["product_group", "keyword"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"Generated: {OUTPUT_FILE}")
    print(f"Keywords: {len(rows)}")


if __name__ == "__main__":
    main()
