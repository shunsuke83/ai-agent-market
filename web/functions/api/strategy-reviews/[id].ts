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

function splitId(id: string): { bidNo: string; bidOrd: string } {
  const m = /^(.+)-(\d{3})$/.exec(id);
  return { bidNo: m ? m[1] : id, bidOrd: m ? m[2] : "000" };
}

type ReviewBody = {
  confirmer?: string;
  notes?: string | null;
  cleared_needs?: string[];
};

function needsFromAnalysis(analysisJson: string | null | undefined): string[] {
  if (!analysisJson) return [];
  try {
    const analysis = JSON.parse(String(analysisJson)) as {
      company_strategy?: {
        draft?: { needs_confirm?: unknown; decisions?: unknown };
      };
    };
    const draft = analysis?.company_strategy?.draft;
    const raw = draft?.needs_confirm ?? draft?.decisions ?? [];
    if (!Array.isArray(raw)) return [];
    return raw.map((s) => String(s).trim()).filter(Boolean);
  } catch {
    return [];
  }
}

export const onRequestGet: PagesFunction<Env> = async (context) => {
  const raw = context.params.id;
  const id = Array.isArray(raw) ? raw[0] : raw;
  if (!id) return json({ error: "missing id" }, 400);
  const { bidNo, bidOrd } = splitId(id);

  try {
    const row = await context.env.DB.prepare(
      `SELECT bid_no, bid_ord, status, confirmer, confirmed_at, cleared_needs_json, notes,
              updated_at, analysis_updated_at
       FROM strategy_reviews WHERE bid_no = ? AND bid_ord = ?`
    )
      .bind(bidNo, bidOrd)
      .first();
    if (!row) {
      return json({
        id: `${bidNo}-${bidOrd}`,
        status: "draft",
        confirmer: null,
        confirmed_at: null,
        cleared_needs: [],
        notes: null,
        updated_at: null,
        analysis_updated_at: null,
      });
    }
    let cleared: string[] = [];
    try {
      cleared = row.cleared_needs_json
        ? (JSON.parse(String(row.cleared_needs_json)) as string[])
        : [];
    } catch {
      cleared = [];
    }
    let status = String(row.status);
    const analysisAt = row.analysis_updated_at
      ? String(row.analysis_updated_at)
      : null;
    try {
      const arow = await context.env.DB.prepare(
        `SELECT updated_at FROM rfp_analysis WHERE bid_no = ? AND bid_ord = ?`
      )
        .bind(bidNo, bidOrd)
        .first<{ updated_at: string }>();
      if (
        status === "confirmed" &&
        arow?.updated_at &&
        analysisAt &&
        String(arow.updated_at) !== analysisAt
      ) {
        status = "draft";
      }
    } catch {
      // analysis table may be missing on older local DBs
    }
    return json({
      id: `${row.bid_no}-${row.bid_ord}`,
      status,
      confirmer: row.confirmer ? String(row.confirmer) : null,
      confirmed_at: row.confirmed_at ? String(row.confirmed_at) : null,
      cleared_needs: Array.isArray(cleared) ? cleared : [],
      notes: row.notes == null ? null : String(row.notes),
      updated_at: row.updated_at ? String(row.updated_at) : null,
      analysis_updated_at: analysisAt,
    });
  } catch {
    return json({ error: "strategy_reviews_unavailable" }, 503);
  }
};

export const onRequestPost: PagesFunction<Env> = async (context) => {
  const raw = context.params.id;
  const id = Array.isArray(raw) ? raw[0] : raw;
  if (!id) return json({ error: "missing id" }, 400);
  const { bidNo, bidOrd } = splitId(id);

  let body: ReviewBody;
  try {
    body = (await context.request.json()) as ReviewBody;
  } catch {
    return json({ error: "invalid_json" }, 400);
  }

  const confirmer = String(body.confirmer || "").trim();
  if (!confirmer) return json({ error: "confirmer required" }, 400);

  let analysisUpdatedAt: string | null = null;
  let needs: string[] = [];
  try {
    const arow = await context.env.DB.prepare(
      `SELECT analysis_json, updated_at FROM rfp_analysis WHERE bid_no = ? AND bid_ord = ?`
    )
      .bind(bidNo, bidOrd)
      .first<{ analysis_json: string; updated_at: string }>();
    if (!arow) {
      return json(
        {
          error: "analysis_missing",
          message: "확정하려면 저장된 RFP 분석 초안이 필요합니다.",
        },
        409
      );
    }
    analysisUpdatedAt = arow.updated_at ? String(arow.updated_at) : null;
    needs = needsFromAnalysis(arow.analysis_json);
  } catch (e) {
    return json({ error: "analysis_unavailable", detail: String(e) }, 503);
  }

  const cleared = Array.isArray(body.cleared_needs)
    ? body.cleared_needs.map((s) => String(s).trim()).filter(Boolean)
    : [];
  const clearedSet = new Set(cleared);
  const remaining = needs.filter((n) => !clearedSet.has(n));
  if (remaining.length) {
    return json(
      {
        error: "needs_confirm_remaining",
        message: "확인 필요 항목이 남아 있으면 확정할 수 없습니다.",
        remaining,
      },
      409
    );
  }

  const now = new Date().toISOString();
  try {
    await context.env.DB.prepare(
      `INSERT INTO strategy_reviews (
         bid_no, bid_ord, status, confirmer, confirmed_at, cleared_needs_json, notes,
         updated_at, analysis_updated_at
       ) VALUES (?, ?, 'confirmed', ?, ?, ?, ?, ?, ?)
       ON CONFLICT(bid_no, bid_ord) DO UPDATE SET
         status = 'confirmed',
         confirmer = excluded.confirmer,
         confirmed_at = excluded.confirmed_at,
         cleared_needs_json = excluded.cleared_needs_json,
         notes = excluded.notes,
         updated_at = excluded.updated_at,
         analysis_updated_at = excluded.analysis_updated_at`
    )
      .bind(
        bidNo,
        bidOrd,
        confirmer,
        now,
        JSON.stringify(cleared),
        body.notes ?? null,
        now,
        analysisUpdatedAt
      )
      .run();
  } catch (e) {
    return json({ error: "upsert_failed", detail: String(e) }, 500);
  }

  return json({
    ok: true,
    id: `${bidNo}-${bidOrd}`,
    status: "confirmed",
    confirmer,
    confirmed_at: now,
    cleared_needs: cleared,
    analysis_updated_at: analysisUpdatedAt,
  });
};
