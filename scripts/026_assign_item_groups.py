import argparse
from sqlalchemy import text
from core.db import engine


def generate_group_item_code(conn, group_code):

    row = conn.execute(text("""
        SELECT MAX(item_code)
        FROM core.items
        WHERE item_code LIKE :prefix
    """), {
        "prefix": f"{group_code}%"
    }).fetchone()

    max_code = row[0]

    if not max_code:
        return f"{group_code}001"

    next_number = int(max_code[-3:]) + 1

    return f"{group_code}{next_number:03d}"

def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--item-code", required=True)
    parser.add_argument("--group-code", required=True)

    args = parser.parse_args()

    with engine.begin() as conn:

        item = conn.execute(text("""
            SELECT id, item_code, item_name
            FROM core.items
            WHERE item_code = :item_code
            LIMIT 1
        """), {
            "item_code": args.item_code
        }).fetchone()

        if not item:
            raise ValueError("Item not found")

        group_row = conn.execute(text("""
            SELECT id, code, name
            FROM core.item_groups
            WHERE code = :code
            LIMIT 1
        """), {
            "code": args.group_code
        }).fetchone()

        if not group_row:
            raise ValueError("Group not found")

        new_code = generate_group_item_code(
            conn,
            args.group_code
        )

        conn.execute(text("""
            UPDATE core.items
            SET
                item_code = :new_code,
                item_group_id = :group_id
            WHERE id = :item_id
        """), {
            "new_code": new_code,
            "group_id": group_row.id,
            "item_id": item.id,
        })

        print("ITEM UPDATED")
        print("Old code :", item.item_code)
        print("New code :", new_code)
        print("Group    :", group_row.name)
        print("Item     :", item.item_name)


if __name__ == "__main__":
    main()

