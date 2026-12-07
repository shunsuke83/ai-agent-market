# RFP extractor bakeoff

Generated from `collector/scripts/rfp_extractor_bakeoff.py`.
Fixtures under `fixtures/rfp/`. Examples: R26BK01864570-000, R26BK01849452-000.

## Per-file results

| bid | file | extractor | chars | tokens_est | table? | pipe_rows | html_tr | eval_kw | req_kw | sec | error |
|-----|------|-----------|------:|-----------:|:------:|----------:|--------:|--------:|-------:|----:|-------|
| R26BK01864570-000 | 2._제안요청서.hwp | rfp.py | 24796 | 15230 | N | 0 | 0 | 10 | 123 | 0.015 |  |
| R26BK01864570-000 | 2._제안요청서.hwp | syhwp | 27420 | 15649 | Y | 265 | 0 | 10 | 123 | 0.037 |  |
| R26BK01864570-000 | 2._제안요청서.hwp | hwp-hwpx-parser | 27784 | 15714 | Y | 307 | 0 | 11 | 123 | 0.081 |  |
| R26BK01864570-000 | 2._제안요청서.hwp | kordoc | 35694 | 18210 | Y | 18 | 248 | 10 | 123 | 2.487 |  |
| R26BK01864570-000 | 4._입찰공고문_AI지원플랫폼_.pdf | rfp.py | 13056 | 7312 | N | 0 | 0 | 1 | 5 | 0.763 |  |
| R26BK01864570-000 | 4._입찰공고문_AI지원플랫폼_.pdf | syhwp | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01864570-000 | 4._입찰공고문_AI지원플랫폼_.pdf | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01864570-000 | 4._입찰공고문_AI지원플랫폼_.pdf | kordoc | 11380 | 7262 | Y | 10 | 6 | 2 | 5 | 2.213 |  |
| R26BK01849452-000 | 입찰공고문.hwp | rfp.py | 5393 | 3498 | N | 0 | 0 | 8 | 2 | 0.002 |  |
| R26BK01849452-000 | 입찰공고문.hwp | syhwp | 5393 | 3498 | N | 0 | 0 | 8 | 2 | 0.002 |  |
| R26BK01849452-000 | 입찰공고문.hwp | hwp-hwpx-parser | 5309 | 3498 | N | 0 | 0 | 8 | 2 | 0.012 |  |
| R26BK01849452-000 | 입찰공고문.hwp | kordoc | 5448 | 3512 | N | 0 | 0 | 8 | 2 | 1.685 |  |
| R26BK01849452-000 | 입찰공고문.pdf | rfp.py | 5744 | 3498 | N | 0 | 0 | 7 | 2 | 0.081 |  |
| R26BK01849452-000 | 입찰공고문.pdf | syhwp | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01849452-000 | 입찰공고문.pdf | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01849452-000 | 입찰공고문.pdf | kordoc | 5639 | 3526 | N | 0 | 0 | 8 | 2 | 1.938 |  |
| R26BK01849452-000 | DSU-AX_플랫폼_구축_제안요청서.hwp | rfp.py | 76087 | 48673 | N | 0 | 0 | 7 | 588 | 0.018 |  |
| R26BK01849452-000 | DSU-AX_플랫폼_구축_제안요청서.hwp | syhwp | 84490 | 50003 | Y | 1026 | 0 | 7 | 588 | 0.033 |  |
| R26BK01849452-000 | DSU-AX_플랫폼_구축_제안요청서.hwp | hwp-hwpx-parser | 82091 | 49703 | Y | 1026 | 0 | 7 | 588 | 0.159 |  |
| R26BK01849452-000 | DSU-AX_플랫폼_구축_제안요청서.hwp | kordoc | 110377 | 57809 | Y | 126 | 790 | 7 | 588 | 1.721 |  |

## Gold-scale check (examples)

### KOMERI (`R26BK01864570-000`)
Target: requirements ~17, eval items ~12.
- best row: `kordoc` on `2._제안요청서.hwp` chars=35694 table=True
- rfp.py: table_signal=miss, max_chars=24796, max_tokens_est=15230
- syhwp: table_signal=hit, max_chars=27420, max_tokens_est=15649
- hwp-hwpx-parser: table_signal=hit, max_chars=27784, max_tokens_est=15714
- kordoc: table_signal=hit, max_chars=35694, max_tokens_est=18210
### DSU-AX (`R26BK01849452-000`)
Target: requirements ~88, eval items ~9.
- best row: `kordoc` on `DSU-AX_플랫폼_구축_제안요청서.hwp` chars=110377 table=True
- rfp.py: table_signal=miss, max_chars=76087, max_tokens_est=48673
- syhwp: table_signal=hit, max_chars=84490, max_tokens_est=50003
- hwp-hwpx-parser: table_signal=hit, max_chars=82091, max_tokens_est=49703
- kordoc: table_signal=hit, max_chars=110377, max_tokens_est=57809

## Token band (example RFP bodies)

- KOMERI: rfp.py=15230, syhwp=15649, hwp-hwpx-parser=15714, kordoc=18210
- DSU-AX: rfp.py=48673, hwp-hwpx-parser=49703, syhwp=50003, kordoc=57809

## Recommendation (stage 0)

Table-structure hits by extractor: kordoc=3, syhwp=2, hwp-hwpx-parser=2, rfp.py=0.

- **Primary for stage 1: kordoc** (HWP+PDF table signals).
- **HWP fast path:** syhwp (or hwp-hwpx-parser without double-appending tables).
- Keep `rfp.py` for the summary pipeline until cutover.
- Do not use hwp-hwpx-parser chars from runs that concatenated body+tables (inflated).

