import type { RfpAnalysisBody, RfpAnalysisRecord } from "../data/types";

/**
 * Public vs internal RFP display policy (Stage 5 default):
 * - Public: RFP-derived structure only (requirements, evaluation, disqualify, business_card, …).
 * - Internal: + company_strategy, track_record, strategy_review, confirm/export.
 */
export function stripCompanyFields(analysis: RfpAnalysisBody | null | undefined): RfpAnalysisBody | null {
  if (!analysis) return null;
  const { company_strategy: _drop, ...rest } = analysis;
  return rest;
}

export function publicRfpRecord(record: RfpAnalysisRecord | null | undefined): RfpAnalysisRecord | null {
  if (!record) return null;
  return {
    ...record,
    analysis: stripCompanyFields(record.analysis ?? undefined),
  };
}
