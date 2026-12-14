"""Upsert notices.json (+ fit scores) into Cloudflare D1 via HTTP API.

Uses /batch (multiple statements per request) and a local fingerprint file so
unchanged rows are skipped. Fall back to per-statement /query on batch failure.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .gonogo import load_profile
from .gonogo_policy import score_policy
from .classify import load_keywords
from .normalize import list_exclude_reason, list_excluded, read_notices, sort_notices
from .render import KST
from .rfp import compact_summary, load_summaries

D1_BATCH = 40  # statements per /batch HTTP call
STATE_PATH = Path("data") / "d1_sync_state.json"


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _stable_hash(obj: Any) -> str:
    blob = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:32]


def _state_file(repo_root: Path) -> Path:
    return Path(repo_root) / STATE_PATH


def _load_state(repo_root: Path) -> dict[str, Any]:
    path = _state_file(repo_root)
    if not path.is_file():
        return {"notices": {}, "rfp_docs": {}, "rfp_analysis": {}, "profile_fp": ""}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"notices": {}, "rfp_docs": {}, "rfp_analysis": {}, "profile_fp": ""}
    if not isinstance(raw, dict):
        return {"notices": {}, "rfp_docs": {}, "rfp_analysis": {}, "profile_fp": ""}
    return {
        "notices": dict(raw.get("notices") or {}),
        "rfp_docs": dict(raw.get("rfp_docs") or {}),
        "rfp_analysis": dict(raw.get("rfp_analysis") or {}),
        "profile_fp": str(raw.get("profile_fp") or ""),
    }


def _save_state(repo_root: Path, state: dict[str, Any]) -> None:
    path = _state_file(repo_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _profile_fp(profile: dict[str, Any] | None) -> str:
    if not profile:
        return "none"
    # Stable subset — avoid hashing secrets / huge blobs.
    slim = {
        "company": (profile.get("company") or {}).get("name"),
        "hard_gates": profile.get("hard_gates"),
        "scoring": profile.get("scoring"),
        "policy": profile.get("policy"),
        "capabilities": {
            "core_fields": (profile.get("capabilities") or {}).get("core_fields"),
            "title_keywords": (profile.get("capabilities") or {}).get("title_keywords"),
        },
    }
    return _stable_hash(slim)


def _d1_query(
    account_id: str,
    database_id: str,
    token: str,
    sql: str,
    params: list[Any] | None = None,
) -> dict[str, Any]:
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/d1/database/{database_id}/query"
    body: dict[str, Any] = {"sql": sql}
    if params is not None:
        body["params"] = params
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "authorization": f"Bearer {token}",
            "content-type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"D1 HTTP {e.code}: {detail}") from e
    if not payload.get("success"):
        raise RuntimeError(f"D1 error: {payload.get('errors')}")
    return payload


def _d1_batch(
    account_id: str,
    database_id: str,
    token: str,
    statements: list[tuple[str, list[Any]]],
) -> dict[str, Any]:
    """Run many statements in one HTTP call. On failure, fall back to /query per row."""
    if not statements:
        return {"success": True, "result": []}
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/d1/database/{database_id}/batch"
    body = [{"sql": sql, "params": params} for sql, params in statements]
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "authorization": f"Bearer {token}",
            "content-type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        # Fall back to single statements for this chunk.
        for sql, params in statements:
            _d1_query(account_id, database_id, token, sql, params)
        return {"success": True, "fallback": "query", "http_error": e.code, "detail": detail[:200]}
    if not payload.get("success"):
        for sql, params in statements:
            _d1_query(account_id, database_id, token, sql, params)
        return {"success": True, "fallback": "query", "errors": payload.get("errors")}
    return payload


def _exec_batches(
    account_id: str,
    database_id: str,
    token: str,
    statements: list[tuple[str, list[Any]]],
    *,
    batch_size: int = D1_BATCH,
) -> int:
    n = 0
    for i in range(0, len(statements), batch_size):
        chunk = statements[i : i + batch_size]
        _d1_batch(account_id, database_id, token, chunk)
        n += len(chunk)
    return n


def _content_fingerprint(
    n: dict[str, Any],
    *,
    soft: int,
    reason: str | None,
    rfp: dict[str, Any] | None,
) -> str:
    slim = {k: v for k, v in n.items() if k not in ("_soft_excluded", "_exclude_reason")}
    return _stable_hash({"n": slim, "soft": soft, "reason": reason, "rfp": rfp})


def _row(
    n: dict[str, Any],
    *,
    repo_root: Path,
    rules: dict[str, Any],
    profile: dict[str, Any] | None,
    now: datetime,
    summaries: dict[str, dict[str, Any]],
    updated_at: str,
    scored: dict[str, Any] | None = None,
) -> tuple[str, list[Any]]:
    bid = n.get("bid_no") or ""
    ord_ = n.get("bid_ord") or "000"
    soft = 1 if list_excluded(n, rules) else 0
    reason = list_exclude_reason(n, rules) if soft else None
    fit_verdict = fit_score = None
    fit_reasons: list[str] = []
    if scored is None and profile:
        scored = score_policy(n, profile, now, summary=summaries.get(bid), rules=rules)
        from .rfp_risk_gates import apply_fit_cap

        scored = apply_fit_cap(scored, repo_root, n)
    if scored:
        fit_verdict = scored.get("verdict")
        fit_score = scored.get("score")
        fit_reasons = list(scored.get("reasons") or [])

    slim = {k: v for k, v in n.items() if k not in ("_soft_excluded", "_exclude_reason")}
    rfp = compact_summary(summaries.get(bid))
    if rfp:
        slim["rfp_summary"] = rfp
    sql = (
        "INSERT INTO notices ("
        "bid_no, bid_ord, title, org, scope, nature, fields_json, budget_eok, notice_date, "
        "close_at, open_date, open_at, contract_method, ntce_kind, winner, first_rank, bid_count, "
        "award_amount_eok, win_rate_pct, g2b_url, soft_excluded, exclude_reason, "
        "fit_verdict, fit_score, fit_reasons_json, payload_json, updated_at"
        ") VALUES ("
        "?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?"
        ") ON CONFLICT(bid_no, bid_ord) DO UPDATE SET "
        "title=excluded.title, org=excluded.org, scope=excluded.scope, nature=excluded.nature, "
        "fields_json=excluded.fields_json, budget_eok=excluded.budget_eok, "
        "notice_date=excluded.notice_date, close_at=excluded.close_at, open_date=excluded.open_date, "
        "open_at=excluded.open_at, contract_method=excluded.contract_method, ntce_kind=excluded.ntce_kind, "
        "winner=excluded.winner, first_rank=excluded.first_rank, bid_count=excluded.bid_count, "
        "award_amount_eok=excluded.award_amount_eok, win_rate_pct=excluded.win_rate_pct, "
        "g2b_url=excluded.g2b_url, soft_excluded=excluded.soft_excluded, "
        "exclude_reason=excluded.exclude_reason, fit_verdict=excluded.fit_verdict, "
        "fit_score=excluded.fit_score, fit_reasons_json=excluded.fit_reasons_json, "
        "payload_json=excluded.payload_json, updated_at=excluded.updated_at"
    )
    bid_count = n.get("bid_count")
    try:
        bid_count_i = int(float(bid_count)) if bid_count not in (None, "") else None
    except (TypeError, ValueError):
        bid_count_i = None
    params: list[Any] = [
        bid,
        ord_,
        n.get("title"),
        n.get("org"),
        n.get("scope"),
        n.get("nature"),
        json.dumps(n.get("fields") or [], ensure_ascii=False),
        n.get("budget_eok"),
        n.get("notice_date"),
        n.get("close_at"),
        n.get("open_date"),
        n.get("open_at"),
        n.get("contract_method"),
        n.get("ntce_kind"),
        n.get("winner"),
        n.get("first_rank"),
        bid_count_i,
        n.get("award_amount_eok"),
        n.get("win_rate_pct"),
        n.get("g2b_url"),
        soft,
        reason,
        fit_verdict,
        fit_score,
        json.dumps(fit_reasons, ensure_ascii=False),
        json.dumps(slim, ensure_ascii=False),
        updated_at,
    ]
    return sql, params


def sync_notices_to_d1(
    repo_root: Path,
    *,
    account_id: str | None = None,
    database_id: str | None = None,
    token: str | None = None,
    limit: int | None = None,
    dry_run: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    account_id = account_id or os.environ.get("CLOUDFLARE_ACCOUNT_ID") or ""
    database_id = database_id or os.environ.get("CLOUDFLARE_D1_DATABASE_ID") or ""
    token = token or os.environ.get("CLOUDFLARE_API_TOKEN") or ""
    force = force or os.environ.get("D1_SYNC_FORCE", "").strip().lower() in ("1", "true", "yes")
    if not dry_run and (not account_id or not database_id or not token):
        return {
            "skipped": "missing CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_D1_DATABASE_ID / CLOUDFLARE_API_TOKEN",
        }

    rules = load_keywords()
    profile = load_profile()
    summaries = load_summaries(repo_root)
    now = datetime.now(KST)
    updated_at = _utc_now()
    path = repo_root / "data" / "notices.json"
    notices = sort_notices(read_notices(path, collapse=True))
    if limit is not None:
        notices = notices[:limit]

    state = _load_state(repo_root)
    prev_notices: dict[str, str] = state["notices"]
    cur_profile = _profile_fp(profile)
    profile_changed = force or (cur_profile != state.get("profile_fp"))

    statements: list[tuple[str, list[Any]]] = []
    new_fps: dict[str, str] = dict(prev_notices)
    would_upsert = 0
    skipped_unchanged = 0
    scored_n = 0

    for n in notices:
        bid = n.get("bid_no") or ""
        if not bid:
            continue
        ord_ = str(n.get("bid_ord") or "000")
        key = f"{bid}-{ord_}"
        soft = 1 if list_excluded(n, rules) else 0
        reason = list_exclude_reason(n, rules) if soft else None
        rfp = compact_summary(summaries.get(bid))
        content_fp = _content_fingerprint(n, soft=soft, reason=reason, rfp=rfp)
        # Include profile so gate/score changes force resync without re-reading every row's fit.
        row_fp = _stable_hash({"c": content_fp, "p": cur_profile})
        if not force and not profile_changed and prev_notices.get(key) == row_fp:
            skipped_unchanged += 1
            continue

        scored = None
        if profile:
            scored = score_policy(n, profile, now, summary=summaries.get(bid), rules=rules)
            from .rfp_risk_gates import apply_fit_cap

            scored = apply_fit_cap(scored, repo_root, n)
            scored_n += 1

        statements.append(
            _row(
                n,
                repo_root=repo_root,
                rules=rules,
                profile=profile,
                now=now,
                summaries=summaries,
                updated_at=updated_at,
                scored=scored,
            )
        )
        new_fps[key] = row_fp
        would_upsert += 1

    meta_sql = (
        "INSERT INTO meta(key, value, updated_at) VALUES(?,?,?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at"
    )
    total_notices = len([n for n in notices if n.get("bid_no")])
    meta_rows = [
        (meta_sql, ["synced_at", updated_at, updated_at]),
        (meta_sql, ["notice_count", str(total_notices), updated_at]),
        (meta_sql, ["fit_enabled", "1" if profile else "0", updated_at]),
    ]

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    if dry_run:
        return {
            "dry_run": True,
            "notices": total_notices,
            "would_upsert": would_upsert,
            "skipped_unchanged": skipped_unchanged,
            "scored": scored_n,
            "fit_enabled": bool(profile),
            "force": force,
            "profile_changed": profile_changed,
            "batch_size": D1_BATCH,
            "elapsed_ms": elapsed_ms,
            "sample": statements[0][1][:8] if statements else None,
        }

    upserted = _exec_batches(account_id, database_id, token, statements)
    _exec_batches(account_id, database_id, token, meta_rows, batch_size=len(meta_rows) or 1)

    state["notices"] = new_fps
    state["profile_fp"] = cur_profile
    _save_state(repo_root, state)

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "upserted": upserted,
        "skipped_unchanged": skipped_unchanged,
        "scored": scored_n,
        "fit_enabled": bool(profile),
        "synced_at": updated_at,
        "database_id": database_id,
        "batch_size": D1_BATCH,
        "elapsed_ms": elapsed_ms,
        "force": force,
    }


def sync_rfp_to_d1(
    repo_root: Path,
    *,
    account_id: str | None = None,
    database_id: str | None = None,
    token: str | None = None,
    dry_run: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    """Upsert data/rfp_docs + data/rfp_analysis into D1 (bound params for large JSON)."""
    t0 = time.perf_counter()
    account_id = account_id or os.environ.get("CLOUDFLARE_ACCOUNT_ID") or ""
    database_id = database_id or os.environ.get("CLOUDFLARE_D1_DATABASE_ID") or ""
    token = token or os.environ.get("CLOUDFLARE_API_TOKEN") or ""
    force = force or os.environ.get("D1_SYNC_FORCE", "").strip().lower() in ("1", "true", "yes")
    if not dry_run and (not account_id or not database_id or not token):
        return {
            "skipped": "missing CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_D1_DATABASE_ID / CLOUDFLARE_API_TOKEN",
        }

    docs_root = repo_root / "data" / "rfp_docs"
    analysis_root = repo_root / "data" / "rfp_analysis"
    state = _load_state(repo_root)
    prev_docs: dict[str, str] = state["rfp_docs"]
    prev_analysis: dict[str, str] = state["rfp_analysis"]
    new_docs = dict(prev_docs)
    new_analysis = dict(prev_analysis)

    statements: list[tuple[str, list[Any]]] = []
    analysis_resets: list[tuple[str, str, str]] = []  # bid, ord, updated_at
    would_upsert = 0
    skipped_unchanged = 0

    doc_sql = (
        "INSERT INTO rfp_docs ("
        "bid_no, bid_ord, source_file, sha256, extractor, extractor_version, body_md, chars, updated_at"
        ") VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(bid_no, bid_ord, source_file) DO UPDATE SET "
        "sha256=excluded.sha256, extractor=excluded.extractor, "
        "extractor_version=excluded.extractor_version, body_md=excluded.body_md, "
        "chars=excluded.chars, updated_at=excluded.updated_at"
    )
    if docs_root.is_dir():
        for index_path in docs_root.glob("*/index.json"):
            index = json.loads(index_path.read_text(encoding="utf-8"))
            bid = index.get("bid_no") or ""
            ord_ = index.get("bid_ord") or "000"
            cache = index_path.parent
            seen_files: set[str] = set()
            for fmeta in index.get("files") or []:
                src = fmeta.get("source_file") or "x"
                if src in seen_files:
                    continue
                seen_files.add(src)
                base = re.sub(r"[^\w.\uac00-\ud7a3\-]+", "_", src)[:120]
                jp = cache / f"{base}.json"
                if not jp.exists():
                    jp = cache / f"{re.sub(r'[^\w.\uac00-\ud7a3\-]+', '_', Path(src).stem)[:120]}.json"
                if not jp.exists():
                    continue
                doc = json.loads(jp.read_text(encoding="utf-8"))
                sha = str(doc.get("sha256") or "")
                fp_key = f"{bid}-{ord_}:{src}"
                fp = _stable_hash({"sha": sha, "chars": doc.get("chars"), "ext": doc.get("extractor")})
                if not force and prev_docs.get(fp_key) == fp:
                    skipped_unchanged += 1
                    continue
                statements.append(
                    (
                        doc_sql,
                        [
                            bid,
                            ord_,
                            src,
                            doc.get("sha256"),
                            doc.get("extractor"),
                            doc.get("extractor_version"),
                            doc.get("body_md") or "",
                            int(doc.get("chars") or 0),
                            doc.get("updated_at") or _utc_now(),
                        ],
                    )
                )
                new_docs[fp_key] = fp
                would_upsert += 1

    analysis_sql = (
        "INSERT INTO rfp_analysis ("
        "bid_no, bid_ord, schema_version, analysis_json, checks_json, model_id, status, updated_at"
        ") VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(bid_no, bid_ord) DO UPDATE SET "
        "schema_version=excluded.schema_version, analysis_json=excluded.analysis_json, "
        "checks_json=excluded.checks_json, model_id=excluded.model_id, "
        "status=excluded.status, updated_at=excluded.updated_at"
    )
    if analysis_root.is_dir():
        for path in analysis_root.glob("*.json"):
            rec = json.loads(path.read_text(encoding="utf-8"))
            bid = rec.get("bid_no") or ""
            ord_ = rec.get("bid_ord") or "000"
            if not bid:
                continue
            updated = rec.get("updated_at") or _utc_now()
            fp_key = f"{bid}-{ord_}"
            fp = _stable_hash(
                {
                    "updated_at": updated,
                    "status": rec.get("status"),
                    "model_id": rec.get("model_id"),
                    "extract_fingerprint": (rec.get("analysis") or {}).get("extract_fingerprint"),
                    "checks": rec.get("checks"),
                }
            )
            if not force and prev_analysis.get(fp_key) == fp:
                skipped_unchanged += 1
                continue
            statements.append(
                (
                    analysis_sql,
                    [
                        bid,
                        ord_,
                        int(rec.get("schema_version") or 1),
                        json.dumps(rec.get("analysis") or {}, ensure_ascii=False),
                        json.dumps(rec.get("checks") or {}, ensure_ascii=False),
                        rec.get("model_id"),
                        rec.get("status") or "pending",
                        updated,
                    ],
                )
            )
            analysis_resets.append((bid, ord_, str(updated)))
            new_analysis[fp_key] = fp
            would_upsert += 1

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    if dry_run:
        return {
            "dry_run": True,
            "statements": len(statements),
            "would_upsert": would_upsert,
            "skipped_unchanged": skipped_unchanged,
            "elapsed_ms": elapsed_ms,
            "force": force,
        }

    upserted = _exec_batches(account_id, database_id, token, statements)

    reset_drafts = 0
    reset_stmts: list[tuple[str, list[Any]]] = []
    for bid, ord_, updated_at in analysis_resets:
        reset_stmts.append(
            (
                "UPDATE strategy_reviews SET status = 'draft', updated_at = ? "
                "WHERE bid_no = ? AND bid_ord = ? AND status = 'confirmed' "
                "AND (analysis_updated_at IS NULL OR analysis_updated_at != ?)",
                [updated_at, bid, ord_, updated_at],
            )
        )
    if reset_stmts:
        try:
            _exec_batches(account_id, database_id, token, reset_stmts)
            reset_drafts = len(reset_stmts)
        except RuntimeError:
            # Column may be missing until migration 0005 is applied.
            pass

    state["rfp_docs"] = new_docs
    state["rfp_analysis"] = new_analysis
    _save_state(repo_root, state)

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "upserted": upserted,
        "skipped_unchanged": skipped_unchanged,
        "database_id": database_id,
        "strategy_draft_resets": reset_drafts,
        "batch_size": D1_BATCH,
        "elapsed_ms": elapsed_ms,
        "force": force,
    }


def _d1_creds() -> tuple[str, str, str] | None:
    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID") or ""
    database_id = os.environ.get("CLOUDFLARE_D1_DATABASE_ID") or ""
    token = os.environ.get("CLOUDFLARE_API_TOKEN") or ""
    if not account_id or not database_id or not token:
        return None
    return account_id, database_id, token


def fetch_analysis_from_d1(bid_no: str, bid_ord: str = "000") -> dict[str, Any] | None:
    """Read one rfp_analysis row from D1 (for skip / fit-cap across CI runs)."""
    creds = _d1_creds()
    if not creds or not bid_no:
        return None
    account_id, database_id, token = creds
    try:
        payload = _d1_query(
            account_id,
            database_id,
            token,
            "SELECT schema_version, analysis_json, checks_json, model_id, status, updated_at "
            "FROM rfp_analysis WHERE bid_no = ? AND bid_ord = ?",
            [bid_no, bid_ord or "000"],
        )
    except RuntimeError:
        return None
    results = ((payload.get("result") or [{}])[0] or {}).get("results") or []
    if not results:
        return None
    row = results[0]
    try:
        analysis = json.loads(row["analysis_json"]) if row.get("analysis_json") else {}
        checks = json.loads(row["checks_json"]) if row.get("checks_json") else {}
    except (TypeError, json.JSONDecodeError):
        return None
    return {
        "bid_no": bid_no,
        "bid_ord": bid_ord or "000",
        "schema_version": row.get("schema_version"),
        "analysis": analysis,
        "checks": checks,
        "model_id": row.get("model_id"),
        "status": row.get("status"),
        "updated_at": row.get("updated_at"),
        "extract_fingerprint": (analysis or {}).get("extract_fingerprint"),
    }


def pull_analysis_to_local(repo_root: Path, bid_no: str, bid_ord: str = "000") -> Path | None:
    """Materialize a D1 analysis row under data/rfp_analysis for local skip/cap."""
    rec = fetch_analysis_from_d1(bid_no, bid_ord)
    if not rec:
        return None
    out_dir = Path(repo_root) / "data" / "rfp_analysis"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{bid_no}-{bid_ord or '000'}.json"
    path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
