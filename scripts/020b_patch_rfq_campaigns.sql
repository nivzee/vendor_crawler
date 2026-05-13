ALTER TABLE core.rfq_campaigns
ADD COLUMN IF NOT EXISTS period TEXT;

ALTER TABLE core.rfq_campaigns
ADD COLUMN IF NOT EXISTS source_file TEXT;

ALTER TABLE core.rfq_campaigns
ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT NOW();

CREATE INDEX IF NOT EXISTS idx_rfq_campaigns_period
ON core.rfq_campaigns(period);
