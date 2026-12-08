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

type DecisionBody = {
  notice_id?: string;
  action?: string;
  outcome?: string | null;
  notes?: string | null;
  fit_score_at_decision?: number | null;
  fit_verdict_at_decision?: string | null;
  budget_eok?: number | null;
  listed3_present?: boolean;
};

const ACTIONS = new Set(["go", "skip", "consortium"]);
const OUTCOMES = new Set(["won", "lost", "first", "n/a"]);

export const onRequestGet: PagesFunction<Env> = async (context) => {
  try {
    const { results } = await context.env.DB.prepare(
      `SELECT notice_id, decided_at, action, fit_score_at_decision, fit_verdict_at_decision,
              outcome, notes, budget_eok, listed3_present
       FROM decisions
       ORDER BY decided_at DESC
       LIMIT 500`
    ).all();
    const decisions = (results ?? []).map((r) => ({
      notice_id: String(r.notice_id),
      decided_at: r.decided_at ? String(r.decided_at) : null,
      action: r.action ? String(r.action) : null,
      fit_score_at_decision:
        r.fit_score_at_decision == null ? null : Number(r.fit_score_at_decision),
      fit_verdict_at_decision: r.fit_verdict_at_decision
        ? String(r.fit_verdict_at_decision)
        : null,
      outcome: r.outcome == null ? null : String(r.outcome),
      notes: r.notes == null ? null : String(r.notes),
      budget_eok: r.budget_eok == null ? null : Number(r.budget_eok),
      listed3_present: !!r.listed3_present,
    }));
    return json({
      schema_version: 1,
      source: "d1",
      as_of: new Date().toISOString().slice(0, 10),
      decisions,
    });
  } catch {
    return json({ error: "decisions_unavailable", decisions: [] }, 503);
  }
};

export const onRequestPost: PagesFunction<Env> = async (context) => {
  let body: DecisionBody;
  try {
    body = (await context.request.json()) as DecisionBody;
  } catch {
    return json({ error: "invalid_json" }, 400);
  }

  const noticeId = String(body.notice_id || "").trim();
  const action = String(body.action || "").trim();
  if (!noticeId || !ACTIONS.has(action)) {
    return json({ error: "notice_id and action(go|skip|consortium) required" }, 400);
  }
  const outcomeRaw = body.outcome == null || body.outcome === "" ? null : String(body.outcome);
  if (outcomeRaw != null && !OUTCOMES.has(outcomeRaw)) {
    return json({ error: "outcome must be won|lost|first|n/a" }, 400);
  }

  const decidedAt = new Date().toISOString();
  try {
    await context.env.DB.prepare(
      `INSERT INTO decisions (
         notice_id, decided_at, action, fit_score_at_decision, fit_verdict_at_decision,
         outcome, notes, budget_eok, listed3_present
       ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`
    )
      .bind(
        noticeId,
        decidedAt,
        action,
        body.fit_score_at_decision ?? null,
        body.fit_verdict_at_decision ?? null,
        outcomeRaw,
        body.notes ?? null,
        body.budget_eok ?? null,
        body.listed3_present ? 1 : 0
      )
      .run();
  } catch (e) {
    return json({ error: "insert_failed", detail: String(e) }, 500);
  }

  return json({ ok: true, notice_id: noticeId, decided_at: decidedAt, action, outcome: outcomeRaw });
};
