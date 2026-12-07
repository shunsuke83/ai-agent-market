# RFP 분석 스키마 v1 (초안)

Stage 0 산출물. Stage 1 탭은 블록 **2·3·4·9** (+ 검산). 회사 자료·전략(B층) 필드는 포함하지 않습니다.
블록 1·7·14는 A층 후속(Stage 1~2)용 **예약 필드**만 둡니다.

근거 단위: 모든 추출 항목에 `quote` / `source_file` / `locator`를 붙입니다.

```ts
type Cite = {
  quote: string;          // 원문 인용 (검증 가능해야 함)
  source_file: string;    // 첨부 파일명
  locator?: string;       // 쪽/표/절 등 사람이 찾을 위치
};

type ExtraRow = {
  label: string;          // 납품장소, 구축 대상, 원천 연계, 운영 조건 등
  value: string;
  impact?: string;        // 제안에 미치는 영향
  cite: Cite;
};

type DisqualifyRule = {
  summary: string;
  cite: Cite;
};

type RfpAnalysisV1 = {
  schema_version: 1;
  bid_no: string;
  bid_ord: string;
  extracted_at: string;   // ISO
  extractor: { name: string; version?: string };
  model?: { id: string; params?: Record<string, string> };

  /** 공고 메타 (입찰공고·API 교차) */
  award_method?: string;
  consortium_rule?: string;
  close_at?: string;      // 마감 일시
  disqualify_rules?: DisqualifyRule[];

  /** 원본 첨부 */
  source_files?: Array<{
    name: string;
    sha256?: string;
    extractor?: string;
  }>;

  /** 총괄표에 적힌 요구사항 건수(문서 표기, 실제와 다를 수 있음 — DSU 84 vs 88) */
  requirement_summary_count?: number | null;

  /** 블록 1 입력 — 배점 막대·핵심 수치 (계산 모듈이 채움) */
  score_bar?: {
    total_points?: number;
    tech_points?: number;
    price_points?: number;
    pass_score?: number | null;
    items_summary?: Array<{ id: string; name: string; points: number }>;
  };

  /** 블록 2 — 사업 한눈에 보기 */
  business_card: {
    org?: string;
    contract_method?: string;
    budget_eok?: number | null;
    period?: string;
    eligibility?: string[];
    proposal_format?: string;
    evaluation_procedure?: string;
    warranty?: string;
    consortium?: string;       // 공동수급 조건
    impact_notes?: string[];   // "제안에 미치는 영향"
    /** 사업마다 다른 행 (납품장소·구축 대상·원천 연계·운영 조건 등) */
    extra_rows?: ExtraRow[];
    cites: Cite[];
  };

  /** 제출 형식 (블록 2·7 공통 재료) */
  submission?: {
    format?: string;           // 제안서 형식·부수
    delivery?: string;         // 제출 방법·기한
    parallel_required?: boolean | null;
    cites: Cite[];
  };

  /** 지정 목차·쪽수 상한 (블록 7 재료, Stage 2에서 계산) */
  outline_constraints?: {
    required_toc?: string[];   // 지정 목차 항목
    page_limit?: number | null;
    page_allocation_hint?: string;
    cites: Cite[];
  };

  /** 블록 3 — 요구사항 목록 */
  requirements: Array<{
    id: string;             // 문서 ID 또는 생성 ID
    name?: string;          // 명칭(총괄표 제목)
    text: string;
    category?: string;      // DSU 유형 등
    difficulty?: "low" | "mid" | "high";
    cost_drivers?: string[];
    eval_links?: string[];  // 평가항목 id
    cite: Cite;
  }>;

  /** 블록 4 — 평가표 */
  evaluation: {
    items: Array<{
      id: string;
      name: string;
      points: number;
      category?: string;                      // 대분류(병합 셀)
      kind?: "qualitative" | "quantitative";  // 정성·정량
      scoring_rule?: string;                  // 정량 채점 기준 원문/요약
      criteria_quote: string;
      evidence_hint?: string;                 // 위원이 찾을 증거
      cite: Cite;
    }>;
    total_points?: number;
    pass_score?: number | null;
    tech_price_ratio?: { tech: number; price: number } | null;
    /** 등급표 (예: 10점→10/7/5/2, 5점→5/4.5/4/3.5) — 점수 시뮬용 */
    grade_scale?: Array<{
      max_points: number;
      grades: number[];     // 우수→미흡 점수
      cite?: Cite;
    }>;
  };

  /** 블록 9 — RFP 누락·모순 */
  defects: Array<{
    kind: "missing_annex" | "conflict" | "edit_note" | "count_mismatch" | "other";
    summary: string;
    cite: Cite;
  }>;

  /** 블록 14 예약 — 시장 맥락 (Stage 2, 기존 pricing/bidders 데이터) */
  market_context?: {
    similar_notice_ids?: string[];
    notes?: string;
  };

  /** 검산 결과 (코드) */
  checks: {
    api_cross: Array<{ field: string; extracted: string; api: string; ok: boolean }>;
    points_sum_ok?: boolean;
    requirement_count_ok?: boolean | null;
    cite_found: Array<{ path: string; ok: boolean }>;
    incomplete_extraction?: boolean;
  };
};
```

## 검산 규칙 (코드)

| 검사 | 방법 | 실패 시 |
|------|------|---------|
| API 교차 | 예산·마감·기술/가격 비율·낙찰방식·공동수급 vs notices API 필드 | 화면 불일치 표시, 원문 우선 |
| 합계 | 배점 합 = 만점, 총괄표 건수 ≈ 상세 건수, 쪽 배분 합 ≤ 쪽수 상한 | defects로 보냄 |
| 인용 | `quote`가 추출 본문에 존재 | 해당 항목 "근거 없음" |
| 추출 완전성 | 평가표·요구사항 표가 0건 | `incomplete_extraction` |
| 계산 재현 (Stage 2) | KOMERI 등급표로 86·84·83점 | 계산 모듈 수정 |

## Stage 1 메모

- **HWP/HWPX 정답 경로: `syhwp==0.0.8`** (요구 ID·배점·표 구조 관문).
- **PDF·병합 셀 HTML: `kordoc@4.25.52`**. PDF 전용 RFP는 표 구조 게이트(`PDF_STRUCTURE_GOLD`).
- `rfp.py`는 요약 파이프라인 전용. 분석 관문은 표 구조 없으면 실패(ID 개수·「100점」문구만으로는 통과 불가).
- D1 본문은 바인딩 파라미터로 저장(SQL 100KB 한도).

## Stage 2 메모

- 코드 enrich [`rfp_enrich.py`](rfp_enrich.py): `score_bar`, `score_simulation`(KOMERI 86/84/83), `outline_constraints`+쪽 배분, `market_context`(pricing ContextIndex).
- 검산: `checks.komeri_sim_ok` (KOMERI만).

## Stage 3 메모 (B층)

- [`rfp_strategy.py`](rfp_strategy.py): `company_strategy` = `score_policy`(COMPANY_PROFILE) + 배점/요구 포커스.
- **회사 프로필·원문은 Gemini에 넣지 않음.** 내부 D1/UI만.
- Stage 4: [`rfp_track_record.py`](rfp_track_record.py) + [`track_record_ledger.py`](track_record_ledger.py) — 요건 억 vs 원장(`track_record_ledger.local.json` / `TRACK_RECORD_LEDGER`) 우선, 없으면 profile·contracts. 예시 [`config/track_record_ledger.example.json`](../config/track_record_ledger.example.json).
