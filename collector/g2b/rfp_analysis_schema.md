# RFP 분석 스키마 v1 (초안)

Stage 0 산출물. 블록 **2·3·4·9** (+ 검산 훅). 회사 자료·전략(B층) 필드는 포함하지 않습니다.

근거 단위: 모든 추출 항목에 `quote` / `source_file` / `locator`를 붙입니다.

```ts
type Cite = {
  quote: string;          // 원문 인용 (검증 가능해야 함)
  source_file: string;    // 첨부 파일명
  locator?: string;       // 쪽/표/절 등 사람이 찾을 위치
};

type RfpAnalysisV1 = {
  schema_version: 1;
  bid_no: string;
  bid_ord: string;
  extracted_at: string;   // ISO
  extractor: { name: string; version?: string };
  model?: { id: string; params?: Record<string, string> };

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
    impact_notes?: string[];  // "제안에 미치는 영향"
    cites: Cite[];
  };

  /** 블록 3 — 요구사항 목록 */
  requirements: Array<{
    id: string;             // 문서 ID 또는 생성 ID
    text: string;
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
      criteria_quote: string;
      evidence_hint?: string; // 위원이 찾을 증거
      cite: Cite;
    }>;
    total_points?: number;
    pass_score?: number | null;
    tech_price_ratio?: { tech: number; price: number } | null;
  };

  /** 블록 9 — RFP 누락·모순 */
  defects: Array<{
    kind: "missing_annex" | "conflict" | "edit_note" | "count_mismatch" | "other";
    summary: string;
    cite: Cite;
  }>;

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
| 합계 | 배점 합 = 만점, 총괄표 건수 ≈ 상세 건수 | defects로 보냄 |
| 인용 | `quote`가 추출 본문에 존재 | 해당 항목 "근거 없음" |
| 추출 완전성 | 평가표·요구사항 표가 0건 | `incomplete_extraction` |

## Stage 1 메모

- 추출기 1순위 후보: **kordoc**(HWP+PDF 표 신호 최다), HWP 고속 보조 **syhwp** / **hwp-hwpx-parser**.
- 현재 `rfp.py`는 요약 파이프라인 유지, 분석 경로와 분리.
