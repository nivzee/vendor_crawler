from datetime import datetime

import pandas as pd
from sqlalchemy import text

from core.db import engine


VALID_DECISIONS = {
    "keep_supplier",
    "reject",
    "needs_more_info",
    "preferred_supplier",
    "blacklist",
}


def apply_decision(row):

    decision = str(row.get("manual_decision") or "").strip()

    if decision not in VALID_DECISIONS:
        return None

    update = {
        "vendor_type": None,
        "status": None,
        "review_required": False,
        "is_verified": False,
    }

    if decision == "keep_supplier":

        update["vendor_type"] = "supplier"
        update["status"] = "active"
        update["is_verified"] = True

    elif decision == "preferred_supplier":

        update["vendor_type"] = "supplier"
        update["status"] = "preferred_supplier"
        update["is_verified"] = True

    elif decision == "reject":

        update["vendor_type"] = "buyer_entity"
        update["status"] = "rejected_manual"

    elif decision == "blacklist":

        update["vendor_type"] = "blacklisted"
        update["status"] = "blacklisted"

    elif decision == "needs_more_info":

        update["review_required"] = True
        update["status"] = "needs_more_info"

    return update


def main():

    import argparse

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--file",
        required=True,
    )

    parser.add_argument(
        "--reviewer",
        default="procurement_team",
    )

    args = parser.parse_args()

    df = pd.read_excel(args.file)

    updated = 0
    skipped = 0

    for _, row in df.iterrows():

        decision_data = apply_decision(row)

        if not decision_data:
            skipped += 1
            continue

        sql = text("""
            UPDATE core.vendors
            SET
                vendor_type = COALESCE(:vendor_type, vendor_type),
                status = :status,
                review_required = :review_required,
                is_verified = :is_verified,
                manual_decision = :manual_decision,
                manual_note = :manual_note,
                reviewed_by = :reviewed_by,
                reviewed_at = NOW()
            WHERE id = :vendor_id
        """)

        with engine.begin() as conn:
            conn.execute(sql, {
                "vendor_id": int(row["id"]),
                "manual_decision": row.get("manual_decision"),
                "manual_note": row.get("manual_note"),
                "reviewed_by": args.reviewer,
                **decision_data,
            })

        updated += 1

    print("\nDONE")
    print("Updated:", updated)
    print("Skipped:", skipped)


if __name__ == "__main__":
    main()
