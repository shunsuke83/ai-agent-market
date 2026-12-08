import { useMemo, useState } from "react";
import { Alert, Badge, Text } from "@genonai/admin-design-system";
import { IS_INTERNAL } from "../config";
import type { NoticeDetail, RfpAnalysisBody, StrategyReview } from "../data/types";

const DRAFT_LABELS = [
  ["intent", "발주처 의도"],
  ["win_themes", "승부 테마"],
  ["risks", "리스크"],
  ["questions", "발주처 질의"],
  ["decisions", "결정 필요"],
  ["participation", "공동수급·하도급"],
] as const;

type Props = {
  notice: NoticeDetail;
  analysis: RfpAnalysisBody;
  review?: StrategyReview | null;
};

export default function StrategyOpsPanel({ notice, analysis, review }: Props) {
  const draft = analysis.company_strategy?.draft;
  const needs = draft?.needs_confirm ?? draft?.decisions ?? [];
  const [cleared, setCleared] = useState<Set<string>>(
    () => new Set(review?.cleared_needs ?? []),
  );
  const [confirmer, setConfirmer] = useState(review?.confirmer ?? "");
  const [notes, setNotes] = useState(review?.notes ?? "");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [localReview, setLocalReview] = useState<StrategyReview | null>(review ?? null);

  const remaining = useMemo(
    () => needs.filter((n) => !cleared.has(n)),
    [needs, cleared],
  );
  const confirmed = localReview?.status === "confirmed";

  function toggle(item: string) {
    if (confirmed) return;
    setCleared((prev) => {
      const next = new Set(prev);
      if (next.has(item)) next.delete(item);
      else next.add(item);
      return next;
    });
  }

  function exportJson() {
    const payload = {
      id: notice.id,
      title: notice.title,
      org: notice.org,
      exported_at: new Date().toISOString(),
      company_strategy: analysis.company_strategy,
      disqualify_rules: analysis.disqualify_rules ?? [],
      strategy_review: localReview,
      checks: analysis.checks,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: "application/json;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `strategy-${notice.id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function confirm() {
    setErr(null);
    setMsg(null);
    if (!IS_INTERNAL) {
      setErr("전략 확정은 내부 사이트에서만 가능합니다.");
      return;
    }
    if (remaining.length) {
      setErr("확인 필요 항목이 남아 있으면 확정할 수 없습니다.");
      return;
    }
    const name = confirmer.trim();
    if (!name) {
      setErr("확인자 이름을 입력하세요.");
      return;
    }
    setBusy(true);
    try {
      const res = await fetch(`/api/strategy-reviews/${encodeURIComponent(notice.id)}`, {
        method: "POST",
        headers: { "content-type": "application/json", accept: "application/json" },
        body: JSON.stringify({
          confirmer: name,
          notes: notes.trim() || null,
          needs_confirm: needs,
          cleared_needs: [...cleared],
        }),
      });
      const data = (await res.json()) as {
        error?: string;
        message?: string;
        remaining?: string[];
        confirmer?: string;
        confirmed_at?: string;
        status?: string;
        cleared_needs?: string[];
        notes?: string | null;
      };
      if (!res.ok) {
        setErr(data.message || data.error || `HTTP ${res.status}`);
        return;
      }
      setLocalReview({
        status: data.status ?? "confirmed",
        confirmer: data.confirmer ?? name,
        confirmed_at: data.confirmed_at ?? new Date().toISOString(),
        cleared_needs: data.cleared_needs ?? [...cleared],
        notes: data.notes ?? (notes.trim() || null),
      });
      setMsg("전략 초안을 확정했습니다.");
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  if (!draft) return null;

  return (
    <div className="strategy-ops" style={{ display: "grid", gap: 10 }}>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
        <Text as="h3" variant="heading">
          전략 검토·내보내기
        </Text>
        {confirmed ? <Badge tone="success">확정</Badge> : <Badge tone="warning">초안</Badge>}
      </div>

      <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
        <button type="button" onClick={exportJson}>
          JSON 내보내기
        </button>
        <button type="button" onClick={() => window.print()}>
          인쇄(PDF)
        </button>
      </div>

      {needs.length ? (
        <div style={{ display: "grid", gap: 6 }}>
          <Text as="h4" variant="heading">
            확인 필요
          </Text>
          <Text variant="muted">모두 체크하고 확인자를 남겨야 확정됩니다.</Text>
          <ul style={{ margin: 0, paddingLeft: 0, listStyle: "none", display: "grid", gap: 6 }}>
            {needs.map((item) => (
              <li key={item}>
                <label style={{ display: "flex", gap: 8, alignItems: "flex-start" }}>
                  <input
                    type="checkbox"
                    checked={cleared.has(item)}
                    disabled={confirmed}
                    onChange={() => toggle(item)}
                  />
                  <span>{item}</span>
                </label>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <div style={{ display: "grid", gap: 8, maxWidth: 420 }}>
        <label style={{ display: "grid", gap: 4 }}>
          <Text variant="muted">확인자</Text>
          <input
            value={confirmer}
            disabled={confirmed}
            onChange={(e) => setConfirmer(e.target.value)}
            placeholder="이름"
          />
        </label>
        <label style={{ display: "grid", gap: 4 }}>
          <Text variant="muted">메모</Text>
          <textarea
            value={notes}
            disabled={confirmed}
            onChange={(e) => setNotes(e.target.value)}
            rows={2}
          />
        </label>
        <button
          type="button"
          disabled={busy || confirmed || remaining.length > 0 || !confirmer.trim()}
          onClick={() => void confirm()}
        >
          {confirmed ? "확정됨" : busy ? "저장 중…" : "전략 확정"}
        </button>
      </div>

      {confirmed && localReview ? (
        <Alert tone="success" title="확정 기록">
          {localReview.confirmer} · {(localReview.confirmed_at ?? "").replace("T", " ").slice(0, 19)}
        </Alert>
      ) : null}
      {err ? (
        <Alert tone="danger" title="확정 불가">
          {err}
        </Alert>
      ) : null}
      {msg ? (
        <Alert tone="success" title="완료">
          {msg}
        </Alert>
      ) : null}

      <div className="strategy-print-blocks" style={{ display: "grid", gap: 10 }}>
        {DRAFT_LABELS.map(([key, label]) => {
          const rows = draft[key] ?? [];
          if (!rows.length) return null;
          return (
            <div key={key}>
              <Text as="h4" variant="heading">
                {label}
              </Text>
              <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>
                {rows.map((line, i) => (
                  <li key={i}>{line}</li>
                ))}
              </ul>
            </div>
          );
        })}
      </div>
    </div>
  );
}
