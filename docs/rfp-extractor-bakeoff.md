# RFP extractor bakeoff

Generated from `collector/scripts/rfp_extractor_bakeoff.py`.
kordoc pin: `kordoc@4.25.52` (HTML tables by default).
Token method: **heuristic** (stable across hosts; see `g2b.token_estimate`).
Fixtures under `fixtures/rfp/`. Examples: R26BK01864570-000, R26BK01849452-000.

## Per-file results

| bid | file | extractor | chars | tokens_est | table? | md_tables | html_tr | eval_kw | req_kw | sec | error |
|-----|------|-----------|------:|-----------:|:------:|----------:|--------:|--------:|-------:|----:|-------|
| R26BK01864570-000 | 2._제안요청서.hwp | rfp.py | 24796 | 15230 | N | 0 | 0 | 10 | 123 | 0.014 |  |
| R26BK01864570-000 | 2._제안요청서.hwp | syhwp | 27420 | 15649 | Y | 30 | 0 | 10 | 123 | 0.024 |  |
| R26BK01864570-000 | 2._제안요청서.hwp | hwp-hwpx-parser | 27784 | 15714 | Y | 42 | 0 | 11 | 123 | 0.074 |  |
| R26BK01864570-000 | 2._제안요청서.hwp | kordoc | 35694 | 18210 | Y | 3 | 248 | 10 | 123 | 1.649 |  |
| R26BK01864570-000 | 4._입찰공고문_AI지원플랫폼_.pdf | rfp.py | 13056 | 7312 | N | 0 | 0 | 1 | 5 | 0.544 |  |
| R26BK01864570-000 | 4._입찰공고문_AI지원플랫폼_.pdf | syhwp | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01864570-000 | 4._입찰공고문_AI지원플랫폼_.pdf | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01864570-000 | 4._입찰공고문_AI지원플랫폼_.pdf | kordoc | 11380 | 7262 | Y | 2 | 6 | 2 | 5 | 2.136 |  |
| R26BK01849452-000 | 입찰공고문.hwp | rfp.py | 5393 | 3498 | N | 0 | 0 | 8 | 2 | 0.002 |  |
| R26BK01849452-000 | 입찰공고문.hwp | syhwp | 5393 | 3498 | N | 0 | 0 | 8 | 2 | 0.005 |  |
| R26BK01849452-000 | 입찰공고문.hwp | hwp-hwpx-parser | 5309 | 3498 | N | 0 | 0 | 8 | 2 | 0.011 |  |
| R26BK01849452-000 | 입찰공고문.hwp | kordoc | 5448 | 3512 | N | 0 | 0 | 8 | 2 | 1.685 |  |
| R26BK01849452-000 | 입찰공고문.pdf | rfp.py | 5744 | 3498 | N | 0 | 0 | 7 | 2 | 0.111 |  |
| R26BK01849452-000 | 입찰공고문.pdf | syhwp | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01849452-000 | 입찰공고문.pdf | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01849452-000 | 입찰공고문.pdf | kordoc | 5639 | 3526 | N | 0 | 0 | 8 | 2 | 1.892 |  |
| R26BK01849452-000 | DSU-AX_플랫폼_구축_제안요청서.hwp | rfp.py | 76087 | 48673 | N | 0 | 0 | 7 | 588 | 0.02 |  |
| R26BK01849452-000 | DSU-AX_플랫폼_구축_제안요청서.hwp | syhwp | 84490 | 50003 | Y | 103 | 0 | 7 | 588 | 0.047 |  |
| R26BK01849452-000 | DSU-AX_플랫폼_구축_제안요청서.hwp | hwp-hwpx-parser | 82091 | 49703 | Y | 103 | 0 | 7 | 588 | 0.169 |  |
| R26BK01849452-000 | DSU-AX_플랫폼_구축_제안요청서.hwp | kordoc | 110377 | 57809 | Y | 5 | 790 | 7 | 588 | 1.73 |  |
| R26BK01878193-000 | 입찰공고문_안_.hwpx | rfp.py | 17329 | 12074 | N | 0 | 0 | 7 | 0 | 0.005 |  |
| R26BK01878193-000 | 입찰공고문_안_.hwpx | syhwp | 17642 | 12117 | Y | 3 | 0 | 7 | 0 | 0.007 |  |
| R26BK01878193-000 | 입찰공고문_안_.hwpx | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.001 | Invalid HWPX file: D:\project\ai-agent-m |
| R26BK01878193-000 | 입찰공고문_안_.hwpx | kordoc | 18234 | 12294 | Y | 0 | 10 | 7 | 0 | 1.67 |  |
| R26BK01878193-000 | 입찰공고문_안_.pdf | rfp.py | 17286 | 12089 | N | 0 | 0 | 7 | 0 | 1.36 |  |
| R26BK01878193-000 | 입찰공고문_안_.pdf | syhwp | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01878193-000 | 입찰공고문_안_.pdf | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01878193-000 | 입찰공고문_안_.pdf | kordoc | 18208 | 12313 | Y | 0 | 20 | 7 | 0 | 2.337 |  |
| R26BK01878193-000 | 제안요청서.hwpx | rfp.py | 78821 | 52201 | N | 0 | 0 | 32 | 369 | 0.032 |  |
| R26BK01878193-000 | 제안요청서.hwpx | syhwp | 92163 | 52746 | Y | 104 | 0 | 32 | 363 | 0.121 |  |
| R26BK01878193-000 | 제안요청서.hwpx | hwp-hwpx-parser | 89115 | 51994 | Y | 104 | 0 | 30 | 363 | 0.915 |  |
| R26BK01878193-000 | 제안요청서.hwpx | kordoc | 124248 | 63584 | Y | 19 | 741 | 32 | 370 | 2.138 |  |
| R26BK01856322-000 | _붙임1_입찰공고문_필리핀_Pasay_360_FS.hwp | rfp.py | 6157 | 4156 | N | 0 | 0 | 4 | 1 | 0.003 |  |
| R26BK01856322-000 | _붙임1_입찰공고문_필리핀_Pasay_360_FS.hwp | syhwp | 6196 | 4162 | Y | 1 | 0 | 4 | 1 | 0.003 |  |
| R26BK01856322-000 | _붙임1_입찰공고문_필리핀_Pasay_360_FS.hwp | hwp-hwpx-parser | 6280 | 4160 | Y | 1 | 0 | 4 | 1 | 0.014 |  |
| R26BK01856322-000 | _붙임1_입찰공고문_필리핀_Pasay_360_FS.hwp | kordoc | 6515 | 4228 | Y | 1 | 0 | 4 | 1 | 1.715 |  |
| R26BK01856322-000 | _붙임1_입찰공고문_필리핀_Pasay_360_FS.pdf | rfp.py | 6143 | 4176 | N | 0 | 0 | 4 | 1 | 0.239 |  |
| R26BK01856322-000 | _붙임1_입찰공고문_필리핀_Pasay_360_FS.pdf | syhwp | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01856322-000 | _붙임1_입찰공고문_필리핀_Pasay_360_FS.pdf | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01856322-000 | _붙임1_입찰공고문_필리핀_Pasay_360_FS.pdf | kordoc | 6544 | 4237 | Y | 1 | 0 | 4 | 1 | 2.013 |  |
| R26BK01856322-000 | _붙임2_제안요청서_필리핀_Pasay_360_FS.hwpx | rfp.py | 60855 | 39982 | N | 0 | 0 | 44 | 10 | 0.018 |  |
| R26BK01856322-000 | _붙임2_제안요청서_필리핀_Pasay_360_FS.hwpx | syhwp | 67324 | 40637 | Y | 28 | 0 | 45 | 10 | 0.055 |  |
| R26BK01856322-000 | _붙임2_제안요청서_필리핀_Pasay_360_FS.hwpx | hwp-hwpx-parser | 67156 | 40229 | Y | 28 | 0 | 43 | 10 | 0.244 |  |
| R26BK01856322-000 | _붙임2_제안요청서_필리핀_Pasay_360_FS.hwpx | kordoc | 79303 | 44186 | Y | 8 | 245 | 44 | 10 | 1.929 |  |
| R26BK01856322-000 | _붙임2_제안요청서_필리핀_Pasay_360_FS.pdf | rfp.py | 58803 | 38328 | N | 0 | 0 | 43 | 10 | 3.394 |  |
| R26BK01856322-000 | _붙임2_제안요청서_필리핀_Pasay_360_FS.pdf | syhwp | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01856322-000 | _붙임2_제안요청서_필리핀_Pasay_360_FS.pdf | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01856322-000 | _붙임2_제안요청서_필리핀_Pasay_360_FS.pdf | kordoc | 80383 | 44766 | Y | 9 | 243 | 44 | 10 | 2.971 |  |
| R26BK01839998-000 | _업체_입찰참가_및_계약서_작성_방법_261019.hwp | rfp.py | 4250 | 2631 | N | 0 | 0 | 0 | 0 | 0.006 |  |
| R26BK01839998-000 | _업체_입찰참가_및_계약서_작성_방법_261019.hwp | syhwp | 4608 | 2774 | N | 0 | 0 | 0 | 0 | 0.006 |  |
| R26BK01839998-000 | _업체_입찰참가_및_계약서_작성_방법_261019.hwp | hwp-hwpx-parser | 5433 | 3160 | N | 0 | 0 | 0 | 0 | 0.014 |  |
| R26BK01839998-000 | _업체_입찰참가_및_계약서_작성_방법_261019.hwp | kordoc | 8312 | 4163 | N | 0 | 0 | 0 | 0 | 1.701 |  |
| R26BK01839998-000 | 안전계약_특수조건_2026.10.01부__공사_용역_설치조건부_자재.hw | rfp.py | 13702 | 9615 | N | 0 | 0 | 0 | 0 | 0.004 |  |
| R26BK01839998-000 | 안전계약_특수조건_2026.10.01부__공사_용역_설치조건부_자재.hw | syhwp | 14776 | 9742 | Y | 6 | 0 | 0 | 0 | 0.022 |  |
| R26BK01839998-000 | 안전계약_특수조건_2026.10.01부__공사_용역_설치조건부_자재.hw | hwp-hwpx-parser | 14231 | 9677 | Y | 6 | 0 | 0 | 0 | 0.031 |  |
| R26BK01839998-000 | 안전계약_특수조건_2026.10.01부__공사_용역_설치조건부_자재.hw | kordoc | 15883 | 10120 | Y | 2 | 24 | 0 | 0 | 1.663 |  |
| R26BK01839998-000 | 용역계약일반조건_2026.10.19일부_.hwp | rfp.py | 37607 | 26982 | N | 0 | 0 | 0 | 34 | 0.008 |  |
| R26BK01839998-000 | 용역계약일반조건_2026.10.19일부_.hwp | syhwp | 38164 | 27044 | Y | 2 | 0 | 0 | 34 | 0.017 |  |
| R26BK01839998-000 | 용역계약일반조건_2026.10.19일부_.hwp | hwp-hwpx-parser | 37805 | 27022 | Y | 2 | 0 | 0 | 34 | 0.092 |  |
| R26BK01839998-000 | 용역계약일반조건_2026.10.19일부_.hwp | kordoc | 39415 | 27430 | Y | 0 | 23 | 0 | 34 | 1.682 |  |
| R26BK01839998-000 | 용역시방서.hwp | rfp.py | 21238 | 14385 | N | 0 | 0 | 0 | 4 | 0.007 |  |
| R26BK01839998-000 | 용역시방서.hwp | syhwp | 22512 | 14596 | Y | 18 | 0 | 0 | 4 | 0.013 |  |
| R26BK01839998-000 | 용역시방서.hwp | hwp-hwpx-parser | 22619 | 14663 | Y | 18 | 0 | 0 | 4 | 0.048 |  |
| R26BK01839998-000 | 용역시방서.hwp | kordoc | 26186 | 15702 | Y | 7 | 76 | 0 | 4 | 1.738 |  |
| R26BK01839998-000 | 청렴계약_및_공정거래_이행각서.hwp | rfp.py | 2349 | 1643 | N | 0 | 0 | 0 | 0 | 0.001 |  |
| R26BK01839998-000 | 청렴계약_및_공정거래_이행각서.hwp | syhwp | 2349 | 1643 | N | 0 | 0 | 0 | 0 | 0.002 |  |
| R26BK01839998-000 | 청렴계약_및_공정거래_이행각서.hwp | hwp-hwpx-parser | 2377 | 1643 | N | 0 | 0 | 0 | 0 | 0.008 |  |
| R26BK01839998-000 | 청렴계약_및_공정거래_이행각서.hwp | kordoc | 2397 | 1654 | N | 0 | 0 | 0 | 0 | 1.691 |  |
| R26BK01839998-000 | 하도급_지킴이_이용확약서.hwp | rfp.py | 547 | 375 | N | 0 | 0 | 0 | 0 | 0.001 |  |
| R26BK01839998-000 | 하도급_지킴이_이용확약서.hwp | syhwp | 553 | 377 | N | 0 | 0 | 0 | 0 | 0.003 |  |
| R26BK01839998-000 | 하도급_지킴이_이용확약서.hwp | hwp-hwpx-parser | 539 | 375 | N | 0 | 0 | 0 | 0 | 0.003 |  |
| R26BK01839998-000 | 하도급_지킴이_이용확약서.hwp | kordoc | 566 | 378 | N | 0 | 0 | 0 | 0 | 1.633 |  |
| R26BK01839998-000 | 한전KDN_협력사_행동규범.pdf | rfp.py | 2628 | 1846 | N | 0 | 0 | 0 | 0 | 0.101 |  |
| R26BK01839998-000 | 한전KDN_협력사_행동규범.pdf | syhwp | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01839998-000 | 한전KDN_협력사_행동규범.pdf | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01839998-000 | 한전KDN_협력사_행동규범.pdf | kordoc | 2744 | 1872 | N | 0 | 0 | 0 | 0 | 1.957 |  |
| R26BK01839998-000 | _입찰공고_수정__한전KDN型_중소기업_AXDX_상생협력_연구개발_용역_ | rfp.py | 8254 | 5769 | N | 0 | 0 | 4 | 0 | 0.429 |  |
| R26BK01839998-000 | _입찰공고_수정__한전KDN型_중소기업_AXDX_상생협력_연구개발_용역_ | syhwp | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01839998-000 | _입찰공고_수정__한전KDN型_중소기업_AXDX_상생협력_연구개발_용역_ | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01839998-000 | _입찰공고_수정__한전KDN型_중소기업_AXDX_상생협력_연구개발_용역_ | kordoc | 8799 | 5877 | Y | 0 | 8 | 4 | 0 | 2.115 |  |
| R26BK01839998-000 | _입찰공고_수정__한전KDN型_중소기업_AXDX_상생협력_연구개발_용역. | rfp.py | 8464 | 5830 | N | 0 | 0 | 4 | 0 | 0.002 |  |
| R26BK01839998-000 | _입찰공고_수정__한전KDN型_중소기업_AXDX_상생협력_연구개발_용역. | syhwp | 8615 | 5825 | Y | 1 | 0 | 4 | 0 | 0.004 |  |
| R26BK01839998-000 | _입찰공고_수정__한전KDN型_중소기업_AXDX_상생협력_연구개발_용역. | hwp-hwpx-parser | 8524 | 5696 | Y | 1 | 0 | 2 | 0 | 0.01 |  |
| R26BK01839998-000 | _입찰공고_수정__한전KDN型_중소기업_AXDX_상생협력_연구개발_용역. | kordoc | 8842 | 5895 | Y | 0 | 8 | 4 | 0 | 1.684 |  |
| R26BK01839998-000 | 제안요청서_최종_1118.pdf | rfp.py | 86898 | 54109 | N | 0 | 0 | 0 | 745 | 3.349 |  |
| R26BK01839998-000 | 제안요청서_최종_1118.pdf | syhwp | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01839998-000 | 제안요청서_최종_1118.pdf | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01839998-000 | 제안요청서_최종_1118.pdf | kordoc | 224285 | 117250 | Y | 20 | 1481 | 25 | 1238 | 4.221 |  |
| R26BK01817766-000 | 1.입찰공고문_전자입찰_.hwp | rfp.py | 5961 | 4143 | N | 0 | 0 | 14 | 0 | 0.002 |  |
| R26BK01817766-000 | 1.입찰공고문_전자입찰_.hwp | syhwp | 6005 | 4151 | Y | 1 | 0 | 14 | 0 | 0.003 |  |
| R26BK01817766-000 | 1.입찰공고문_전자입찰_.hwp | hwp-hwpx-parser | 6072 | 4150 | Y | 1 | 0 | 14 | 0 | 0.022 |  |
| R26BK01817766-000 | 1.입찰공고문_전자입찰_.hwp | kordoc | 6216 | 4189 | Y | 1 | 0 | 14 | 0 | 1.694 |  |
| R26BK01817766-000 | 2.용역계약_일반조건_재정경제부_.pdf | rfp.py | 41895 | 29356 | N | 0 | 0 | 0 | 28 | 0.295 |  |
| R26BK01817766-000 | 2.용역계약_일반조건_재정경제부_.pdf | syhwp | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01817766-000 | 2.용역계약_일반조건_재정경제부_.pdf | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01817766-000 | 2.용역계약_일반조건_재정경제부_.pdf | kordoc | 41628 | 28760 | N | 0 | 0 | 0 | 28 | 2.038 |  |
| R26BK01817766-000 | 3.과업지시서.pdf | rfp.py | 14720 | 10067 | N | 0 | 0 | 1 | 14 | 0.559 |  |
| R26BK01817766-000 | 3.과업지시서.pdf | syhwp | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01817766-000 | 3.과업지시서.pdf | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01817766-000 | 3.과업지시서.pdf | kordoc | 15878 | 10331 | Y | 1 | 12 | 1 | 14 | 2.181 |  |
| R26BK01817766-000 | 4.제안요청서.pdf | rfp.py | 63841 | 38525 | N | 0 | 0 | 29 | 370 | 2.352 |  |
| R26BK01817766-000 | 4.제안요청서.pdf | syhwp | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01817766-000 | 4.제안요청서.pdf | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01817766-000 | 4.제안요청서.pdf | kordoc | 100017 | 54219 | Y | 10 | 551 | 31 | 371 | 2.96 |  |
| R26BK01817766-000 | 1.입찰공고문_전자입찰_.pdf | rfp.py | 6248 | 4143 | N | 0 | 0 | 14 | 0 | 0.123 |  |
| R26BK01817766-000 | 1.입찰공고문_전자입찰_.pdf | syhwp | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01817766-000 | 1.입찰공고문_전자입찰_.pdf | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01817766-000 | 1.입찰공고문_전자입찰_.pdf | kordoc | 6070 | 4168 | Y | 1 | 0 | 14 | 0 | 1.9 |  |
| R26BK01805572-000 | 1._공고서_국가_제한_개발_단독_수요기관평가.hwpx | rfp.py | 18960 | 12393 | N | 0 | 0 | 4 | 8 | 0.005 |  |
| R26BK01805572-000 | 1._공고서_국가_제한_개발_단독_수요기관평가.hwpx | syhwp | 41880 | 14415 | Y | 1 | 0 | 4 | 8 | 0.011 |  |
| R26BK01805572-000 | 1._공고서_국가_제한_개발_단독_수요기관평가.hwpx | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.002 | Invalid HWPX file: D:\project\ai-agent-m |
| R26BK01805572-000 | 1._공고서_국가_제한_개발_단독_수요기관평가.hwpx | kordoc | 21663 | 13122 | Y | 3 | 71 | 4 | 8 | 1.812 |  |
| R26BK01805572-000 | 1._공고서_국가_제한_개발_단독_수요기관평가.pdf | rfp.py | 21573 | 12403 | N | 0 | 0 | 4 | 8 | 0.428 |  |
| R26BK01805572-000 | 1._공고서_국가_제한_개발_단독_수요기관평가.pdf | syhwp | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | syhwp: HWP/HWPX only |
| R26BK01805572-000 | 1._공고서_국가_제한_개발_단독_수요기관평가.pdf | hwp-hwpx-parser | 0 | 0 | N | 0 | 0 | 0 | 0 | 0.0 | hwp-hwpx-parser: HWP/HWPX only |
| R26BK01805572-000 | 1._공고서_국가_제한_개발_단독_수요기관평가.pdf | kordoc | 18618 | 12354 | Y | 0 | 11 | 4 | 8 | 2.356 |  |

