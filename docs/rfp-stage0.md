# RFP 분석·수주 전략 — Stage 0 결과

기준일: 2026-12-07. 예시: KOMERI `R26BK01864570-000`, DSU-AX `R26BK01849452-000`.
관문 기준: 내부 `/api` JSON + 표 복원 정답 검사 + 스키마 빈칸.

## 체크리스트 (관문)

| 항목 | 상태 | 메모 |
|------|------|------|
| 내부 `/api` 복구 | 반영 | `web/`에서 `dist-internal`→`dist` 배포. soft-fail + 끝 `/api/meta` JSON smoke |
| 저녁 정기 collect (고친 yml 첫 실행) | 대기 | 12-07 15:00 기준 최신 Actions collect는 12-06. 배포본 `synced_at`도 12-06. **오늘 19시 이후 확인** |
| 표 복원 정답 검사 | 통과 | syhwp가 예시 2건 모두 req·배점 합 일치. [`rfp-extractor-bakeoff.md`](rfp-extractor-bakeoff.md) |
| 분석 스키마 v1 | 통과(초안) | extra_rows·평가 대분류/정량·요구 name·메타·source_files 보강 |
| 토큰·모델 | 문서 고정 | heuristic 고정(`method` 반환). A층 Gemini. B층 미정 |
| 내부 Access | 제외 | Stage 0 범위 밖 |
| 실적 원장 담당/형식 | 미결 | 사람 |
| 예시 페이지 공개 범위 | 미결 | 사람 |

## 관문 확인 (배포)

- 2026-12-07 수동 재배포 후 `/api/meta` → `application/json` (Functions 포함).
- D1 `synced_at`: `2026-12-06T10:27:59Z` — 고친 워크플로의 저녁 정기 실행은 아직 없음.
- `collect.yml`: 내부 deploy `continue-on-error: true` + job 끝 `Smoke internal /api JSON` (데이터 커밋은 배포 실패와 분리).

## `/api` 배포

```bash
# working-directory: web
rm -rf dist && cp -a dist-internal dist
npx wrangler pages deploy dist --project-name=ai-agent-market-internal --commit-dirty=true
```

## 추출기 정답 검사

- 표 판정: 헤더+구분선+데이터행 또는 HTML `<tr>`≥3. 구분선 단독(`----------`)은 제외.
- kordoc 핀: `kordoc@4.25.52` (HTML 표 기본).
- Gold: 요구사항 ID 개수·접두어, 평가 항목 수·배점 합.

| 예시 | syhwp | kordoc |
|------|-------|--------|
| KOMERI req 17 / 합 100 | PASS | PASS |
| DSU-AX req 88 / 합 90 | PASS | req만 OK(배점 HTML 미파싱) |

**Stage-1 ready (kordoc\|syhwp 중 하나가 양 예시 통과): YES** (syhwp).

1단계: HWP는 syhwp 정답 경로, PDF·병합 셀은 kordoc — 병행.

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

## Stage 1 착수 시 고정값

- kordoc 표: HTML(병합 셀). HWP 정답 보조: syhwp.
- collect: Node setup을 summarize-rfp **앞**으로 이동 후 kordoc 핀 설치.
- D1 본문: 바인딩 파라미터(`sync_d1.py`와 동일).

## 재실행

```bash
PYTHONPATH=collector python collector/scripts/rfp_extractor_bakeoff.py --limit-go 5
```
