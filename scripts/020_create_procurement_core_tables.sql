CREATE SCHEMA IF NOT EXISTS core;

-- 1. Item groups
CREATE TABLE IF NOT EXISTS core.item_groups (
    id SERIAL PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    parent_id INTEGER REFERENCES core.item_groups(id),
    level INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT NOW()
);

-- 2. Item master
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

-- 3. Item aliases
CREATE TABLE IF NOT EXISTS core.item_aliases (
    id SERIAL PRIMARY KEY,
    item_id INTEGER REFERENCES core.items(id) ON DELETE CASCADE,
    alias_name TEXT NOT NULL,
    normalized_alias TEXT,
    source TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(item_id, normalized_alias)
);

-- 4. Vendor-item relation
CREATE TABLE IF NOT EXISTS core.vendor_items (
    id SERIAL PRIMARY KEY,
    vendor_id INTEGER REFERENCES core.vendors(id) ON DELETE CASCADE,
    item_id INTEGER REFERENCES core.items(id) ON DELETE CASCADE,
    vendor_item_name TEXT,
    vendor_item_code TEXT,
    brand TEXT,
    origin TEXT,
    moq TEXT,
    lead_time TEXT,
    status TEXT DEFAULT 'active',
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(vendor_id, item_id, vendor_item_name)
);

-- 5. Vendor item quotes by period/month
CREATE TABLE IF NOT EXISTS core.vendor_item_quotes (
    id SERIAL PRIMARY KEY,
    vendor_item_id INTEGER REFERENCES core.vendor_items(id) ON DELETE CASCADE,
    quote_period TEXT NOT NULL, -- e.g. 2025-05, 2025-06
    unit_price NUMERIC,
    currency TEXT DEFAULT 'VND',
    tax_included BOOLEAN,
    quote_source TEXT,
    quote_file TEXT,
    note TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(vendor_item_id, quote_period, quote_source)
);
