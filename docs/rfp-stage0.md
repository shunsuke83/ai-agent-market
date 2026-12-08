# RFP 분석·수주 전략 — Stage 0 결과

기준일: 2026-12-07. 예시: KOMERI `R26BK01864570-000`, DSU-AX `R26BK01849452-000`.
관문 기준: 내부 `/api` JSON + 표 복원 정답 검사 + 스키마 빈칸.

## 체크리스트 (관문)

| 항목 | 상태 | 메모 |
|------|------|------|
| 내부 `/api` 복구 | 반영 | `web/`에서 `dist-internal`→`dist` 배포. soft-fail + 끝 `/api/meta` JSON smoke |
| 저녁 정기 collect (고친 yml 첫 실행) | 통과 | 2026-12-07 schedule `0a95076f` 성공. 이후 수동 재분석 `47953815256` → `synced_at=2026-12-08T00:44:10Z`. 상세 [rfp-stages.md](rfp-stages.md) |
| 표 복원 정답 검사 | 통과 | syhwp가 예시 2건 모두 req·배점 합 일치. [`rfp-extractor-bakeoff.md`](rfp-extractor-bakeoff.md) |
| 분석 스키마 v1 | 통과(초안) | extra_rows·평가 대분류/정량·요구 name·메타·source_files 보강 |
| 토큰·모델 | 문서 고정 | heuristic 고정(`method` 반환). A층 Gemini. B층 미정 |
| 내부 Access | 보류(권한) | 재시도 403. Token에 Access Edit 후 `setup-access`. [rfp-stages.md](rfp-stages.md) |
| 실적 원장 담당/형식 | 형식+운영 런북 | 스키마·로더·`rfp-ledger-check`. 실데이터는 local.json→secret. 절차 [rfp-stages.md](rfp-stages.md) |
| 예시 페이지 공개 범위 | 기본 확정 | 공개=RFP 구조화 · 전략/실적/확정=내부. [rfp-stages.md](rfp-stages.md) |

## 관문 확인 (배포)

- 수동 재분석 collect `47953815256` 후 `/api/meta` → JSON, `synced_at=2026-12-08T00:44:10Z`.
- 예시 상세 `/api/notices/<id>`: KOMERI 17/12/100·`komeri_sim_ok`·`status=ok`. DSU-AX 88/9/90·`status=ok`.
- **Stage 1→2 관문: 통과** (구조·배점·status). 상세 [rfp-stages.md](rfp-stages.md).
- `collect.yml`: 내부 deploy soft-fail + job 끝 `Smoke internal /api JSON`.

## `/api` 배포

```bash
# working-directory: web
rm -rf dist && cp -a dist-internal dist
npx wrangler pages deploy dist --project-name=ai-agent-market-internal --commit-dirty=true
```

## 추출기 정답 검사

- 표 판정: 헤더+구분선+데이터행 또는 HTML `<tr>`≥3. 구분선 단독(`----------`)은 제외. **표 없으면 관문 실패**.
- Gold(HWP): 요구 ID·접두어·평가 항목 수·배점 벡터·합 + 표 구조. 합/중복 grade 보정 없음. 「100점」문구 폴백 없음.
- `syhwp==0.0.8` 핀. `kordoc@4.25.52` 핀.
- PDF 전용 예시(한전KDN·K-Health): `PDF_STRUCTURE_GOLD` (표·분량·kordoc).

| 예시 | syhwp | kordoc | rfp.py |
|------|-------|--------|--------|
| KOMERI req 17 / 합 100 | PASS(표) | 표 OK·배점 중복 시 hits FAIL 가능 | FAIL(무표) |
| DSU-AX req 88 / 합 90 | PASS(표) | 배점 HTML 약함 | FAIL |

**Stage-1 ready: YES** — HWP=`syhwp==0.0.8`, PDF=`kordoc@4.25.52`.

## 토큰 (method=heuristic)

| bid | extractor | chars | tokens_est |
|-----|-----------|------:|-----------:|
| KOMERI | syhwp | 27,420 | 15,649 |
| KOMERI | kordoc | 35,694 | 18,210 |
| DSU-AX | syhwp | 84,490 | 50,003 |
| DSU-AX | kordoc | 110,377 | 57,809 |

밴드 약 1.5만~6만 토큰/건. 월 비용 가정 약 **$14–36**(6만~9만·A/B 층 가정). cl100k는 참고용(`method="cl100k"`).

## 스키마

[`collector/g2b/rfp_analysis_schema.md`](../collector/g2b/rfp_analysis_schema.md) — `extra_rows`, `consortium`, 평가 `category`/`kind`/`scoring_rule`, 요구 `name`, `requirement_summary_count`, `award_method`/`close_at`/`disqualify_rules`, `source_files`.

## Stage 1–4 고정값

- HWP: `syhwp==0.0.8`. PDF/병합 셀: `kordoc@4.25.52`.
- collect: Node setup을 summarize-rfp **앞** + analyze-rfp. 내부 deploy soft-fail 시 smoke가 **이번 run 실패면 exit 1** (이전 배포 JSON으로 통과 불가).
- D1 본문: 바인딩 파라미터(`sync_d1.py`와 동일).
- Stage 2–4: enrich / `company_strategy` / `track_record` — 요약 [`rfp-stages.md`](rfp-stages.md).
- 실적 원장: [`track_record_ledger.example.json`](../collector/config/track_record_ledger.example.json) → `*.local.json`(gitignore).

## 재실행

```bash
PYTHONPATH=collector python collector/scripts/rfp_extractor_bakeoff.py --limit-go 5
PYTHONPATH=collector python -m g2b.collect analyze-rfp --bid R26BK01864570-000 --bid R26BK01849452-000 --no-llm
```
