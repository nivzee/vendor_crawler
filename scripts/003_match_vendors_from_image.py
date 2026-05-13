import sys
import psycopg2

DB_NAME = "vendor_crawler"
DB_USER = "c"
DB_HOST = "/var/run/postgresql"
DB_PORT = 5432


def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/003_match_vendors_from_image.py <candidate_id>")
        sys.exit(1)

    candidate_id = int(sys.argv[1])

    conn = psycopg2.connect(
        dbname=DB_NAME,
        user=DB_USER,
        host=DB_HOST,
        port=DB_PORT,
    )

    with conn:
        with conn.cursor() as cur:

            # =========================
            # LOAD IMAGE CANDIDATE
            # =========================

            cur.execute(
                """
                SELECT
                    image_request_id,
                    item_name_guess,
                    category_guess,
                    keywords
                FROM core.image_item_candidates
                WHERE id = %s;
                """,
                (candidate_id,)
            )

            row = cur.fetchone()

            if not row:
                raise ValueError("candidate not found")

            image_request_id, item_name, category, keywords = row

            print()
            print("ITEM:", item_name)
            print("CATEGORY:", category)
            print("KEYWORDS:", keywords)
            print()

            matched_vendor_ids = set()

            # =========================
            # SEARCH VENDORS
            # =========================

            for kw in keywords:

                print(f"Searching keyword: {kw}")

                cur.execute(
                    """
                    SELECT
                        v.id,
                        v.name
                    FROM core.vendors v
                    LEFT JOIN core.vendor_products vp
                        ON vp.vendor_id = v.id
                    WHERE
                        LOWER(v.name) LIKE LOWER(%s)
                        OR LOWER(vp.product_name) LIKE LOWER(%s)
                    LIMIT 20;
                    """,
                    (
                        f"%{kw}%",
                    )
                )

                rows = cur.fetchall()

                for vendor_id, vendor_name in rows:

                    if vendor_id in matched_vendor_ids:
                        continue

                    matched_vendor_ids.add(vendor_id)

                    print(f"  MATCH: {vendor_name}")

                    cur.execute(
                        """
                        INSERT INTO core.image_vendor_matches
                            (
                                image_request_id,
                                vendor_id,
                                match_reason,
                                score
                            )
                        VALUES
                            (%s, %s, %s, %s);
                        """,
                        (
                            image_request_id,
                            vendor_id,
                            f"keyword match: {kw}",
                            0.5
                        )
                    )

    conn.close()

    print()
    print(f"Saved {len(matched_vendor_ids)} vendor matches")


if __name__ == "__main__":
    main()
