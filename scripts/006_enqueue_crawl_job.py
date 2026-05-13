import argparse
import csv
from datetime import datetime

from core.db import SessionLocal
from core.models import CrawlJob, CrawlJobItem


def load_seed_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--name", default=None)
    parser.add_argument("--limit-keywords", type=int, default=None)
    args = parser.parse_args()

    rows = load_seed_rows(args.seed)

    if args.limit_keywords:
        rows = rows[:args.limit_keywords]

    db = SessionLocal()

    job = CrawlJob(
        name=args.name or f"crawl job {datetime.utcnow().isoformat()}",
        seed_file=args.seed,
        status="pending",
        total_items=len(rows),
        completed_items=0,
        failed_items=0,
    )

    db.add(job)
    db.commit()
    db.refresh(job)

    job_id = job.id

    for row in rows:
        item = CrawlJobItem(
            job_id=job_id,
            product_group=row["product_group"],
            keyword=row["keyword"],
            status="pending",
        )
        db.add(item)

    db.commit()

    print(f"Created job_id={job_id}")
    print(f"Items={len(rows)}")

    db.close()


if __name__ == "__main__":
    main()
