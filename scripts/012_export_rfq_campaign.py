import argparse
import pandas as pd
from sqlalchemy import text

from core.db import engine


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--campaign-id", type=int, required=True)
    args = parser.parse_args()

    sql = """
        SELECT
            c.id AS campaign_id,
            c.name AS campaign_name,
            v.id AS vendor_id,
            v.name AS vendor_name,
            v.phone,
            v.email,
            v.facebook_url,
            t.channel,
            t.contact_value,
            t.send_status,
            m.message_text
        FROM core.rfq_targets t
        JOIN core.rfq_campaigns c
          ON c.id = t.campaign_id
        JOIN core.vendors v
          ON v.id = t.vendor_id
        LEFT JOIN core.rfq_messages m
          ON m.target_id = t.id
         AND m.direction = 'outbound'
        WHERE c.id = :campaign_id
        ORDER BY t.id
    """

    df = pd.read_sql(
        text(sql),
        engine,
        params={"campaign_id": args.campaign_id},
    )

    output = f"data/rfq_campaign_{args.campaign_id}.xlsx"

    df.to_excel(output, index=False)

    print(f"Exported: {output}")
    print(f"Rows: {len(df)}")


if __name__ == "__main__":
    main()
