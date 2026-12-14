# RFP 분석·수주 전략 — 단계 현황

기준일: 2026-12-08. 검토 문서(손대희) 번호를 따른다. 저장소 Stage 번호와 어긋남에 주의.

| 플랜 | 저장소 표기 | 판정 | 메모 |
|------|-------------|------|------|
| 0 기반 | Stage 0 | 코드 완료 | 원격 D1 `0003` 적용. 저녁 collect `0a95076f` 성공 |
| 1 구조화 추출 | Stage 1 | 관문 통과 | 수동 재분석 후 KOMERI/DSU 배포 `status=ok` |
| 2 계산·시장 | Stage 2 | 보완 | KOMERI `komeri_sim_ok=true`(정량 이름 보정). DSU 배점 90 |
| 3 회사 자료 | Stage 4 track_record | 보완 | eligibility·기간·분야. CI `rfp-ledger-check` 경고 |
| 4 전략 초안 | Stage 3 `draft` | 초안 | 여섯 블록+`needs_confirm`+`source`(프로필→모델 금지) |
| 5 운영 | D1 decisions·strategy_reviews | 종료(코드) | 공개범위·원장 점검·재분석/비용. 잔여는 사람 |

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

로컬 `--no-llm`·UI 계약: `collector/tests/test_rfp_ui_contract.py` (추출 완료/미완, draft 6블록, 골드 스모크). 원장 secret은 사람이 등록(값 채팅 금지); CI는 `rfp-ledger-check`로 부재·스키마만 경고.

## Stage 5 운영 체크리스트 (2026-12-08)

| 항목 | 상태 | 메모 |
|------|------|------|
| 전략 검토·확정 UI | 반영 | `StrategyOpsPanel` — 확인 필요 잔여 시 확정 409 |
| JSON·인쇄(PDF) 내보내기 | 반영 | 내부 상세. PDF는 브라우저 인쇄 |
| D1 `strategy_reviews` | 반영 | migration `0004` + `/api/strategy-reviews/<id>` |
| D1 `decisions` 연결 | 반영 | `/api/decisions` GET/POST · 내부 사후검증 폼 |
| 실격·무효 체크리스트+인용 | 반영 | `disqualify_rules` 표시(인용 없으면 경고) |
| 정정 공고·발주처 답변 재분석 | 반영 | 아래 운영 절차 · workflow `rfp_bids`/`rfp_refresh`/`rfp_force` |
| 비용 점검 | 반영 | [`rfp-cost-baseline.md`](rfp-cost-baseline.md) · `rfp-cost-check` |
| `TRACK_RECORD_LEDGER` secret | 점검 반영 | `rfp-ledger-check` + collect 경고. **값 등록은 사람**(채팅 금지) |
| 예시 페이지 공개 범위 | 기본 확정 | 공개=RFP 구조화만 · 전략/실적/확정=내부 (`rfpPublicScope`) |

## 공개 범위 기본 정책

| 구분 | 공개 사이트 | 내부 사이트 |
|------|-------------|-------------|
| 요구·평가·실격·사업카드 | 표시 가능 | 표시 |
| `company_strategy` / 실적 / 확정·내보내기 | 숨김(`stripCompanyFields`) | 표시 |
| D1 `/api/*` · decisions | 없음 | 전용 |

Access 로그인(`setup-access.yml`)은 Stage 0에서 제외했다가 재시도함(2026-12-08): wrangler OAuth에 Access Write 없음 → **HTTP 403**. API Token에 `Access: Apps and Policies Edit`를 넣은 뒤 `python web/_setup_access.py` 또는 workflow `setup-access` 재실행.

## 플랜 0–5 코드 트랙 종료

코드·문서·골드 관문·Stage 5 운영 UI/API는 `main`에 있다. 내부 Pages는 `0344e5a2`+공개범위 반영분 재배포 완료.

**사람만 남은 일**

1. 원장 실데이터: `track_record_ledger.local.json` 작성 → `rfp-ledger-check` → `gh secret set TRACK_RECORD_LEDGER` (현재 repo secret 목록에 없음) → collect 재분석  
2. 내부 Access: CF 토큰에 Access Edit 권한 추가 후 `setup-access`  
3. (선택) Access 통과 후 내부 URL이 비로그인에 막히는지 수동 확인

## 정정·답변 재분석 절차

| 상황 | 로컬 | Actions `workflow_dispatch` |
|------|------|------------------------------|
| 첨부·정정공고·답변서 반영 | `analyze-rfp --bid <id> --refresh` | `rfp_bids=<id>` + `rfp_refresh=true` |
| 추출 동일, 코드/머지만 재적용 | `analyze-rfp --bid <id>` 또는 풀 모드 `--force` | `rfp_bids=<id>` 또는 `rfp_force=true` |
| 해시 스킵으로 슬롯만 채우기 | (기본) `--limit N` | 입력 비움(저녁 schedule과 동일) |

