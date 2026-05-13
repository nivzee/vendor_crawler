import argparse
import json
import subprocess
import sys

from sqlalchemy import text

from core.db import engine


def norm(x):
    return str(x).strip().lower()


def ensure_vendor(conn, vendor_name):
    normalized = norm(vendor_name)

    row = conn.execute(text("""
        SELECT id
        FROM core.vendors
        WHERE normalized_name = :normalized
        LIMIT 1
    """), {
        "normalized": normalized
    }).fetchone()

    if row:
        return row.id

    return conn.execute(text("""
        INSERT INTO core.vendors
            (name, normalized_name, status)
        VALUES
            (:name, :normalized, 'active')
        RETURNING id
    """), {
        "name": vendor_name,
        "normalized": normalized,
    }).scalar()


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--file", required=True)
    parser.add_argument("--vendor", required=True)
    parser.add_argument("--profile-name", default="default")

    args = parser.parse_args()

    cmd = [
        sys.executable,
        "-m",
        "scripts.038_detect_quotation_profile",
        "--file",
        args.file,
    ]

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        check=True,
    )

    detected = json.loads(result.stdout)

    with engine.begin() as conn:
        vendor_id = ensure_vendor(conn, args.vendor)

        conn.execute(text("""
            INSERT INTO core.quotation_import_profiles
            (
                vendor_id,
                profile_name,
                sheet_name,
                header_row,
                column_map,
                status,
                updated_at
            )
            VALUES
            (
                :vendor_id,
                :profile_name,
                :sheet_name,
                :header_row,
                CAST(:column_map AS JSONB),
                'active',
                NOW()
            )
            ON CONFLICT (vendor_id, profile_name)
            DO UPDATE SET
                sheet_name = EXCLUDED.sheet_name,
                header_row = EXCLUDED.header_row,
                column_map = EXCLUDED.column_map,
                status = 'active',
                updated_at = NOW()
        """), {
            "vendor_id": vendor_id,
            "profile_name": args.profile_name,
            "sheet_name": detected["selected_sheet"],
            "header_row": detected["selected_header_row"],
            "column_map": json.dumps(
                detected["column_map"],
                ensure_ascii=False,
            ),
        })

    print("PROFILE SAVED")
    print("Vendor:", args.vendor)
    print("Profile:", args.profile_name)
    print("Sheet:", detected["selected_sheet"])
    print("Header row:", detected["selected_header_row"])
    print("Column map:")
    print(json.dumps(detected["column_map"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
