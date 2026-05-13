import re
from datetime import datetime
from urllib.parse import urljoin

import requests
import urllib3
from bs4 import BeautifulSoup

from core.db import SessionLocal
from core.models import Vendor


urllib3.disable_warnings()

EMAIL_REGEX = r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    )
}


CONTACT_PATHS = [
    "",
    "/contact",
    "/contact-us",
    "/contacts",
    "/lien-he",
    "/lienhe",
    "/gioi-thieu",
]


def normalize_url(url):
    if not url:
        return None

    url = url.strip()

    if url.startswith("//"):
        return "https:" + url

    if not url.startswith("http"):
        return "https://" + url

    return url


def fetch_html(url):
    url = normalize_url(url)

    if not url:
        return None

    candidates = []

    if url.startswith("https://"):
        candidates.append(url)
        candidates.append(url.replace("https://", "http://", 1))
    elif url.startswith("http://"):
        candidates.append(url)
        candidates.append(url.replace("http://", "https://", 1))

    for candidate in candidates:
        try:
            print("FETCH:", candidate)

            r = requests.get(
                candidate,
                headers=HEADERS,
                timeout=20,
                allow_redirects=True,
                verify=False,
            )

            if r.status_code >= 400:
                continue

            if r.text:
                return r.text

        except Exception as e:
            print("FETCH ERROR:", e)

    return None


def extract_email(html):
    if not html:
        return None

    matches = re.findall(EMAIL_REGEX, html)

    blacklist = [
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
        ".gif",
        ".svg",
        "example.com",
        "domain.com",
        "wixpress.com",
        "sentry.io",
    ]

    for m in matches:
        lower = m.lower()

        if any(x in lower for x in blacklist):
            continue

        return m

    return None


def extract_social_links(html):
    links = {
        "facebook": None,
        "telegram": None,
        "whatsapp": None,
        "zalo": None,
    }

    if not html:
        return links

    soup = BeautifulSoup(html, "lxml")

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        h = href.lower()

        if "facebook.com" in h and not links["facebook"]:
            links["facebook"] = href

        if "t.me" in h and not links["telegram"]:
            links["telegram"] = href

        if "wa.me" in h and not links["whatsapp"]:
            links["whatsapp"] = href

        if "zalo.me" in h and not links["zalo"]:
            links["zalo"] = href

    return links


def enrich_vendor(vendor):
    website = normalize_url(vendor.website)

    if not website:
        return False

    print(f"\n=== {vendor.id} | {vendor.name} ===")
    print("WEBSITE:", website)

    updated = False
    lower_site = website.lower()

    # Direct social URLs from Google Maps
    if "facebook.com" in lower_site:
        if not vendor.facebook_url:
            vendor.facebook_url = website
            updated = True
        vendor.last_enriched_at = datetime.utcnow()
        print("direct facebook:", website)
        return updated

    if "zalo.me" in lower_site:
        if not vendor.zalo_phone:
            vendor.zalo_phone = website
            updated = True
        vendor.last_enriched_at = datetime.utcnow()
        print("direct zalo:", website)
        return updated

    found_email = None
    found_socials = {
        "facebook": None,
        "telegram": None,
        "whatsapp": None,
        "zalo": None,
    }

    for path in CONTACT_PATHS:
        target = urljoin(website, path)

        html = fetch_html(target)

        if not html:
            continue

        if not found_email:
            found_email = extract_email(html)

        socials = extract_social_links(html)

        for k, v in socials.items():
            if v and not found_socials[k]:
                found_socials[k] = v

        if found_email or any(found_socials.values()):
            break

    if found_email and not vendor.email:
        vendor.email = found_email
        updated = True

    if found_socials["facebook"] and not vendor.facebook_url:
        vendor.facebook_url = found_socials["facebook"]
        updated = True

    if found_socials["telegram"] and not vendor.telegram_url:
        vendor.telegram_url = found_socials["telegram"]
        updated = True

    if found_socials["whatsapp"] and not vendor.whatsapp_phone:
        vendor.whatsapp_phone = found_socials["whatsapp"]
        updated = True

    if found_socials["zalo"] and not vendor.zalo_phone:
        vendor.zalo_phone = found_socials["zalo"]
        updated = True

    vendor.last_enriched_at = datetime.utcnow()

    print("email:", found_email)
    print("facebook:", found_socials["facebook"])
    print("zalo:", found_socials["zalo"])

    return updated


def main():
    db = SessionLocal()

    vendors = (
        db.query(Vendor)
        .filter(Vendor.website.isnot(None))
        .order_by(Vendor.id.asc())
        .all()
    )

    updated_count = 0
    checked_count = 0

    for vendor in vendors:
        try:
            checked_count += 1

            updated = enrich_vendor(vendor)
            db.commit()

            if updated:
                updated_count += 1

        except Exception as e:
            db.rollback()
            print("ERROR:", e)

    db.close()

    print("\nDONE")
    print("Checked:", checked_count)
    print("Updated:", updated_count)


if __name__ == "__main__":
    main()