`--bid`가 있으면 해시 스킵을 쓰지 않는다. `--refresh`는 첨부 재추출 후 분석한다.

## 비용 기준선

```bash
PYTHONPATH=collector python -m g2b.collect rfp-cost-check --write
PYTHONPATH=collector python -m g2b.collect rfp-cost-check --check
```

모델·프롬프트·pack 예산을 바꾸면 `--write`로 기준선을 갱신하고 diff를 남긴다. collect 워크플로는 분석 후 `rfp-cost-check`를 soft-fail로 출력한다.

## 실적 원장 (실데이터 운영)

원칙: **실데이터는 git에 올리지 않는다.** 예시만 커밋한다. 로더는 env `TRACK_RECORD_LEDGER` → 로컬 파일 순. 원장이 있으면 프로필 최대금액 폴백을 쓰지 않는다.

| 경로 | 용도 |
|------|------|
| [`track_record_ledger.example.json`](../collector/config/track_record_ledger.example.json) | 스키마 예시(git) |
| `collector/config/track_record_ledger.local.json` | 실데이터(gitignore) |
| GitHub secret `TRACK_RECORD_LEDGER` | CI 주입(JSON 텍스트, 채팅·이슈 금지) |

### 한 번 세팅

```bash
copy collector\config\track_record_ledger.example.json collector\config\track_record_ledger.local.json
```

| 필드 | 필수 | 판정에 쓰이는 방식 |
|------|------|-------------------|
| `owner` | 예 | 담당 표기·검증 |
| `updated_at` | 권장 | 갱신일 |
| `id` | 예 | 건별 식별(중복 금지) |
| `title` / `customer` | 예 | 화면·기존고객 매칭 |
| `amount_eok` | 예 | 금액(억). `share_pct` 있으면 지분 반영 |
| `end_date` | 강력 권장 | RFP `최근 N년` 창 |
| `tags` | 강력 권장 | 분야 매칭(AX/LLM 등) |
| `signed_date` / `role` / `channel` / `evidence` | 권장 | 감사·근거 |

```bash
PYTHONPATH=collector python -m g2b.collect rfp-ledger-check
# source=file:…, ok=true 확인 (항목 본문은 출력되지 않음)

PYTHONPATH=collector python -m g2b.collect analyze-rfp --bid R26BK01864570-000 --bid R26BK01849452-000 --no-llm
# 내부 상세 실적 대조가 원장 모드인지 확인 (원장 JSON을 로그에 붙이지 말 것)
```

Secret 등록(값 출력·채팅 금지):

```bash
# Git Bash
gh secret set TRACK_RECORD_LEDGER < collector/config/track_record_ledger.local.json

# PowerShell
Get-Content -Raw collector/config/track_record_ledger.local.json | gh secret set TRACK_RECORD_LEDGER
```

올린 뒤 Actions의 `Track-record ledger check`는 `source=env`·`ok`만 보여야 한다. 그다음 저녁 collect 또는 `rfp_bids` 수동 재분석으로 배포 실적 대조를 맞춘다.

### 일상 갱신

- **누가:** `owner` 제안담당(한 명). 변경 시 `updated_at`·`notes`만 짧게.
- **언제:** 신규 계약·공동수급 지분 확정·최소 분기 1회.
- **어떻게:** 로컬 JSON 수정 → `rfp-ledger-check` → `gh secret set`으로 **통째 교체**(부분 PATCH 없음).
- **백업:** 로컬 파일이 진실 공급원. 비밀번호 관리기/공유 드라이브에 백업(git 아님).

### 넣지 말 것

- 주민·계좌·계약 PDF 전문
- `COMPANY_PROFILE`과 원장 혼재
- 예시 `ex-001`을 실데이터인 척 secret에 넣기

## RFP 분석 on/off (2026-12-08)

저녁 `analyze-rfp`가 **돌릴지 말지**의 기준. `--limit`은 그 후보 중 당일 건수일 뿐.

| 적합도 | RFP 분석 |
|--------|----------|
| **GO** (참여) | 함 (열린 공고·첨부 있으면 전원 후보) |
| **REVIEW** (검토) | **score ≥ 80** 이면 함 |
| **NO-GO** | 안 함 (`rfp_bids` / `--bid`만 예외) |

채움 순서: GOLD → GO(점수↓) → REVIEW≥80(점수↓). 상수 `ANALYZE_REVIEW_MIN_SCORE` in `rfp_analyze.py`.

분석이 **끝난** 공고 상세는 DSU-AX처럼 요구·평가·체크 배지·`company_strategy.draft`가 보인다. 미분석 건은 요약·적합도만.

## False GO 차단 · RFP 직접 판정 (2026-12-08)

RFP/공고에 **문자로 있는 치명 신호**는 코드가 잡아 GO를 막는다. 회사 보유·견적·가정 원가는 미확인으로 남긴다.

