from sqlalchemy import text
from core.db import engine


sql = text("""
INSERT INTO staging.vendor_candidates
    (
        name,
        normalized_name,
        phone,
        address,
        website,
        product_keyword,
        product_group,
        source,
        confidence_score,
        status
    )
SELECT
    title AS name,
    LOWER(title) AS normalized_name,
    NULL AS phone,
    NULL AS address,
    url AS website,
    keyword AS product_keyword,
    product_group,
    source,
    60 AS confidence_score,
    'new' AS status
FROM raw.google_search_results
ON CONFLICT (normalized_name, phone, address) DO NOTHING;
""")


def main():
    with engine.begin() as conn:
        result = conn.execute(sql)

    print("DONE")
    print(f"Inserted candidates: {result.rowcount}")


if __name__ == "__main__":
    main()
