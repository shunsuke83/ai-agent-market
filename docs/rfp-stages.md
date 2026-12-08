# RFP 분석·수주 전략 — 단계 현황

기준일: 2026-12-08. 검토 문서(손대희) 번호를 따른다. 저장소 Stage 번호와 어긋남에 주의.

| 플랜 | 저장소 표기 | 판정 | 메모 |
|------|-------------|------|------|
| 0 기반 | Stage 0 | 코드 완료 | 원격 D1 `0003` 적용. 저녁 collect `0a95076f` 성공 |
| 1 구조화 추출 | Stage 1 | 동작·보완 | nightly 후 DSU 누락·cite 보정 반영(재분석 대기) |
| 2 계산·시장 | Stage 2 | 보완 | KOMERI 정량 이름 보정으로 86/84/83 재현 |
| 3 회사 자료 | Stage 4 track_record | 보완 | eligibility·기간·분야. CI `TRACK_RECORD_LEDGER` |
| 4 전략 초안 | Stage 3 `draft` | 초안 | 여섯 블록 코드 생성(프로필→모델 금지) |
| 5 운영 | 없음 | 시작 전 | |

## 저녁 collect 확인 (2026-12-07 schedule)

Run: https://github.com/shunsuke83/ai-agent-market/actions/runs/47810631919 (`headSha` `0a95076f`)

| 항목 | 결과 |
|------|------|
| Analyze RFP | success · analyzed 8 |
| Sync D1 | success |
| Deploy internal Pages | success |
| Smoke `/api/meta` | success · `synced_at=2026-12-07T11:52:18Z` |

### 예시 2건 실측 (배포 API)

| bid | model | req | eval | 배점합 | status(당시) | 비고 |
|-----|-------|----:|-----:|-------:|--------------|------|
| KOMERI `R26BK01864570-000` | gemini-3.6-flash | 17 | 12 | 100 | incomplete | req/배점 OK. `komeri_sim_ok=false`(정량 30 표기) → 코드 보정 |
| DSU-AX `R26BK01849452-000` | gemini-3.6-flash | 5 | 10 | 100 | incomplete | 모델 과소추출·가격행 포함 → merge 보정으로 88/9/90·`ok` 재현 |

1→2 관문: 구조(요구·평가 수)는 KOMERI 통과, DSU는 nightly 원본 실패 → **보정 코드 반영 후 다음 collect/재분석에서 재확인**.

### 장문 (한전KDN `R26BK01839998-000`)

- `truncated=true` · `body_chars=324912` → `sent_chars=180000` (절단 표시 OK)
- 모델 출력은 여전히 빈약(req 5). pack은 평가표 중복 없이 유지하도록 보정

## 실적 원장

1. 예시: [`collector/config/track_record_ledger.example.json`](../collector/config/track_record_ledger.example.json)
2. 로컬: `track_record_ledger.local.json` (gitignore)
3. CI: GitHub secret `TRACK_RECORD_LEDGER` (JSON 텍스트)

## 재분석·운영화 (2026-12-08)

- 로컬 `--no-llm` 재분석: KOMERI/DSU 모두 `status=ok` (17/88).
- CI 수동 collect 재실행: `rfp_bids=R26BK01864570-000,R26BK01849452-000` → Actions에서 Gemini+merge 후 D1 반영.
- UI 계약 테스트: `collector/tests/test_rfp_ui_contract.py` (추출 완료/미완, draft 6블록, 골드 스모크).

## 로컬 스모크

```bash
PYTHONPATH=collector python -m g2b.collect analyze-rfp --bid R26BK01864570-000 --bid R26BK01849452-000 --no-llm
PYTHONPATH=collector python -m pytest collector/tests/test_rfp_stage1.py collector/tests/test_rfp_stage2.py collector/tests/test_rfp_strategy.py collector/tests/test_rfp_track_record.py collector/tests/test_rfp_ui_contract.py -q
```