| 신호 | 직접 판정? | 시스템 | 사람/프로필 |
|------|------------|--------|-------------|
| 정보통신공사업 0036 요구 | 요구=예 / 보유=아니오 | 본문·요약 신호 → 게이트 UNKNOWN(명시 확인만 PASS) + risk review | 나라장터 등록 여부 |
| 지정·협약 대금 비중 | 예(추출·본문 금액) | 합/예산 ≥40% REVIEW, ≥60% stop→NO-GO | 실제 견적·마진 |
| 적격선(pass_score) | 부분 | 시뮬 최고 < 적격 → stop; **시뮬 없음만으로는 GO 유지** | 채점 가정 |
| 대금·선금 공백 | 부분 | **본문을 읽은 뒤** 지급 문구 부재+예산≥3억 → REVIEW | 선금 협상 |
| 원가·M/M·CONDITIONAL GO | 예 | `default_v1` 가정 + MM 예산 scale; 0036 미확인×적격선은 **확인된 사실**일 때만 주관 NO-GO | 가정·승인 |

요구사항 검산: `name`/`text`가 id와 같으면 `requirement_content_ok=false`(요구사항 ✓ 금지). 부분 추출 시 요구사항 재호출 1회. 접두어는 영문 2–4자+숫자. KOMERI 배점 강제 보정 없음.

분석 지속성: analyze 스킵·fit 캡이 로컬 또는 **D1** fingerprint를 본다. 확정 API는 D1 초안의 `needs_confirm`을 검사하고 `analysis_updated_at`을 저장하며, 분석이 바뀌면 draft로 되돌린다(`0005_strategy_reviews_analysis_at.sql`).

구현: `collector/g2b/rfp_risk_gates.py` → `rfp_strategy` / `sync_d1` / `spa_export` fit 캡. UI는 추출 미완·`verdict_capped` 시 초록 GO 배지 금지.

회귀: `collector/tests/test_rfp_risk_gates.py`. 장학콜봇 `R26BK01878193-000` 재분석 시 strategy verdict ≠ GO.

## 클로드급 검토 초안 (사람 선행 입력 없음)

RFP + `default_v1` 임시 가정으로 원가 3시나리오·주관/공급사 이중 판정을 만든다. 견적·자격 secret 불필요. 출력: `company_strategy.review_report` / `participation`. 공급사는 `CONDITIONAL-GO` + 조건 전부 `unmet` 초안.

**조건·확인 목록은 콜봇 등 샘플 고정 체크리스트를 붙이지 않는다.** 자격·0036·지정대금·적격선·선금·실적·기간 등은 해당 공고의 게이트·리스크·분석 신호가 있을 때만 넣고, `condition_source: "rfp_signals"`로 표시한다. 원가 숫자는 가정, 조건 문구는 공고 근거.

- 코드: [`bid_cost_assumptions.py`](../collector/g2b/bid_cost_assumptions.py), [`bid_cost_engine.py`](../collector/g2b/bid_cost_engine.py), [`rfp_strategy_draft.py`](../collector/g2b/rfp_strategy_draft.py)
- 회귀: `collector/tests/test_bid_cost_engine.py`

## Collect Actions 모드

`collect.yml` `workflow_dispatch` 입력 `mode` (기본 `ui`):

| mode | 내용 | 목표 시간 |
|------|------|-----------|
| `ui` | export-spa + SPA 빌드·Pages 배포만 (수집/RFP/D1 스킵) | ~5분 |
| `data` | 일일 수집(days=3) + RFP limit 4 + D1 증분 | ~15–20분 |
| `full` | 주간(awards/bidders/firms, days=14, RFP 8) | ~20분대 |
| `rfp` | 분석(+force/refresh) + D1 + 배포 | 가변 |

스케줄: 월요일(KST)=`full`, 평일=`data`. D1은 `/batch` + `data/d1_sync_state.json` 지문으로 변경분만 upsert.

## 로컬 스모크

```bash
PYTHONPATH=collector python -m g2b.collect analyze-rfp --bid R26BK01864570-000 --bid R26BK01849452-000 --no-llm
PYTHONPATH=collector python -m g2b.collect rfp-cost-check --write
PYTHONPATH=collector python -m g2b.collect rfp-ledger-check
PYTHONPATH=collector python -m g2b.collect sync-d1 --dry-run --limit 20
PYTHONPATH=collector python -m pytest collector/tests/test_rfp_stage1.py collector/tests/test_rfp_stage2.py collector/tests/test_rfp_strategy.py collector/tests/test_rfp_track_record.py collector/tests/test_rfp_ui_contract.py collector/tests/test_rfp_cost.py collector/tests/test_rfp_ledger_check.py collector/tests/test_rfp_risk_gates.py collector/tests/test_bid_cost_engine.py collector/tests/test_sync_d1.py -q
```
