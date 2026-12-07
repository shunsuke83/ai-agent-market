# RFP 분석·수주 전략 — Stage 0 결과

기준일: 2026-12-07. 예시: KOMERI `R26BK01864570-000`, DSU-AX `R26BK01849452-000`.
확인 기준: PR #79 계열 + 배포 smoke.

## 체크리스트 (정직)

| 항목 | 상태 | 메모 |
|------|------|------|
| 내부 `/api` 복구 | 완료(코드) | `collect.yml`: `working-directory: web`에서 `cp -a dist-internal dist` 후 deploy. `continue-on-error` 제거. 병합·재배포 후 `/api/meta`·`/api/notices` JSON 확인 |
| 내부 Access `@genon.ai` | 미반영 | API 토큰에 Access Edit 없음(403). **Zero Trust 콘솔에서 수동 잠금** 필요(아래). 잠그기 전에는 누구나 `/api` 호출 가능 |
| 추출기 비교 | 완료(측정) | 표 중복 append 수정 후 재측정. [`rfp-extractor-bakeoff.md`](rfp-extractor-bakeoff.md) |
| 토큰·모델 경로 | 완료(문서) | [`g2b/token_estimate.py`](../collector/g2b/token_estimate.py). A층=기존 Gemini 유지. B층=유료·비학습 **미정** |
| 스키마 v1 초안 | 완료(초안) | [`rfp_analysis_schema.md`](../collector/g2b/rfp_analysis_schema.md) — submission/outline/grade_scale/score_bar 보강 |
| 실적 원장 담당/형식 | 미반영 | 사람 확정 필요 |
| 예시 페이지 공개 범위 | 미반영 | 수동 확인 필요. 기본 정책은 **내부** |

## `/api` 배포 수정

잘못된 PR 초안: `working-directory: web`인데 `web/dist-internal`을 참조 → `cp` 실패 → 내부 배포만 조용히 빠짐.

올바른 경로:

```bash
# working-directory: web
rm -rf dist
cp -a dist-internal dist
npx wrangler pages deploy dist --project-name=ai-agent-market-internal --commit-dirty=true
```

공개 배포는 functions 없는 정적 복사본 유지.

## Access — Zero Trust 콘솔 절차

토큰에 **Access: Apps and Policies Edit**가 생길 때까지 Actions/`_setup_access.py`는 403입니다. 당장 잠그려면:

1. [Cloudflare Zero Trust](https://one.dash.cloudflare.com/) → Access → Applications → Add self-hosted.
2. Application domain: `ai-agent-market-internal.pages.dev`  
   추가: `*.ai-agent-market-internal.pages.dev` (프리뷰).
3. Policy: Allow, Include → Emails ending in `@genon.ai`.
4. 시크릿 창에서 `https://ai-agent-market-internal.pages.dev/` → 로그인 게이트 확인.
5. (선택) 토큰에 Access Edit 추가 후 `gh workflow run setup-access.yml` 또는 `cd web && python _setup_access.py`로 정책 upsert 유지.

## 추출기 선정안 (재측정)

hwp-hwpx-parser가 `extract_text` + `get_tables_as_markdown`을 이어 붙여 **표가 두 번** 들어가던 버그를 고침(본문에 표 신호가 있으면 tables 생략).

예시 2건 재실행: 표 신호 **kordoc ≥ syhwp ≈ hwp-hwpx-parser ≫ rfp.py**. Stage 1 **kordoc 1차**, HWP 보조 **syhwp**.

## 토큰 실측 (제안요청서, 잘림·중복 없음)

`estimate_tokens` (`tiktoken` cl100k 또는 CJK 휴리스틱).

| bid | extractor | chars | tokens_est |
|-----|-----------|------:|-----------:|
| KOMERI | rfp.py | 24,796 | 15,230 |
| KOMERI | syhwp | 27,420 | 15,649 |
| KOMERI | hwp-hwpx-parser | 27,784 | 15,714 |
| KOMERI | kordoc | 35,694 | 18,210 |
| DSU-AX | rfp.py | 76,087 | 48,673 |
| DSU-AX | syhwp | 84,490 | 50,003 |
| DSU-AX | hwp-hwpx-parser | 82,091 | 49,703 |
| DSU-AX | kordoc | 110,377 | 57,809 |

밴드: RFP 1건 **약 1.5만~6만 토큰**(구 15만 가정·중복 측정은 폐기).  
월 비용 가정(문서 정정): **약 $14~28**(구 $15–50·15만 토큰 가정 대비 하향).

모델: **A층 = 기존 Gemini**. **B층 = 유료·비학습 경로 후행(미정)**.

## 재실행

```bash
PYTHONPATH=collector python collector/scripts/rfp_extractor_bakeoff.py --limit-go 0
# local D1 seed (stop pages first)
PYTHONPATH=collector python collector/scripts/sync_d1_local.py --open-only
```

첨부 캐시: `fixtures/rfp/` (gitignore).
