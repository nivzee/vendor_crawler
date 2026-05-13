import argparse
import re
import time
from datetime import datetime

from playwright.sync_api import sync_playwright
from sqlalchemy import text

from core.db import SessionLocal
from core.models import RawVendorSearchResult


EMAIL_REGEX = r'[\w\.-]+@[\w\.-]+\.\w+'


def safe_text(locator, timeout=1500):
    try:
        if locator.count() > 0:
            return locator.first.inner_text(timeout=timeout).strip()
    except Exception:
        return None
    return None


def safe_attr(locator, attr, timeout=1500):
    try:
        if locator.count() > 0:
            return locator.first.get_attribute(attr, timeout=timeout)
    except Exception:
        return None
    return None


def extract_review_count(page):
    try:
        text_value = safe_text(page.locator('button[jsaction*="pane.rating.moreReviews"]'))
        if not text_value:
            return None

        m = re.search(r"([\d,\.]+)", text_value)
        if not m:
            return None

        return int(m.group(1).replace(",", "").replace(".", ""))
    except Exception:
        return None


def extract_website(page):
    selectors = [
        'a[data-item-id="authority"]',
        'a[aria-label^="Website"]',
        'a[href^="http"]:has-text("Website")',
    ]

    for sel in selectors:
        try:
            loc = page.locator(sel).first
            if loc.count() > 0:
                href = loc.get_attribute("href")
                if href:
                    return href
        except Exception:
            pass

    return None


def extract_phone(page):
    selectors = [
        'button[data-item-id^="phone"] div.fontBodyMedium',
        'button[aria-label^="Phone"]',
    ]

    for sel in selectors:
        value = safe_text(page.locator(sel))
        if value:
            return value

    return None


def extract_address(page):
    selectors = [
        'button[data-item-id="address"] div.fontBodyMedium',
        'button[aria-label^="Address"]',
    ]

    for sel in selectors:
        value = safe_text(page.locator(sel))
        if value:
            return value

    return None


def extract_category(page):
    value = safe_text(page.locator('button[jsaction*="category"]'))
    return value


def extract_plus_code(page):
    value = safe_text(page.locator('button[data-item-id="oloc"] div.fontBodyMedium'))
    return value


def extract_opening_hours(page):
    try:
        btn = page.locator('button[data-item-id="oh"]').first
        if btn.count() > 0:
            return btn.inner_text(timeout=1500).strip()
    except Exception:
        return None

    return None


def extract_email_from_page_text(page):
    try:
        body = page.locator("body").inner_text(timeout=3000)
        matches = re.findall(EMAIL_REGEX, body)
        if matches:
            return matches[0]
    except Exception:
        return None

    return None


def scrape_detail(page, url):
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    time.sleep(4)

    return {
        "raw_website": extract_website(page),
        "raw_phone": extract_phone(page),
        "raw_address": extract_address(page),
        "raw_category": extract_category(page),
        "review_count": extract_review_count(page),
        "opening_hours": extract_opening_hours(page),
        "plus_code": extract_plus_code(page),
        "email": extract_email_from_page_text(page),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()

    db = SessionLocal()

    rows = (
        db.query(RawVendorSearchResult)
        .filter(RawVendorSearchResult.source == "google_maps")
        .filter(RawVendorSearchResult.detail_scraped == False)  # noqa
        .order_by(RawVendorSearchResult.id.asc())
        .limit(args.limit)
        .all()
    )

    print(f"Rows to detail scrape: {len(rows)}")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=args.headless)
        page = browser.new_page(viewport={"width": 1366, "height": 768})

        for row in rows:
            try:
                raw_json = row.raw_json or {}
                url = raw_json.get("url")

                if not url:
                    row.detail_scraped = True
                    row.enriched_at = datetime.utcnow()
                    db.commit()
                    continue

                print(f"\n=== {row.id} | {row.raw_name} ===")

                data = scrape_detail(page, url)

                for key, value in data.items():
                    if value:
                        setattr(row, key, value)

                row.detail_scraped = True
                row.enriched_at = datetime.utcnow()

                db.commit()

                print("website:", row.raw_website)
                print("phone:", row.raw_phone)
                print("category:", row.raw_category)
                print("reviews:", row.review_count)

            except Exception as e:
                db.rollback()

                db.execute(
                    text("""
                        UPDATE raw.vendor_search_results
                        SET detail_scraped = TRUE,
                            enriched_at = NOW()
                        WHERE id = :id
                    """),
                    {"id": row.id},
                )
                db.commit()

                print("FAILED:", e)

        browser.close()

    db.close()

    print("\nDONE")


if __name__ == "__main__":
    main()
