from sqlalchemy.exc import IntegrityError

from core.db import SessionLocal
from core.models import VendorCandidate, Vendor
from core.normalizer import similarity


MIN_QUALITY_SCORE = 60
MIN_SUPPLIER_PROBABILITY = 0.55
SIMILARITY_THRESHOLD = 0.92


def vendor_exists(db, normalized_name):
    existing = db.query(Vendor).all()

    for v in existing:
        score = similarity(normalized_name, v.normalized_name)

        if score >= SIMILARITY_THRESHOLD:
            return v

    return None


def main():
    db = SessionLocal()

    inserted = 0
    skipped = 0
    rejected = 0

    candidates = (
        db.query(VendorCandidate)
        .filter(VendorCandidate.status == "approved")
        .filter(VendorCandidate.entity_type.in_(["supplier", "possible_supplier"]))
        .filter(VendorCandidate.quality_score >= MIN_QUALITY_SCORE)
        .filter(VendorCandidate.supplier_probability >= MIN_SUPPLIER_PROBABILITY)
        .order_by(VendorCandidate.quality_score.desc())
        .all()
    )

    print(f"Candidates to promote: {len(candidates)}")

    for c in candidates:

        existing = vendor_exists(db, c.normalized_name)

        if existing:
            c.status = "promoted"
            db.commit()

            skipped += 1
            print(f"[FUZZY DUPLICATE] {c.name}")
            continue

        vendor = Vendor(
            name=c.name,
            normalized_name=c.normalized_name,
            phone=c.phone,
            address=c.address,
            website=c.website,
            category=c.product_group,
            status="active",
        )

        db.add(vendor)

        try:
            db.commit()

            c.status = "promoted"
            db.commit()

            inserted += 1

            print(
                f"[PROMOTED] {c.name} "
                f"| quality={c.quality_score} "
                f"| supplier_prob={c.supplier_probability}"
            )

        except IntegrityError:
            db.rollback()
            skipped += 1
            print(f"[DB DUPLICATE] {c.name}")

    db.close()

    print("\nDONE")
    print(f"Promoted: {inserted}")
    print(f"Skipped: {skipped}")
    print(f"Rejected: {rejected}")


if __name__ == "__main__":
    main()
