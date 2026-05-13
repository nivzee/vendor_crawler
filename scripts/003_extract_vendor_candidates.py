from sqlalchemy.exc import IntegrityError

from core.db import SessionLocal
from core.models import (
    RawVendorSearchResult,
    VendorCandidate,
)

from core.normalizer import (
    normalize_vendor_name,
    normalize_phone,
    normalize_text,
    score_vendor,
)


def main():
    db = SessionLocal()

    inserted = 0
    skipped = 0

    raw_rows = (
        db.query(RawVendorSearchResult)
        .order_by(RawVendorSearchResult.id.asc())
        .all()
    )

    for raw in raw_rows:

        normalized_name = normalize_vendor_name(raw.raw_name)
        normalized_phone = normalize_phone(raw.raw_phone)
        normalized_address = normalize_text(raw.raw_address)

        score = score_vendor(
            raw_name=raw.raw_name,
            raw_phone=raw.raw_phone,
            raw_address=raw.raw_address,
            raw_website=raw.raw_website,
            raw_category=raw.raw_category,
            keyword=raw.keyword,
        )

        candidate = VendorCandidate(
            raw_id=raw.id,

            name=raw.raw_name,
            normalized_name=normalized_name,

            phone=normalized_phone,
            address=normalized_address,
            website=raw.raw_website,

            product_keyword=raw.keyword,
            product_group=raw.product_group,

            source=raw.source,
            confidence_score=score,
        )

        db.add(candidate)

        try:
            db.commit()
            inserted += 1

            print(
                f"[INSERTED] "
                f"{candidate.name} | "
                f"score={candidate.confidence_score}"
            )

        except IntegrityError:
            db.rollback()
            skipped += 1

            print(
                f"[SKIPPED DUPLICATE] "
                f"{candidate.name}"
            )

    db.close()

    print("\nDONE")
    print(f"Inserted: {inserted}")
    print(f"Skipped: {skipped}")


if __name__ == "__main__":
    main()
