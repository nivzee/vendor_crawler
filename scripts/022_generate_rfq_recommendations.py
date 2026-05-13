import argparse
from sqlalchemy import text
from core.db import engine


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--campaign", required=True)
    args = parser.parse_args()

    with engine.begin() as conn:
        campaign = conn.execute(text("""
            SELECT id, name
            FROM core.rfq_campaigns
            WHERE name = :name
            LIMIT 1
        """), {"name": args.campaign}).fetchone()

        if not campaign:
            raise ValueError(f"Campaign not found: {args.campaign}")

        campaign_id = campaign.id

        conn.execute(text("""
            DELETE FROM core.rfq_recommendations
            WHERE campaign_id = :campaign_id
        """), {"campaign_id": campaign_id})

        result = conn.execute(text("""
            INSERT INTO core.rfq_recommendations
                (
                    campaign_id,
                    item_id,
                    recommended_quote_line_id,
                    recommended_vendor_id,
                    recommended_price,
                    reason
                )
            SELECT
                campaign_id,
                item_id,
                id AS recommended_quote_line_id,
                vendor_id AS recommended_vendor_id,
                unit_price AS recommended_price,
                'lowest_price' AS reason
            FROM (
                SELECT
                    q.*,
                    ROW_NUMBER() OVER (
                        PARTITION BY q.campaign_id, q.item_id
                        ORDER BY q.unit_price ASC, q.id ASC
                    ) AS rn
                FROM core.rfq_quote_lines q
                WHERE q.campaign_id = :campaign_id
                  AND q.unit_price IS NOT NULL
            ) x
            WHERE rn = 1
        """), {"campaign_id": campaign_id})

        print("RECOMMENDATION OK")
        print(f"Campaign: {campaign.name}")
        print(f"Rows inserted: {result.rowcount}")


if __name__ == "__main__":
    main()
