import { StrictMode, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity, ArrowDownRight, ArrowRight, ArrowUpRight, CircleAlert, FileText,
  Fingerprint, GitFork, LayoutDashboard, Link2, Network, ScanSearch, ShieldCheck, ShieldHalf,
  type LucideIcon,
} from "lucide-react";
import "./styles.css";

type Overview = {
  workspace: "fictional";
  metrics: { reports: number; indicators: number; groups: number; linked_reports: number };
  daily_reports: { day: string; count: number }[];
  recent_reports: { reference: string; reported_at: string }[];
  candidate_groups: { number: number; report_count: number; evidence_types: string[] }[];
  preview: { evidence_type: string; report_count: number; references: number[] } | null;
};

const API = "/api/v1/overview";
const BACKUP = "http://127.0.0.1:8501";
const UTC_DAY = new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", timeZone: "UTC" });
const UTC_TIME = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
const INT = new Intl.NumberFormat("en-GB");

function Sidebar() {
  return (
    <aside className="sidebar" aria-label="Workspace navigation">
      <a href="#overview" className="brand">
        <span className="brand-icon"><ShieldHalf size={23} strokeWidth={1.8} /></span>
        <span>ScamGraph <b>BD</b><small>Investigation workspace</small></span>
      </a>
      <nav className="navigation" aria-label="Overview sections">
        <a className="current" href="#overview" aria-current="page"><LayoutDashboard size={17} />Overview</a>
        <a href="#evidence"><Network size={17} />Evidence preview</a>
        <a href="#recent"><FileText size={17} />Recent reports</a>
        <a href="#groups"><GitFork size={17} />Possible campaigns</a>
      </nav>
      <div className="sidebar-bottom">
        <a className="backup-link" href={BACKUP}>Open Streamlit demo <ArrowUpRight size={15} aria-hidden="true" /></a>
      </div>
    </aside>
  );
}

function Action({ title, text, icon: Icon, primary = false, onClick }: {
  title: string; text: string; icon: LucideIcon; primary?: boolean; onClick: () => void;
}) {
  return (
    <button className={primary ? "action primary" : "action"} type="button" onClick={onClick}>
      <span className="action-icon"><Icon size={21} aria-hidden="true" /></span>
      <span><strong>{title}</strong><small>{text}</small></span>
      <ArrowRight className="action-arrow" size={18} aria-hidden="true" />
    </button>
  );
}

function Metric({ title, value, icon: Icon }: { title: string; value: number; icon: LucideIcon }) {
  return (
    <div className="metric">
      <Icon size={17} aria-hidden="true" />
      <div><dt>{title}</dt><dd>{INT.format(value)}</dd></div>
    </div>
  );
}

function Evidence({ preview }: { preview: Overview["preview"] }) {
  return (
    <section className="panel evidence" id="evidence" aria-labelledby="evidence-heading">
      <div className="panel-top">
        <div><h2 id="evidence-heading">Evidence preview</h2>
          <p>{preview ? `${preview.report_count} reports share the same ${preview.evidence_type.toLowerCase()}.`
            : "Shared evidence will appear here as reports are connected."}</p>
        </div>
        {preview && <span className="chip"><Link2 size={13} aria-hidden="true" /> Strong link</span>}
      </div>
      {preview ? (
        <>
          <iframe title="Interactive graph of the masked shared evidence" sandbox="allow-scripts"
            src={`${API}/graph-preview`} />
          <div className="evidence-footer">
            <details>
              <summary>View evidence references</summary>
              <p>{preview.evidence_type}: {preview.references.map((ref) => `#${ref}`).join(", ")}</p>
            </details>
            <span>Shared evidence alone cannot establish common ownership.</span>
          </div>
        </>
      ) : <p className="empty">No eligible links in this workspace yet.</p>}
    </section>
  );
}

function ReportingChart({ days }: { days: Overview["daily_reports"] }) {
  const maximum = Math.max(1, ...days.map(({ count }) => count));
  const ticks = [maximum, Math.round(maximum / 2), 0];
  const total = days.reduce((sum, { count }) => sum + count, 0);
  return (
    <section className="panel activity-panel" aria-labelledby="activity-heading">
      <div className="panel-top">
        <div><h2 id="activity-heading">Reporting activity</h2>
          <p>{days.length ? `Last ${days.length} active days · UTC` : "Daily report counts · UTC"}</p>
        </div><Activity size={19} className="panel-symbol" aria-hidden="true" />
      </div>
      {days.length ? (
        <>
          <div className="chart-total"><strong>{INT.format(total)}</strong><span>reports in view</span></div>
          <div className="chart">
            <div className="chart-scale" aria-hidden="true">{ticks.map((tick, index) => <span key={index}>{tick}</span>)}</div>
            <ol className="chart-bars" aria-label="Reports per active day">
              {days.map(({ day, count }) => {
                const text = UTC_DAY.format(new Date(day));
                return (
                  <li key={day} aria-label={`${text}: ${count} reports`}>
                    <span className={count === maximum ? "bar peak" : "bar"} title={`${text} · ${count} reports`}
                      style={{ height: `${count / maximum * 100}%` }} aria-hidden="true" />
                    <time dateTime={day} aria-hidden="true">{day.slice(8, 10)}</time>
                  </li>
                );
              })}
            </ol>
          </div>
          <p className="chart-caption">{UTC_DAY.format(new Date(days[0].day))} – {UTC_DAY.format(new Date(days.at(-1)!.day))}</p>
        </>
      ) : <p className="empty">There are no dated reports to show.</p>}
    </section>
  );
}

