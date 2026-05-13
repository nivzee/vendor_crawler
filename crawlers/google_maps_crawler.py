import time
from urllib.parse import quote_plus, unquote

from playwright.sync_api import sync_playwright


def safe_text(locator):
    try:
        if locator.count() > 0:
            return locator.first.inner_text(timeout=1500).strip()
    except Exception:
        return None
    return None


def name_from_maps_url(url: str):
    try:
        marker = "/place/"
        if marker not in url:
            return None
        part = url.split(marker, 1)[1].split("/data=", 1)[0]
        return unquote(part).replace("+", " ").strip()
    except Exception:
        return None


def crawl_google_maps(keyword: str, product_group: str = None, max_results: int = 10, headless: bool = False):
    results = []
    url = f"https://www.google.com/maps/search/{quote_plus(keyword)}"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        page = browser.new_page(viewport={"width": 1366, "height": 768})
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        time.sleep(5)

        try:
            feed = page.locator('div[role="feed"]').first
            for _ in range(5):
                feed.evaluate("(el) => el.scrollTop = el.scrollHeight")
                time.sleep(2)
        except Exception:
            pass

        cards = page.locator('a[href*="/maps/place/"]')
        count = min(cards.count(), max_results)
        seen_links = set()

        for i in range(count):
            try:
                card = cards.nth(i)
                link = card.get_attribute("href")

                if not link or link in seen_links:
                    continue

                seen_links.add(link)
                card.click(timeout=5000)
                time.sleep(3)

                name = name_from_maps_url(link)
                h1_name = safe_text(page.locator("h1"))

                if not name and h1_name and h1_name.lower() != "results":
                    name = h1_name

                category = safe_text(page.locator('button[jsaction*="category"]'))

                address = safe_text(
                    page.locator('button[data-item-id="address"] div.fontBodyMedium')
                )

                phone = safe_text(
                    page.locator('button[data-item-id^="phone"] div.fontBodyMedium')
                )

                website = None
                try:
                    website_btn = page.locator('a[data-item-id="authority"]').first
                    if website_btn.count() > 0:
                        website = website_btn.get_attribute("href")
                except Exception:
                    pass

                rating_text = safe_text(page.locator('div.F7nice span[aria-hidden="true"]'))
                rating = None
                try:
                    if rating_text:
                        rating = float(rating_text.replace(",", "."))
                except Exception:
                    rating = None

                row = {
                    "keyword": keyword,
                    "product_group": product_group,
                    "source": "google_maps",
                    "raw_name": name,
                    "raw_address": address,
                    "raw_phone": phone,
                    "raw_website": website,
                    "raw_category": category,
                    "rating": rating,
                    "url": link,
                }

                results.append(row)
                print(f"[{len(results)}] {name} | {phone} | {address}")

            except Exception as e:
                print("Skip card:", e)

        browser.close()

    return results


if __name__ == "__main__":
    rows = crawl_google_maps(
        keyword="Heineken beer supplier Hải Phòng",
        product_group="beer",
        max_results=5,
        headless=False,
    )

    print("\nRESULTS:")
    for row in rows:
        print(row)
