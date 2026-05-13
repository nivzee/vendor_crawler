from datetime import datetime
from sqlalchemy.exc import IntegrityError

from core.db import SessionLocal
from core.models import (
    CrawlJob,
    CrawlJobItem,
    RawVendorSearchResult,
)

from crawlers.google_maps_crawler import crawl_google_maps


def insert_raw_rows(db, rows):
    inserted = 0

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

    return inserted


def process_job(job_id):
    db = SessionLocal()

    job = db.query(CrawlJob).filter_by(id=job_id).first()

    if not job:
        print("Job not found")
        return

    job.status = "running"
    job.started_at = datetime.utcnow()
    db.commit()

    items = (
        db.query(CrawlJobItem)
        .filter_by(job_id=job_id, status="pending")
        .order_by(CrawlJobItem.id.asc())
        .all()
    )

    for item in items:
        try:
            print(f"\n=== Crawling: {item.keyword} ===")

            item.status = "running"
            item.started_at = datetime.utcnow()
            db.commit()

            rows = crawl_google_maps(
                keyword=item.keyword,
                product_group=item.product_group,
                max_results=5,
                headless=True,
            )

            inserted = insert_raw_rows(db, rows)

            item.status = "done"
            item.result_count = inserted
            item.finished_at = datetime.utcnow()

            job.completed_items += 1

            db.commit()

            print(f"Inserted: {inserted}")

        except Exception as e:
            db.rollback()

            item.status = "failed"
            item.error = str(e)
            item.finished_at = datetime.utcnow()

            job.failed_items += 1

            db.commit()

            print(f"FAILED: {e}")

    remaining = (
        db.query(CrawlJobItem)
        .filter(
            CrawlJobItem.job_id == job_id,
            CrawlJobItem.status.in_(["pending", "running"])
        )
        .count()
    )

    if remaining == 0:
        job.status = "done"
        job.finished_at = datetime.utcnow()
        db.commit()

    db.close()

    print("\nJOB COMPLETE")


def main():
    db = SessionLocal()

    job = (
        db.query(CrawlJob)
        .filter_by(status="pending")
        .order_by(CrawlJob.id.asc())
        .first()
    )

    db.close()

    if not job:
        print("No pending jobs")
        return

    print(f"Processing job_id={job.id}")
    process_job(job.id)


if __name__ == "__main__":
    main()
