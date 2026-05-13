import sys
from pathlib import Path
import shutil
import psycopg2
from datetime import datetime

DB_NAME = "vendor_crawler"
DB_USER = "c"
DB_HOST = "/var/run/postgresql"
DB_PORT = 5432

IMAGE_DIR = Path("data/image_requests")


def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/001_register_image_request.py <image_path> [note]")
        sys.exit(1)

    src = Path(sys.argv[1])
    note = sys.argv[2] if len(sys.argv) >= 3 else None

    if not src.exists():
        raise FileNotFoundError(src)

    IMAGE_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = IMAGE_DIR / f"{timestamp}_{src.name}"
    shutil.copy2(src, dst)

    print("DB:", DB_NAME)

    conn = psycopg2.connect(
        dbname=DB_NAME,
        user=DB_USER,
        host=DB_HOST,
        port=DB_PORT,
    )

    with conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO raw.image_requests
                    (file_path, original_filename, note)
                VALUES
                    (%s, %s, %s)
                RETURNING id;
                """,
                (str(dst), src.name, note),
            )
            image_request_id = cur.fetchone()[0]

    conn.close()

    print(f"Saved image request ID: {image_request_id}")
    print(f"File: {dst}")


if __name__ == "__main__":
    main()
