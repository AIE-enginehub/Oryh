import { useState } from "react";
import { Link } from "react-router-dom";
import { Copy } from "@phosphor-icons/react";
import type { DashboardData } from "../api/client";
import { useI18n } from "../i18n";

type Trial = NonNullable<DashboardData["routing_trial"]>;

export function RoutingTrial({ trial }: { trial: Trial }) {
  const { t, language } = useI18n();
  const [copied, setCopied] = useState("");
  const numbers = ["NW-ROUTE-1", "NW-ROUTE-2"];
  const rows = numbers.map(number => trial.quotes.find(row => row.number === number));
  const [first, second] = rows;
  const assigned = (row: typeof first, version: number) =>
    row?.status === "submitted" && row.amount === 100 && row.currency === "USD" &&
    row.tasks.length === 1 && row.tasks[0].status === "open" &&
    row.tasks[0].recipient && row.tasks[0].rule?.version === version;
  const current = trial.current.version;
  const step = !first && !second && current === 1 ? 1
    : assigned(first, 1) && !second && current === 1 ? 2
    : assigned(first, 1) && !second && current === 2 ? 3
    : 0;
  const changed = assigned(first, 1) && assigned(second, 2) &&
    first?.tasks[0].employee_id !== second?.tasks[0].employee_id;
  const prompt = step === 2 ? t("routeEdit")
    : t("routeSubmit").replaceAll("{number}", numbers[step === 1 ? 0 : 1])
      .replace("{version}", String(current));
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(prompt);
      setCopied(prompt);
    } catch {
      setCopied("manual");
    }
  };
  return (
    <div className="routing-trial">
      <div className="routing-rule">
        <strong>{t("routeCurrent")} · v{current}</strong>
        <span>{trial.current.body}</span>
      </div>
      <div className="routing-pair" aria-live="polite">
        {rows.map((row, index) => (
          <div className="routing-result" key={numbers[index]}>
            {row ? <>
              <Link className="workspace-text-link" to={`/objects/sales_quotation/${encodeURIComponent(row.id)}?kind=builtin&object_type=sales_quotation`}>{row.number}</Link>
              {" · "}{row.currency} {row.amount == null ? t("unpriced") : row.amount.toLocaleString(language)}
              {" · "}{row.status}
              {row.tasks.length === 0 && <strong>{t("routeNoTask")}</strong>}
              {row.tasks.map(task => (
                <div key={task.id}>
                  <strong>{task.recipient ?? task.employee_id} · {task.status}</strong>
                  <details>
                    <summary>{task.rule ? `${t("routeEvidence")} · v${task.rule.version}` : t("routeMissingRule")}</summary>
                    {task.rule && <div>{task.rule.body}</div>}
                    <small>{t("routeTask")} · {task.id}</small>
                  </details>
                </div>
              ))}
            </> : <>{numbers[index]}<strong>{t("routeNoQuote")}</strong></>}
          </div>
        ))}
      </div>
      {step ? <>
        <div className="trial-actions">
          <b>{step} / 3 · {step === 1 ? t("routeFirst") : step === 2 ? t("routeChange") : t("routeNext")}</b>
          <button type="button" className="button primary" onClick={copy}>
            <Copy size={16} aria-hidden />{copied === prompt ? t("routeCopied") : t("routeCopy")}
          </button>
        </div>
        <details key={step} open={copied === "manual" || undefined}>
          <summary>{t("routeShow")}</summary>
          <blockquote>{prompt}</blockquote>
        </details>
      </> : <b>{changed ? t("routeCompared") : t("routeCheck")}</b>}
    </div>
  );
}
