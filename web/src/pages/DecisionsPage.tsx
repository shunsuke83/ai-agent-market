import { useState } from "react";
import { Link } from "react-router-dom";
import {
  Alert,
  Card,
  DashboardPageLayout,
  DataTable,
  EmptyState,
  StatCard,
  Text,
  type DataTableColumn,
} from "@genonai/admin-design-system";
import AsyncView from "../components/AsyncView";
import { IS_INTERNAL } from "../config";
import { dataClient, type DecisionRow, type DecisionsPayload } from "../data/client";
import { useAsync } from "../hooks/useAsync";
import { fmtEok, fmtNum } from "../lib/format";

const OUTCOME_LABEL: Record<string, string> = {
  won: "낙찰",
  lost: "탈락",
  first: "1순위",
  "n/a": "-",
};

function DecisionForm({ onSaved }: { onSaved: () => void }) {
  const [noticeId, setNoticeId] = useState("");
  const [action, setAction] = useState("go");
  const [outcome, setOutcome] = useState("n/a");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function submit() {
    setErr(null);
    const id = noticeId.trim();
    if (!id) {
      setErr("공고번호(예: R26BK…-000)를 입력하세요.");
      return;
    }
    setBusy(true);
    try {
      const res = await fetch("/api/decisions", {
        method: "POST",
        headers: { "content-type": "application/json", accept: "application/json" },
        body: JSON.stringify({
          notice_id: id,
          action,
          outcome: outcome === "" ? null : outcome,
          notes: notes.trim() || null,
        }),
      });
      const data = (await res.json()) as { error?: string };
      if (!res.ok) {
        setErr(data.error || `HTTP ${res.status}`);
        return;
      }
      setNoticeId("");
      setNotes("");
      onSaved();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  if (!IS_INTERNAL) return null;

  return (
    <Card>
      <div style={{ padding: 16, display: "grid", gap: 10, maxWidth: 520 }}>
        <Text as="h3" variant="heading">
          D1 결정 기록
        </Text>
        <Text variant="muted">수주·탈락 결과를 D1 decisions에 남겨 사후검증에 씁니다.</Text>
        <label style={{ display: "grid", gap: 4 }}>
          <Text variant="muted">공고 ID</Text>
          <input value={noticeId} onChange={(e) => setNoticeId(e.target.value)} placeholder="R26BK…-000" />
        </label>
        <label style={{ display: "grid", gap: 4 }}>
          <Text variant="muted">결정</Text>
          <select value={action} onChange={(e) => setAction(e.target.value)}>
            <option value="go">go</option>
            <option value="skip">skip</option>
            <option value="consortium">consortium</option>
          </select>
        </label>
        <label style={{ display: "grid", gap: 4 }}>
          <Text variant="muted">결과</Text>
          <select value={outcome} onChange={(e) => setOutcome(e.target.value)}>
            <option value="n/a">n/a</option>
            <option value="won">won</option>
            <option value="lost">lost</option>
            <option value="first">first</option>
          </select>
        </label>
        <label style={{ display: "grid", gap: 4 }}>
          <Text variant="muted">메모</Text>
          <textarea value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} />
        </label>
        <button type="button" disabled={busy} onClick={() => void submit()}>
          {busy ? "저장 중…" : "저장"}
        </button>
        {err ? (
          <Alert tone="danger" title="저장 실패">
            {err}
          </Alert>
        ) : null}
      </div>
    </Card>
  );
}

export default function DecisionsPage() {
  const [tick, setTick] = useState(0);
  const state = useAsync(() => dataClient.getDecisions(), [tick]);

  return (
    <DashboardPageLayout
      title="적합도 사후검증"
      description={
        IS_INTERNAL
          ? "D1 decisions와 연결합니다. 시드 JSON은 공개 사이트에서만 읽습니다."
          : "제논 투찰·결정 시드로 예산·상장3강 동반 입찰의 낙찰 여부를 점검합니다. 당시 적합도 점수는 비공개라 null입니다."
      }
      stamp={
        state.status === "ready" && state.data?.as_of
          ? `${IS_INTERNAL ? "D1" : "시드"} ${state.data.as_of}`
          : undefined
      }
    >
      <div style={{ display: "grid", gap: 16 }}>
        <DecisionForm onSaved={() => setTick((n) => n + 1)} />
        <AsyncView state={state}>
          {(data: DecisionsPayload | null) => {
            if (!data) return <EmptyState title="결정 데이터가 없습니다" />;
            const rows = data.decisions ?? [];
            const hard = rows.filter((r) => (r.budget_eok ?? 0) > 20 || r.listed3_present);
            const hardWins = hard.filter((r) => r.outcome === "won").length;
            const wins = rows.filter((r) => r.outcome === "won").length;

            const cols: DataTableColumn<DecisionRow>[] = [
              {
                key: "id",
                header: "공고",
                render: (r) => <Link to={`/bids/${r.notice_id}`}>{r.notice_id}</Link>,
              },
              {
                key: "budget",
                header: "예산",
                align: "right",
                render: (r) => fmtEok(r.budget_eok),
              },
              {
                key: "l3",
                header: "상장3강",
                render: (r) => (r.listed3_present ? "동반" : "-"),
              },
              {
                key: "action",
                header: "결정",
                render: (r) => r.action ?? "-",
              },
              {
                key: "out",
                header: "결과",
                render: (r) => OUTCOME_LABEL[r.outcome ?? ""] ?? r.outcome ?? "-",
              },
              {
                key: "fit",
                header: "당시 점수",
                align: "right",
                render: (r) =>
                  r.fit_score_at_decision != null ? String(r.fit_score_at_decision) : "—",
              },
              { key: "notes", header: "메모", render: (r) => r.notes ?? "-" },
            ];

            return (
              <div style={{ display: "grid", gap: 16 }}>
                <div
                  style={{
                    display: "grid",
                    gap: 12,
                    gridTemplateColumns: "repeat(auto-fit, minmax(140px, 1fr))",
                  }}
                >
                  <StatCard label="건수" value={fmtNum(rows.length)} />
                  <StatCard label="낙찰" value={fmtNum(wins)} />
                  <StatCard
                    label="고위험(>20억·3강)"
                    value={fmtNum(hard.length)}
                    hint={`낙찰 ${hardWins}건`}
                  />
                </div>
                <Alert tone={hardWins === 0 ? "warning" : "info"} title="가설 점검">
                  예산 20억 초과이거나 상장 3강이 함께 들어온 {hard.length}건 중 낙찰은 {hardWins}
                  건입니다. 경쟁 강도·예산 규모를 적합도 점수에 반영할 근거로 씁니다.
                </Alert>
                {data.notes ? <Text variant="muted">{data.notes}</Text> : null}
                <Card>
                  <div style={{ padding: 16, maxWidth: "100%", overflowX: "auto" }}>
                    <DataTable columns={cols} rows={rows} empty="행이 없습니다." />
                  </div>
                </Card>
              </div>
            );
          }}
        </AsyncView>
      </div>
    </DashboardPageLayout>
  );
}
