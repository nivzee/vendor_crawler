import argparse

from core.db import SessionLocal
from core.models import Vendor

from sqlalchemy import text


def pick_channel(vendor):
    if vendor.email:
        return "email", vendor.email

    if vendor.facebook_url:
        return "facebook", vendor.facebook_url

    if vendor.zalo_phone:
        return "zalo", vendor.zalo_phone

    if vendor.phone:
        return "phone", vendor.phone

    return None, None


def is_bad_contact(contact):
    if not contact:
        return True

    c = contact.lower()

    bad_terms = [
        "sharer.php",
        "trangvang",
        "facebook.com/share",
        "mibextid",
        "vincom",
    ]

    return any(x in c for x in bad_terms)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--campaign-name", required=True)
    parser.add_argument("--product-group", required=True)

    args = parser.parse_args()

    db = SessionLocal()

    # create campaign
    result = db.execute(
        text("""
            INSERT INTO core.rfq_campaigns (
                name,
                product_group,
                status
            )
            VALUES (
                :name,
                :group,
                'draft'
            )
            RETURNING id
        """),
        {
            "name": args.campaign_name,
            "group": args.product_group,
        }
    )

    campaign_id = result.fetchone()[0]

    vendors = (
        db.query(Vendor)
        .filter(Vendor.category == args.product_group)
        .filter(Vendor.status == "active")
        .all()
    )

    inserted = 0
    skipped = 0

    for vendor in vendors:

        channel, contact = pick_channel(vendor)

        if is_bad_contact(contact):
            skipped += 1
            continue

        if not channel or not contact:
            skipped += 1
            continue

        db.execute(
            text("""
                INSERT INTO core.rfq_targets (
                    campaign_id,
                    vendor_id,
                    channel,
                    contact_value,
                    send_status
                )
                VALUES (
                    :campaign_id,
                    :vendor_id,
                    :channel,
                    :contact,
                    'pending'
                )
            """),
            {
                "campaign_id": campaign_id,
                "vendor_id": vendor.id,
                "channel": channel,
                "contact": contact,
            }
        )

        inserted += 1

        print(
            f"[TARGET] "
            f"{vendor.name} "
            f"| {channel} "
            f"| {contact}"
        )

    db.commit()
    db.close()

    print("\nDONE")
    print("Campaign ID:", campaign_id)
    print("Targets:", inserted)
    print("Skipped:", skipped)


if __name__ == "__main__":
    main()
