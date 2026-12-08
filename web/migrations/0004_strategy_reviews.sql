-- Stage 5: strategy draft confirmations (internal). Confirmer + timestamp required.
CREATE TABLE IF NOT EXISTS strategy_reviews (
  bid_no TEXT NOT NULL,
  bid_ord TEXT NOT NULL DEFAULT '000',
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'confirmed')),
  confirmer TEXT,
  confirmed_at TEXT,
  cleared_needs_json TEXT,
  notes TEXT,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (bid_no, bid_ord)
);

CREATE INDEX IF NOT EXISTS idx_strategy_reviews_status ON strategy_reviews(status);