## Gold gate (example RFP bodies)

Pass = `req_count` and `points_sum_est` match the example pages. Table markup alone is not enough.

### KOMERI (`R26BK01864570-000`)
Target: requirements=17, eval_items=12, points_sum=100.
- rfp.py on `2._제안요청서.hwp`: req=17/17 (OK), points_sum=100/100 (OK), eval_est=12/12, prefixes ASR:7/7, RCR:2/2, QCR:3/3, PMR:4/4, PSR:1/1 → gate=PASS
- syhwp on `2._제안요청서.hwp`: req=17/17 (OK), points_sum=100/100 (OK), eval_est=12/12, prefixes ASR:7/7, RCR:2/2, QCR:3/3, PMR:4/4, PSR:1/1 → gate=PASS
- hwp-hwpx-parser on `2._제안요청서.hwp`: req=17/17 (OK), points_sum=20/100 (FAIL), eval_est=2/12, prefixes ASR:7/7, RCR:2/2, QCR:3/3, PMR:4/4, PSR:1/1 → gate=FAIL
- kordoc on `2._제안요청서.hwp`: req=17/17 (OK), points_sum=100/100 (OK), eval_est=12/12, prefixes ASR:7/7, RCR:2/2, QCR:3/3, PMR:4/4, PSR:1/1 → gate=PASS
### DSU-AX (`R26BK01849452-000`)
Target: requirements=88, eval_items=9, points_sum=90.
- rfp.py on `DSU-AX_플랫폼_구축_제안요청서.hwp`: req=88/88 (OK), points_sum=0/90 (FAIL), eval_est=0/9, prefixes SFR:31/31, SER:11/11, DAR:10/10, PSR:9/9, TER:8/8, PMR:6/6, SIR:5/5, QUR:5/5, ECR:3/3 → gate=FAIL
- syhwp on `DSU-AX_플랫폼_구축_제안요청서.hwp`: req=88/88 (OK), points_sum=90/90 (OK), eval_est=9/9, prefixes SFR:31/31, SER:11/11, DAR:10/10, PSR:9/9, TER:8/8, PMR:6/6, SIR:5/5, QUR:5/5, ECR:3/3 → gate=PASS
- hwp-hwpx-parser on `DSU-AX_플랫폼_구축_제안요청서.hwp`: req=88/88 (OK), points_sum=15/90 (FAIL), eval_est=2/9, prefixes SFR:31/31, SER:11/11, DAR:10/10, PSR:9/9, TER:8/8, PMR:6/6, SIR:5/5, QUR:5/5, ECR:3/3 → gate=FAIL
- kordoc on `DSU-AX_플랫폼_구축_제안요청서.hwp`: req=88/88 (OK), points_sum=0/90 (FAIL), eval_est=0/9, prefixes SFR:31/31, SER:11/11, DAR:10/10, PSR:9/9, TER:8/8, PMR:6/6, SIR:5/5, QUR:5/5, ECR:3/3 → gate=FAIL

