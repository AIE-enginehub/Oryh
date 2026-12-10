import { zhCN } from "../locales/zh-CN/console";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Fragment, useState } from "react";

import {
  getAging,
  getCustomerStatement,
  getStatementDrift,
  listCustomerStatements,
  type AgingSide,
  type CustomerStatement,
} from "../api/receivables";
import { apiErrorMessage, ListState } from "../components/master-data/ListState";
import { useI18n } from "../i18n";

const z = zhCN.pagesReceivablesViews;

const numberFormat = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function money(value: number | null | undefined): string {
  if (value === null || value === undefined) return "";
  return numberFormat.format(value);
}

function useBucketLabel() {
  const { text } = useI18n();
  return (bucket: string): string => {
    if (bucket === "not_due") return text(z.notDue, "Not due");
    if (bucket === "no_due_date") return text(z.noDueDate, "No due date");
    if (bucket === "credits") return text(z.credits, "Credits");
    if (bucket === "net") return text(z.net, "Net");
    if (bucket.startsWith("over_")) {
      const days = bucket.slice(5);
      return text(z.over(days), `Over ${days} days`);
    }
    return text(z.days(bucket), `${bucket} days`);
  };
}

/**
 * Who owes what, and how late, as of a day: the server's grouping shown as
 * it is. Whom to chase, and whether a write-off still counts, are the
 * workspace's and its agent's (oryh-receivables, oryh-payables).
 */
