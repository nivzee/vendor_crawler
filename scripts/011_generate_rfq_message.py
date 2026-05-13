import argparse

from sqlalchemy import text

from core.db import SessionLocal


EMAIL_TEMPLATE = """
Xin chào {vendor_name},

Bên mình hiện đang tìm nhà cung cấp cho các sản phẩm sau:

{product_lines}

Mong nhận được:
- bảng giá sỉ
- MOQ
- catalogue
- thông tin giao hàng

Xin cảm ơn.
"""


SOCIAL_TEMPLATE = """
Chào shop,

Bên mình đang tìm nguồn các sản phẩm:

{product_lines}

Cho mình xin:
- bảng giá sỉ
- MOQ
- catalogue

Cảm ơn shop.
"""


def build_product_lines(product_list, product_group):
    products = product_list or product_group or ""

    return "\n".join(
        f"- {x.strip()}"
        for x in products.split(",")
        if x.strip()
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--campaign-id", type=int, required=True)
    args = parser.parse_args()

    db = SessionLocal()

    rows = db.execute(
        text("""
            SELECT
                t.id,
                t.channel,
                v.name,
                c.product_group,
                c.product_list
            FROM core.rfq_targets t
            JOIN core.vendors v
              ON v.id = t.vendor_id
            JOIN core.rfq_campaigns c
              ON c.id = t.campaign_id
            WHERE t.campaign_id = :campaign_id
        """),
        {"campaign_id": args.campaign_id}
    ).fetchall()

    generated = 0

    for row in rows:
        target_id = row[0]
        channel = row[1]
        vendor_name = row[2]
        product_group = row[3]
        product_list = row[4]

        product_lines = build_product_lines(
            product_list=product_list,
            product_group=product_group,
        )

        if channel == "email":
            message = EMAIL_TEMPLATE.format(
                vendor_name=vendor_name,
                product_lines=product_lines,
            )
        else:
            message = SOCIAL_TEMPLATE.format(
                product_lines=product_lines,
            )

        db.execute(
            text("""
                INSERT INTO core.rfq_messages (
                    target_id,
                    direction,
                    message_text
                )
                VALUES (
                    :target_id,
                    'outbound',
                    :message
                )
            """),
            {
                "target_id": target_id,
                "message": message.strip(),
            }
        )

        generated += 1
        print(f"[GENERATED] target={target_id}")

    db.commit()
    db.close()

    print("\nDONE")
    print("Generated:", generated)


if __name__ == "__main__":
    main()
