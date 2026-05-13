import sys
import psycopg2

DB_NAME = "vendor_crawler"
DB_USER = "c"
DB_HOST = "/var/run/postgresql"
DB_PORT = 5432


def main():

    if len(sys.argv) < 3:
        print(
            "Usage: python scripts/004_add_vendor_product.py <vendor_id> <product_name>"
        )
        sys.exit(1)

    vendor_id = int(sys.argv[1])

    product_name = " ".join(sys.argv[2:]).strip()

    conn = psycopg2.connect(
        dbname=DB_NAME,
        user=DB_USER,
        host=DB_HOST,
        port=DB_PORT,
    )

    with conn:
        with conn.cursor() as cur:

            cur.execute(
                """
                INSERT INTO core.vendor_products
                    (
                        vendor_id,
                        product_name
                    )
                VALUES
                    (%s, %s)
                RETURNING id;
                """,
                (
                    vendor_id,
                    product_name,
                )
            )

            new_id = cur.fetchone()[0]

    conn.close()

    print(f"Saved vendor product ID: {new_id}")


if __name__ == "__main__":
    main()
