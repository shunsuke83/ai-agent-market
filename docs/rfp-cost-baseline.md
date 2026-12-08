# RFP 분석 비용 기준선

기준일: 2026-12-08 (UTC). 골드 세트 heuristic 토큰·단가 가정.

- 입력 단가 가정: $0.1/1M tokens
- 출력 단가 가정: $0.4/1M tokens (가정 출력 2000 tok/건)
- 모델·프롬프트·pack 예산을 바꾸면 이 표를 다시 만들고 diff를 남긴다.

| bid | model | sent_chars | tokens_est | usd/shot | status |
|-----|-------|----------:|-----------:|---------:|--------|
| R26BK01864570-000 | heuristic | 38878 | 38879 | 0.004688 | ok |
| R26BK01849452-000 | heuristic | 95627 | 95628 | 0.010363 | ok |

합계: bids=2 · tokens≈134507 · $0.015051/shot · 월간(골드 매일 재분석 가정) ≈ $0.4515

재생성:

```bash
PYTHONPATH=collector python -m g2b.collect rfp-cost-check --write
```
