import argparse
import json
import re
from pathlib import Path

import pandas as pd


COLUMN_CANDIDATES = {
    "item_code": [
        "article code",
        "item code",
        "code",
        "sku",
        "mã hàng",
        "ma hang",
        "mã sp",
    ],
    "item_name": [
        "article name",
        "item name",
        "items name",
        "product name",
        "item",
        "tên hàng",
        "ten hang",
        "tên sản phẩm",
    ],
    "unit": [
        "unit",
        "đvt",
        "dvt",
        "uom",
    ],
    "qty": [
        "qty",
        "quantity",
        "quantities",
        "sl",
        "số lượng",
    ],
    "unit_price": [
        "unit price",
        "price",
        "đơn giá",
        "don gia",
        "vnd",
        "ex vat",
    ],
    "vendor_product_name": [
        "thông tin sản phẩm từ ncc",
        "thong tin san pham tu ncc",
        "vendor product",
        "vendor item",
        "supplier product",
        "offered product",
    ],
    "note": [
        "note",
        "ghi chú",
        "ghi chu",
        "remark",
        "remarks",
    ],
    
}


def norm(x):
    if x is None or pd.isna(x):
        return ""

    x = str(x).strip().lower()
    x = re.sub(r"\s+", " ", x)
    return x


def score_header_row(values):
    score = 0
    normalized_values = [norm(v) for v in values]

    for cell in normalized_values:
        for _, candidates in COLUMN_CANDIDATES.items():
            for c in candidates:
                if c in cell:
                    score += 1

    non_empty = sum(1 for v in normalized_values if v)
    score += min(non_empty, 10) * 0.1

    return score


def detect_sheet_and_header(path):
    xls = pd.ExcelFile(path)

    best = None

    for sheet in xls.sheet_names:
        preview = pd.read_excel(
            path,
            sheet_name=sheet,
            header=None,
            nrows=20,
        )

        for idx, row in preview.iterrows():
            score = score_header_row(row.tolist())

            candidate = {
                "sheet_name": sheet,
                "header_row": int(idx + 1),
                "score": score,
            }

            if best is None or score > best["score"]:
                best = candidate

    return best


def map_columns(df):
    result = {}

    for col in df.columns:
        col_norm = norm(col)

        for target, candidates in COLUMN_CANDIDATES.items():
            if target in result:
                continue

            for c in candidates:
                if c in col_norm:
                    result[target] = str(col)
                    break

    return result


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--file", required=True)
    parser.add_argument("--sheet", default=None)
    parser.add_argument("--header-row", type=int, default=None)

    args = parser.parse_args()

    path = Path(args.file)

    if not path.exists():
        raise FileNotFoundError(path)

    detected = detect_sheet_and_header(path)

    sheet_name = args.sheet or detected["sheet_name"]
    header_row = args.header_row or detected["header_row"]

    df = pd.read_excel(
        path,
        sheet_name=sheet_name,
        header=header_row - 1,
        nrows=20,
    )

    column_map = map_columns(df)

    output = {
        "file": str(path),
        "detected": detected,
        "selected_sheet": sheet_name,
        "selected_header_row": header_row,
        "columns": [str(c) for c in df.columns],
        "column_map": column_map,
    }

    print(json.dumps(
        output,
        indent=2,
        ensure_ascii=False,
    ))


if __name__ == "__main__":
    main()