export function AgingView({ today }: { today: string }) {
  const { text } = useI18n();
  const label = useBucketLabel();
  const [side, setSide] = useState<AgingSide>("receivable");
  const [asOf, setAsOf] = useState(today);
  const [orders, setOrders] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  const withOrders = orders && side === "receivable";
  const aging = useQuery({
    queryKey: ["aging", side, asOf, withOrders],
    queryFn: () => getAging(side, asOf, withOrders),
    placeholderData: keepPreviousData,
  });
  const columns = aging.data ? [...aging.data.buckets, "no_due_date", "credits", "net"] : [];
  const empty = Boolean(aging.data && aging.data.currencies.length === 0);
  const partial = Boolean(aging.data && (aging.data.omitted.length > 0 || aging.data.credits_omitted));

  return (
    <>
      <form className="statement-controls" onSubmit={(event) => event.preventDefault()}>
        <div className="field"><label htmlFor="aging-side">{text(z.side, "Side")}</label>
          <select id="aging-side" value={side} onChange={(event) => { setSide(event.target.value as AgingSide); setOpen(null); }}>
            <option value="receivable">{text(z.receivable, "Receivable (customers)")}</option>
            <option value="payable">{text(z.payable, "Payable (vendors and employees)")}</option>
          </select></div>
        <div className="field"><label htmlFor="aging-as-of">{text(z.asOf, "As of")}</label>
          <input id="aging-as-of" type="date" value={asOf} onChange={(event) => event.target.value && setAsOf(event.target.value)} /></div>
        {side === "receivable" && (
          <label className="statement-check">
            <input type="checkbox" checked={orders} onChange={(event) => setOrders(event.target.checked)} />
            {text(z.includeOrders, "Count orders settled directly (no invoice)")}
          </label>
        )}
      </form>
      {/* what this reader cannot see is said whether or not anything is open,
          so an empty view never reads as "all settled" (FIN-10) */}
      {aging.data && aging.data.omitted.length > 0 && (
        <p className="statement-notice" role="status">{text(z.omitted(aging.data.omitted.join(", ")), `Your access does not cover: ${aging.data.omitted.join(", ")}. They are not in these figures.`)}</p>
      )}
      {aging.data?.credits_omitted && (
        <p className="statement-notice" role="status">{text(z.creditsOmitted, "Your access does not cover payments, so unapplied money and prepayments are not in these figures.")}</p>
      )}
      <ListState
        loading={aging.isPending}
        error={aging.isError ? apiErrorMessage(aging.error) : null}
        empty={empty}
        emptyTitle={partial
          ? text(z.nothingOwedInScope, "Nothing open as of this day in what you can see")
          : text(z.nothingOwed, "Nothing open as of this day")}
        emptyDescription={partial
          ? text(z.nothingOwedInScopeDescription, "Records your access does not cover are not included, so this does not mean everything is settled.")
          : text(z.nothingOwedDescription, "Every issued document is settled.")}
        onRetry={() => void aging.refetch()}
      >
        {aging.data && (
          <>
            {aging.data.currencies.map((block) => (
              <div className="table-scroll" key={block.currency}><table className="data-table statement-table aging-table">
                <caption>{block.currency}</caption>
                <thead><tr>
                  <th>{text(z.party, "Party")}</th>
                  {columns.map((column) => <th key={column} className="figure">{label(column)}</th>)}
                  <th className="figure">{text(z.oldest, "Oldest days past due")}</th>
                </tr></thead>
                <tbody>{block.parties.map((party) => {
                  const key = `${block.currency}:${party.party_type}:${party.party_id}`;
                  return (
                    <Fragment key={key}>
                      <tr>
                        <td>
                          <button className="record-name" type="button" aria-expanded={open === key}
                            onClick={() => setOpen(open === key ? null : key)}>
                            {party.name ?? party.party_id}
                          </button>
                        </td>
                        {columns.map((column) => <td key={column} className="figure">{money(party.totals[column])}</td>)}
                        <td className="figure">{party.oldest_days_past_due ?? ""}</td>
                      </tr>
                      {open === key && party.documents && (
                        <tr className="aging-documents"><td colSpan={columns.length + 2}>
                          <table className="data-table statement-table">
                            <caption>{text(z.documents, "Documents")}</caption>
                            <thead><tr>
                              <th>{text(z.document, "Document")}</th><th>{text(z.date, "Date")}</th><th>{text(z.dueDate, "Due date")}</th>
                              <th>{text(z.status, "Status")}</th><th className="figure">{text(z.billed, "Billed")}</th>
                              <th className="figure">{text(z.settled, "Settled")}</th><th className="figure">{text(z.outstanding, "Outstanding")}</th>
                            </tr></thead>
                            <tbody>{party.documents.map((document) => (
                              <tr key={`${document.type}:${document.id}`}>
                                <td className="mono-cell">{document.number ?? document.type}</td>
                                <td className="mono-cell">{document.date ?? ""}</td>
                                <td className="mono-cell">{document.due_date ?? ""}</td>
                                <td>{document.status ?? ""} <small>{label(document.bucket)}</small></td>
                                <td className="figure">{money(document.billed)}</td>
                                <td className="figure">{money(document.settled)}</td>
                                <td className="figure">{money(document.outstanding)}</td>
                              </tr>
                            ))}</tbody>
                          </table>
                        </td></tr>
                      )}
                    </Fragment>
                  );
                })}</tbody>
                <tfoot><tr>
                  <th>{block.currency}</th>
                  {columns.map((column) => <td key={column} className="figure">{money(block.totals[column])}</td>)}
                  <td />
                </tr></tfoot>
              </table></div>
            ))}
            <p className="statement-basis">{aging.data.basis}</p>
          </>
        )}
      </ListState>
    </>
  );
}

function useStatusLabel() {
  const { text } = useI18n();
  const labels: Record<CustomerStatement["status"], string> = {
    draft: text(z.draft, "Draft"),
    sent: text(z.sent, "Sent"),
    confirmed: text(z.confirmed, "Confirmed"),
    disputed: text(z.disputed, "Disputed"),
    superseded: text(z.superseded, "Superseded"),
  };
  return (status: CustomerStatement["status"]) => labels[status] ?? status;
}

/**
 * Customer statements as they were frozen, and what the book says now. The
 * console never sends, answers or supersedes one: those are recorded steps
 * the agent takes with the person.
 */
