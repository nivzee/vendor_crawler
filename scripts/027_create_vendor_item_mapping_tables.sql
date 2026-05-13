CREATE TABLE IF NOT EXISTS core.vendor_items (
    id SERIAL PRIMARY KEY,
    vendor_id INTEGER REFERENCES core.vendors(id),
    vendor_item_code TEXT,
    vendor_item_name TEXT NOT NULL,
    normalized_vendor_item_name TEXT,
    brand TEXT,
    vendor_unit TEXT,
    pack_size TEXT,
    raw_note TEXT,
    status TEXT DEFAULT 'active',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(vendor_id, vendor_item_code, normalized_vendor_item_name)
);

CREATE TABLE IF NOT EXISTS core.item_vendor_mappings (
    id SERIAL PRIMARY KEY,
    item_id INTEGER REFERENCES core.items(id),
    vendor_item_id INTEGER REFERENCES core.vendor_items(id),
    mapping_type TEXT DEFAULT 'manual_review',
    rule_reason TEXT,
    confidence NUMERIC,
    status TEXT DEFAULT 'active',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(item_id, vendor_item_id)
);

ALTER TABLE core.rfq_quote_lines
ADD COLUMN IF NOT EXISTS vendor_item_id INTEGER REFERENCES core.vendor_items(id);

ALTER TABLE core.rfq_quote_lines
ADD COLUMN IF NOT EXISTS mapping_type TEXT;

ALTER TABLE core.rfq_quote_lines
ADD COLUMN IF NOT EXISTS needs_review BOOLEAN DEFAULT FALSE;

ALTER TABLE core.rfq_quote_lines
ADD COLUMN IF NOT EXISTS vendor_product_name TEXT;

ALTER TABLE core.rfq_quote_lines
ADD COLUMN IF NOT EXISTS vendor_pack_note TEXT;
