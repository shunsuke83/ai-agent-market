"""Full-body RFP extraction for Stage 1 analysis (no FILE_CHARS truncation).

HWP/HWPX → syhwp; PDF → kordoc@4.25.52; fallback → g2b.rfp.extract_text.
Writes per-file JSON under data/rfp_docs/<bid_no>-<ord>/.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import requests

from .normalize import read_notices, utc_now_iso
from .rfp import SKIP_NAMES, extract_text, _rank

KORDOC_PKG = "kordoc@4.25.52"
SYHWP_PIN = "0.0.8"
DOCS_REL = Path("data") / "rfp_docs"
FIXTURES = Path("fixtures") / "rfp"


def _syhwp_version() -> str | None:
    try:
        import importlib.metadata as md

        return md.version("syhwp")
    except Exception:  # noqa: BLE001
        return None


def _safe_name(name: str) -> str:
    return re.sub(r"[^\w.\uac00-\ud7a3\-]+", "_", name)[:120]


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _notice_id(n: dict[str, Any]) -> str:
    return f"{n.get('bid_no')}-{n.get('bid_ord') or '000'}"


def _files_from_notice(n: dict[str, Any]) -> list[dict[str, str]]:
    payload = n.get("payload") or {}
    raw = list(payload.get("notice_files") or n.get("notice_files") or [])
    out: list[dict[str, str]] = []
    for f in raw:
        name = f.get("name") or ""
        url = f.get("url") or ""
        if any(w in name for w in SKIP_NAMES):
            continue
        out.append({"name": name, "url": url})
    out.sort(key=lambda f: _rank(f["name"]))
    return out


def _extract_syhwp(path: Path) -> tuple[str, str | None]:
    try:
        import syhwp  # type: ignore

        return str(syhwp.extract_markdown(str(path)) or ""), None
    except Exception as e:  # noqa: BLE001
        return "", str(e)[:200]


def _extract_kordoc(path: Path) -> tuple[str, str | None]:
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
            err = (proc.stderr or proc.stdout or "")[:200]
            return "", err or f"exit {proc.returncode}"
        text = out_md.read_text(encoding="utf-8", errors="ignore") if out_md.exists() else ""
        return text, None
    except Exception as e:  # noqa: BLE001
        return "", str(e)[:200]


def extract_file(path: Path, data: bytes | None = None) -> dict[str, Any]:
    """Extract one local file. Returns meta + body_md (uncut)."""
    raw = data if data is not None else path.read_bytes()
    digest = _sha256(raw)
    suf = path.suffix.lower()
    extractor = "none"
    version = None
    err = None
    body = ""
    t0 = time.perf_counter()

    if suf in {".hwp", ".hwpx"}:
        body, err = _extract_syhwp(path if data is None else _write_temp(path, raw))
        extractor, version = "syhwp", _syhwp_version() or SYHWP_PIN
        if not body:
            body = extract_text(raw)
            extractor, version = "rfp.py", None
            err = err or None
    elif suf == ".pdf":
        work = path if data is None else _write_temp(path, raw)
        body, err = _extract_kordoc(work)
        extractor, version = KORDOC_PKG, "4.25.52"
        if not body:
            body = extract_text(raw)
            extractor, version = "rfp.py", None
    else:
        body = extract_text(raw)
        extractor = "rfp.py"

    return {
        "source_file": path.name,
        "sha256": digest,
        "extractor": extractor,
        "extractor_version": version,
        "body_md": body,
        "chars": len(body),
        "seconds": round(time.perf_counter() - t0, 3),
        "error": err,
        "updated_at": utc_now_iso(),
    }


def _write_temp(path: Path, raw: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.stat().st_size < 50:
        path.write_bytes(raw)
    return path


def download_files(n: dict[str, Any], dest: Path) -> list[Path]:
    dest.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    sess = requests.Session()
    for i, f in enumerate(_files_from_notice(n)):
        name = f.get("name") or f"file-{i}"
        safe = _safe_name(name)
        path = dest / safe
        if path.exists() and path.stat().st_size > 100:
            saved.append(path)
            continue
        url = f.get("url") or ""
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


def preferred_bodies(docs: list[dict[str, Any]]) -> str:
    """Concatenate bodies with 제안요청서 first."""
    ranked = sorted(
        [d for d in docs if (d.get("chars") or 0) > 200],
        key=lambda d: (0 if re.search(r"제안요청|rfp", d.get("source_file") or "", re.I) else 1, -d["chars"]),
    )
    parts = []
    for d in ranked:
        parts.append(f"--- {d['source_file']} ({d['extractor']}) ---\n{d['body_md']}")
    return "\n\n".join(parts)


def extract_notice(repo_root: Path, n: dict[str, Any], *, use_fixtures: bool = True) -> dict[str, Any]:
    nid = _notice_id(n)
    fixture_dir = repo_root / FIXTURES / nid
    cache_dir = repo_root / DOCS_REL / nid
    cache_dir.mkdir(parents=True, exist_ok=True)

    paths: list[Path] = []
    if use_fixtures and fixture_dir.is_dir():
        paths = [
            p
            for p in fixture_dir.iterdir()
            if p.suffix.lower() in {".hwp", ".hwpx", ".pdf", ".docx"} and not p.name.startswith("_")
        ]
    if not paths:
        paths = download_files(n, fixture_dir if use_fixtures else cache_dir / "files")

    docs: list[dict[str, Any]] = []
    for path in paths:
        doc = extract_file(path)
        # Include suffix so 입찰공고문.hwp / .pdf do not collide.
        base = _safe_name(path.name)
        out = cache_dir / f"{base}.json"
        out.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (cache_dir / f"{base}.md").write_text(doc.get("body_md") or "", encoding="utf-8")
        docs.append(doc)

    combined = preferred_bodies(docs)
    index = {
        "bid_no": n.get("bid_no"),
        "bid_ord": n.get("bid_ord") or "000",
        "id": nid,
        "title": n.get("title"),
        "files": [
            {k: d.get(k) for k in ("source_file", "sha256", "extractor", "extractor_version", "chars", "error")}
            for d in docs
        ],
        "combined_chars": len(combined),
        "updated_at": utc_now_iso(),
    }
    (cache_dir / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (cache_dir / "combined.md").write_text(combined, encoding="utf-8")
    return {"index": index, "docs": docs, "combined_chars": len(combined), "dir": str(cache_dir)}


def run_extract(
    repo_root: Path,
    *,
    bids: list[str] | None = None,
    limit: int = 0,
) -> dict[str, Any]:
    notices = read_notices(repo_root / "data" / "notices.json", collapse=True)
    by_id = {f"{n.get('bid_no')}-{n.get('bid_ord') or '000'}": n for n in notices if n.get("bid_no")}
    by_no = {n["bid_no"]: n for n in notices if n.get("bid_no")}

    targets: list[dict[str, Any]] = []
    if bids:
        for b in bids:
            b = b.strip()
            if not b:
                continue
            n = by_id.get(b) or by_no.get(b)
            if n:
                targets.append(n)
    else:
        # Prefer example IDs then open GO
        for eid in ("R26BK01864570-000", "R26BK01849452-000"):
            if eid in by_id:
                targets.append(by_id[eid])
        if limit:
            targets = targets[:limit]

    results = []
    for n in targets:
        results.append(extract_notice(repo_root, n))
    return {"extracted": len(results), "results": [{"id": r["index"]["id"], "chars": r["combined_chars"]} for r in results]}
