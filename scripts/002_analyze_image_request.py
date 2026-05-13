import sys
import psycopg2

DB_NAME = "vendor_crawler"
DB_USER = "c"
DB_HOST = "/var/run/postgresql"
DB_PORT = 5432


def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/002_analyze_image_request.py <image_request_id>")
        sys.exit(1)

    image_request_id = int(sys.argv[1])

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
                SELECT file_path, original_filename
                FROM raw.image_requests
                WHERE id = %s;
                """,
                (image_request_id,),
            )
            row = cur.fetchone()

            if not row:
                raise ValueError(f"Image request not found: {image_request_id}")

            file_path, original_filename = row

            print("Image:", file_path)
            print("Filename:", original_filename)
            print()

            item_name_guess = input("Tên hàng đoán được: ").strip()
            category_guess = input("Nhóm hàng/category: ").strip()
            keywords_raw = input("Keywords, ngăn cách bằng dấu phẩy: ").strip()
            confidence_raw = input("Confidence 0-1, bỏ trống = 0.6: ").strip()

            keywords = [x.strip() for x in keywords_raw.split(",") if x.strip()]
            confidence = float(confidence_raw) if confidence_raw else 0.6

            description_generated = f"""
Cần tìm nhà cung cấp sản phẩm tương tự hình ảnh đính kèm.

Tên hàng dự kiến: {item_name_guess}
Nhóm hàng: {category_guess}
Từ khóa tìm kiếm: {", ".join(keywords)}

Yêu cầu vendor báo giá sản phẩm tương đương hoặc gần giống, kèm:
- hình ảnh sản phẩm
- kích thước
- vật liệu
- màu sắc/hoàn thiện
- đơn giá
- MOQ nếu có
- thời gian giao hàng
- điều kiện bảo hành
""".strip()

            cur.execute(
                """
                INSERT INTO core.image_item_candidates
                    (
                        image_request_id,
                        item_name_guess,
                        category_guess,
                        keywords,
                        description_generated,
                        confidence
                    )
                VALUES
                    (%s, %s, %s, %s, %s, %s)
                RETURNING id;
                """,
                (
                    image_request_id,
                    item_name_guess,
                    category_guess,
                    keywords,
                    description_generated,
                    confidence,
                ),
            )

            candidate_id = cur.fetchone()[0]

    conn.close()

    print()
    print(f"Saved candidate ID: {candidate_id}")
    print()
    print(description_generated)


if __name__ == "__main__":
    main()