export function CustomerStatementsView() {
  const { text } = useI18n();
  const statusLabel = useStatusLabel();
  const [selected, setSelected] = useState<string | null>(null);
  const list = useQuery({ queryKey: ["customer-statements"], queryFn: listCustomerStatements });

  return (
    <>
      <p className="statement-notice final">{text(z.statementsIntro, "A statement is frozen when generated: what it stated never changes. Generating, sending and recording the customer's answer are done by your agent; this view only reads.")}</p>
      <ListState
        loading={list.isPending}
        error={list.isError ? apiErrorMessage(list.error) : null}
        empty={Boolean(list.data && list.data.length === 0)}
        emptyTitle={text(z.noStatements, "No customer statements yet")}
        emptyDescription={text(z.noStatementsDescription, "Ask your agent to generate one for a customer.")}
        onRetry={() => void list.refetch()}
      >
        {list.data && (
          <div className="table-scroll"><table className="data-table statement-table">
            <thead><tr>
              <th>{text(z.number, "Number")}</th><th>{text(z.customer, "Customer")}</th><th>{text(z.period, "Period")}</th>
              <th className="figure">{text(z.opening, "Opening")}</th><th className="figure">{text(z.closing, "Closing")}</th>
              <th>{text(z.status, "Status")}</th><th>{text(z.book, "Book")}</th>
            </tr></thead>
            <tbody>{list.data.map((statement) => (
              <tr key={statement.id}>
                <td><button className="record-name" type="button" onClick={() => setSelected(statement.id)}>{statement.statement_no}</button></td>
                <td>{statement.customer_name ?? statement.customer_id}</td>
                <td className="mono-cell">{statement.period_start} – {statement.period_end}</td>
                <td className="figure">{statement.currency} {money(statement.opening_balance)}</td>
                <td className="figure">{statement.currency} {money(statement.closing_balance)}</td>
                <td>{statusLabel(statement.status)}</td>
                <td>{statement.has_drift === true
                  ? <span className="statement-flag">{text(z.changedSince, "Changed since frozen")}</span>
                  : statement.has_drift === false
                    ? text(z.unchanged, "Unchanged")
                    : <span className="statement-unknown">{text(z.cannotVerify, "Cannot verify: your access does not cover the book behind it")}</span>}</td>
              </tr>
            ))}</tbody>
          </table></div>
        )}
      </ListState>
      {selected && <StatementPanel id={selected} onClose={() => setSelected(null)} />}
    </>
  );
}