**Table-restore gate (examples): PASS** (need ≥1 extractor PASS on both bids ideally; Stage 1 needs kordoc or syhwp PASS).

**Stage-1 ready (kordoc|syhwp gate on both examples): YES**

## Token band (example RFP bodies, method=heuristic)

- KOMERI: rfp.py=15230, syhwp=15649, hwp-hwpx-parser=15714, kordoc=18210
- DSU-AX: rfp.py=48673, hwp-hwpx-parser=49703, syhwp=50003, kordoc=57809

## GO sample (table signal only)

- `R26BK01878193-000` AI 콜봇 고도화 사업: rfp.py=N, syhwp=Y, hwp-hwpx-parser=Y, kordoc=Y
- `R26BK01856322-000` 「필리핀 Pasay 360 스마트시티 지능형 물순환 인프라 구축 사업」타당성조사(F/S) 용역: rfp.py=N, syhwp=Y, hwp-hwpx-parser=Y, kordoc=Y
- `R26BK01839998-000` [경쟁입찰] 한전KDN型 중소기업 AXDX 상생협력 연구개발 용역: rfp.py=N, syhwp=Y, hwp-hwpx-parser=Y, kordoc=Y
- `R26BK01817766-000` [K-Health 국민의료 AI서비스]골다공증 특화 Foundation Model 기반 임상,환자지원 플랫폼: rfp.py=N, syhwp=Y, hwp-hwpx-parser=Y, kordoc=Y
- `R26BK01805572-000` 학생의 실질적 AI 역량 강화를 위한 주권 AI 구축 사업: rfp.py=N, syhwp=Y, hwp-hwpx-parser=N, kordoc=Y

## Recommendation (stage 0)

Real table-structure hits: kordoc=22, syhwp=12, hwp-hwpx-parser=10, rfp.py=0.

- **HWP gold path: syhwp** (both examples PASS req + points).
- **Primary for PDF / merged cells: kordoc@4.25.52** (HTML). KOMERI PASS; DSU 배점 HTML 파싱은 Stage 1에서 보강.
- Keep `rfp.py` for the summary pipeline until cutover.

