CREATE SCHEMA IF NOT EXISTS core;

-- =========================
-- ITEM MASTER
-- =========================
CREATE TABLE IF NOT EXISTS core.item_groups (
    id SERIAL PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    parent_id INTEGER REFERENCES core.item_groups(id),
    level INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS core.items (
    id SERIAL PRIMARY KEY,
    item_code TEXT UNIQUE,
    item_name TEXT NOT NULL,
    normalized_name TEXT,
    item_group_id INTEGER REFERENCES core.item_groups(id),
    unit TEXT,
    specification TEXT,
    status TEXT DEFAULT 'active',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_items_item_code
ON core.items(item_code);

CREATE INDEX IF NOT EXISTS idx_items_normalized_name
ON core.items(normalized_name);

-- =========================
-- RFQ CAMPAIGN
-- =========================
CREATE TABLE IF NOT EXISTS core.rfq_campaigns (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    period TEXT NOT NULL, -- example: 2025-06
    source_file TEXT,
    status TEXT DEFAULT 'draft', -- draft, quoted, submitted, approved, closed
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS core.rfq_items (
    id SERIAL PRIMARY KEY,
    campaign_id INTEGER REFERENCES core.rfq_campaigns(id) ON DELETE CASCADE,
    item_id INTEGER REFERENCES core.items(id),
    requested_qty NUMERIC,
    unit TEXT,
    note TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(campaign_id, item_id)
);

-- =========================
-- ALL VENDOR QUOTATIONS
-- =========================
CREATE TABLE IF NOT EXISTS core.rfq_quote_lines (
    id SERIAL PRIMARY KEY,
    campaign_id INTEGER REFERENCES core.rfq_campaigns(id) ON DELETE CASCADE,
    rfq_item_id INTEGER REFERENCES core.rfq_items(id) ON DELETE CASCADE,
    item_id INTEGER REFERENCES core.items(id),
    vendor_id INTEGER REFERENCES core.vendors(id),

    vendor_name_raw TEXT,
    quoted_qty NUMERIC,
    unit TEXT,
    unit_price NUMERIC,
    currency TEXT DEFAULT 'VND',
    tax_included BOOLEAN,
    delivery_time TEXT,
    payment_term TEXT,
    note TEXT,

    source_file TEXT,
    source_sheet TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_rfq_quote_lines_campaign_item
ON core.rfq_quote_lines(campaign_id, item_id);

CREATE INDEX IF NOT EXISTS idx_rfq_quote_lines_vendor
ON core.rfq_quote_lines(vendor_id);

-- =========================
-- SYSTEM RECOMMENDATION
-- usually lowest price
-- =========================
CREATE TABLE IF NOT EXISTS core.rfq_recommendations (
    id SERIAL PRIMARY KEY,
    campaign_id INTEGER REFERENCES core.rfq_campaigns(id) ON DELETE CASCADE,
    item_id INTEGER REFERENCES core.items(id),
    recommended_quote_line_id INTEGER REFERENCES core.rfq_quote_lines(id),
    recommended_vendor_id INTEGER REFERENCES core.vendors(id),
    recommended_price NUMERIC,
    reason TEXT DEFAULT 'lowest_price',
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(campaign_id, item_id)
);

-- =========================
-- FINAL APPROVED PRICE
-- official decision after MKL approval
-- =========================
CREATE TABLE IF NOT EXISTS core.approved_prices (
    id SERIAL PRIMARY KEY,
    campaign_id INTEGER REFERENCES core.rfq_campaigns(id),
    item_id INTEGER REFERENCES core.items(id),
    vendor_id INTEGER REFERENCES core.vendors(id),

    selected_quote_line_id INTEGER REFERENCES core.rfq_quote_lines(id),

    approved_qty NUMERIC,
    approved_unit_price NUMERIC,
    currency TEXT DEFAULT 'VND',

    period TEXT NOT NULL, -- example: 2025-06
    approval_status TEXT DEFAULT 'approved',
    approval_note TEXT,
    approved_by TEXT,
    approved_at TIMESTAMP DEFAULT NOW(),

    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    UNIQUE(item_id, period)
);

CREATE INDEX IF NOT EXISTS idx_approved_prices_period
ON core.approved_prices(period);

CREATE INDEX IF NOT EXISTS idx_approved_prices_item_period
ON core.approved_prices(item_id, period);
