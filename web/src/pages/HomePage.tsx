import { Link } from "react-router-dom";
import {
  Badge,
  Card,
  DashboardPageLayout,
  DataTable,
  EmptyState,
  StatCard,
  Text,
} from "@genonai/admin-design-system";
import AsyncView from "../components/AsyncView";
import NoticeTable from "../components/NoticeTable";
import { IS_INTERNAL, SITE_TITLE } from "../config";
import {
  dataClient,
  type Bidder,
  type NoticeListItem,
  type SpaSummary,
} from "../data/client";
import { useAsync } from "../hooks/useAsync";
import { nowKstStamp } from "../lib/dday";
import { fmtEok, fmtNum } from "../lib/format";

type HomeData = {
  summary: SpaSummary;
  stamp: string | null;
  recentAwards: NoticeListItem[];
  recentWinners: Bidder[];
};

async function loadHome(): Promise<HomeData> {
  const [meta, summary, openList, allList, biddersPayload] = await Promise.all([
    dataClient.getMeta(),
    dataClient.getSummary(),
    dataClient.listNotices({ openOnly: true, limit: 3000 }),
    dataClient.listNotices({ openOnly: false, includeExcluded: true, limit: 5000 }).catch(() => null),
    dataClient.getBidders().catch(() => null),
  ]);
  const items = openList.items;
  const now = nowKstStamp();
  const byClose = [...items]
    .filter((n) => n.close_at && n.close_at >= now)
    .sort((a, b) => (a.close_at ?? "").localeCompare(b.close_at ?? ""));
  const derived: SpaSummary = {
    ...summary,
    open_notices: summary?.open_notices ?? openList.total,
    go_count: summary?.go_count ?? items.filter((n) => n.fit_verdict === "GO").length,
    review_count: summary?.review_count ?? items.filter((n) => n.fit_verdict === "REVIEW").length,
    closing_soon: byClose.length,
    new:
      summary?.new?.length && !IS_INTERNAL
        ? summary.new
        : [...items].sort((a, b) => (b.notice_date ?? "").localeCompare(a.notice_date ?? "")).slice(0, 8),
    fit:
      summary?.fit?.length && !IS_INTERNAL
        ? summary.fit
        : items.filter((n) => n.fit_verdict === "GO").slice(0, 8),
    // Always recompute closing against the client clock (Z-05).
    closing: byClose.slice(0, 8),
  };

  const recentAwards = (allList?.items ?? [])
    .filter((n) => n.winner || n.first_rank)
    .sort((a, b) => {
      const byDate = (b.open_date ?? "").localeCompare(a.open_date ?? "");
      if (byDate) return byDate;
      return (b.award_amount_eok ?? b.budget_eok ?? 0) - (a.award_amount_eok ?? a.budget_eok ?? 0);
    })
    .slice(0, 6);

  const rawFirms = biddersPayload?.firms ?? biddersPayload?.bidders ?? [];
  const recentWinners = [...rawFirms]
    .filter((f) => f.latest_win && (f.latest_win.title || f.latest_win.id))
    .sort((a, b) => {
      const da = a.latest_win?.date ?? "";
      const db = b.latest_win?.date ?? "";
      if (da !== db) return db.localeCompare(da);
      return Number(b.wins ?? 0) - Number(a.wins ?? 0);
    })
    .slice(0, 6);

  return {
    summary: derived,
    stamp: summary?.generated_at ?? meta.stamp,
    recentAwards,
    recentWinners,
  };
}

