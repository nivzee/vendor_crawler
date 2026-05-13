import argparse
import csv
import time

from sqlalchemy.exc import IntegrityError

from core.db import SessionLocal
from core.models import RawVendorSearchResult
from crawlers.google_maps_crawler import crawl_google_maps


def insert_raw_rows(db, rows):
    inserted = 0
    skipped = 0

    for row in rows:
        obj = RawVendorSearchResult(
            keyword=row.get("keyword"),
            product_group=row.get("product_group"),
            source=row.get("source", "google_maps"),
            raw_name=row.get("raw_name"),
            raw_address=row.get("raw_address"),
            raw_phone=row.get("raw_phone"),
            raw_website=row.get("raw_website"),
            raw_category=row.get("raw_category"),
            rating=row.get("rating"),
            raw_json=row,
        )

        db.add(obj)

        try:
            db.commit()
            inserted += 1
        except IntegrityError:
            db.rollback()
            skipped += 1

    return inserted, skipped


def load_seed_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", default="data/seed_products.csv")
    parser.add_argument("--limit-keywords", type=int, default=1)
    parser.add_argument("--max-results", type=int, default=5)
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()

    seed_rows = load_seed_rows(args.seed)

    db = SessionLocal()

    total_inserted = 0
    total_skipped = 0

    try:
        for idx, seed in enumerate(seed_rows[:args.limit_keywords], start=1):
            product_group = seed["product_group"]
            keyword = seed["keyword"]

            print(f"\n=== [{idx}] Crawling: {keyword} ({product_group}) ===")

            rows = crawl_google_maps(
                keyword=keyword,
                product_group=product_group,
                max_results=args.max_results,
                headless=args.headless,
            )

            inserted, skipped = insert_raw_rows(db, rows)

            total_inserted += inserted
            total_skipped += skipped

            print(f"Inserted: {inserted}, skipped duplicate: {skipped}")

            time.sleep(2)

    finally:
        db.close()

    print("\nDONE")
    print(f"Total inserted: {total_inserted}")
    print(f"Total skipped: {total_skipped}")


if __name__ == "__main__":
    main()
