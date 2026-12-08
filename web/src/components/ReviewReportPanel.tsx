import { Alert, Badge, Text } from "@genonai/admin-design-system";
import type { RfpAnalysisBody } from "../data/types";

type Props = {
  analysis: RfpAnalysisBody;
};

function fmt(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return "-";
  return n.toLocaleString("ko-KR", { maximumFractionDigits: 1 });
}

export default function ReviewReportPanel({ analysis }: Props) {
  const report = analysis.company_strategy?.review_report;
  if (!report) return null;
  const cost = report.cost;
  const part = analysis.company_strategy?.participation ?? {
    prime: undefined,
    supplier: undefined,
  };
  const prime = part.prime;
  const supplier = part.supplier;
  const scenarios = cost?.scenarios ?? [];
  const lines = cost?.line_items ?? [];

  return (
    <div className="review-report" style={{ display: "grid", gap: 12 }}>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
        <Text as="h3" variant="heading">
          검토 초안 (가정)
        </Text>
        <Badge tone="warning">{report.banner ?? "견적 0건 · 임시 가정"}</Badge>
        {report.assumption_source ? (
          <Badge>{report.assumption_source}</Badge>
        ) : null}
        {report.condition_source === "rfp_signals" ? (
          <Badge>공고 근거 조건</Badge>
        ) : null}
      </div>

      <Alert tone="warning" title="확정 원가 아님">
        견적 {(report.quotes_received ?? 0).toString()}건. 숫자는 코드 기본 가정(
        {report.assumption_source ?? "default_v1"})이며 경영 확정 전 초안입니다.
      </Alert>

      {report.executive_summary?.length ? (
        <ul style={{ margin: 0, paddingLeft: 18 }}>
          {report.executive_summary.map((line, i) => (
            <li key={i}>{line}</li>
          ))}
        </ul>
      ) : null}

      {(prime || supplier) && (
        <div style={{ display: "grid", gap: 8 }}>
          <Text as="h4" variant="heading">
            참여 형태별 판정
          </Text>
          {prime ? (
            <Alert
              tone={prime.verdict === "NO-GO" ? "danger" : prime.verdict === "GO" ? "success" : "warning"}
              title={`주관: ${prime.verdict ?? "-"}`}
            >
              {(prime.reasons ?? []).slice(0, 4).join(" · ")}
              {prime.reopen_note ? (
                <Text as="div" variant="muted">
                  {prime.reopen_note}
                </Text>
              ) : null}
            </Alert>
          ) : null}
          {supplier ? (
            <Alert tone="warning" title={`공급사: ${supplier.verdict ?? "-"}`}>
              {(supplier.reasons ?? []).slice(0, 3).join(" · ")}
              {supplier.note ? (
                <Text as="div" variant="muted">
                  {supplier.note}
                </Text>
              ) : null}
            </Alert>
          ) : null}
        </div>
      )}

      {scenarios.length ? (
        <div style={{ display: "grid", gap: 6, overflowX: "auto" }}>
          <Text as="h4" variant="heading">
            원가·손익 (백만 원, VAT 제외)
          </Text>
          <table style={{ borderCollapse: "collapse", minWidth: 420, fontSize: 14 }}>
            <thead>
              <tr>
                <th style={{ textAlign: "left", padding: "4px 8px" }}>시나리오</th>
                <th style={{ textAlign: "right", padding: "4px 8px" }}>원가</th>
                <th style={{ textAlign: "right", padding: "4px 8px" }}>매출(예산100%)</th>
                <th style={{ textAlign: "right", padding: "4px 8px" }}>총이익</th>
                <th style={{ textAlign: "right", padding: "4px 8px" }}>M/M</th>
              </tr>
            </thead>
            <tbody>
              {scenarios.map((s) => (
                <tr key={s.id ?? s.label}>
                  <td style={{ padding: "4px 8px" }}>{s.label ?? s.id}</td>
                  <td style={{ textAlign: "right", padding: "4px 8px" }}>{fmt(s.cost_million)}</td>
                  <td style={{ textAlign: "right", padding: "4px 8px" }}>
                    {fmt(s.revenue_million_at_budget)}
                  </td>
                  <td style={{ textAlign: "right", padding: "4px 8px" }}>{fmt(s.gross_million)}</td>
                  <td style={{ textAlign: "right", padding: "4px 8px" }}>{fmt(s.mm)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      {lines.length ? (
        <div style={{ display: "grid", gap: 6, overflowX: "auto" }}>
          <Text as="h4" variant="heading">
            항목별 원가
          </Text>
          <table style={{ borderCollapse: "collapse", minWidth: 480, fontSize: 14 }}>
            <thead>
              <tr>
                <th style={{ textAlign: "left", padding: "4px 8px" }}>항목</th>
                <th style={{ textAlign: "right", padding: "4px 8px" }}>낙관</th>
                <th style={{ textAlign: "right", padding: "4px 8px" }}>기준</th>
                <th style={{ textAlign: "right", padding: "4px 8px" }}>비관</th>
                <th style={{ textAlign: "left", padding: "4px 8px" }}>성격</th>
              </tr>
            </thead>
            <tbody>
              {lines.map((row) => (
                <tr key={row.id ?? row.label}>
                  <td style={{ padding: "4px 8px" }}>{row.label}</td>
                  <td style={{ textAlign: "right", padding: "4px 8px" }}>{fmt(row.optimistic)}</td>
                  <td style={{ textAlign: "right", padding: "4px 8px" }}>{fmt(row.base)}</td>
                  <td style={{ textAlign: "right", padding: "4px 8px" }}>{fmt(row.pessimistic)}</td>
                  <td style={{ padding: "4px 8px" }}>
                    {row.assumption ? "임시 가정" : row.nature === "rfp_fixed" ? "RFP 확정" : row.nature}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      {prime?.conditions?.length ? (
        <div>
          <Text as="h4" variant="heading">
            주관 재판정 조건 (공고 근거·미충족)
          </Text>
          <ol style={{ margin: "4px 0 0", paddingLeft: 22 }}>
            {prime.conditions.map((c) => (
              <li key={c.id ?? c.label}>
                {c.label}{" "}
                <Badge tone="warning">{c.status === "met" ? "충족" : "미충족"}</Badge>
              </li>
            ))}
          </ol>
        </div>
      ) : null}

      {supplier?.conditions?.length ? (
        <div>
          <Text as="h4" variant="heading">
            공급사 CONDITIONAL 조건 (공고 근거·미충족)
          </Text>
          <ol style={{ margin: "4px 0 0", paddingLeft: 22 }}>
            {supplier.conditions.map((c) => (
              <li key={c.id ?? c.label}>
                {c.label}{" "}
                <Badge tone="warning">{c.status === "met" ? "충족" : "미충족"}</Badge>
              </li>
            ))}
          </ol>
        </div>
      ) : null}
    </div>
  );
}