function Section({ title, rows, more }: { title: string; rows: NoticeListItem[]; more?: string }) {
  return (
    <Card flush>
      <div style={{ padding: "16px 16px 8px", display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
        <Text as="h2" variant="heading">
          {title}
        </Text>
        {more ? <Link to={more}>더 보기</Link> : null}
      </div>
      <NoticeTable rows={rows} showDday />
    </Card>
  );
}

function RecentAwardsSection({ rows }: { rows: NoticeListItem[] }) {
  return (
    <Card flush>
      <div style={{ padding: "16px 16px 8px", display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
        <Text as="h2" variant="heading">
          최근 개찰·결과공고
        </Text>
        <Link to="/awards">더 보기</Link>
      </div>
      <DataTable
        columns={[
          { key: "open", header: "개찰일", render: (r) => r.open_date ?? "-" },
          {
            key: "org",
            header: "수요기관",
            render: (r) => (r.org ? <Link to={`/agencies?q=${encodeURIComponent(r.org)}`}>{r.org}</Link> : "-"),
          },
          {
            key: "title",
            header: "사업명",
            render: (r) => <Link to={`/bids/${encodeURIComponent(r.id)}`}>{r.title ?? r.bid_no}</Link>,
          },
          {
            key: "winner",
            header: "1순위·낙찰자",
            render: (r) => {
              const firm = r.winner || r.first_rank;
              if (!firm) return "-";
              return (
                <span>
                  <Link to={`/bidders?q=${encodeURIComponent(firm)}`}>{firm}</Link>
                  {!r.winner && r.first_rank ? (
                    <>
                      {" "}
                      <Badge tone="warning">1순위</Badge>
                    </>
                  ) : null}
                </span>
              );
            },
          },
          {
            key: "bidders",
            header: "참여",
            align: "right",
            render: (r) => (r.bid_count != null ? `${r.bid_count}개사` : "-"),
          },
          {
            key: "award",
            header: "낙찰(억)",
            align: "right",
            render: (r) => fmtEok(r.award_amount_eok ?? r.budget_eok),
          },
        ]}
        rows={rows}
        empty={<EmptyState title="최근 결과공고가 없습니다." />}
      />
    </Card>
  );
}

function RecentWinnersSection({ firms }: { firms: Bidder[] }) {
  return (
    <Card flush>
      <div style={{ padding: "16px 16px 8px", display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
        <Text as="h2" variant="heading">
          최근 낙찰 기업
        </Text>
        <Link to="/bidders">더 보기</Link>
      </div>
      <DataTable
        columns={[
          {
            key: "name",
            header: "기업명",
            render: (f) => {
              const label = String(f.name ?? f.firm ?? f.bidder ?? f.bizno ?? "-");
              return <Link to={`/bidders?q=${encodeURIComponent(label)}`}>{label}</Link>;
            },
          },
          {
            key: "win_title",
            header: "최근 낙찰 공고",
            render: (f) => {
              const w = f.latest_win;
              if (!w) return "-";
              return w.id ? (
                <Link to={`/bids/${encodeURIComponent(w.id)}`}>{w.title ?? w.id}</Link>
              ) : (
                (w.title ?? "-")
              );
            },
          },
          {
            key: "win_org",
            header: "수요기관",
            render: (f) =>
              f.latest_win?.org ? (
                <Link to={`/agencies?q=${encodeURIComponent(f.latest_win.org)}`}>{f.latest_win.org}</Link>
              ) : (
                "-"
              ),
          },
          {
            key: "win_amt",
            header: "낙찰·예산(억)",
            align: "right",
            render: (f) => fmtEok(f.latest_win?.amount_eok ?? f.latest_win?.budget_eok),
          },
          {
            key: "win_date",
            header: "최종 낙찰일",
            render: (f) => f.latest_win?.date ?? "-",
          },
        ]}
        rows={firms}
        empty={<EmptyState title="최근 낙찰 기업 정보가 없습니다." />}
      />
    </Card>
  );
}

export default function HomePage() {
  const state = useAsync(loadHome, []);
  const summary = state.status === "ready" ? state.data.summary : null;
  const stamp = state.status === "ready" ? state.data.stamp : null;

  return (
    <DashboardPageLayout
      title={SITE_TITLE}
      description={
        IS_INTERNAL
          ? "내부 D1 공고·전략 + 공개와 동일한 시장 데이터(결과·기업·발주계획)"
          : "공개 데이터 기준 AI 사업 입찰 현황"
      }
      stamp={stamp ? `업데이트 ${stamp}` : undefined}
      stats={
        summary ? (
          <>
            <StatCard label="진행 중 공고" value={fmtNum(summary.open_notices)} />
            <StatCard label="참여(GO)" value={fmtNum(summary.go_count)} hint="적합도 기준" />
            <StatCard label="검토(REVIEW)" value={fmtNum(summary.review_count)} />
            <StatCard label="마감 임박" value={fmtNum(summary.closing_soon ?? summary.closing?.length)} />
          </>
        ) : null
      }
    >
      <AsyncView state={state}>
        {({ summary: s, recentAwards, recentWinners }) => (
          <>
            <Section title="신규 공고" rows={s.new ?? []} more="/band" />
            <Section title="참여 적합 공고" rows={s.fit ?? []} more="/band?fit=GO" />
            <Section title="마감 임박" rows={s.closing ?? []} more="/band?closing=1" />
            <RecentAwardsSection rows={recentAwards} />
            <RecentWinnersSection firms={recentWinners} />
            <Card>
              <div style={{ padding: 16, display: "flex", flexWrap: "wrap", gap: 16, alignItems: "center" }}>
                <Text variant="muted">사전·시장 탐색:</Text>
                <Link to="/plans">발주계획 →</Link>
                <Link to="/prespecs">사전규격 →</Link>
                <Link to="/agencies">발주기관 →</Link>
                <Link to="/competitors">경쟁사 분석 →</Link>
              </div>
            </Card>
          </>
        )}
      </AsyncView>
    </DashboardPageLayout>
  );
}
