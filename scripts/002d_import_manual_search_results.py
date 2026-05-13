import argparse
import csv
import json
from urllib.parse import urlparse

from sqlalchemy import text
from core.db import engine


def domain_from_url(url):
    if not url:
        return None
    return urlparse(url).netloc.replace("www.", "")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default="data/manual_search_results.csv")
    args = parser.parse_args()

    sql = text("""
        INSERT INTO raw.google_search_results
            (keyword, product_group, source, title, url, domain, snippet, raw_json)
        VALUES
            (:keyword, :product_group, 'manual_search', :title, :url, :domain, :snippet, :raw_json)
        ON CONFLICT (keyword, url) DO NOTHING
    """)

    inserted = 0
    skipped = 0

    with open(args.file, newline="", encoding="utf-8") as f, engine.begin() as conn:
        for row in csv.DictReader(f):
            url = row.get("url")
            row["domain"] = row.get("domain") or domain_from_url(url)
            row["raw_json"] = json.dumps(dict(row), ensure_ascii=False)

            result = conn.execute(sql, row)
            if result.rowcount:
                inserted += 1
            else:
                skipped += 1

    print("DONE")
    print(f"Inserted: {inserted}")
    print(f"Skipped: {skipped}")


if __name__ == "__main__":
    main()
