# RFP extractor bakeoff

Generated from `collector/scripts/rfp_extractor_bakeoff.py`.
Fixtures under `fixtures/rfp/`. Examples: R26BK01864570-000, R26BK01849452-000.

## Per-file results

| bid | file | extractor | chars | table? | pipe_rows | html_tr | eval_kw | req_kw | sec | error |
|-----|------|-----------|------:|:------:|----------:|--------:|--------:|-------:|----:|-------|
| R26BK01864570-000 | 2._제안요청서.hwp | rfp.py | 24796 | N | 0 | 0 | 10 | 123 | 0.014 |  |
| R26BK01864570-000 | 2._제안요청서.hwp | syhwp | 27420 | Y | 265 | 0 | 10 | 123 | 0.029 |  |
| R26BK01864570-000 | 2._제안요청서.hwp | hwp-hwpx-parser | 44816 | Y | 627 | 0 | 16 | 232 | 0.099 |  |
| R26BK01864570-000 | 2._제안요청서.hwp | kordoc | 35694 | Y | 18 | 248 | 10 | 123 | 2.188 |  |
| R26BK01864570-000 | 4._입찰공고문_AI지원플랫폼_.pdf | rfp.py | 13056 | N | 0 | 0 | 1 | 5 | 0.598 |  |
| R26BK01864570-000 | 4._입찰공고문_AI지원플랫폼_.pdf | syhwp | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01864570-000 | 4._입찰공고문_AI지원플랫폼_.pdf | hwp-hwpx-parser | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01864570-000 | 4._입찰공고문_AI지원플랫폼_.pdf | kordoc | 11380 | Y | 10 | 6 | 2 | 5 | 2.176 |  |
| R26BK01849452-000 | 입찰공고문.hwp | rfp.py | 5393 | N | 0 | 0 | 8 | 2 | 0.003 |  |
| R26BK01849452-000 | 입찰공고문.hwp | syhwp | 5393 | N | 0 | 0 | 8 | 2 | 0.002 |  |
| R26BK01849452-000 | 입찰공고문.hwp | hwp-hwpx-parser | 5309 | N | 0 | 0 | 8 | 2 | 0.011 |  |
| R26BK01849452-000 | 입찰공고문.hwp | kordoc | 5448 | N | 0 | 0 | 8 | 2 | 1.671 |  |
| R26BK01849452-000 | 입찰공고문.pdf | rfp.py | 5744 | N | 0 | 0 | 7 | 2 | 0.076 |  |
| R26BK01849452-000 | 입찰공고문.pdf | syhwp | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01849452-000 | 입찰공고문.pdf | hwp-hwpx-parser | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01849452-000 | 입찰공고문.pdf | kordoc | 5639 | N | 0 | 0 | 8 | 2 | 1.872 |  |
| R26BK01849452-000 | DSU-AX_플랫폼_구축_제안요청서.hwp | rfp.py | 76087 | N | 0 | 0 | 7 | 588 | 0.019 |  |
| R26BK01849452-000 | DSU-AX_플랫폼_구축_제안요청서.hwp | syhwp | 84490 | Y | 1026 | 0 | 7 | 588 | 0.031 |  |
| R26BK01849452-000 | DSU-AX_플랫폼_구축_제안요청서.hwp | hwp-hwpx-parser | 156434 | Y | 2055 | 0 | 12 | 1161 | 0.267 |  |
| R26BK01849452-000 | DSU-AX_플랫폼_구축_제안요청서.hwp | kordoc | 110377 | Y | 126 | 790 | 7 | 588 | 1.694 |  |

## Gold-scale check (examples)

### KOMERI (`R26BK01864570-000`)
Target: requirements ~17, eval items ~12.
- best row: `hwp-hwpx-parser` on `2._제안요청서.hwp` chars=44816 table=True
- rfp.py: table_signal=miss, max_chars=24796
- syhwp: table_signal=hit, max_chars=27420
- hwp-hwpx-parser: table_signal=hit, max_chars=44816
- kordoc: table_signal=hit, max_chars=35694
### DSU-AX (`R26BK01849452-000`)
Target: requirements ~88, eval items ~9.
- best row: `hwp-hwpx-parser` on `DSU-AX_플랫폼_구축_제안요청서.hwp` chars=156434 table=True
- rfp.py: table_signal=miss, max_chars=76087
- syhwp: table_signal=hit, max_chars=84490
- hwp-hwpx-parser: table_signal=hit, max_chars=156434
- kordoc: table_signal=hit, max_chars=110377

## Recommendation (stage 0)

Table-structure hits by extractor: kordoc=3, syhwp=2, hwp-hwpx-parser=2, rfp.py=0.

- Prefer an extractor with table hits on both example RFPs for stage 1.
- Keep `rfp.py` as fallback for PDF/plain text and summary pipeline until cutover.
- If all optional extractors miss, stage 1 must add PDF/OCR or manual upload path.

