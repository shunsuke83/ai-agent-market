# RFP 분석·수주 전략 — 단계 현황

기준일: 2026-12-07. 검토 문서(손대희) 번호를 따른다. 저장소 Stage 번호와 어긋남에 주의.

| 플랜 | 저장소 표기 | 판정 | 메모 |
|------|-------------|------|------|
| 0 기반 | Stage 0 | 코드 완료 | 원격 D1 `0003` 적용됨. 저녁 collect 검증 대기 |
| 1 구조화 추출 | Stage 1 | 동작·보완 | 본문 묶기·비-gold 배점 검산·해시 스킵 반영 |
| 2 계산·시장 | Stage 2 | 보완 | 등급표 있을 때만 시뮬. 쪽수 `이내/이하`+단위 |
| 3 회사 자료 | Stage 4 track_record | 보완 | eligibility·기간·분야·원장 건별. CI `TRACK_RECORD_LEDGER` |
| 4 전략 초안 | Stage 3 `draft` | 초안 | 여섯 블록 코드 생성(프로필→모델 금지) |
| 5 운영 | 없음 | 시작 전 | |

## 저녁 collect 확인 체크리스트

1. Actions collect 성공 여부 (analyze soft-fail이어도 sync/deploy 확인)
2. 내부 `/api/meta` → JSON, `synced_at`이 오늘
3. 예시 상세 API에 `rfp_analysis` 존재, `model_id` ≠ `heuristic`(키 있을 때)
4. KOMERI/DSU-AX 요구 17·88 · 평가 12·9 (1→2 관문)
5. 한전KDN 등 장문 — `truncated` 표시와 평가표 누락 여부

## 실적 원장

1. 예시: [`collector/config/track_record_ledger.example.json`](../collector/config/track_record_ledger.example.json)
2. 로컬: `track_record_ledger.local.json` (gitignore)
3. CI: GitHub secret `TRACK_RECORD_LEDGER` (JSON 텍스트)

## 로컬 스모크

```bash
PYTHONPATH=collector python -m g2b.collect analyze-rfp --bid R26BK01864570-000 --bid R26BK01849452-000 --no-llm
PYTHONPATH=collector python -m pytest collector/tests/test_rfp_stage1.py collector/tests/test_rfp_stage2.py collector/tests/test_rfp_strategy.py collector/tests/test_rfp_track_record.py -q
```
