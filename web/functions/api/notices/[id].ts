type Env = { DB: D1Database };

function json(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
    },
  });
}

export const onRequestGet: PagesFunction<Env> = async (context) => {
  const raw = context.params.id;
  const id = Array.isArray(raw) ? raw[0] : raw;
  if (!id) return json({ error: "missing id" }, 400);

  const m = /^(.+)-(\d{3})$/.exec(id);
  const bidNo = m ? m[1] : id;
  const bidOrd = m ? m[2] : "000";

  const row = await context.env.DB.prepare(
    `SELECT bid_no, bid_ord, title, org, scope, nature, fields_json, budget_eok, notice_date,
      close_at, open_date, open_at, contract_method, ntce_kind, winner, first_rank, bid_count,
      award_amount_eok, win_rate_pct, g2b_url, soft_excluded, exclude_reason, fit_verdict,
      fit_score, fit_reasons_json, payload_json, updated_at
     FROM notices WHERE bid_no = ? AND bid_ord = ?`
  )
    .bind(bidNo, bidOrd)
    .first();

  if (!row) return json({ error: "not_found" }, 404);

  const payload = row.payload_json ? JSON.parse(String(row.payload_json)) : null;
  const rfp_summary =
    payload && typeof payload === "object" && "rfp_summary" in payload
      ? (payload as { rfp_summary?: unknown }).rfp_summary
      : undefined;

  let rfp_analysis: unknown = null;
  try {
    const arow = await context.env.DB.prepare(
      `SELECT schema_version, analysis_json, checks_json, model_id, status, updated_at
       FROM rfp_analysis WHERE bid_no = ? AND bid_ord = ?`
    )
      .bind(bidNo, bidOrd)
      .first();
    if (arow) {
      rfp_analysis = {
        schema_version: arow.schema_version,
        analysis: arow.analysis_json ? JSON.parse(String(arow.analysis_json)) : null,
        checks: arow.checks_json ? JSON.parse(String(arow.checks_json)) : null,
        model_id: arow.model_id,
        status: arow.status,
        updated_at: arow.updated_at,
      };
    }
  } catch {
    // Migration 0003 may not be applied yet on older local DBs.
    rfp_analysis = null;
  }

  let strategy_review: unknown = null;
  try {
    const srow = await context.env.DB.prepare(
      `SELECT status, confirmer, confirmed_at, cleared_needs_json, notes, updated_at,
              analysis_updated_at
       FROM strategy_reviews WHERE bid_no = ? AND bid_ord = ?`
    )
      .bind(bidNo, bidOrd)
      .first();
    if (srow) {
      let cleared: unknown[] = [];
      try {
        cleared = srow.cleared_needs_json
          ? (JSON.parse(String(srow.cleared_needs_json)) as unknown[])
          : [];
      } catch {
        cleared = [];
      }
      let status = srow.status;
      const analysisAt = srow.analysis_updated_at
        ? String(srow.analysis_updated_at)
        : null;
      const analysisUpdated =
        rfp_analysis &&
        typeof rfp_analysis === "object" &&
        "updated_at" in rfp_analysis
          ? String((rfp_analysis as { updated_at?: unknown }).updated_at || "")
          : "";
      if (
        status === "confirmed" &&
        analysisAt &&
        analysisUpdated &&
        analysisAt !== analysisUpdated
      ) {
        status = "draft";
      }
      strategy_review = {
        status,
        confirmer: srow.confirmer,
        confirmed_at: srow.confirmed_at,
        cleared_needs: cleared,
        notes: srow.notes,
        updated_at: srow.updated_at,
        analysis_updated_at: analysisAt,
      };
    }
  } catch {
    strategy_review = null;
  }

  return json({
    ...row,
    soft_excluded: !!row.soft_excluded,
    fields: row.fields_json ? JSON.parse(String(row.fields_json)) : [],
    fit_reasons: row.fit_reasons_json ? JSON.parse(String(row.fit_reasons_json)) : [],
    payload,
    rfp_summary: rfp_summary ?? null,
    rfp_analysis,
    strategy_review,
    id: `${row.bid_no}-${row.bid_ord}`,
  });
};
