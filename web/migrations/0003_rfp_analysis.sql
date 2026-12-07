-- Stage 1: full-body RFP extracts + structured analysis JSON (A-layer).
CREATE TABLE IF NOT EXISTS rfp_docs (
  bid_no TEXT NOT NULL,
  bid_ord TEXT NOT NULL DEFAULT '000',
  source_file TEXT NOT NULL,
  sha256 TEXT,
  extractor TEXT,
  extractor_version TEXT,
  body_md TEXT,
  chars INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (bid_no, bid_ord, source_file)
);

CREATE INDEX IF NOT EXISTS idx_rfp_docs_bid ON rfp_docs(bid_no, bid_ord);

CREATE TABLE IF NOT EXISTS rfp_analysis (
  bid_no TEXT NOT NULL,
  bid_ord TEXT NOT NULL DEFAULT '000',
  schema_version INTEGER NOT NULL DEFAULT 1,
  analysis_json TEXT,
  checks_json TEXT,
  model_id TEXT,
  status TEXT NOT NULL DEFAULT 'pending',
  updated_at TEXT NOT NULL,
  PRIMARY KEY (bid_no, bid_ord)
);

CREATE INDEX IF NOT EXISTS idx_rfp_analysis_status ON rfp_analysis(status);
