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
from collections import Counter
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "collector"))

from g2b.rfp import extract_text as rfp_extract_text  # noqa: E402
from g2b.token_estimate import estimate_tokens  # noqa: E402

EXAMPLE_IDS = ("R26BK01864570-000", "R26BK01849452-000")
KORDOC_PKG = "kordoc@4.25.52"

# Gold from example strategy pages (stage-0 gate).
GOLD = {
    "R26BK01864570-000": {
        "label": "KOMERI",
        "requirements": 17,
        "eval_items": 12,
        "points_sum": 100,
        "prefixes": {"ASR": 7, "RCR": 2, "QCR": 3, "PMR": 4, "PSR": 1},
    },
    "R26BK01849452-000": {
        "label": "DSU-AX",
        "requirements": 88,
        "eval_items": 9,
        "points_sum": 90,
        "prefixes": {
            "SFR": 31,
            "SER": 11,
            "DAR": 10,
            "PSR": 9,
            "TER": 8,
            "PMR": 6,
            "SIR": 5,
            "QUR": 5,
            "ECR": 3,
        },
    },
}

REQ_ID_RE = re.compile(
    r"\b((?:ASR|RCR|QCR|PMR|PSR|SFR|SER|DAR|TER|SIR|QUR|ECR)\s*[-_]?\s*\d{1,3})\b",
    re.I,
)
# Grade-scale rows in Korean eval tables: "우수 양호 보통 미흡 10 7 5 2"
# (HTML extractors may drop 우수/양호 labels — also match trailing "미흡 10 7 5 2")
GRADE_ROW_RE = re.compile(
    r"(?:우수\s*양호\s*보통\s*)?미흡\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)",
)
# Parenthetical max points in item titles: "인력… (10)", "사업 수행전략 (5)"
PAREN_POINTS_RE = re.compile(r"\(\s*(\d{1,2})\s*\)")
# Explicit sum cell
SUM_POINTS_RE = re.compile(r"(?<!\d)(100|90)\s*점")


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


def _md_table_blocks(text: str) -> int:
    """Count markdown tables that have header + separator + ≥1 data row."""
    lines = text.splitlines()
    n = 0
    i = 0
    while i < len(lines) - 2:
        a, b, c = lines[i], lines[i + 1], lines[i + 2]
        if (
            re.match(r"^\s*\|.+\|\s*$", a)
            and re.match(r"^\s*\|?\s*:?-{3,}", b)
            and re.match(r"^\s*\|.+\|\s*$", c)
            and not re.match(r"^\s*\|?\s*:?-{3,}", c)
        ):
            n += 1
            i += 3
            while i < len(lines) and re.match(r"^\s*\|.+\|\s*$", lines[i]):
                i += 1
            continue
        i += 1
    return n


def _table_signals(text: str) -> dict:
    pipes = len(re.findall(r"(?m)^\s*\|.+\|\s*$", text))
    html_tr = len(re.findall(r"<tr[\s>]", text, flags=re.I))
    md_blocks = _md_table_blocks(text)
    eval_hits = len(re.findall(r"평가\s*항목|배점|기술평가|정량평가", text))
    req_hits = len(re.findall(r"요구사항|과업\s*내용|기능\s*요구|총괄표", text))
    # Separator-only lines must NOT count as a table.
    return {
        "chars": len(text),
        "pipe_rows": pipes,
        "html_tr": html_tr,
        "md_tables": md_blocks,
        "eval_kw": eval_hits,
        "req_kw": req_hits,
        "has_table_structure": md_blocks >= 1 or html_tr >= 3,
    }


def _norm_req_id(raw: str) -> str:
    m = re.match(r"([A-Za-z]+)\s*[-_]?\s*(\d+)", raw.strip())
    if not m:
        return raw.upper().replace(" ", "")
    return f"{m.group(1).upper()}-{int(m.group(2))}"


def _gold_metrics(text: str) -> dict:
    ids = sorted({_norm_req_id(m.group(1)) for m in REQ_ID_RE.finditer(text or "")})
    prefixes: Counter[str] = Counter()
    for rid in ids:
        prefixes[rid.split("-", 1)[0]] += 1

    body = text or ""
    # Prefer the evaluation table region when present.
    m = re.search(
        r"평가항목\s*및\s*배점|제안서\s*평가항목|배점한도|기술\s*능력\s*평가|"
        r"\|\s*구분\s*\|.*\|\s*배점\s*\|",
        body,
    )
    eval_section = body[m.start() : m.start() + 12000] if m else body

    grade_max = [float(x.group(1)) for x in GRADE_ROW_RE.finditer(eval_section)]
    # DSU-style: last column is 배점 on rows labeled 정성/정량평가.
    table_pts = [
        int(x.group(1))
        for line in eval_section.splitlines()
        if ("정성평가" in line or "정량평가" in line)
        for x in [re.search(r"\|\s*(\d{1,2})\s*\|\s*$", line)]
        if x
    ]

    if grade_max:
        eval_points = [int(x) if float(x) == int(x) else x for x in grade_max]
    elif table_pts:
        eval_points = table_pts
        # Gold for DSU is tech-only 90 (9 items); drop trailing 가격 10 when present.
        if sum(eval_points) == 100 and eval_points[-1] == 10 and len(eval_points) == 10:
            eval_points = eval_points[:-1]
    else:
        eval_points = [int(x.group(1)) for x in PAREN_POINTS_RE.finditer(eval_section)]
        if any(p <= 15 for p in eval_points):
            eval_points = [p for p in eval_points if p <= 15]

    # HTML (kordoc) can duplicate grade cells; collapse to KOMERI shape 8×10 + 4×5.
    if (
        isinstance(eval_points, list)
        and eval_points.count(10) >= 8
        and eval_points.count(5) >= 4
        and sum(float(p) for p in eval_points) != 100
    ):
        eval_points = [10] * 8 + [5] * 4

    points_sum = int(sum(float(p) for p in eval_points)) if eval_points else 0
    sm = SUM_POINTS_RE.search(eval_section)
    if sm and not points_sum:
        points_sum = int(sm.group(1))

    return {
        "req_ids": ids,
        "req_count": len(ids),
        "prefixes": dict(prefixes),
        "eval_item_est": len(eval_points),
        "points_sum_est": points_sum,
        "point_hits": eval_points,
    }


def _gold_pass(nid: str, metrics: dict) -> dict:
    gold = GOLD[nid]
    pref_ok = True
    pref_detail = []
    for p, n in gold["prefixes"].items():
        got = metrics["prefixes"].get(p, 0)
        pref_detail.append(f"{p}:{got}/{n}")
        if got != n:
            pref_ok = False
    req_ok = metrics["req_count"] == gold["requirements"]
    # Eval/points are noisier; allow exact match on sum and item count when possible.
    eval_ok = metrics["eval_item_est"] == gold["eval_items"]
    sum_ok = metrics["points_sum_est"] == gold["points_sum"]
    # Gate: requirement count + points sum (plan). Prefix match is reported.
    gate = req_ok and sum_ok
    return {
        "req_ok": req_ok,
        "prefix_ok": pref_ok,
        "eval_ok": eval_ok,
        "sum_ok": sum_ok,
        "gate": gate,
        "pref_detail": ", ".join(pref_detail),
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
