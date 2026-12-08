# RFP 분석·수주 전략 — 단계 현황

기준일: 2026-12-08. 검토 문서(손대희) 번호를 따른다. 저장소 Stage 번호와 어긋남에 주의.

| 플랜 | 저장소 표기 | 판정 | 메모 |
|------|-------------|------|------|
| 0 기반 | Stage 0 | 코드 완료 | 원격 D1 `0003` 적용. 저녁 collect `0a95076f` 성공 |
| 1 구조화 추출 | Stage 1 | 관문 통과 | 수동 재분석 후 KOMERI/DSU 배포 `status=ok` |
| 2 계산·시장 | Stage 2 | 보완 | KOMERI `komeri_sim_ok=true`(정량 이름 보정). DSU 배점 90 |
| 3 회사 자료 | Stage 4 track_record | 보완 | eligibility·기간·분야. CI `TRACK_RECORD_LEDGER` 미설정 |
| 4 전략 초안 | Stage 3 `draft` | 초안 | 여섯 블록+`source` 코드 생성(프로필→모델 금지) |
| 5 운영 | 없음 | 시작 전 | |

## 저녁 collect 확인 (2026-12-07 schedule)

Run: https://github.com/shunsuke83/ai-agent-market/actions/runs/47810631919 (`headSha` `0a95076f`)

| 항목 | 결과 |
|------|------|
| Analyze RFP | success · analyzed 8 |
| Sync D1 | success |
| Deploy internal Pages | success |
| Smoke `/api/meta` | success · `synced_at=2026-12-07T11:52:18Z` |

### 예시 2건 실측 (당시 배포 API)

| bid | model | req | eval | 배점합 | status(당시) | 비고 |
|-----|-------|----:|-----:|-------:|--------------|------|
| KOMERI `R26BK01864570-000` | gemini-3.6-flash | 17 | 12 | 100 | incomplete | req/배점 OK. `komeri_sim_ok=false`(정량 30 표기) → 코드 보정 |
| DSU-AX `R26BK01849452-000` | gemini-3.6-flash | 5 | 10 | 100 | incomplete | 모델 과소추출·가격행 포함 → merge 보정으로 88/9/90·`ok` 재현 |

당시 1→2 관문: 구조(요구·평가 수)는 KOMERI 통과, DSU는 nightly 원본 실패 → 보정 코드 반영 후 재분석으로 재확인.

### 장문 (한전KDN `R26BK01839998-000`)

- `truncated=true` · `body_chars=324912` → `sent_chars=180000` (절단 표시 OK)
- 모델 출력은 여전히 빈약(req 5). pack은 평가표 중복 없이 유지하도록 보정

## 재분석·관문 닫힘 (2026-12-08)

Run: https://github.com/shunsuke83/ai-agent-market/actions/runs/47953815256 (`headSha` `8cc7d69b`, 입력 `rfp_bids=R26BK01864570-000,R26BK01849452-000`)

| 항목 | 결과 |
|------|------|
| Analyze RFP | success · analyzed 2 · 둘 다 `status=ok` |
| Sync D1 | success · `synced_at=2026-12-08T00:44:10Z` · rfp upserted 7 |
| Deploy internal Pages | success |
| Smoke `/api/meta` | success |

### 배포 API 재검증 (`/api/notices/<id>`)

| bid | model | req | eval | 배점합 | status | 비고 |
|-----|-------|----:|-----:|-------:|--------|------|
| KOMERI `R26BK01864570-000` | gemini-3.6-flash | 17 | 12 | 100 | **ok** | `komeri_sim_ok=true`, draft 6블록+`source` |
| DSU-AX `R26BK01849452-000` | gemini-3.6-flash | 88 | 9 | 90 | **ok** | merge overlay·가격행 제거 반영, draft 6블록+`source` |

**1→2 관문: 통과** — 구조(요구·평가·배점)와 `status=ok`가 예시 2건 모두 배포 API에서 확인됨.

로컬 `--no-llm`·UI 계약: `collector/tests/test_rfp_ui_contract.py` (추출 완료/미완, draft 6블록, 골드 스모크). CI secret `TRACK_RECORD_LEDGER`는 여전히 비어 있음(사람 설정).

## 실적 원장

1. 예시: [`collector/config/track_record_ledger.example.json`](../collector/config/track_record_ledger.example.json)
2. 로컬: `track_record_ledger.local.json` (gitignore)
3. CI: GitHub secret `TRACK_RECORD_LEDGER` (JSON 텍스트)

## 로컬 스모크

```bash
PYTHONPATH=collector python -m g2b.collect analyze-rfp --bid R26BK01864570-000 --bid R26BK01849452-000 --no-llm
PYTHONPATH=collector python -m pytest collector/tests/test_rfp_stage1.py collector/tests/test_rfp_stage2.py collector/tests/test_rfp_strategy.py collector/tests/test_rfp_track_record.py collector/tests/test_rfp_ui_contract.py -q
```
