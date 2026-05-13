import sys
import subprocess
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st
from sqlalchemy import text

from core.db import engine


PRODUCTS_FILE = Path("config/products.csv")
CITIES_FILE = Path("config/cities.csv")
INTENTS_FILE = Path("config/intents.csv")


def ensure_config_files():
    PRODUCTS_FILE.parent.mkdir(exist_ok=True)

    if not PRODUCTS_FILE.exists():
        PRODUCTS_FILE.write_text(
            "product_group,brand\n"
            "beer,Peroni\n"
            "beer,Corona beer\n"
            "liquor,rượu mầm\n"
            "tobacco,Marlboro\n"
            "cigar,Cohiba\n",
            encoding="utf-8",
        )

    if not CITIES_FILE.exists():
        CITIES_FILE.write_text(
            "city\n"
            "Vân Đồn\n"
            "Quảng Ninh\n"
            "Hạ Long\n"
            "Hải Phòng\n"
            "Hà Nội\n"
            "TP HCM\n",
            encoding="utf-8",
        )

    if not INTENTS_FILE.exists():
        INTENTS_FILE.write_text(
            "intent\n"
            "đại lý\n"
            "nhà phân phối\n"
            "wholesaler\n"
            "supplier\n"
            "cửa hàng\n",
            encoding="utf-8",
        )


def read_csv(path):
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def save_csv(df, path):
    df.to_csv(path, index=False, encoding="utf-8")


def run_command(cmd):
    result = subprocess.run(
        cmd,
        shell=True,
        text=True,
        capture_output=True,
    )
    return result.returncode, result.stdout, result.stderr


def query_df(sql, params=None):
    with engine.begin() as conn:
        return pd.read_sql(text(sql), conn, params=params or {})


def execute_sql(sql, params=None):
    with engine.begin() as conn:
        conn.execute(text(sql), params or {})


