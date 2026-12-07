# RFP 분석·수주 전략 — Stage 0 결과

기준일: 2026-12-07. 예시: KOMERI `R26BK01864570-000`, DSU-AX `R26BK01849452-000`.

## 체크리스트

| 항목 | 상태 | 메모 |
|------|------|------|
| 내부 `/api` JSON | 완료 | `collect.yml`이 `web/`에서 deploy → Functions 포함. `/api/meta` → `application/json` 확인 |
| 내부 Access `@genon.ai` | 보류 | `web/_setup_access.py` upsert 보강. Actions·로컬 모두 CF 토큰이 Access 쓰기 권한 없음(403 `auth.forbidden`). 토큰에 **Access: Apps and Policies Edit** 추가 후 `setup-access` 재실행 또는 Zero Trust 콘솔에서 앱 생성 |
| 추출기 비교 | 완료 | [`rfp-extractor-bakeoff.md`](rfp-extractor-bakeoff.md), 스크립트 `collector/scripts/rfp_extractor_bakeoff.py` |
| 토큰 실측 | 완료 | 아래 표 (cl100k 미설치 시 CJK≈1토큰/자 휴리스틱) |
| 스키마 v1 초안 | 완료 | [`collector/g2b/rfp_analysis_schema.md`](../collector/g2b/rfp_analysis_schema.md) |
| 실적 원장 담당/형식 | 미결 | 사람 확정 필요 (코드 범위 밖) |
| 예시 페이지 공개 범위 | 미결 | 수동 확인 |

## `/api` 배포 수정

이전: `wrangler pages deploy web/dist-internal` (repo root) → Functions 미포함 → `/api/*`가 SPA HTML.

이후: `working-directory: web`에서 `dist-internal`을 `dist`로 복사 후 `wrangler pages deploy dist` → `web/functions` + `wrangler.toml` D1 바인딩 적용.

공개 배포는 기존처럼 functions 없는 정적 복사본 유지.

## 추출기 선정안 (Stage 1)

Bakeoff(예시 2 + GO 5, 116행): 표 구조 신호 **kordoc 22 > syhwp 13 > hwp-hwpx-parser 11 > rfp.py 1**.

- KOMERI/DSU HWP에서 syhwp·hwp-hwpx-parser·kordoc 모두 표 신호 hit. `rfp.py`는 miss.
- PDF는 **kordoc만** 표 복원(또는 의미 있는 구조).
- Stage 1: **kordoc 1차**, HWP 빠른 경로로 syhwp/hwp-hwpx-parser 보조, `rfp.py`는 요약 파이프라인 유지.

## 토큰 실측 (제안요청서 본문, 잘림 없음)

| bid | extractor | chars | tokens_est |
|-----|-----------|------:|-----------:|
| KOMERI | rfp.py | 24,796 | 16,989 |
| KOMERI | syhwp | 27,420 | 17,648 |
| KOMERI | hwp-hwpx-parser | 44,816 | 27,700 |
| KOMERI | kordoc | 35,694 | 19,717 |
| DSU-AX | rfp.py | 76,087 | 53,635 |
| DSU-AX | syhwp | 84,490 | 55,737 |
| DSU-AX | hwp-hwpx-parser | 156,434 | 104,738 |
| DSU-AX | kordoc | 110,377 | 62,215 |

플랜의 A층 가정(15만 토큰)은 DSU 표 포함 본문(hwp-hwpx-parser) 기준으로 타당. A층은 당분간 기존 Gemini 유지, B층은 유료/비학습 경로로 분리.

## Access 수동 절차

1. Cloudflare API Token에 Access Apps/Policies Edit 권한 추가(또는 Zero Trust 콘솔).
2. `gh workflow run setup-access.yml` 또는 `cd web && python _setup_access.py`.
3. 시크릿 창에서 `https://ai-agent-market-internal.pages.dev/` → 로그인 게이트 확인.

## 재실행

```bash
PYTHONPATH=collector python collector/scripts/rfp_extractor_bakeoff.py --limit-go 5
```

첨부 캐시: `fixtures/rfp/` (대용량 바이너리 — 커밋하지 말 것).
