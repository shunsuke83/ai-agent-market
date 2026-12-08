-- Tie strategy confirmations to the analysis version they were checked against.
ALTER TABLE strategy_reviews ADD COLUMN analysis_updated_at TEXT;
