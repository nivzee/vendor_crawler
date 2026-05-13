# scripts/006_google_lens_search.py

import sys
from pathlib import Path
from playwright.sync_api import sync_playwright


def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/006_google_lens_search.py <image_path>")
        sys.exit(1)

    image_path = Path(sys.argv[1]).expanduser().resolve()

    if not image_path.exists():
        raise FileNotFoundError(image_path)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            slow_mo=300,
        )

        page = browser.new_page()

        # Google Images upload page
        page.goto("https://images.google.com/", wait_until="domcontentloaded")

        print("Opened Google Images")
        print("Image:", image_path)

        # Click camera / lens button
        try:
            page.get_by_label("Search by image").click(timeout=5000)
        except Exception:
            print("Could not auto-click camera button.")
            print("Please click the camera / Google Lens icon manually.")

        # Upload image
        try:
            file_input = page.locator("input[type='file']")
            file_input.set_input_files(str(image_path))
            print("Uploaded image to Google Lens.")
        except Exception:
            print("Could not auto-upload image.")
            print("Please upload manually:", image_path)

        print()
        print("Browser is open. Review Google Lens results manually.")
        print("Press ENTER here to close browser.")
        input()

        browser.close()


if __name__ == "__main__":
    main()
