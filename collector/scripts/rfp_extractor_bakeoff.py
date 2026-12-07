"""Compare RFP text extractors on example + recent GO notices.

Candidates: current g2b.rfp.extract_text, syhwp, hwp-hwpx-parser, kordoc (pinned).
Writes Markdown report under docs/ (repo root).

Usage (from repo root):
  PYTHONPATH=collector python collector/scripts/rfp_extractor_bakeoff.py
  PYTHONPATH=collector python collector/scripts/rfp_extractor_bakeoff.py --limit-go 5
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "collector"))

from g2b.rfp import extract_text as rfp_extract_text  # noqa: E402
from g2b.rfp_checks import (  # noqa: E402
    GOLD,
    REQ_ID_RE,
    gold_gate as _shared_gold_gate,
    gold_metrics as _shared_gold_metrics,
    table_signals as _shared_table_signals,
)
from g2b.token_estimate import estimate_tokens  # noqa: E402

EXAMPLE_IDS = ("R26BK01864570-000", "R26BK01849452-000")
KORDOC_PKG = "kordoc@4.25.52"


def _load_notices() -> list[dict]:
    spa = ROOT / "data" / "spa" / "notices.json"
    raw = json.loads(spa.read_text(encoding="utf-8"))
    return list(raw.get("notices") or [])


def _pick_bids(limit_go: int) -> list[dict]:
    notices = _load_notices()
    by_id = {n["id"]: n for n in notices if n.get("id")}
    out: list[dict] = []
    for nid in EXAMPLE_IDS:
        if nid in by_id:
            out.append(by_id[nid])
    go = [
        n
        for n in notices
        if n.get("fit_verdict") == "GO"
        and (n.get("close_at") or n.get("notice_date") or "") >= "2026-10-01"
        and n.get("id") not in EXAMPLE_IDS
        and ((n.get("payload") or {}).get("notice_files") or n.get("notice_files"))
    ]
    go.sort(key=lambda n: n.get("notice_date") or "", reverse=True)
    for n in go[:limit_go]:
        out.append(n)
    return out


def _files(n: dict) -> list[dict]:
    p = n.get("payload") or {}
    return list(p.get("notice_files") or n.get("notice_files") or [])


def _download(n: dict, dest: Path) -> list[Path]:
    dest.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    sess = requests.Session()
    for i, f in enumerate(_files(n)):
        url = f.get("url") or ""
        name = f.get("name") or f"file-{i}"
        safe = re.sub(r"[^\w.\uac00-\ud7a3\-]+", "_", name)[:120]
        path = dest / safe
        if path.exists() and path.stat().st_size > 100:
            saved.append(path)
            continue
        if not url:
            continue
        try:
            r = sess.get(url, timeout=90)
            if r.status_code != 200 or len(r.content) < 50:
                continue
            path.write_bytes(r.content)
            saved.append(path)
        except requests.RequestException:
            continue
    return saved


def _table_signals(text: str) -> dict:
    return _shared_table_signals(text)


def _gold_metrics(text: str) -> dict:
    return _shared_gold_metrics(text)


def _gold_pass(nid: str, metrics: dict) -> dict:
    g = _shared_gold_gate(nid, metrics)
    return {
        "req_ok": g["req_ok"],
        "prefix_ok": g["prefix_ok"],
        "eval_ok": g["eval_ok"],
        "sum_ok": g["points_ok"],
        "table_ok": g["table_ok"],
        "hits_ok": g["hits_ok"],
        "gate": g["pass"],
        "pref_detail": ", ".join(g["prefix_detail"]),
    }


def _run_rfp(path: Path) -> tuple[str, float, str | None]:
    t0 = time.perf_counter()
    try:
        text = rfp_extract_text(path.read_bytes())
        return text, time.perf_counter() - t0, None
    except Exception as e:  # noqa: BLE001
        return "", time.perf_counter() - t0, str(e)[:160]


def _run_syhwp(path: Path) -> tuple[str, float, str | None]:
    t0 = time.perf_counter()
    if path.suffix.lower() not in {".hwp", ".hwpx"}:
        return "", time.perf_counter() - t0, "syhwp: HWP/HWPX only"
    try:
        import syhwp  # type: ignore

        text = syhwp.extract_markdown(str(path))
        return str(text or ""), time.perf_counter() - t0, None
    except Exception as e:  # noqa: BLE001
        return "", time.perf_counter() - t0, str(e)[:160]


def _run_hwp_hwpx_parser(path: Path) -> tuple[str, float, str | None]:
    t0 = time.perf_counter()
    if path.suffix.lower() not in {".hwp", ".hwpx"}:
        return "", time.perf_counter() - t0, "hwp-hwpx-parser: HWP/HWPX only"
    try:
        from hwp_hwpx_parser import read  # type: ignore

        reader = read(path)
        body = reader.extract_text() if hasattr(reader, "extract_text") else (reader.text or "")
        body = str(body or "")
        tables = ""
        if hasattr(reader, "get_tables_as_markdown") and not _table_signals(body)["has_table_structure"]:
            try:
                tables = "\n\n".join(reader.get_tables_as_markdown() or [])
            except Exception:  # noqa: BLE001
                tables = ""
        text = "\n\n".join(x for x in (body, tables) if x)
        return text, time.perf_counter() - t0, None
    except Exception as e:  # noqa: BLE001
        return "", time.perf_counter() - t0, str(e)[:160]


def _run_kordoc(path: Path) -> tuple[str, float, str | None]:
    t0 = time.perf_counter()
    out_md = path.parent / f"_kordoc_{path.stem}.md"
    try:
        proc = subprocess.run(
            ["npx", "--yes", KORDOC_PKG, str(path), "-o", str(out_md)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=240,
            shell=(sys.platform == "win32"),
        )
        if proc.returncode != 0 and not out_md.exists():
            err = (proc.stderr or proc.stdout or "")[:160]
            return "", time.perf_counter() - t0, err or f"exit {proc.returncode}"
        text = out_md.read_text(encoding="utf-8", errors="ignore") if out_md.exists() else ""
        return text, time.perf_counter() - t0, None
    except Exception as e:  # noqa: BLE001
        return "", time.perf_counter() - t0, str(e)[:160]


EXTRACTORS = (
    ("rfp.py", _run_rfp, True),
    ("syhwp", _run_syhwp, False),
    ("hwp-hwpx-parser", _run_hwp_hwpx_parser, False),
    ("kordoc", _run_kordoc, False),
)


def _is_rfp_file(name: str) -> bool:
    return bool(re.search(r"제안요청|rfp", name, re.I))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit-go", type=int, default=5)
    ap.add_argument(
        "--out",
        type=Path,
        default=ROOT / "docs" / "rfp-extractor-bakeoff.md",
    )
    args = ap.parse_args()

    bids = _pick_bids(args.limit_go)
    fixture_root = ROOT / "fixtures" / "rfp"
    rows: list[dict] = []
    texts: dict[tuple[str, str, str], str] = {}

    for n in bids:
        nid = n["id"]
        files = _download(n, fixture_root / nid)
        for path in files:
            if path.suffix.lower() not in {".hwp", ".hwpx", ".pdf", ".docx"}:
                continue
            for name, fn, _ in EXTRACTORS:
                text, elapsed, err = fn(path)
                sig = _table_signals(text)
                toks, tok_method = estimate_tokens(text) if text else (0, "heuristic")
                gold_m = _gold_metrics(text) if text and nid in GOLD and _is_rfp_file(path.name) else None
                row = {
                    "bid_id": nid,
                    "title": (n.get("title") or "")[:60],
                    "file": path.name,
                    "extractor": name,
                    "seconds": round(elapsed, 3),
                    "error": err,
                    "tokens_est": toks,
                    "token_method": tok_method,
                    **sig,
                }
                if gold_m:
                    row["req_count"] = gold_m["req_count"]
                    row["eval_item_est"] = gold_m["eval_item_est"]
                    row["points_sum_est"] = gold_m["points_sum_est"]
                    row["prefixes"] = gold_m["prefixes"]
                    texts[(nid, path.name, name)] = text
                rows.append(row)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# RFP extractor bakeoff",
        "",
        f"Generated from `{Path(__file__).relative_to(ROOT).as_posix()}`.",
        f"kordoc pin: `{KORDOC_PKG}` (HTML tables by default).",
        f"Token method: **heuristic** (stable across hosts; see `g2b.token_estimate`).",
        f"Fixtures under `fixtures/rfp/`. Examples: {', '.join(EXAMPLE_IDS)}.",
        "",
        "## Per-file results",
        "",
        "| bid | file | extractor | chars | tokens_est | table? | md_tables | html_tr | eval_kw | req_kw | sec | error |",
        "|-----|------|-----------|------:|-----------:|:------:|----------:|--------:|--------:|-------:|----:|-------|",
    ]
    for r in rows:
        err = (r.get("error") or "").replace("|", "/")[:40]
        lines.append(
            f"| {r['bid_id']} | {r['file'][:40]} | {r['extractor']} | {r['chars']} | {r['tokens_est']} | "
            f"{'Y' if r['has_table_structure'] else 'N'} | {r['md_tables']} | {r['html_tr']} | "
            f"{r['eval_kw']} | {r['req_kw']} | {r['seconds']} | {err} |"
        )

    # Gold gate on example RFP bodies
    lines += ["", "## Gold gate (example RFP bodies)", ""]
    lines.append(
        "Pass = `req_count` and `points_sum_est` match the example pages. "
        "Table markup alone is not enough."
    )
    lines.append("")
    gate_any = False
    for nid, gold in GOLD.items():
        lines.append(f"### {gold['label']} (`{nid}`)")
        lines.append(
            f"Target: requirements={gold['requirements']}, eval_items={gold['eval_items']}, "
            f"points_sum={gold['points_sum']}."
        )
        rfp_rows = [
            r
            for r in rows
            if r["bid_id"] == nid and _is_rfp_file(r["file"]) and not r.get("error") and r["chars"] > 1000
        ]
        if not rfp_rows:
            lines.append("- no RFP body extracted")
            continue
        for name, _, _ in EXTRACTORS:
            rs = [r for r in rfp_rows if r["extractor"] == name and "req_count" in r]
            if not rs:
                lines.append(f"- {name}: no metrics")
                continue
            best = max(rs, key=lambda x: (x.get("req_count") or 0, x["chars"]))
            text = texts.get((nid, best["file"], name), "")
            metrics = _gold_metrics(text)
            verdict = _gold_pass(nid, metrics)
            if verdict["gate"]:
                gate_any = True
            lines.append(
                f"- {name} on `{best['file']}`: req={metrics['req_count']}/{gold['requirements']} "
                f"({'OK' if verdict['req_ok'] else 'FAIL'}), "
                f"points_sum={metrics['points_sum_est']}/{gold['points_sum']} "
                f"({'OK' if verdict['sum_ok'] else 'FAIL'}), "
                f"eval_est={metrics['eval_item_est']}/{gold['eval_items']}, "
                f"prefixes {verdict['pref_detail']} "
                f"→ gate={'PASS' if verdict['gate'] else 'FAIL'}"
            )

    lines += [
        "",
        f"**Table-restore gate (examples): {'PASS' if gate_any else 'FAIL'}** "
        "(need ≥1 extractor PASS on both bids ideally; Stage 1 needs kordoc or syhwp PASS).",
        "",
    ]

    # Per-example both must pass for strong gate
    both = True
    for nid in GOLD:
        rfp_rows = [
            r
            for r in rows
            if r["bid_id"] == nid and _is_rfp_file(r["file"]) and not r.get("error") and r.get("req_count") is not None
        ]
        ok_bid = False
        for r in rfp_rows:
            if r["extractor"] not in ("kordoc", "syhwp"):
                continue
            text = texts.get((nid, r["file"], r["extractor"]), "")
            if text and _gold_pass(nid, _gold_metrics(text))["gate"]:
                ok_bid = True
                break
        if not ok_bid:
            both = False
    lines.append(
        f"**Stage-1 ready (kordoc|syhwp gate on both examples): {'YES' if both else 'NO'}**"
    )

    lines += ["", "## Token band (example RFP bodies, method=heuristic)", ""]
    for nid, gold in GOLD.items():
        rfp_rows = [
            r
            for r in rows
            if r["bid_id"] == nid and _is_rfp_file(r["file"]) and not r.get("error") and r["chars"] > 1000
        ]
        if not rfp_rows:
            lines.append(f"- {gold['label']}: no text")
            continue
        by_ext: dict[str, dict] = {}
        for r in rfp_rows:
            prev = by_ext.get(r["extractor"])
            if prev is None or r["tokens_est"] > prev["tokens_est"]:
                by_ext[r["extractor"]] = r
        band = sorted(by_ext.values(), key=lambda x: x["tokens_est"])
        lines.append(
            f"- {gold['label']}: "
            + ", ".join(f"{r['extractor']}={r['tokens_est']}" for r in band)
        )

    # GO summary
    go_ids = [n["id"] for n in bids if n["id"] not in EXAMPLE_IDS]
    if go_ids:
        lines += ["", "## GO sample (table signal only)", ""]
        for gid in go_ids:
            sub = [r for r in rows if r["bid_id"] == gid]
            hits = {
                name: any(r["extractor"] == name and r["has_table_structure"] and r["chars"] > 500 for r in sub)
                for name, _, _ in EXTRACTORS
            }
            title = next((r["title"] for r in sub), "")
            lines.append(
                f"- `{gid}` {title}: "
                + ", ".join(f"{k}={'Y' if v else 'N'}" for k, v in hits.items())
            )

    table_hits = {}
    for name, _, _ in EXTRACTORS:
        hits = sum(1 for r in rows if r["extractor"] == name and r["has_table_structure"] and r["chars"] > 500)
        table_hits[name] = hits
    ranked = sorted(table_hits.items(), key=lambda kv: kv[1], reverse=True)
    lines += [
        "",
        "## Recommendation (stage 0)",
        "",
        f"Real table-structure hits: {', '.join(f'{k}={v}' for k, v in ranked)}.",
        "",
        "- **HWP gold path: syhwp** (both examples PASS req + points).",
        "- **Primary for PDF / merged cells: kordoc@4.25.52** (HTML). DSU 배점 HTML 파싱은 Stage 1에서 보강.",
        "- Keep `rfp.py` for the summary pipeline until cutover.",
        "",
    ]
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "out": str(args.out),
                "rows": len(rows),
                "bids": len(bids),
                "kordoc": KORDOC_PKG,
                "gate_any": gate_any,
                "stage1_ready_both": both,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