function RecentReports({ reports }: { reports: Overview["recent_reports"] }) {
  return (
    <section className="panel" id="recent" aria-labelledby="recent-heading">
      <div className="panel-top"><div><h2 id="recent-heading">Recent reports</h2><p>Newest first · UTC</p></div>
        <FileText size={18} className="panel-symbol" aria-hidden="true" /></div>
      {reports.length ? <ul className="data-list">
        {reports.map(({ reference, reported_at }) => (
          <li key={reference}>
            <span><FileText size={14} aria-hidden="true" /><strong>{reference}</strong></span>
            <time dateTime={reported_at}>{UTC_DAY.format(new Date(reported_at))} · {UTC_TIME.format(new Date(reported_at))}</time>
          </li>
        ))}
      </ul> : <p className="empty">No fictional reports have been stored.</p>}
    </section>
  );
}

function Groups({ groups }: { groups: Overview["candidate_groups"] }) {
  return (
    <section className="panel" id="groups" aria-labelledby="groups-heading">
      <div className="panel-top"><div><h2 id="groups-heading">Possible campaigns</h2>
        <p>Reports grouped by strong shared evidence</p></div><GitFork size={18} className="panel-symbol" aria-hidden="true" /></div>
      {groups.length ? <ul className="data-list">
        {groups.map(({ number, report_count, evidence_types }) => (
          <li key={number}>
            <span><GitFork size={15} aria-hidden="true" /><span><strong>Group {number}</strong>
              <small>{evidence_types.join(" · ")}</small></span></span>
            <span className="count-tag">{report_count} reports</span>
          </li>
        ))}
      </ul> : <p className="empty">There are no possible campaigns in this workspace.</p>}
    </section>
  );
}

function App() {
  const [view, setView] = useState<Overview | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [destination, setDestination] = useState("Scam Analyzer");
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const request = new AbortController();
    fetch(API, { signal: request.signal, cache: "no-store" })
      .then((response) => {
        if (!response.ok) throw new Error("Workspace unavailable");
        return response.json() as Promise<Overview>;
      })
      .then(setView)
      .catch(() => { if (!request.signal.aborted) setFailed(true); });
    return () => request.abort();
  }, [attempt]);

  function openWorkflow(page: string) {
    setDestination(page);
    dialog.current?.showModal();
  }

  return (
    <div className="app-shell">
      <a href="#main" className="skip-link">Skip to content</a>
      <Sidebar />
      <div className="workspace" id="overview">
        <header className="topbar"><span>Workspace <ArrowDownRight size={13} aria-hidden="true" /> <strong>Overview</strong></span>
          <span className="workspace-status"><i aria-hidden="true" /> Fictional demo <span>·</span> Local workspace</span>
        </header>
        <main id="main" className="content">
          <div className="page-heading">
            <h1>Investigation overview</h1>
            <p>Check suspicious messages, verify where you’re sending money, and see how reports connect.</p>
          </div>
          <section className="actions" aria-label="Start an investigation">
            <Action title="Check a suspicious message" text="See warning signs and why they matter" icon={ScanSearch}
              onClick={() => openWorkflow("Scam Analyzer")} primary />
            <Action title="Verify before paying" text="Check an identifier against past reports" icon={ShieldCheck}
              onClick={() => openWorkflow("Verify Before Paying")} />
          </section>
          {failed ? (
            <section className="panel notice" role="alert"><CircleAlert size={20} aria-hidden="true" />
              <div><h2>Workspace unavailable</h2><p>Start the local Overview server with its fictional database, then retry.</p></div>
              <button type="button" onClick={() => { setFailed(false); setAttempt((value) => value + 1); }}>Retry</button>
            </section>
          ) : view ? (
            <>
              <dl className="metrics" aria-label="Fictional workspace totals">
                <Metric title="Reports stored" value={view.metrics.reports} icon={FileText} />
                <Metric title="Distinct indicators" value={view.metrics.indicators} icon={Fingerprint} />
                <Metric title="Reports with strong links" value={view.metrics.linked_reports} icon={Link2} />
                <Metric title="Possible campaigns" value={view.metrics.groups} icon={GitFork} />
              </dl>
              <div className="work-grid">
                <Evidence preview={view.preview} />
                <ReportingChart days={view.daily_reports} />
              </div>
              <div className="work-grid">
                <RecentReports reports={view.recent_reports} />
                <Groups groups={view.candidate_groups} />
              </div>
            </>
          ) : <div className="panel notice" role="status"><Activity size={19} aria-hidden="true" /> Loading fictional workspace…</div>}
        </main>
      </div>
      <dialog ref={dialog} aria-labelledby="workflow-title" aria-describedby="workflow-description">
        <h2 id="workflow-title">Open {destination}</h2>
        <p id="workflow-description">This workflow is available in the existing Streamlit demo. Open it and select <strong>{destination}</strong> in the sidebar.</p>
        <form method="dialog" className="dialog-actions">
          <button type="submit">Back</button>
          <a href={BACKUP} className="continue">Open Streamlit demo <ArrowUpRight size={15} aria-hidden="true" /></a>
        </form>
      </dialog>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
