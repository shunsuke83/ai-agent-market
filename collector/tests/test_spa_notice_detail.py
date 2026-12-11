"""SPA notice slim keeps win rate / g2b / bidders for detail UI."""

from __future__ import annotations

import json
from pathlib import Path


def test_slim_notice_fills_g2b_win_rate_and_bidders(tmp_path: Path, monkeypatch):
    from g2b import spa_export

    root = tmp_path
    (root / "data").mkdir()
    (root / "data" / "notices.json").write_text(
        json.dumps(
            {
                "notices": [
                    {
                        "bid_no": "R25BK01123269",
                        "bid_ord": "000",
                        "title": "가스안전 AI",
                        "org": "한국가스안전공사",
                        "budget_eok": 8.1,
                        "notice_date": "2025-10-30",
                        "open_date": "2025-11-25",
                        "winner": "코난테크놀로지",
                        "award_amount_eok": 7.93,
                        "award_to_budget_pct": 97.9,
                        "second": "와이즈넛",
                        "status": "낙찰",
                        "bid_count": 6,
                        "bidders": [
                            {"rank": 1, "name": "코난테크놀로지", "amount_eok": 7.93, "rate_pct": 8.5},
                            {"rank": 2, "name": "와이즈넛", "amount_eok": 8.0, "rate_pct": 8.0},
                        ],
                        "source": "bootstrap",
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (root / "data" / "seed").mkdir()
    (root / "data" / "seed" / "editorial-2026-10-28.json").write_text(
        json.dumps(
            {
                "band_notices": [
                    {
                        "bid_no": "R25BK01123269",
                        "bid_ord": "000",
                        "g2b_url": "https://www.g2b.go.kr/seed-url",
                        "win_rate_pct": 98.0,
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    # Empty run status / profile / summaries so scoring stays optional.
    (root / "data" / "run_status.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(spa_export, "load_profile", lambda: None)
    monkeypatch.setattr(spa_export, "load_summaries", lambda _root: {})
    monkeypatch.setattr(spa_export, "load_keywords", lambda: {})

    payload = spa_export.build_spa_payload(root)
    row = payload["notices"]["notices"][0]
    assert row["id"] == "R25BK01123269-000"
    assert row["g2b_url"] == "https://www.g2b.go.kr/seed-url"
    assert row["win_rate_pct"] == 98.0
    assert row["award_to_budget_pct"] == 97.9
    assert row["second"] == "와이즈넛"
    assert row["status"] == "낙찰"
    assert len(row["bidders"]) == 2


def test_g2b_url_synthesized_without_seed():
    from g2b.spa_export import _g2b_url, _win_rate_pct

    assert _g2b_url({"bid_no": "R1", "bid_ord": "1"}).endswith("bidPbancNo=R1&bidPbancOrd=001")
    assert _win_rate_pct({"award_to_budget_pct": 97.9}) == 97.9
    assert _win_rate_pct({"win_rate_pct": 88, "award_to_budget_pct": 97.9}) == 88.0


def test_slim_notice_includes_rfp_summary(tmp_path: Path, monkeypatch):
    from g2b import spa_export

    root = tmp_path
    (root / "data").mkdir()
    (root / "data" / "notices.json").write_text(
        json.dumps(
            {
                "notices": [
                    {
                        "bid_no": "R26BK01878193",
                        "bid_ord": "000",
                        "title": "AI 콜봇 고도화 사업",
                        "org": "한국장학재단",
                        "budget_eok": 8.01,
                        "notice_date": "2026-12-03",
                        "close_at": "2027-01-13 11:00",
                        "source": "api",
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (root / "data" / "seed").mkdir()
    (root / "data" / "run_status.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(spa_export, "load_profile", lambda: None)
    monkeypatch.setattr(
        spa_export,
        "load_summaries",
        lambda _root: {
            "R26BK01878193": {
                "bid_no": "R26BK01878193",
                "status": "ok",
                "source": "notice",
                "updated_at": "2026-12-04T03:14:39Z",
                "model": "gemini-3.5-flash",
                "summary": {
                    "overview": "생성형 AI 콜봇 고도화",
                    "tasks": ["RAG 구축"],
                    "tech": ["sLLM", "RAG"],
                    "requirements": ["중소기업"],
                    "evaluation": "기술 90 : 가격 10",
                    "cautions": ["HW 포함"],
                },
                "fields": {"period": "6.5개월", "sme_only": True, "presentation": True},
                "files": [{"name": "제안요청서.hwpx", "url": "https://www.g2b.go.kr/x"}],
            }
        },
    )
    monkeypatch.setattr(spa_export, "load_keywords", lambda: {})

    payload = spa_export.build_spa_payload(root)
    row = payload["notices"]["notices"][0]
    rfp = row["rfp_summary"]
    assert rfp["overview"] == "생성형 AI 콜봇 고도화"
    assert rfp["tech"] == ["sLLM", "RAG"]
    assert "중소기업 제한 언급" in rfp["condition_flags"]
    assert rfp["period"] == "6.5개월"
    assert payload["details"]["R26BK01878193-000"]["rfp_summary"]["overview"] == rfp["overview"]


def test_bidders_payload_includes_latest_win(tmp_path: Path):
    from g2b.spa_export import _bidders_payload

    root = tmp_path
    (root / "data").mkdir()
    (root / "data" / "run_status.json").write_text("{}", encoding="utf-8")
    (root / "data" / "bidders.json").write_text(
        json.dumps(
            {
                "notices": [
                    ["2026-01-10", "기관A", "구 공고", 5.0, "bids/R1-000.html", "1111111111", "낙찰"],
                    ["2026-06-20", "기관B", "최신 낙찰 공고", 12.0, "bids/R2-000.html", "1111111111", "낙찰"],
                    ["2026-09-01", "기관C", "미낙찰 투찰", 8.0, "bids/R3-000.html", "2222222222", "낙찰"],
                ],
                "firms": {
                    "1111111111": [
                        "알파AI",
                        "서울·중소",
                        [
                            [0, 1, 90.0, 4.5],
                            [1, 1, 88.5, 10.6],
                            [2, 2, 92.0, 7.3],
                        ],
                        [],
                    ],
                    "2222222222": [
                        "베타AI",
                        "경기·중소",
                        [[2, 1, 89.0, 7.1]],
                        [],
                    ],
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    payload = _bidders_payload(root)
    by_bz = {f["bizno"]: f for f in payload["firms"]}
    alpha = by_bz["1111111111"]
    assert alpha["latest_bid_date"] == "2026-09-01"
    assert alpha["latest_win"] == {
        "id": "R2-000",
        "title": "최신 낙찰 공고",
        "org": "기관B",
        "date": "2026-06-20",
        "budget_eok": 12.0,
        "amount_eok": 10.6,
    }
    beta = by_bz["2222222222"]
    assert beta["latest_win"]["id"] == "R3-000"
    assert beta["latest_bid_date"] == "2026-09-01"