def generate_seed_from_config(output_file="data/dashboard_seed.csv"):
    products = read_csv(PRODUCTS_FILE)
    cities = read_csv(CITIES_FILE)
    intents = read_csv(INTENTS_FILE)

    rows = []
    seen = set()

    for _, p in products.iterrows():
        for _, c in cities.iterrows():
            for _, i in intents.iterrows():
                product_group = str(p["product_group"]).strip()
                brand = str(p["brand"]).strip()
                city = str(c["city"]).strip()
                intent = str(i["intent"]).strip()

                if not product_group or not brand or not city or not intent:
                    continue

                keyword = f"{intent} {brand} {city}"
                key = (product_group.lower(), keyword.lower())

                if key in seen:
                    continue

                seen.add(key)

                rows.append({
                    "product_group": product_group,
                    "keyword": keyword,
                })

    Path("data").mkdir(exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(output_file, index=False, encoding="utf-8")
    return output_file, df


ensure_config_files()

st.set_page_config(
    page_title="Vendor Crawler Dashboard",
    layout="wide",
)

st.title("Vendor Crawler Dashboard")


tab_products, tab_crawl, tab_jobs, tab_review, tab_vendors, tab_rfq, tab_stats, tab_image, tab_mapping_review = st.tabs([
    "Products",
    "Crawl",
    "Jobs",
    "Review",
    "Vendors",
    "RFQ Outreach",
    "Stats",
    "Image Sourcing",
    "Mapping Review",
])


with tab_products:
    st.subheader("Products / Brands")

    products_df = read_csv(PRODUCTS_FILE)
    st.dataframe(products_df, width="stretch")

    with st.form("add_product"):
        col1, col2 = st.columns(2)

        with col1:
            product_group = st.selectbox(
                "Product group",
                ["beer", "liquor", "tobacco", "cigar", "other"],
            )

        with col2:
            brand = st.text_input("Brand / product name")

        submitted = st.form_submit_button("Add product")

        if submitted and brand.strip():
            new_row = pd.DataFrame([{
                "product_group": product_group,
                "brand": brand.strip(),
            }])

            products_df = pd.concat([products_df, new_row], ignore_index=True)
            products_df = products_df.drop_duplicates()
            save_csv(products_df, PRODUCTS_FILE)

            st.success("Product added. Refresh page if table does not update.")

    st.divider()

    st.subheader("Cities")

    cities_df = read_csv(CITIES_FILE)
    st.dataframe(cities_df, width="stretch")

    with st.form("add_city"):
        city = st.text_input("City / location")
        submitted = st.form_submit_button("Add city")

        if submitted and city.strip():
            cities_df = pd.concat(
                [cities_df, pd.DataFrame([{"city": city.strip()}])],
                ignore_index=True,
            )
            cities_df = cities_df.drop_duplicates()
            save_csv(cities_df, CITIES_FILE)

            st.success("City added.")

    st.divider()

    st.subheader("Search intents")

    intents_df = read_csv(INTENTS_FILE)
    st.dataframe(intents_df, width="stretch")


with tab_crawl:
    st.subheader("Generate Keywords")

    if st.button("Generate seed from config"):
        output_file, seed_df = generate_seed_from_config()
        st.success(f"Generated {len(seed_df)} keywords: {output_file}")
        st.dataframe(seed_df.head(100), width="stretch")

    st.divider()

    st.subheader("Run Crawl Directly")

    seed_file = st.text_input("Seed file", "data/dashboard_seed.csv")
    limit_keywords = st.number_input(
        "Limit keywords",
        min_value=1,
        max_value=10000,
        value=20,
    )
    max_results = st.number_input(
        "Max results per keyword",
        min_value=1,
        max_value=50,
        value=5,
    )
    headless = st.checkbox("Headless", value=True)

    if st.button("Start crawl directly"):
        cmd = (
            f"python -m scripts.002_crawl_google_maps "
            f"--seed {seed_file} "
            f"--limit-keywords {limit_keywords} "
            f"--max-results {max_results}"
        )

        if headless:
            cmd += " --headless"

        st.code(cmd)

        with st.spinner("Crawling..."):
            code, out, err = run_command(cmd)

        st.text_area("stdout", out, height=300)

        if err:
            st.text_area("stderr", err, height=200)

        if code == 0:
            st.success("Crawl finished")
        else:
            st.error("Crawl failed")

    st.divider()

    st.subheader("Pipeline")

    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("Extract candidates"):
            code, out, err = run_command("python -m scripts.003_extract_vendor_candidates")
            st.text_area("Extract output", out + "\n" + err, height=250)

    with col2:
        if st.button("Promote to core"):
            code, out, err = run_command("python -m scripts.004_promote_to_core")
            st.text_area("Promote output", out + "\n" + err, height=250)

    with col3:
        if st.button("Export review Excel"):
            code, out, err = run_command("python -m scripts.005_export_staging_review")
            st.text_area("Export output", out + "\n" + err, height=250)


with tab_jobs:
    st.subheader("Create Crawl Job")

    job_seed_file = st.text_input("Job seed file", "data/dashboard_seed.csv")
    job_name = st.text_input("Job name", "dashboard crawl job")
    job_limit_keywords = st.number_input(
        "Job limit keywords",
        min_value=1,
        max_value=10000,
        value=20,
    )

    if st.button("Enqueue crawl job"):
        cmd = (
            f'python -m scripts.006_enqueue_crawl_job '
            f'--seed "{job_seed_file}" '
            f'--name "{job_name}" '
            f'--limit-keywords {job_limit_keywords}'
        )

        st.code(cmd)

        code, out, err = run_command(cmd)
        st.text_area("Enqueue output", out + "\n" + err, height=180)

        if code == 0:
            st.success("Job enqueued")
        else:
            st.error("Failed to enqueue job")

    st.divider()

    st.subheader("Crawl Jobs")

    jobs_df = query_df("""
        SELECT
            id,
            name,
            status,
            total_items,
            completed_items,
            failed_items,
            created_at,
            started_at,
            finished_at
        FROM core.crawl_jobs
        ORDER BY id DESC
        LIMIT 100
    """)

    st.dataframe(jobs_df, width="stretch")

    st.divider()

    st.subheader("Run Worker")

    if st.button("Run one pending job"):
        code, out, err = run_command("python -m scripts.007_crawl_worker")

        st.text_area(
            "Worker output",
            out + "\n" + err,
            height=300,
        )

        if code == 0:
            st.success("Worker finished")
        else:
            st.error("Worker failed")

    st.divider()

    st.subheader("Job Items")

    default_job_id = 1

    if not jobs_df.empty:
        default_job_id = int(jobs_df.iloc[0]["id"])

    selected_job_id = st.number_input(
        "Job ID",
        min_value=1,
        value=default_job_id,
    )

    items_df = query_df(
        """
        SELECT
            id,
            keyword,
            status,
            result_count,
            error,
            started_at,
            finished_at
        FROM core.crawl_job_items
        WHERE job_id = :job_id
        ORDER BY id ASC
        LIMIT 500
        """,
        {"job_id": int(selected_job_id)},
    )

    st.dataframe(items_df, width="stretch")


with tab_review:
    st.subheader("Vendor Candidates")

    status_filter = st.selectbox(
        "Status",
        ["all", "new", "promoted", "rejected", "reviewed"],
    )

    sql = """
        SELECT
            id,
            name,
            normalized_name,
            phone,
            address,
            website,
            product_group,
            product_keyword,
            confidence_score,
            status
        FROM staging.vendor_candidates
    """

    params = {}

    if status_filter != "all":
        sql += " WHERE status = :status"
        params["status"] = status_filter

    sql += " ORDER BY confidence_score DESC, id DESC LIMIT 500"

    df = query_df(sql, params)

    st.dataframe(df, width="stretch")

    st.divider()

    st.subheader("Manual action")

    candidate_id = st.number_input("Candidate ID", min_value=1, value=1)

    col1, col2 = st.columns(2)

    with col1:
        if st.button("Reject candidate"):
            execute_sql(
                "UPDATE staging.vendor_candidates SET status='rejected' WHERE id=:id",
                {"id": int(candidate_id)},
            )
            st.success("Rejected")

    with col2:
        if st.button("Mark as new"):
            execute_sql(
                "UPDATE staging.vendor_candidates SET status='new' WHERE id=:id",
                {"id": int(candidate_id)},
            )
            st.success("Marked as new")


with tab_vendors:
    st.subheader("Approved Vendors")

    search = st.text_input("Search vendor")
    category = st.selectbox(
        "Category",
                [
            "all",
            "pool_furniture",
            "hk_chemical",
            "walkie",
            "linen",
            "kitchen",
            "banquet",
            "front_office",
            "minibar",
            "hotel_supplies",
            "resort_supplies",
        ]
    )

    sql = """
        SELECT
            id,
            name,
            normalized_name,
            phone,
            address,
            website,
            email,
            facebook_url,
            category,
            preferred_supplier,
            blacklist,
            response_score,
            status,
            sourcing_priority,
            sourcing_note,
            quotation_status
        FROM core.vendors
        WHERE 1=1
    """

    params = {}

    if search.strip():
        sql += """
            AND (
                name ILIKE :search
                OR phone ILIKE :search
                OR address ILIKE :search
            )
        """
        params["search"] = f"%{search.strip()}%"

    if category != "all":
        sql += " AND category = :category"
        params["category"] = category

    sql += " ORDER BY id DESC LIMIT 1000"

    vendors_df = query_df(sql, params)

    st.dataframe(vendors_df, width="stretch")

    st.divider()

    st.subheader("Vendor Actions")

    vendor_action_id = st.number_input(
        "Vendor ID",
        min_value=1,
        value=1,
    )

    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("Toggle Preferred Supplier"):

            execute_sql("""
                UPDATE core.vendors
                SET preferred_supplier = NOT preferred_supplier
                WHERE id = :id
            """, {
                "id": int(vendor_action_id)
            })

            st.success("Updated")
            st.rerun()

    with col2:
        if st.button("Toggle Blacklist"):

            execute_sql("""
                UPDATE core.vendors
                SET blacklist = NOT blacklist
                WHERE id = :id
            """, {
                "id": int(vendor_action_id)
            })

            st.success("Updated")
            st.rerun()

    with col3:
        if st.button("Boost Response Score"):

            execute_sql("""
                UPDATE core.vendors
                SET response_score = response_score + 1
                WHERE id = :id
            """, {
                "id": int(vendor_action_id)
            })

            st.success("Updated")
            st.rerun()

        csv_data = vendors_df.to_csv(index=False).encode("utf-8")

        st.download_button(
            "Download vendors CSV",
            csv_data,
            "vendors.csv",
            "text/csv",
        )

with tab_rfq:
    st.subheader("RFQ Outreach Queue")

    campaigns_df = query_df("""
        SELECT
            id,
            name
        FROM core.rfq_campaigns
        ORDER BY id DESC
    """)

    if campaigns_df.empty:
        st.info("No RFQ campaigns yet.")

    else:
        campaign_options = {
            f"{row['id']} - {row['name']}": row["id"]
            for _, row in campaigns_df.iterrows()
        }

        selected_campaign = st.selectbox(
            "Campaign",
            list(campaign_options.keys())
        )

        campaign_id = campaign_options[selected_campaign]

        rfq_df = query_df("""
            SELECT
                t.id,
                v.name AS vendor_name,
                t.channel,
                t.contact_value,
                t.send_status,

                (
                    SELECT m.message_text
                    FROM core.rfq_messages m
                    WHERE m.target_id = t.id
                      AND m.direction = 'outbound'
                    ORDER BY m.id DESC
                    LIMIT 1
                ) AS message_text

            FROM core.rfq_targets t

            JOIN core.vendors v
              ON v.id = t.vendor_id

            WHERE t.campaign_id = :campaign_id

            ORDER BY t.id DESC
            LIMIT 500
        """, {
            "campaign_id": int(campaign_id)
        })

        st.write(f"Targets: {len(rfq_df)}")

        status_filter = st.selectbox(
            "Send status",
            ["all", "pending", "sent"],
        )

        if status_filter != "all":
            rfq_df = rfq_df[
                rfq_df["send_status"] == status_filter
            ]

        for _, row in rfq_df.iterrows():

            with st.container(border=True):

                st.subheader(row["vendor_name"])

                c1, c2, c3 = st.columns([1, 2, 1])

                with c1:
                    st.write("Channel")
                    st.code(row["channel"])

                with c2:
                    st.write("Contact")

                    contact_value = row["contact_value"]

                    if (
                        row["channel"] == "facebook"
                        and contact_value
                    ):
                        st.link_button(
                            "Open Facebook",
                            contact_value,
                            width="stretch",
                        )

                    else:
                        st.code(contact_value or "")

                with c3:
                    st.write("Status")
                    st.code(row["send_status"])

                st.text_area(
                    "Message",
                    value=row["message_text"] or "",
                    height=220,
                    key=f"msg_{row['id']}",
                )

                if st.button(
                    f"Mark Sent #{row['id']}",
                    key=f"sent_{row['id']}",
                    width="stretch",
                ):
                    execute_sql("""
                        UPDATE core.rfq_targets
                        SET send_status = 'sent',
                            sent_at = NOW()
                        WHERE id = :id
                    """, {
                        "id": int(row["id"])
                    })

                    st.success("Updated")
                    st.rerun()

with tab_stats:
    st.subheader("Database Stats")

    counts = query_df("""
        SELECT 'raw' AS layer, COUNT(*) FROM raw.vendor_search_results
        UNION ALL
        SELECT 'staging', COUNT(*) FROM staging.vendor_candidates
        UNION ALL
        SELECT 'core', COUNT(*) FROM core.vendors
    """)

    st.dataframe(counts, width="stretch")

    st.subheader("Raw by product group")

    by_group = query_df("""
        SELECT product_group, COUNT(*)
        FROM raw.vendor_search_results
        GROUP BY product_group
        ORDER BY product_group
    """)

    st.dataframe(by_group, width="stretch")

    st.subheader("Core vendors by category")

    core_by_category = query_df("""
        SELECT category, COUNT(*)
        FROM core.vendors
        GROUP BY category
        ORDER BY category
    """)

    st.dataframe(core_by_category, width="stretch")

with tab_image:

    st.subheader("Image-based Sourcing")

    # =========================
    # SESSION STATE
    # =========================

    if "image_request_id" not in st.session_state:
        st.session_state.image_request_id = None

    if "saved_image_path" not in st.session_state:
        st.session_state.saved_image_path = None

    # =========================
    # UPLOAD IMAGE
    # =========================

    uploaded_file = st.file_uploader(
        "Upload product image",
        type=["jpg", "jpeg", "png", "webp"]
    )

    if uploaded_file:

        if st.button("Save Image"):

            from pathlib import Path
            from datetime import datetime

            upload_dir = Path("data/image_requests")
            upload_dir.mkdir(parents=True, exist_ok=True)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            save_path = upload_dir / f"{timestamp}_{uploaded_file.name}"

            with open(save_path, "wb") as f:
                f.write(uploaded_file.getbuffer())

            with engine.begin() as conn:
                result = conn.execute(
                    text("""
                        INSERT INTO raw.image_requests
                            (
                                file_path,
                                original_filename
                            )
                        VALUES
                            (
                                :file_path,
                                :original_filename
                            )
                        RETURNING id
                    """),
                    {
                        "file_path": str(save_path),
                        "original_filename": uploaded_file.name,
                    }
                )

                image_request_id = result.scalar()

            st.session_state.image_request_id = image_request_id
            st.session_state.saved_image_path = str(save_path)

            st.success(f"Saved image_request_id = {image_request_id}")

    # =========================
    # CURRENT IMAGE
    # =========================

    if st.session_state.image_request_id:

        st.divider()

        st.success(
            f"Current image_request_id = {st.session_state.image_request_id}"
        )

        st.image(
            st.session_state.saved_image_path,
            width=400,
        )

        # =========================
        # ANALYZE IMAGE
        # =========================

        if st.button("Analyze Image"):

            item_name_guess = "ghế hồ bơi có nệm"
            category_guess = "Outdoor furniture"

            keywords = [
                "pool furniture",
                "outdoor cushion",
                "resort seating",
                "pool bench",
            ]

            description_generated = f"""
Cần tìm nhà cung cấp sản phẩm tương tự hình ảnh đính kèm.

Tên hàng dự kiến:
{item_name_guess}

Nhóm hàng:
{category_guess}

Keywords:
{", ".join(keywords)}

Yêu cầu vendor báo giá:
- hình ảnh sản phẩm
- kích thước
- vật liệu
- màu sắc
- đơn giá
- MOQ
- thời gian giao hàng
""".strip()

            try:
                with engine.begin() as conn:
                    result = conn.execute(
                        text("""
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
                                (
                                    :image_request_id,
                                    :item_name_guess,
                                    :category_guess,
                                    :keywords,
                                    :description_generated,
                                    :confidence
                                )
                            RETURNING id
                        """),
                        {
                            "image_request_id": st.session_state.image_request_id,
                            "item_name_guess": item_name_guess,
                            "category_guess": category_guess,
                            "keywords": keywords,
                            "description_generated": description_generated,
                            "confidence": 0.7,
                        }
                    )

                    candidate_id = result.scalar()

                st.success(f"Created candidate_id = {candidate_id}")

                st.subheader("Generated Procurement Description")

                st.text_area(
                    "RFQ Draft",
                    value=description_generated,
                    height=300,
                )

                # =========================
                # MATCH VENDORS
                # =========================

                st.subheader("Matched Vendors")

                matched_vendors = pd.DataFrame()

                for kw in keywords:

                    df = query_df("""
                        SELECT
                            v.id,
                            v.name,
                            v.phone,
                            vp.product_name
                        FROM core.vendor_products vp

                        JOIN core.vendors v
                          ON v.id = vp.vendor_id

                        WHERE LOWER(vp.product_name) LIKE :kw

                        LIMIT 20
                    """, {
                        "kw": f"%{kw.lower()}%"
                    })

                    matched_vendors = pd.concat(
                        [matched_vendors, df],
                        ignore_index=True,
                    )

                if not matched_vendors.empty:
                    matched_vendors = matched_vendors.drop_duplicates()

                if matched_vendors.empty:
                    st.warning("No matched vendors found.")
                else:
                    st.success(f"Found {len(matched_vendors)} vendors")
                    st.dataframe(matched_vendors, width="stretch")

            except Exception as e:
                st.error("Analyze failed")
                st.exception(e)


            st.divider()
            st.subheader("Uploaded Image Requests")

            image_requests_df = query_df("""
                SELECT
                    id,
                    file_path,
                    original_filename,
                    uploaded_at
                FROM raw.image_requests
                ORDER BY id DESC
                LIMIT 100
            """)

            st.dataframe(image_requests_df, width="stretch")

            with st.form("manual_image_analysis"):

                item_name_guess = st.text_input("Tên hàng dự kiến")
                category_guess = st.text_input("Nhóm hàng")
                keywords_raw = st.text_area(
                    "Keywords, mỗi dòng một keyword",
                    "pool furniture\noutdoor cushion\nresort seating"
                )

                submitted = st.form_submit_button("Save analysis")

                if submitted:
                    keywords = [
                        x.strip()
                        for x in keywords_raw.splitlines()
                        if x.strip()
                    ]

                    description_generated = f"""
            Cần tìm nhà cung cấp sản phẩm tương tự hình ảnh đính kèm.

            Tên hàng dự kiến:
            {item_name_guess}

            Nhóm hàng:
            {category_guess}

            Keywords:
            {", ".join(keywords)}

            Yêu cầu vendor báo giá:
            - hình ảnh sản phẩm
            - kích thước
            - vật liệu
            - màu sắc
            - đơn giá
            - MOQ
            - thời gian giao hàng
            """.strip()

                    with engine.begin() as conn:
                        result = conn.execute(
                            text("""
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
                                    (
                                        :image_request_id,
                                        :item_name_guess,
                                        :category_guess,
                                        :keywords,
                                        :description_generated,
                                        :confidence
                                    )
                                RETURNING id
                            """),
                            {
                                "image_request_id": int(selected_image_request_id),
                                "item_name_guess": item_name_guess,
                                "category_guess": category_guess,
                                "keywords": keywords,
                                "description_generated": description_generated,
                                "confidence": 0.8,
                            }
                        )

                        candidate_id = result.scalar()

                    st.success(f"Saved candidate_id = {candidate_id}")
                    st.text_area("RFQ Draft", description_generated, height=250)

with tab_mapping_review:

    st.subheader("Item ↔ Vendor Item Mapping Review")

    df = query_df("""
        SELECT
            rt.id AS review_task_id,
            m.id AS mapping_id,
            rt.priority,
            rt.status AS review_status,

            i.item_code,
            i.item_name,

            vi.vendor_item_name,

            m.mapping_type,
            m.confidence,
            m.rule_reason,
            m.status AS mapping_status

        FROM core.review_tasks rt

        JOIN core.item_vendor_mappings m
            ON m.id = rt.entity_id

        JOIN core.items i
            ON i.id = m.item_id

        JOIN core.vendor_items vi
            ON vi.id = m.vendor_item_id

        WHERE rt.task_type = 'mapping_review'
          AND rt.entity_type = 'item_vendor_mapping'
          AND rt.status = 'open'

        ORDER BY
            CASE rt.priority
                WHEN 'high' THEN 1
                WHEN 'normal' THEN 2
                ELSE 3
            END,
            rt.id
    """)

    st.dataframe(df, width="stretch")

    st.divider()

    if not df.empty:

        mapping_id = st.number_input(
            "Mapping ID",
            min_value=1,
            step=1,
        )

        action = st.selectbox(
            "Action",
            [
                "approved",
                "approved_substitute",
                "approved_pack_equivalent",
                "rejected",
            ],
        )

        note = st.text_input("Review note")

        if st.button("Resolve mapping"):

            execute_sql("""
                UPDATE core.item_vendor_mappings
                SET
                    status = :status,
                    updated_at = NOW(),
                    rule_reason = CONCAT(
                        COALESCE(rule_reason, ''),
                        CASE
                            WHEN :note IS NOT NULL
                                 AND :note <> ''
                            THEN ' | review_note=' || :note
                            ELSE ''
                        END
                    )
                WHERE id = :mapping_id
            """, {
                "mapping_id": mapping_id,
                "status": action,
                "note": note,
            })

            execute_sql("""
                UPDATE core.review_tasks
                SET
                    status = 'resolved',
                    resolved_at = NOW()
                WHERE task_type = 'mapping_review'
                  AND entity_type = 'item_vendor_mapping'
                  AND entity_id = :mapping_id
            """, {
                "mapping_id": mapping_id,
            })

            st.success(
                f"Resolved mapping {mapping_id} as {action}"
            )

            st.rerun()

    else:
        st.info("No open mapping review tasks.")
