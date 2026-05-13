import pandas as pd

from core.db import SessionLocal
from core.models import VendorCandidate


OUTPUT_FILE = "data/staging_vendor_review.xlsx"


def main():
    db = SessionLocal()

    rows = (
        db.query(VendorCandidate)
        .order_by(
            VendorCandidate.confidence_score.desc(),
            VendorCandidate.id.asc(),
        )
        .all()
    )

    data = []

    for r in rows:
        data.append({
            "candidate_id": r.id,
            "name": r.name,
            "normalized_name": r.normalized_name,
            "phone": r.phone,
            "address": r.address,
            "website": r.website,
            "product_group": r.product_group,
            "product_keyword": r.product_keyword,
            "source": r.source,
            "confidence_score": r.confidence_score,
            "status": r.status,
            "review_note": "",
        })

    df = pd.DataFrame(data)

    with pd.ExcelWriter(
        OUTPUT_FILE,
        engine="openpyxl"
    ) as writer:

        df.to_excel(
            writer,
            sheet_name="vendor_review",
            index=False,
        )

        ws = writer.sheets["vendor_review"]

        widths = {
            "A": 12,
            "B": 40,
            "C": 35,
            "D": 18,
            "E": 60,
            "F": 35,
            "G": 18,
            "H": 40,
            "I": 18,
            "J": 18,
            "K": 15,
            "L": 40,
        }

        for col, width in widths.items():
            ws.column_dimensions[col].width = width

    db.close()

    print(f"Exported: {OUTPUT_FILE}")
    print(f"Rows: {len(df)}")


if __name__ == "__main__":
    main()
