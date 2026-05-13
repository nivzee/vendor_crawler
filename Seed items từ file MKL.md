# Seed items từ file MKL hiện có

Mục tiêu:

* Đọc master sheet MKL cũ
* Tạo item master ban đầu vào `core.items`
* Không import quotation/vendor price
* Dùng để build item list nền trước

---

# 1. Tạo script

```bash
mkdir -p scripts
nano scripts/010_seed_items_from_mkl.py
```

Dán toàn bộ:

```python
import argparse
import re
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from core.db import engine


# =========================
# NORMALIZE
# =========================
def norm(x):
    if x is None or pd.isna(x):
        return None

    x = str(x).strip().lower()
    x = re.sub(r"\s+", " ", x)

    return x or None


# =========================
# CLEAN CODE
# =========================
def clean_code(x):
    if x is None or pd.isna(x):
        return None

    s = str(x).strip()

    if not s:
        return None

    if s.endswith(".0"):
        s = s[:-2]

    return s


# =========================
# GENERATE ITEM CODE
# =========================
def generate_item_code(conn):
    conn.execute(text("""
        CREATE SEQUENCE IF NOT EXISTS core.item_code_seq_unknown
        START 1;
    """))

    n = conn.execute(text("""
        SELECT nextval('core.item_code_seq_unknown')
    """)).scalar()

    return f"{int(n):09d}"


# =========================
# PICK COLUMN
# =========================
def pick_col(df, options):
    cols = {norm(c): c for c in df.columns}

    for opt in options:
        if norm(opt) in cols:
            return cols[norm(opt)]

    return None


# =========================
# MAIN
# =========================
def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--file", required=True)
    parser.add_argument("--sheet", default=0)
    parser.add_argument("--header-row", type=int, default=1)

    args = parser.parse_args()

    path = Path(args.file)

    df = pd.read_excel(
        path,
        sheet_name=args.sheet,
        header=args.header_row - 1,
    )

    # =========================
    # MAP COLUMNS
    # =========================
    col_group = pick_col(df, [
        "Item Group",
        "Category",
        "Group"
    ])

    col_code = pick_col(df, [
        "Item code",
        "Item Code",
        "Article Code",
        "Code"
    ])

    col_name = pick_col(df, [
        "Items Name",
        "Item Name",
        "Article Name",
        "Item"
    ])

    col_unit = pick_col(df, [
        "Unit",
        "ĐVT"
    ])

    if not col_name:
        raise ValueError("Cannot find item name column")

    inserted = 0
    skipped = 0

    with engine.begin() as conn:

        for _, row in df.iterrows():

            item_name = row.get(col_name)

            if pd.isna(item_name) or not str(item_name).strip():
                skipped += 1
                continue

            item_name = str(item_name).strip()
            normalized_name = norm(item_name)

            # =========================
            # DUP CHECK
            # =========================
            existing = conn.execute(text("""
                SELECT id
                FROM core.items
                WHERE normalized_name = :normalized_name
                LIMIT 1
            """), {
                "normalized_name": normalized_name
            }).fetchone()

            if existing:
                skipped += 1
                continue

            raw_code = clean_code(row.get(col_code)) if col_code else None

            # nếu code không phải 9 digits -> generate
            if raw_code and re.fullmatch(r"\d{9}", raw_code):
                final_code = raw_code
            else:
                final_code = generate_item_code(conn)

            unit = row.get(col_unit) if col_unit else None
            group_name = row.get(col_group) if col_group else None

            conn.execute(text("""
                INSERT INTO core.items
                    (
                        item_code,
                        item_name,
                        normalized_name,
                        unit,
                        status
                    )
                VALUES
                    (
                        :item_code,
                        :item_name,
                        :normalized_name,
                        :unit,
                        'active'
                    )
            """), {
                "item_code": final_code,
                "item_name": item_name,
                "normalized_name": normalized_name,
                "unit": None if pd.isna(unit) else str(unit).strip(),
            })

            inserted += 1

    print("SEED ITEMS OK")
    print(f"Inserted: {inserted}")
    print(f"Skipped : {skipped}")


if __name__ == "__main__":
    main()
```

---

# 2. Chạy seed từ file MKL cũ

Ví dụ:

```bash
python -m scripts.010_seed_items_from_mkl \
  --file "data/master/MKL T6.2025.xlsx" \
  --header-row 2
```

hoặc:

```bash
python -m scripts.010_seed_items_from_mkl \
  --file "data/master/MKL T6.2025.xlsx" \
  --sheet 0 \
  --header-row 2
```

---

# 3. Kiểm tra

```bash
psql "$DATABASE_URL" -c "
SELECT item_code, item_name, unit
FROM core.items
ORDER BY item_code
LIMIT 30;
"
```

---

# Logic hiện tại

* Nếu item code trong file là 9 digits:

  * giữ nguyên

* Nếu item code không hợp lệ:

  * generate:

```text
000000001
000000002
...
```

* Duplicate item name:

  * skip

* Chưa xử lý category mapping tự động

* Chưa xử lý alias vendor code

* Chưa xử lý fuzzy matching

Nhưng đủ tốt để tạo item master nền ban đầu.

