# RFP 분석·수주 전략 — Stage 0–4

기준일: 2026-12-07.

| Stage | 내용 | 상태 |
|-------|------|------|
| 0 | 추출기 bakeoff, 스키마, 내부 `/api`, soft deploy smoke | 완료 |
| 1 | syhwp/kordoc 추출, Gemini 구조화, 검산, D1, RFP 탭 | 완료 |
| 2 | 배점 시뮬·쪽 배분·시장 맥락 | 완료 |
| 3 | B층 `company_strategy` (프로필→모델 금지) | 완료 |
| 4 | 실적 원장 JSON + 요건 대조 | 완료(원장 파일은 로컬/secret) |

## 실적 원장 (Stage 4)

1. 예시: [`collector/config/track_record_ledger.example.json`](../collector/config/track_record_ledger.example.json)
2. 복사: `collector/config/track_record_ledger.local.json` (gitignore) 또는 env `TRACK_RECORD_LEDGER`
3. 분석 시 원장 최대 실적 → 없으면 profile + contracts 폴백

## 로컬 스모크

```bash
PYTHONPATH=collector python -m g2b.collect analyze-rfp --bid R26BK01864570-000 --bid R26BK01849452-000 --no-llm
PYTHONPATH=collector python -m pytest collector/tests/test_rfp_stage1.py collector/tests/test_rfp_stage2.py collector/tests/test_rfp_strategy.py collector/tests/test_rfp_track_record.py -q
```

## 남은 사람 결정

- 예시 전략 페이지 공개 범위
- 원장 담당자·갱신 주기 (파일은 준비됨)
