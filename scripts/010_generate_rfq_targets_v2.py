import argparse
from datetime import datetime

import pandas as pd
from sqlalchemy import text

from core.db import engine


def build_must_any_filter(terms):
    if not terms:
        return "", {}

    clauses = []
    params = {}

    for i, term in enumerate(terms):
        key = f"term_{i}"
        clauses.append(f"""
            (
                name ILIKE :{key}
                OR address ILIKE :{key}
                OR website ILIKE :{key}
            )
        """)
        params[key] = f"%{term}%"

    return " AND (" + " OR ".join(clauses) + ")", params


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--category", required=True)
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--output", default=None)
    parser.add_argument(
        "--must-any",
        default="",
        help="Comma-separated terms that must appear in name/address/website/category"
    )
    args = parser.parse_args()

    must_terms = [
        x.strip()
        for x in args.must_any.split(",")
        if x.strip()
    ]

    output = args.output or f"data/rfq_targets_{args.category}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

    must_sql, must_params = build_must_any_filter(must_terms)

    sql = f"""
        SELECT
            id,
            name,
            phone,
            email,
            website,
            facebook_url,
            address,
            category,
            vendor_type,
            quality_score,
            supplier_probability,
            buyer_probability,
            is_verified,
            response_score,
            preferred_supplier,
            blacklist,
            status
        FROM core.vendors
        WHERE status = 'active'
          AND blacklist = FALSE
          AND category = :category
          AND vendor_type IN ('supplier', 'possible_supplier')
          AND (
                is_verified = TRUE
                OR quality_score >= 50
                OR supplier_probability >= 0.55
          )
          {must_sql}
        ORDER BY
            is_verified DESC,
            preferred_supplier DESC,
            supplier_probability DESC,
            quality_score DESC,
            response_score DESC,
            id DESC
        LIMIT :limit
    """

    params = {
        "category": args.category,
        "limit": args.limit,
    }
    params.update(must_params)

    with engine.begin() as conn:
        df = pd.read_sql(text(sql), conn, params=params)

    df.to_excel(output, index=False)

    print(f"Exported: {output}")
    print(f"Rows: {len(df)}")

    if must_terms:
        print(f"Must match any: {must_terms}")

    if not df.empty:
        print(df[[
            "id", "name", "phone", "category",
            "quality_score", "supplier_probability"
        ]].head(30).to_string(index=False))


if __name__ == "__main__":
    main()
