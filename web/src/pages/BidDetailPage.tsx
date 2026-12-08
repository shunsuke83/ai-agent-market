import type { ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import {
  Alert,
  Badge,
  Card,
  DataTable,
  DescriptionList,
  DetailPageLayout,
  EmptyState,
  Tag,
  Text,
  type AlertTone,
  type DataTableColumn,
} from "@genonai/admin-design-system";
import AsyncView from "../components/AsyncView";
import FitBadge, { fitLabel } from "../components/FitBadge";
import ReviewReportPanel from "../components/ReviewReportPanel";
import StrategyOpsPanel from "../components/StrategyOpsPanel";
import { IS_INTERNAL } from "../config";
import {
  dataClient,
  type FitVerdict,
  type NoticeBidder,
  type NoticeDetail,
  type RfpAnalysisRecord,
  type RfpSummary,
} from "../data/client";
import { useAsync } from "../hooks/useAsync";
import { fmtDateTime, fmtEok, fmtNum, fmtWinRate, g2bUrl } from "../lib/format";
import { publicRfpRecord } from "../lib/rfpPublicScope";

const FIT_ALERT: Record<FitVerdict, AlertTone> = { GO: "success", REVIEW: "warning", "NO-GO": "danger" };
const RATE_MIN = 50;
const RATE_MAX = 110;

function rateOrScore(
  b: NoticeBidder,
): { rate: number | null; score: number | null } {
  if (b.price_score != null && Number.isFinite(b.price_score)) {
    const rate =
      b.rate_pct != null && b.rate_pct >= RATE_MIN && b.rate_pct <= RATE_MAX
        ? b.rate_pct
        : null;
    return { rate, score: b.price_score };
  }
  const rate = b.rate_pct;
  if (rate == null || !Number.isFinite(rate)) return { rate: null, score: null };
  if (rate >= RATE_MIN && rate <= RATE_MAX) return { rate, score: null };
  if (rate >= 0 && rate < RATE_MIN) return { rate: null, score: rate };
  return { rate: null, score: null };
}

function BidderTable({ notice }: { notice: NoticeDetail }) {
  const bidders = (notice.bidders ?? notice.payload?.bidders ?? []).filter(
    (b): b is NoticeBidder => !!b && typeof b === "object",
  );
  if (!bidders.length) return null;

  const split = bidders.map((b) => rateOrScore(b));
  const hasRate = split.some((s) => s.rate != null);
  const hasScore = split.some((s) => s.score != null);
  const hasTech = bidders.some((b) => b.tech_score != null);
  const hasTotal = bidders.some((b) => b.total_score != null);
  const pricePts = notice.payload?.price_rate;

  const columns: DataTableColumn<NoticeBidder & { _i: number }>[] = [
    {
      key: "rank",
      header: "순위",
      align: "right",
      render: (r) => fmtNum(r.rank ?? undefined),
    },
    {
      key: "name",
      header: "업체",
      render: (r) =>
        r.name ? (
          <Link to={`/bidders?q=${encodeURIComponent(r.name)}`}>{r.name}</Link>
        ) : (
          "-"
        ),
    },
    {
      key: "amount",
      header: "투찰금액(억)",
      align: "right",
      render: (r) => fmtEok(r.amount_eok),
    },
  ];
  if (hasRate) {
    columns.push({
      key: "rate",
      header: "투찰률",
      align: "right",
      render: (r) => {
        const v = split[r._i]?.rate;
        return v != null ? `${v.toFixed(3)}%` : "-";
      },
    });
  }
  if (hasScore) {
    columns.push({
      key: "score",
      header: pricePts != null ? `가격점수 (${pricePts}점 만점)` : "가격점수",
      align: "right",
      render: (r) => {
        const v = split[r._i]?.score;
        return v != null ? v.toFixed(3) : "-";
      },
    });
  }
  if (hasTech) {
    columns.push({
      key: "tech",
      header: "기술점수",
      align: "right",
      render: (r) => (r.tech_score != null ? r.tech_score.toFixed(3) : "-"),
    });
  }
  if (hasTotal) {
    columns.push({
      key: "total",
      header: "종합점수",
      align: "right",
      render: (r) => (r.total_score != null ? r.total_score.toFixed(3) : "-"),
    });
  }

  const rows = bidders.map((b, i) => ({ ...b, _i: i }));
  const notes = ["나라장터 개찰결과 기준."];
  if (hasRate) notes.push("투찰률은 예정가격 대비입니다.");
  if (hasScore || hasTech || hasTotal) {
    const tech = notice.payload?.tech_rate;
    const weights =
      tech != null && pricePts != null
        ? `기술평가 ${tech}점과 가격평가 ${pricePts}점을`
        : "기술평가 점수와 가격평가 점수를";
    if (hasTech || hasTotal) {
      notes.push(
        `협상에 의한 계약은 ${weights} 합친 종합점수로 순위를 정합니다. 개찰결과에 공개된 기술·가격·종합점수를 표시합니다.`,
      );
    } else {
      notes.push(
        `협상에 의한 계약은 ${weights} 합친 종합점수로 순위를 정합니다. 이 공고 개찰결과에는 가격점수만 있어 기술·종합점수는 표시하지 못합니다.`,
      );
    }
  }

  return (
    <Card>
      <div style={{ padding: 16, display: "grid", gap: 12 }}>
        <Text as="h2" variant="heading">
          투찰 업체
        </Text>
        <DataTable columns={columns} rows={rows} empty="투찰 업체가 없습니다." />
        <Text variant="muted">{notes.join(" ")}</Text>
      </div>
    </Card>
  );
}

function infoItems(n: NoticeDetail) {
  const p = n.payload ?? {};
  const url = g2bUrl(n);
  const limits = (
    [
      ["industry_limit", "업종"],
      ["participation_limit", "참가 자격"],
      ["record_limit", "실적"],
    ] as const
  )
    .filter(([k]) => p[k])
    .map(([, label]) => label);

  const items: { label: string; value: ReactNode }[] = [
    { label: "공고번호", value: `${n.bid_no}-${n.bid_ord}` },
    {
      label: "수요기관",
      value: n.org ? <Link to={`/agencies?q=${encodeURIComponent(n.org)}`}>{n.org}</Link> : "-",
    },
    { label: "예산", value: fmtEok(n.budget_eok) },
  ];
  if (p.budget_kind) {
    items.push({ label: "예산 기준", value: String(p.budget_kind) });
  }
  if (p.asign_budget_eok != null) items.push({ label: "배정예산", value: fmtEok(p.asign_budget_eok as number) });
  if (p.presmpt_eok != null) items.push({ label: "추정가격", value: fmtEok(p.presmpt_eok as number) });
  if (p.base_amount_eok != null) items.push({ label: "기초금액", value: fmtEok(p.base_amount_eok as number) });

  items.push(
    { label: "공고일", value: n.notice_date ?? "-" },
    { label: "입찰 마감", value: fmtDateTime(n.close_at) },
    { label: "개찰", value: fmtDateTime(n.open_at ?? n.open_date) },
  );
  if (n.contract_method) items.push({ label: "계약방법", value: n.contract_method });
  if (n.ntce_kind) items.push({ label: "공고종류", value: n.ntce_kind });
  if (n.status) items.push({ label: "상태", value: n.status });

  if (n.winner) {
    items.push({
      label: "낙찰업체",
      value: <Link to={`/bidders?q=${encodeURIComponent(n.winner)}`}>{n.winner}</Link>,
    });
  } else if (n.first_rank) {
    items.push({
      label: "개찰 1순위",
      value: (
        <span>
          <Link to={`/bidders?q=${encodeURIComponent(n.first_rank)}`}>{n.first_rank}</Link>
          <Text as="span" variant="muted">
            {" "}
            (낙찰 확정 전)
          </Text>
        </span>
      ),
    });
  }
  if (n.winner || n.award_amount_eok != null) {
    items.push({ label: "낙찰금액", value: fmtEok(n.award_amount_eok) });
  }
  if (n.award_to_budget_pct != null) {
    items.push({
      label: "예산 대비 낙찰금액",
      value: `${Number(n.award_to_budget_pct).toLocaleString("ko-KR", { maximumFractionDigits: 2 })}%`,
    });
  }
  if (n.winner || n.win_rate_pct != null || n.award_to_budget_pct != null) {
    items.push({
      label: "낙찰률",
      value: fmtWinRate(n.win_rate_pct, n.award_to_budget_pct),
    });
  }
  if (n.bid_count != null) {
    items.push({ label: "투찰 업체 수", value: fmtNum(n.bid_count) });
  }
  if (n.second) {
    items.push({
      label: "2순위",
      value: <Link to={`/bidders?q=${encodeURIComponent(n.second)}`}>{n.second}</Link>,
    });
  }
  if (p.award_method) items.push({ label: "낙찰 방법", value: String(p.award_method) });
  if (p.tech_rate != null && p.price_rate != null) {
    items.push({ label: "평가 비율", value: `기술 ${p.tech_rate} : 가격 ${p.price_rate}` });
  }
  if (p.joint_method) items.push({ label: "공동수급", value: String(p.joint_method).replace(/\(\s*\)/g, "").trim() });
  if (limits.length) {
    items.push({ label: "제한", value: `${limits.join(" · ")} 제한 — 공고서에서 조건 확인` });
  }
  const files = Array.isArray(p.notice_files) ? p.notice_files : [];
  if (files.length) {
    items.push({
      label: "공고 첨부",
      value: (
        <span style={{ display: "inline-flex", flexWrap: "wrap", gap: 8 }}>
          {files.map((f, i) =>
            f?.url ? (
              <a key={`${f.url}-${i}`} href={f.url} target="_blank" rel="noreferrer">
                {f.name || `첨부 ${i + 1}`}
              </a>
            ) : null,
          )}
        </span>
      ),
    });
  }
  items.push({
    label: "나라장터",
    value: url ? (
      <a href={url} target="_blank" rel="noreferrer">
        원문 보기
      </a>
    ) : (
      "-"
    ),
  });
  return items;
}

function rfpOf(n: NoticeDetail): RfpSummary | null {
  return n.rfp_summary ?? n.payload?.rfp_summary ?? null;
}

function RfpSummaryCard({ summary }: { summary: RfpSummary }) {
  const rows: { label: string; value: ReactNode }[] = [];
  if (summary.tasks?.length) {
    rows.push({
      label: "주요 과업",
      value: (
        <ul style={{ margin: 0, paddingLeft: 18 }}>
          {summary.tasks.map((t, i) => (
            <li key={i}>{t}</li>
          ))}
        </ul>
      ),
    });
  }
  if (summary.tech?.length) {
    rows.push({ label: "요구 기술", value: summary.tech.join(", ") });
  }
  if (summary.requirements?.length) {
    rows.push({
      label: "자격·요건",
      value: (
        <ul style={{ margin: 0, paddingLeft: 18 }}>
          {summary.requirements.map((t, i) => (
            <li key={i}>{t}</li>
          ))}
        </ul>
      ),
    });
  }
  if (summary.evaluation) {
    rows.push({ label: "평가", value: summary.evaluation });
  }
  if (summary.cautions?.length) {
    rows.push({
      label: "유의 사항",
      value: (
        <ul style={{ margin: 0, paddingLeft: 18 }}>
          {summary.cautions.map((t, i) => (
            <li key={i}>{t}</li>
          ))}
        </ul>
      ),
    });
  }
  if (summary.period) {
    rows.push({ label: "사업 기간", value: summary.period });
  }
  if (summary.condition_flags?.length) {
    rows.push({ label: "문서 내 조건", value: summary.condition_flags.join(" · ") });
  }

  const sourceLabel =
    summary.source === "prespec"
      ? "사전규격 규격서"
      : summary.source === "notice+prespec"
        ? "공고 첨부 + 사전규격 규격서"
        : "공고 첨부";
  const how = summary.status === "ok" ? "Gemini가 자동 요약" : "규칙으로 추출";
  const files = (summary.files ?? []).filter((f) => f.url);
  const updated = (summary.updated_at ?? "").slice(0, 10);

  return (
    <Card>
      <div style={{ padding: 16, display: "grid", gap: 12 }}>
        <Text as="h2" variant="heading">
          제안요청서 요약
        </Text>
        {summary.overview ? <Text as="p">{summary.overview}</Text> : null}
        {rows.length ? <DescriptionList items={rows} /> : null}
        <Text variant="muted">
          {sourceLabel}
          {files.length ? (
            <>
              (
              {files.map((f, i) => (
                <span key={`${f.url}-${i}`}>
                  {i > 0 ? " · " : null}
                  <a href={f.url} target="_blank" rel="noreferrer">
                    {f.name || `문서 ${i + 1}`}
                  </a>
                </span>
              ))}
              )
            </>
          ) : null}
          를 {how}했습니다
          {updated ? ` · ${updated}` : ""}. 오류가 있을 수 있으니 입찰 전 원문을 확인하세요.
        </Text>
      </div>
    </Card>
  );
}

function checkBadge(ok: boolean | null | undefined, label: string): ReactNode {
  if (ok === true) return <Badge tone="success">{label} ✓</Badge>;
  if (ok === false) return <Badge tone="danger">{label} ✗</Badge>;
  return <Badge>{label}</Badge>;
}

function RfpAnalysisCard({
  record,
  notice,
}: {
  record: RfpAnalysisRecord;
  notice: NoticeDetail;
}) {
  const a = record.analysis;
  if (!a) return null;
  const checks = record.checks ?? a.checks;
  const disqualify = a.disqualify_rules ?? [];
  const card = a.business_card;
  const reqs = a.requirements ?? [];
  const evalItems = a.evaluation?.items ?? [];
  const defects = a.defects ?? [];
  const cardRows: { label: string; value: ReactNode }[] = [];
  if (card?.org) cardRows.push({ label: "발주기관", value: card.org });
  if (card?.budget_eok != null) cardRows.push({ label: "예산(억)", value: fmtEok(card.budget_eok) });
  if (card?.contract_method) cardRows.push({ label: "계약방법", value: card.contract_method });
  if (card?.period) cardRows.push({ label: "기간", value: card.period });
  if (card?.consortium) cardRows.push({ label: "공동수급", value: card.consortium });
  if (a.award_method) cardRows.push({ label: "낙찰방식", value: a.award_method });
  const ratio = a.evaluation?.tech_price_ratio;
  if (ratio && (ratio.tech != null || ratio.price != null)) {
    cardRows.push({
      label: "기술:가격",
      value: `${ratio.tech ?? "-"}:${ratio.price ?? "-"}`,
    });
  }
  if (a.close_at) cardRows.push({ label: "마감", value: a.close_at });
  if (card?.extra_rows?.length) {
    for (const row of card.extra_rows) {
      if (row.label && row.value) cardRows.push({ label: row.label, value: row.value });
    }
  }

  const reqCols: DataTableColumn<{ id?: string; name?: string; text?: string; category?: string }>[] = [
    { key: "id", header: "ID", render: (r) => r.id ?? "-" },
    { key: "name", header: "명칭", render: (r) => r.name || r.text || "-" },
    { key: "category", header: "분류", render: (r) => r.category ?? "-" },
  ];
  const evalCols: DataTableColumn<{
    id?: string;
    name?: string;
    points?: number;
    kind?: string;
    category?: string;
  }>[] = [
    { key: "id", header: "ID", render: (r) => r.id ?? "-" },
    { key: "name", header: "항목", render: (r) => r.name ?? "-" },
    {
      key: "points",
      header: "배점",
      align: "right",
      render: (r) => fmtNum(r.points ?? undefined),
    },
    { key: "kind", header: "유형", render: (r) => r.kind ?? r.category ?? "-" },
  ];

  return (
    <Card>
      <div style={{ padding: 16, display: "grid", gap: 16 }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
          <Text as="h2" variant="heading">
            RFP 분석
          </Text>
          {record.status ? (
            <Badge tone={record.status === "ok" ? "success" : "warning"}>
              {record.status === "ok" ? "추출 완료" : "추출 미완"}
            </Badge>
          ) : null}
          {checkBadge(checks?.requirement_count_ok, "요구사항")}
          {checkBadge(checks?.points_sum_ok, "배점합")}
          {checks?.table_structure_ok === false ? <Badge tone="danger">표 없음</Badge> : null}
          {checks?.incomplete_extraction ? <Badge tone="danger">추출 미완</Badge> : null}
          {checks?.truncated || a.model?.truncation?.truncated ? (
            <Badge tone="warning">본문 절단</Badge>
          ) : null}
          {checks?.komeri_sim_ok === true ? <Badge tone="success">시뮬 86/84/83</Badge> : null}
          {checks?.komeri_sim_ok === false ? <Badge tone="danger">시뮬 불일치</Badge> : null}
          {IS_INTERNAL && a.company_strategy?.verdict ? (
            <Badge
              tone={
                a.company_strategy.verdict === "NO-GO"
                  ? "danger"
                  : checks?.incomplete_extraction ||
                      a.company_strategy.verdict_capped ||
                      a.company_strategy.verdict !== "GO"
                    ? "warning"
                    : "success"
              }
            >
              {checks?.incomplete_extraction && a.company_strategy.verdict === "GO"
                ? "추출 미완 · GO 보류"
                : a.company_strategy.verdict_capped
                  ? `전략 ${a.company_strategy.verdict}(캡)`
                  : `전략 ${a.company_strategy.verdict}`}
              {a.company_strategy.score != null ? ` ${a.company_strategy.score}` : ""}
            </Badge>
          ) : null}
        </div>

        {cardRows.length ? (
          <div style={{ display: "grid", gap: 8 }}>
            <Text as="h3" variant="heading">
              사업 카드
            </Text>
            <DescriptionList items={cardRows} />
          </div>
        ) : null}

        {a.score_bar || (a.score_simulation?.scenarios?.length ?? 0) > 0 ? (
          <div style={{ display: "grid", gap: 8 }}>
            <Text as="h3" variant="heading">
              배점·점수 시뮬
            </Text>
            {a.score_bar ? (
              <DescriptionList
                items={[
                  ...(a.score_bar.total_points != null
                    ? [{ label: "총점", value: String(a.score_bar.total_points) }]
                    : []),
                  ...(a.score_bar.tech_points != null || a.score_bar.price_points != null
                    ? [
                        {
                          label: "기술/가격",
                          value: `${a.score_bar.tech_points ?? "-"} / ${a.score_bar.price_points ?? "-"}`,
                        },
                      ]
                    : []),
                ]}
              />
            ) : null}
            {a.score_simulation?.scenarios?.length ? (
              <ul style={{ margin: 0, paddingLeft: 18 }}>
                {a.score_simulation.scenarios.map((s) => (
                  <li key={s.id ?? s.label}>
                    {s.label ?? s.id}: {s.score}
                    {s.target != null ? ` (목표 ${s.target})` : ""}
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : null}

        {a.outline_constraints &&
        (a.outline_constraints.page_limit != null ||
          (a.outline_constraints.required_toc?.length ?? 0) > 0 ||
          (a.outline_constraints.page_allocation?.length ?? 0) > 0) ? (
          <div style={{ display: "grid", gap: 8 }}>
            <Text as="h3" variant="heading">
              목차·쪽 배분
            </Text>
            <DescriptionList
              items={[
                ...(a.outline_constraints.page_limit != null
                  ? [{ label: "쪽수 상한", value: `${a.outline_constraints.page_limit}쪽` }]
                  : []),
                ...(a.outline_constraints.allocation_sum != null
                  ? [
                      {
                        label: "배분 합",
                        value: `${a.outline_constraints.allocation_sum}${
                          a.outline_constraints.allocation_ok === false ? " (초과)" : ""
                        }`,
                      },
                    ]
                  : []),
              ]}
            />
            {a.outline_constraints.required_toc?.length ? (
              <Text variant="muted">목차: {a.outline_constraints.required_toc.join(" · ")}</Text>
            ) : null}
            {a.outline_constraints.page_allocation?.length ? (
              <ul style={{ margin: 0, paddingLeft: 18 }}>
                {a.outline_constraints.page_allocation.map((p) => (
                  <li key={p.id ?? p.name}>
                    {p.name ?? p.id}: {p.pages}쪽
                  </li>
                ))}
              </ul>
            ) : null}
            {a.outline_constraints.page_allocation_hint ? (
              <Text variant="muted">{a.outline_constraints.page_allocation_hint}</Text>
            ) : null}
          </div>
        ) : null}

        {a.market_context &&
        (a.market_context.notes || (a.market_context.similar_notice_ids?.length ?? 0) > 0) ? (
          <div style={{ display: "grid", gap: 8 }}>
            <Text as="h3" variant="heading">
              시장 맥락
            </Text>
            {a.market_context.notes ? <Text as="p">{a.market_context.notes}</Text> : null}
            {(a.market_context.similar_notice_ids ?? []).length > 0 ? (
              <Text variant="muted">
                유사 공고:{" "}
                {(a.market_context.similar_notice_ids ?? []).slice(0, 6).map((id, i) => (
                  <span key={id}>
                    {i > 0 ? " · " : null}
                    <Link to={`/bids/${encodeURIComponent(id)}`}>{id}</Link>
                  </span>
                ))}
              </Text>
            ) : null}
          </div>
        ) : null}

        {IS_INTERNAL ? (
          a.company_strategy?.profile_present ? (
            <div style={{ display: "grid", gap: 8 }}>
              <Text as="h3" variant="heading">
                회사 전략 (B층)
              </Text>
              <DescriptionList
                items={[
                  {
                    label: "판정",
                    value: `${a.company_strategy.verdict ?? "-"}${
                      a.company_strategy.score != null ? ` · ${a.company_strategy.score}` : ""
                    }`,
                  },
                  ...(a.company_strategy.solution
                    ? [
                        {
                          label: "솔루션",
                          value: `${a.company_strategy.solution}${
                            a.company_strategy.solution_priority
                              ? ` (${a.company_strategy.solution_priority})`
                              : ""
                          }`,
                        },
                      ]
                    : []),
                  ...(a.company_strategy.engagement
                    ? [{ label: "사업유형", value: a.company_strategy.engagement }]
                    : []),
                ]}
              />
              {a.company_strategy.track_record?.summary ? (
                <Alert
                  tone={
                    a.company_strategy.track_record.status === "pass"
                      ? "success"
                      : a.company_strategy.track_record.status === "fail"
                        ? "danger"
                        : "warning"
                  }
                  title="실적 대조"
                >
                  {a.company_strategy.track_record.summary}
                  {a.company_strategy.track_record.own_customer ? " · 기존 고객 기관" : ""}
                </Alert>
              ) : null}
              {a.company_strategy.review_report ? <ReviewReportPanel analysis={a} /> : null}
              {a.company_strategy.draft ? (
                <StrategyOpsPanel
                  notice={notice}
                  analysis={a}
                  review={notice.strategy_review}
                />
              ) : null}
              {a.company_strategy.focus?.length ? (
                <ul style={{ margin: 0, paddingLeft: 18 }}>
                  {a.company_strategy.focus.map((f, i) => (
                    <li key={i}>{f}</li>
                  ))}
                </ul>
              ) : null}
              {a.company_strategy.stops?.length ? (
                <Alert tone="danger" title="참여 저해">
                  <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>
                    {a.company_strategy.stops.map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ul>
                </Alert>
              ) : null}
              {a.company_strategy.gates?.length ? (
                <ul style={{ margin: 0, paddingLeft: 18 }}>
                  {a.company_strategy.gates.map((g, i) => (
                    <li key={i}>
                      [{g.status}] {g.label}: {g.detail}
                    </li>
                  ))}
                </ul>
              ) : null}
              <Text variant="muted">회사 프로필·원장은 모델 입력에 넣지 않습니다. 내부 전용.</Text>
            </div>
          ) : a.company_strategy?.review_report || a.company_strategy?.draft ? (
            <div style={{ display: "grid", gap: 8 }}>
              {a.company_strategy.review_report ? <ReviewReportPanel analysis={a} /> : null}
              {a.company_strategy.draft ? (
                <StrategyOpsPanel notice={notice} analysis={a} review={notice.strategy_review} />
              ) : null}
              {a.company_strategy.profile_present === false ? (
                <Text variant="muted">회사 프로필 없음 — 적합도 판정 생략. 검토 초안·전략은 구조화 결과로 작성.</Text>
              ) : null}
            </div>
          ) : a.company_strategy && a.company_strategy.profile_present === false ? (
            <Text variant="muted">회사 프로필 없음 — 적합도 판정 생략. 전략 초안만 구조화 결과로 작성.</Text>
          ) : null
        ) : a.company_strategy ? (
          <Text variant="muted">
            회사 전략·실적·확정은 내부 사이트 전용입니다. 공개 화면은 RFP 구조화(요구·평가·실격)만 표시합니다.
          </Text>
        ) : null}

        {disqualify.length ? (
          <div style={{ display: "grid", gap: 8 }}>
            <Text as="h3" variant="heading">
              실격·무효 체크리스트
            </Text>
            <ul style={{ margin: 0, paddingLeft: 18 }}>
              {disqualify.map((d, i) => (
                <li key={i}>
                  {d.summary}
                  {d.cite?.quote ? (
                    <Text as="div" variant="muted">
                      인용: {d.cite.quote}
                      {d.cite.source_file ? ` (${d.cite.source_file})` : ""}
                    </Text>
                  ) : (
                    <Text as="div" variant="muted">
                      원문 인용 없음 — 확정 전 원문 확인
                    </Text>
                  )}
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        {reqs.length ? (
          <div style={{ display: "grid", gap: 8 }}>
            <Text as="h3" variant="heading">
              요구사항 ({reqs.length})
            </Text>
            <DataTable columns={reqCols} rows={reqs.slice(0, 120)} empty="요구사항 없음" />
            {reqs.length > 120 ? (
              <Text variant="muted">외 {reqs.length - 120}건</Text>
            ) : null}
          </div>
        ) : null}

        {evalItems.length ? (
          <div style={{ display: "grid", gap: 8 }}>
            <Text as="h3" variant="heading">
              평가표
              {a.evaluation?.total_points != null ? ` (합 ${a.evaluation.total_points})` : ""}
            </Text>
            <DataTable columns={evalCols} rows={evalItems} empty="평가항목 없음" />
          </div>
        ) : null}

        {defects.length ? (
          <div style={{ display: "grid", gap: 8 }}>
            <Text as="h3" variant="heading">
              결함·주의
            </Text>
            <ul style={{ margin: 0, paddingLeft: 18 }}>
              {defects.map((d, i) => (
                <li key={i}>
                  {d.kind ? `[${d.kind}] ` : null}
                  {d.summary}
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        <Text variant="muted">
          모델 {record.model_id ?? "-"}
          {record.updated_at ? ` · ${(record.updated_at ?? "").slice(0, 10)}` : ""}. 검산 실패 시
          `python -m g2b.collect analyze-rfp --bid …`로 재실행하세요.
        </Text>
      </div>
    </Card>
  );
}

export default function BidDetailPage() {
  const { id = "" } = useParams();
  const state = useAsync(() => dataClient.getNotice(id), [id]);

  return (
    <AsyncView state={state}>
      {(n) => {
        if (!n) {
          return (
            <Card>
              <EmptyState title="공고를 찾을 수 없습니다" description={id} />
              <div style={{ textAlign: "center" }}>
                <Link to="/band">목록으로</Link>
              </div>
            </Card>
          );
        }
        const rfp = rfpOf(n);
        return (
          <DetailPageLayout
            title={n.title ?? n.bid_no}
            description={`${n.org ?? "-"} · ${n.bid_no}-${n.bid_ord}`}
            badges={
              <>
                <FitBadge verdict={n.fit_verdict} score={n.fit_score} />
                {n.status ? <Badge>{n.status}</Badge> : null}
                {n.hw_included ? <Badge tone="warning">HW 포함</Badge> : null}
                {n.scope ? <Badge tone="brand">{n.scope}</Badge> : null}
                {n.nature ? <Badge>{n.nature}</Badge> : null}
                {n.soft_excluded ? <Badge tone="danger">{n.exclude_reason || "제외"}</Badge> : null}
                {(n.fields ?? []).map((f) => (
                  <Tag key={f}>{f}</Tag>
                ))}
              </>
            }
          >
            {n.fit_verdict ? (
              <Alert tone={FIT_ALERT[n.fit_verdict]} title={`적합도: ${fitLabel(n.fit_verdict)}`}>
                {n.fit_reasons && n.fit_reasons.length > 0 ? (
                  <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>
                    {n.fit_reasons.map((r, i) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                ) : (
                  "판정 사유가 없습니다."
                )}
                {n.hw_included ? (
                  <Text as="p" variant="muted">
                    HW(GPU·서버) 신호가 있습니다. HW 파트너와 묶음 제안을 검토하세요.
                  </Text>
                ) : null}
              </Alert>
            ) : n.hw_included ? (
              <Alert tone="warning" title="HW 포함">
                제목·분류·RFP에 GPU·서버 신호가 있습니다. soft-exclude와 별도로 표시합니다.
              </Alert>
            ) : null}
            <Card>
              <div style={{ padding: 16, display: "grid", gap: 12 }}>
                <Text as="h2" variant="heading">
                  공고 정보
                </Text>
                <DescriptionList items={infoItems(n)} />
              </div>
            </Card>
            {rfp ? <RfpSummaryCard summary={rfp} /> : null}
            {n.rfp_analysis?.analysis
              ? (() => {
                  const rec = IS_INTERNAL ? n.rfp_analysis : publicRfpRecord(n.rfp_analysis);
                  return rec?.analysis ? <RfpAnalysisCard record={rec} notice={n} /> : null;
                })()
              : rfp && IS_INTERNAL ? (
                  <Text variant="muted">
                    RFP 구조화 분석 없음 — 참여(GO) 또는 검토(REVIEW) 80점 이상이면 저녁 collect에서
                    분석됩니다. 수동은 Actions `rfp_bids`.
                  </Text>
                ) : null}
            <BidderTable notice={n} />
          </DetailPageLayout>
        );
      }}
    </AsyncView>
  );
}
