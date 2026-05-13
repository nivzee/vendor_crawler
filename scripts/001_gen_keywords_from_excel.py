import pandas as pd
import os

def generate_keywords():
    excel_path = "data/task/Ut 6-14 Chưa Mua, Đã Có List Hàng v1.xlsx"
    if not os.path.exists(excel_path):
        print(f"File not found: {excel_path}")
        return

    df_list = pd.read_excel(excel_path, sheet_name="Danh sách")
    categories = df_list["Sheet"].dropna().unique().tolist()
    
    keywords = set()
    for cat in categories:
        clean_cat = cat.replace("_", " ").strip()
        if clean_cat:
            keywords.add(clean_cat)
            keywords.add(f"Cung cấp {clean_cat}")

    industry_keywords = [
        "Thiết bị bếp công nghiệp",
        "Dụng cụ nhà hàng khách sạn",
        "Horeca supplies",
        "Thiết bị buffet",
        "Dụng cụ pha chế",
        "Hóa chất vệ sinh công nghiệp",
        "Xe đẩy khách sạn",
        "Nội thất bể bơi",
        "Amenities khách sạn"
    ]
    keywords.update(industry_keywords)

    output_path = "data/seeds/horeca_keywords.txt"
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    with open(output_path, "w", encoding="utf-8") as f:
        for kw in sorted(list(keywords)):
            f.write(f"{kw}\n")
    
    print(f"Generated {len(keywords)} keywords to {output_path}")

if __name__ == "__main__":
    generate_keywords()
