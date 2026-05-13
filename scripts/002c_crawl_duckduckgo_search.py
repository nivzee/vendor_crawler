import argparse
import csv
import time
from urllib.parse import quote_plus, urlparse, parse_qs, unquote

from playwright.sync_api import sync_playwright
from sqlalchemy import text

from core.db import engine


def domain_from_url(url):
    try:
        return urlparse(url).netloc.replace("www.", "")
    except Exception:
        return None


def unwrap_ddg_url(href):
    if not href:
        return None

    if href.startswith("//duckduckgo.com/l/?"):
        href = "https:" + href

    if "duckduckgo.com/l/?" in href:
        qs = parse_qs(urlparse(href).query)
        if "uddg" in qs:
            return unquote(qs["uddg"][0])

    return href


def load_seed_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def crawl_ddg(keyword, product_group=None, max_results=10, headless=True):
    results = []
    url = f"https://duckduckgo.com/html/?q={quote_plus(keyword)}"

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=headless,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        page = browser.new_page(
            viewport={"width": 1366, "height": 768},
            user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
        )

        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        time.sleep(3)

        anchors = page.locator("a.result__a")
        count = min(anchors.count(), max_results)

        for i in range(count):
            a = anchors.nth(i)
            title = a.inner_text(timeout=2000).strip()
            href = unwrap_ddg_url(a.get_attribute("href"))
            domain = domain_from_url(href)

            if not href or not domain:
                continue

            row = {
                "keyword": keyword,
                "product_group": product_group,
                "source": "duckduckgo_search",
                "title": title,
                "url": href,
                "domain": domain,
                "snippet": None,
                "raw_json": {
                    "href": href,
                    "title": title,
                },
            }

            results.append(row)
            print(f"[{len(results)}] {title[:90]} | {domain}")

        browser.close()

    return results


def insert_rows(rows):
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

    inserted = 0
    skipped = 0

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

        print(f"\n=== [{idx}] DuckDuckGo Search: {keyword} ({product_group}) ===")

        rows = crawl_ddg(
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
