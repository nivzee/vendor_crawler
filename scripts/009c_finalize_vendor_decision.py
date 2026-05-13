from sqlalchemy import text

from core.db import engine


SUPPLIER_THRESHOLD = 0.30
BUYER_THRESHOLD = -0.30


def decide(v):

    supplier = v["supplier_probability"] or 0
    buyer = v["buyer_probability"] or 0

    final_score = round(supplier - buyer, 3)

    decision = "review_required"
    review_required = True
    status = v["status"]

    if final_score >= SUPPLIER_THRESHOLD:

        decision = "supplier"

        review_required = False

        if status.startswith("rejected"):
            status = "active"

    elif final_score <= BUYER_THRESHOLD:

        decision = "buyer_entity"

        review_required = False

        status = "rejected_final"

    return {
        "final_score": final_score,
        "decision": decision,
        "review_required": review_required,
        "status": status,
    }


def main():

    sql = text("""
        SELECT
            id,
            name,
            supplier_probability,
            buyer_probability,
            status
        FROM core.vendors
    """)

    with engine.begin() as conn:
        vendors = conn.execute(sql).mappings().all()

    updated = 0
    suppliers = 0
    buyers = 0
    reviews = 0

    for v in vendors:

        result = decide(v)

        update_sql = text("""
            UPDATE core.vendors
            SET
                final_decision_score = :final_score,
                final_decision = :decision,
                review_required = :review_required,
                status = :status
            WHERE id = :vendor_id
        """)

        with engine.begin() as conn:
            conn.execute(update_sql, {
                "vendor_id": v["id"],
                **result,
            })

        updated += 1

        if result["decision"] == "supplier":
            suppliers += 1

        elif result["decision"] == "buyer_entity":
            buyers += 1

        else:
            reviews += 1

    print("\nDONE")
    print("Updated:", updated)
    print("Supplier:", suppliers)
    print("Buyer:", buyers)
    print("Review required:", reviews)


if __name__ == "__main__":
    main()
