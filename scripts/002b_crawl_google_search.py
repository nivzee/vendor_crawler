import argparse
import csv
import time
from urllib.parse import quote_plus, urlparse

from playwright.sync_api import sync_playwright
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from core.db import engine


def domain_from_url(url):
    try:
        return urlparse(url).netloc.replace("www.", "")
    except Exception:
        return None


def load_seed_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def crawl_google_search(keyword, product_group=None, max_results=10, headless=True):
    results = []
    url = f"https://www.google.com/search?q={quote_plus(keyword)}"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        page = browser.new_page(
            viewport={"width": 1366, "height": 768},
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/134.0.0.0 Safari/537.36"
            )
        )

        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        time.sleep(3)

        links = page.locator("a")
        seen = set()

        for i in range(links.count()):
            if len(results) >= max_results:
                break

            try:
                a = links.nth(i)
                href = a.get_attribute("href")
                text = a.inner_text(timeout=1000).strip()

                if not href or not text:
                    continue

                if not href.startswith("http"):
                    continue

                bad_domains = [
                    "google.",
                    "youtube.com",
                    "facebook.com",
                    "support.google",
                    "accounts.google",
                    "maps.google",
                    "translate.google",
                ]

                domain = domain_from_url(href)

                if not domain:
                    continue

                if any(bad in domain for bad in bad_domains):
                    continue

                if href in seen:
                    continue

                seen.add(href)

                row = {
                    "keyword": keyword,
                    "product_group": product_group,
                    "source": "google_search",
                    "title": text[:500],
                    "url": href,
                    "domain": domain,
                    "snippet": None,
                    "raw_json": {
                        "href": href,
                        "text": text,
                    },
                }

                results.append(row)

                print(f"[{len(results)}] {text[:80]} | {domain}")

            except Exception:
                continue

        browser.close()

    return results


def insert_rows(rows):
    inserted = 0
    skipped = 0

    sql = text("""
        INSERT INTO raw.google_search_results
            (
                keyword,
                product_group,
                source,
                title,
                url,
                domain,
                snippet,
                raw_json
            )
        VALUES
            (
                :keyword,
                :product_group,
                :source,
                :title,
                :url,
                :domain,
                :snippet,
                :raw_json
            )
        ON CONFLICT (keyword, url) DO NOTHING
    """)

    with engine.begin() as conn:
        for row in rows:
            result = conn.execute(sql, row)
            if result.rowcount:
                inserted += 1
            else:
                skipped += 1

    return inserted, skipped


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--limit-keywords", type=int, default=5)
    parser.add_argument("--max-results", type=int, default=10)
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()

    seed_rows = load_seed_rows(args.seed)

    total_inserted = 0
    total_skipped = 0

    for idx, seed in enumerate(seed_rows[:args.limit_keywords], start=1):
        product_group = seed["product_group"]
        keyword = seed["keyword"]

        print(f"\n=== [{idx}] Google Search: {keyword} ({product_group}) ===")

        rows = crawl_google_search(
            keyword=keyword,
            product_group=product_group,
            max_results=args.max_results,
            headless=args.headless,
        )

        inserted, skipped = insert_rows(rows)

        total_inserted += inserted
        total_skipped += skipped

        print(f"Inserted: {inserted}, skipped: {skipped}")
        time.sleep(2)

    print("\nDONE")
    print(f"Total inserted: {total_inserted}")
    print(f"Total skipped: {total_skipped}")


if __name__ == "__main__":
    main()