function StatementPanel({ id, onClose }: { id: string; onClose: () => void }) {
  const { text } = useI18n();
  const statusLabel = useStatusLabel();
  const statement = useQuery({ queryKey: ["customer-statements", id], queryFn: () => getCustomerStatement(id) });
  const drift = useQuery({ queryKey: ["customer-statements", id, "drift"], queryFn: () => getStatementDrift(id) });
  const data = statement.data;

  return (
    <section className="data-panel statement-ledger" aria-label={text(z.statement, "Customer statement")}>
      <header className="statement-ledger-head">
        <h3>{data?.statement_no ?? ""} <small>{data ? `${data.customer_name ?? ""} ${data.period_start} – ${data.period_end}` : ""}</small></h3>
        <button className="button" type="button" onClick={onClose}>{text(z.close, "Close")}</button>
      </header>
      <ListState
        loading={statement.isPending}
        error={statement.isError ? apiErrorMessage(statement.error) : null}
        empty={false}
        emptyTitle=""
        emptyDescription=""
        onRetry={() => void statement.refetch()}
      >
        {data && (
          <>
            <dl className="statement-totals">
              <div><dt>{text(z.ordersStated, "Orders settled directly")}</dt><dd>{data.includes_orders ? text(z.included, "Included") : text(z.notIncluded, "Not included")}</dd></div>
              <div><dt>{text(z.status, "Status")}</dt><dd>{statusLabel(data.status)}{data.answered_by && <small> {text(z.answeredBy(data.answered_by), `answered by ${data.answered_by}`)}</small>}</dd></div>
              {data.sent_via && <div><dt>{text(z.sent, "Sent")}</dt><dd>{text(z.sentVia(data.sent_via, data.sent_by ?? ""), `${data.sent_via}, by ${data.sent_by ?? ""}`)}</dd></div>}
              {data.superseded_by_id && <div><dt>{text(z.superseded, "Superseded")}</dt><dd>{text(z.supersededBy, "Replaced by a newer statement")}</dd></div>}
            </dl>
            {data.answer && <blockquote className="statement-answer">{data.answer}</blockquote>}
            <div className="table-scroll"><table className="data-table statement-table">
              <thead><tr>
                <th>{text(z.date, "Date")}</th><th>{text(z.reference, "Reference")}</th><th>{text(z.description, "Description")}</th>
                <th>{text(z.dueDate, "Due date")}</th><th className="figure">{text(z.charge, "Charge")}</th>
                <th className="figure">{text(z.credit, "Credit")}</th><th className="figure">{text(z.balance, "Balance")}</th>
              </tr></thead>
              <tbody>
                <tr className="section-row"><td colSpan={6}>{text(z.opening, "Opening")}</td><td className="figure">{money(data.opening_balance)}</td></tr>
                {(data.items ?? []).map((item) => (
                  <tr key={item.line_no}>
                    <td className="mono-cell">{item.occurred_on}</td><td className="mono-cell">{item.reference ?? ""}</td><td>{item.description ?? ""}</td>
                    <td className="mono-cell">{item.due_date ?? ""}</td>
                    <td className="figure">{item.charge ? money(item.charge) : ""}</td><td className="figure">{item.credit ? money(item.credit) : ""}</td>
                    <td className="figure">{money(item.balance_after)}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot><tr><th colSpan={4}>{text(z.closing, "Closing")} {data.currency}</th><td className="figure">{money(data.charged_total)}</td><td className="figure">{money(data.credited_total)}</td><td className="figure">{money(data.closing_balance)}</td></tr></tfoot>
            </table></div>
          </>
        )}
      </ListState>
      {drift.data && (
        <section aria-label={text(z.whatChanged, "What changed in the book since it was frozen")}>
          <h4>{text(z.whatChanged, "What changed in the book since it was frozen")}</h4>
          {!drift.data.has_drift ? (
            <p className="statement-notice final">{text(z.noDrift, "The book still says what was stated.")}</p>
          ) : (
            <>
              <p className="statement-notice" role="status">{text(
                z.frozenNow(money(drift.data.frozen.closing_balance), money(drift.data.now.closing_balance), money(drift.data.difference.closing)),
                `Closing was ${money(drift.data.frozen.closing_balance)} when frozen, ${money(drift.data.now.closing_balance)} now, a difference of ${money(drift.data.difference.closing)}`,
              )}</p>
              {drift.data.added.length > 0 && (
                <table className="data-table statement-table"><caption>{text(z.added, "Records now in the period that were not stated")}</caption>
                  <tbody>{drift.data.added.map((line) => (
                    <tr key={`${line.entity_type}:${line.entity_id}`}>
                      <td className="mono-cell">{line.occurred_on}</td><td className="mono-cell">{line.reference ?? line.entity_type}</td>
                      <td className="figure">{line.charge ? money(line.charge) : money(-line.credit)}</td>
                      <td>{line.recorded_after_generation ? text(z.recordedAfter, "Recorded after generation") : text(z.recordedBefore, "Recorded before generation")}</td>
                    </tr>
                  ))}</tbody></table>
              )}
              {drift.data.removed.length > 0 && (
                <table className="data-table statement-table"><caption>{text(z.removed, "Stated lines no longer in the period")}</caption>
                  <tbody>{drift.data.removed.map((line) => (
                    <tr key={`${line.entity_type}:${line.entity_id}`}>
                      <td className="mono-cell">{line.occurred_on}</td><td className="mono-cell">{line.reference ?? line.entity_type}</td>
                      <td className="figure">{line.charge ? money(line.charge) : money(-line.credit)}</td>
                      <td className="mono-cell">{Object.entries(line.state_now).map(([name, value]) => `${name}: ${String(value)}`).join(", ")}</td>
                    </tr>
                  ))}</tbody></table>
              )}
              {drift.data.changed.length > 0 && (
                <table className="data-table statement-table"><caption>{text(z.changed, "Stated lines whose amount or date changed")}</caption>
                  <tbody>{drift.data.changed.map((line) => (
                    <tr key={`${line.entity_type}:${line.entity_id}`}>
                      <td className="mono-cell">{line.reference ?? line.entity_type}</td>
                      <td>{text(z.was, "Was")} {line.was.occurred_on} {money(line.was.amount)}</td>
                      <td>{text(z.now, "Now")} {line.now.occurred_on} {money(line.now.amount)}</td>
                    </tr>
                  ))}</tbody></table>
              )}
            </>
          )}
          <p className="statement-basis">{drift.data.basis}</p>
        </section>
      )}
    </section>
  );
}
