import argparse
from sqlalchemy import text
from core.db import engine


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--campaign", required=True)
    parser.add_argument("--approved-by", default="system")
    args = parser.parse_args()

    with engine.begin() as conn:
        campaign = conn.execute(text("""
            SELECT id, name, period
            FROM core.rfq_campaigns
            WHERE name = :name
            LIMIT 1
        """), {"name": args.campaign}).fetchone()

        if not campaign:
            raise ValueError(f"Campaign not found: {args.campaign}")

        result = conn.execute(text("""
            INSERT INTO core.approved_prices
                (
                    campaign_id,
                    item_id,
                    vendor_id,
                    selected_quote_line_id,
                    approved_qty,
                    approved_unit_price,
                    currency,
                    period,
                    approval_status,
                    approval_note,
                    approved_by
                )
            SELECT
                r.campaign_id,
                r.item_id,
                r.recommended_vendor_id,
                r.recommended_quote_line_id,
                q.quoted_qty,
                r.recommended_price,
                q.currency,
                :period,
                'auto_approved',
                'default from lowest price recommendation',
                :approved_by
            FROM core.rfq_recommendations r
            JOIN core.rfq_quote_lines q
              ON q.id = r.recommended_quote_line_id
            WHERE r.campaign_id = :campaign_id
            ON CONFLICT (item_id, period)
            DO UPDATE SET
                campaign_id = EXCLUDED.campaign_id,
                vendor_id = EXCLUDED.vendor_id,
                selected_quote_line_id = EXCLUDED.selected_quote_line_id,
                approved_qty = EXCLUDED.approved_qty,
                approved_unit_price = EXCLUDED.approved_unit_price,
                currency = EXCLUDED.currency,
                approval_status = 'auto_approved',
                approval_note = EXCLUDED.approval_note,
                approved_by = EXCLUDED.approved_by,
                approved_at = NOW(),
                updated_at = NOW()
        """), {
            "campaign_id": campaign.id,
            "period": campaign.period,
            "approved_by": args.approved_by,
        })

        print("AUTO APPROVE OK")
        print(f"Campaign: {campaign.name}")
        print(f"Period: {campaign.period}")
        print(f"Rows affected: {result.rowcount}")


if __name__ == "__main__":
    main()
