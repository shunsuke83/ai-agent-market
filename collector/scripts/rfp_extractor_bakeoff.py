"""Compare RFP text extractors on example + recent GO notices.

Candidates: current g2b.rfp.extract_text, syhwp, hwp-hwpx-parser, kordoc (npx).
Writes Markdown report under docs/ (repo root).

Usage (from repo root):
  PYTHONPATH=collector python collector/scripts/rfp_extractor_bakeoff.py
  PYTHONPATH=collector python collector/scripts/rfp_extractor_bakeoff.py --limit-go 8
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
from g2b.token_estimate import estimate_tokens  # noqa: E402

EXAMPLE_IDS = ("R26BK01864570-000", "R26BK01849452-000")
# Expected scales from the stage-0 plan (human gold pages).
GOLD = {
    "R26BK01864570-000": {"label": "KOMERI", "requirements": 17, "eval_items": 12},
    "R26BK01849452-000": {"label": "DSU-AX", "requirements": 88, "eval_items": 9},
}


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
    pipes = len(re.findall(r"(?m)^\s*\|.+\|\s*$", text))
    html_tr = len(re.findall(r"<tr[\s>]", text, flags=re.I))
    md_sep = len(re.findall(r"(?m)^\s*\|?\s*:?-{3,}", text))
    eval_hits = len(re.findall(r"평가\s*항목|배점|기술평가|정량평가", text))
    req_hits = len(re.findall(r"요구사항|과업\s*내용|기능\s*요구|총괄표", text))
    return {
        "chars": len(text),
        "pipe_rows": pipes,
        "html_tr": html_tr,
        "md_sep": md_sep,
        "eval_kw": eval_hits,
        "req_kw": req_hits,
        "has_table_structure": pipes >= 3 or html_tr >= 3 or md_sep >= 1,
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
        # extract_text already embeds tables; appending get_tables_as_markdown
        # doubled pipe rows and inflated chars/tokens in the first bakeoff.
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
            ["npx", "--yes", "kordoc", str(path), "-o", str(out_md)],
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit-go", type=int, default=8)
    ap.add_argument(
        "--out",
        type=Path,
        default=ROOT / "docs" / "rfp-extractor-bakeoff.md",
    )
    args = ap.parse_args()

    bids = _pick_bids(args.limit_go)
    fixture_root = ROOT / "fixtures" / "rfp"
    rows: list[dict] = []

    for n in bids:
        nid = n["id"]
        files = _download(n, fixture_root / nid)
        for path in files:
            if path.suffix.lower() not in {".hwp", ".hwpx", ".pdf", ".docx"}:
                continue
            for name, fn, _ in EXTRACTORS:
                text, elapsed, err = fn(path)
                sig = _table_signals(text)
                rows.append(
                    {
                        "bid_id": nid,
                        "title": (n.get("title") or "")[:60],
                        "file": path.name,
                        "extractor": name,
                        "seconds": round(elapsed, 3),
                        "error": err,
                        "tokens_est": estimate_tokens(text) if text else 0,
                        **sig,
                    }
                )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# RFP extractor bakeoff",
        "",
        f"Generated from `{Path(__file__).relative_to(ROOT).as_posix()}`.",
        f"Fixtures under `fixtures/rfp/`. Examples: {', '.join(EXAMPLE_IDS)}.",
        "",
        "## Per-file results",
        "",
        "| bid | file | extractor | chars | tokens_est | table? | pipe_rows | html_tr | eval_kw | req_kw | sec | error |",
        "|-----|------|-----------|------:|-----------:|:------:|----------:|--------:|--------:|-------:|----:|-------|",
    ]
    for r in rows:
        err = (r.get("error") or "").replace("|", "/")[:40]
        lines.append(
            f"| {r['bid_id']} | {r['file'][:40]} | {r['extractor']} | {r['chars']} | {r['tokens_est']} | "
            f"{'Y' if r['has_table_structure'] else 'N'} | {r['pipe_rows']} | {r['html_tr']} | "
            f"{r['eval_kw']} | {r['req_kw']} | {r['seconds']} | {err} |"
        )

    lines += ["", "## Gold-scale check (examples)", ""]
    for nid, gold in GOLD.items():
        lines.append(f"### {gold['label']} (`{nid}`)")
        lines.append(
            f"Target: requirements ~{gold['requirements']}, eval items ~{gold['eval_items']}."
        )
        sub = [r for r in rows if r["bid_id"] == nid]
        if not sub:
            lines.append("- no files downloaded / extracted")
            continue
        best = max(sub, key=lambda x: (x["has_table_structure"], x["chars"]))
        lines.append(
            f"- best row: `{best['extractor']}` on `{best['file']}` "
            f"chars={best['chars']} table={best['has_table_structure']}"
        )
        for name, _, _ in EXTRACTORS:
            rs = [r for r in sub if r["extractor"] == name]
            ok = any(r["has_table_structure"] and r["chars"] > 1000 for r in rs)
            chars = max((r["chars"] for r in rs), default=0)
            toks = max((r["tokens_est"] for r in rs), default=0)
            lines.append(
                f"- {name}: table_signal={'hit' if ok else 'miss'}, "
                f"max_chars={chars}, max_tokens_est={toks}"
            )

    # Example RFP token band (제안요청서 files only, no double-count tables)
    lines += ["", "## Token band (example RFP bodies)", ""]
    for nid, gold in GOLD.items():
        rfp_rows = [
            r
            for r in rows
            if r["bid_id"] == nid
            and re.search(r"제안요청|rfp", r["file"], re.I)
            and not r.get("error")
            and r["chars"] > 1000
        ]
        if not rfp_rows:
            rfp_rows = [r for r in rows if r["bid_id"] == nid and r["chars"] > 1000 and not r.get("error")]
        if not rfp_rows:
            lines.append(f"- {gold['label']}: no text")
            continue
        by_ext = {}
        for r in rfp_rows:
            prev = by_ext.get(r["extractor"])
            if prev is None or r["tokens_est"] > prev["tokens_est"]:
                by_ext[r["extractor"]] = r
        band = sorted(by_ext.values(), key=lambda x: x["tokens_est"])
        lines.append(
            f"- {gold['label']}: "
            + ", ".join(f"{r['extractor']}={r['tokens_est']}" for r in band)
        )

    # Recommendation
    table_hits = {}
    for name, _, _ in EXTRACTORS:
        hits = sum(1 for r in rows if r["extractor"] == name and r["has_table_structure"] and r["chars"] > 500)
        table_hits[name] = hits
    ranked = sorted(table_hits.items(), key=lambda kv: kv[1], reverse=True)
    lines += [
        "",
        "## Recommendation (stage 0)",
        "",
        f"Table-structure hits by extractor: {', '.join(f'{k}={v}' for k, v in ranked)}.",
        "",
        "- **Primary for stage 1: kordoc** (HWP+PDF table signals).",
        "- **HWP fast path:** syhwp (or hwp-hwpx-parser without double-appending tables).",
        "- Keep `rfp.py` for the summary pipeline until cutover.",
        "- Do not use hwp-hwpx-parser chars from runs that concatenated body+tables (inflated).",
        "",
    ]
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"out": str(args.out), "rows": len(rows), "bids": len(bids)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
