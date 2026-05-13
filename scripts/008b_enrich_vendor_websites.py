import re
import time
from datetime import datetime
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from sqlalchemy import text

from core.db import engine


EMAIL_REGEX = re.compile(
    r'([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)'
)

PHONE_REGEX = re.compile(
    r'(\+?\d[\d\s\-\(\)]{7,}\d)'
)


def extract_contacts(html, base_url):
    soup = BeautifulSoup(html, "html.parser")

    text_content = soup.get_text(" ", strip=True)

    emails = list(set(EMAIL_REGEX.findall(text_content)))

    phones = list(set(PHONE_REGEX.findall(text_content)))

    facebook_url = None
    contact_page = None
    zalo = None
    whatsapp = None

    for a in soup.find_all("a", href=True):

        href = a["href"]

        if "facebook.com" in href and not facebook_url:
            facebook_url = href

        if "zalo.me" in href and not zalo:
            zalo = href

        if "wa.me" in href and not whatsapp:
            whatsapp = href

        if (
            "contact" in href.lower()
            or "lien-he" in href.lower()
        ):
            contact_page = urljoin(base_url, href)

    return {
        "email": emails[0] if emails else None,
        "phone": phones[0] if phones else None,
        "facebook_url": facebook_url,
        "contact_page": contact_page,
        "zalo": zalo,
        "whatsapp": whatsapp,
    }


def main():

    sql = text("""
        SELECT id, website
        FROM core.vendors
        WHERE website IS NOT NULL
        AND enrichment_status = 'pending'
        ORDER BY is_verified DESC, id DESC
        LIMIT 100
    """)

    with engine.begin() as conn:
        vendors = conn.execute(sql).fetchall()

    print(f"Found vendors: {len(vendors)}")

    enriched = 0
    failed = 0

    for v in vendors:

        vendor_id = v.id
        website = v.website

        print(f"\n=== {vendor_id} | {website}")

        try:

            r = requests.get(
                website,
                timeout=15,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 "
                        "(X11; Linux x86_64) "
                        "AppleWebKit/537.36 "
                        "(KHTML, like Gecko) "
                        "Chrome/134 Safari/537.36"
                    )
                }
            )

            html = r.text

            data = extract_contacts(html, website)

            update_sql = text("""
                UPDATE core.vendors
                SET
                    email = COALESCE(email, :email),
                    phone = COALESCE(phone, :phone),
                    facebook_url = COALESCE(facebook_url, :facebook_url),
                    contact_page = COALESCE(contact_page, :contact_page),
                    zalo = COALESCE(zalo, :zalo),
                    whatsapp = COALESCE(whatsapp, :whatsapp),
                    enrichment_status = 'done',
                    enriched_at = NOW()
                WHERE id = :vendor_id
            """)

            with engine.begin() as conn:
                conn.execute(update_sql, {
                    "vendor_id": vendor_id,
                    **data
                })

            enriched += 1

            print("EMAIL:", data["email"])
            print("PHONE:", data["phone"])

        except Exception as e:

            failed += 1

            print("ERROR:", e)

        time.sleep(2)

    print("\nDONE")
    print("Enriched:", enriched)
    print("Failed:", failed)


if __name__ == "__main__":
    main()
