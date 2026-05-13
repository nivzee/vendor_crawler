# scripts/005_auto_extract_vendor_products.py

import psycopg2

DB_NAME = "vendor_crawler"
DB_USER = "c"
DB_HOST = "/var/run/postgresql"
DB_PORT = 5432

KEYWORDS = [
    "pool furniture",
    "outdoor furniture",
    "sofa",
    "cushion",
    "security service",
    "cleaning chemical",
    "minibar",
    "built-in bench seating",
    "outdoor bench",
    "pool bench",
    "resort furniture",
]


def main():
    conn = psycopg2.connect(
        dbname=DB_NAME,
        user=DB_USER,
        host=DB_HOST,
        port=DB_PORT,
    )

    inserted = 0

    with conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, name, description
                FROM core.vendors
                WHERE description IS NOT NULL
                  AND description <> '';
            """)

            vendors = cur.fetchall()

            for vendor_id, vendor_name, description in vendors:
                description_lower = description.lower()

                for kw in KEYWORDS:
                    if kw.lower() in description_lower:
                        cur.execute("""
                            INSERT INTO core.vendor_products
                                (vendor_id, product_name, category)
                            VALUES
                                (%s, %s, %s);
                        """, (vendor_id, kw, "auto_extracted"))

                        inserted += 1
                        print(f"Inserted: {vendor_name} -> {kw}")

    conn.close()
    print(f"Done. Inserted {inserted} vendor_products.")


if __name__ == "__main__":
    main()
