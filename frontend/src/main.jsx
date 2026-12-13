import React, { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const NAV = [
  ["workspace", "Cases", "▤"], ["approvals", "Approvals", "◇"],
  ["insights", "Insights", "▥"], ["knowledge", "Knowledge", "▧"],
];
const label = value => (value || "unknown").replaceAll("_", " ");
const money = value => new Intl.NumberFormat("en-US", {
  style: "currency", currency: "USD", maximumFractionDigits: 4, minimumFractionDigits: 2,
}).format(value || 0);

function Tag({ value }) {
  return <span className={"tag " + String(value).replaceAll("_", "-")}>{label(value)}</span>;
}

function Blank({ children }) {
  return <p className="empty">{children}</p>;
}

function MarkdownView({ text }) {
  return <div className="record-text">{text.split("\n").map((line, i) => {
    if (line.startsWith("## ")) return <h3 key={i}>{line.slice(3)}</h3>;
    if (line.startsWith("# ") || !line.trim()) return null;
    return <p key={i} className={line.startsWith("- ") ? "record-item" : ""}>
      {line.startsWith("- ") ? line.slice(2) : line}
    </p>;
  })}</div>;
}

function App() {
  const [actor, setActor] = useState(() => sessionStorage.getItem("triage-role") || "requester-1");
  const [screen, setScreen] = useState("workspace");
  const [users, setUsers] = useState([]);
  const [clock, setClock] = useState("");
  const [cases, setCases] = useState([]);
  const [selected, select] = useState(null);
  const [details, setDetails] = useState(null);
  const [notes, setNotes] = useState("");
  const [messages, setMessages] = useState([]);
  const [events, setEvents] = useState([]);
  const [delivery, setDelivery] = useState({ prds: [], tickets: [], prs: [], conflicts: [] });
  const [artifact, setArtifact] = useState("");
  const [approvals, setApprovals] = useState([]);
  const [insights, setInsights] = useState(null);
  const [evaluations, setEvaluations] = useState(null);
  const [query, setQuery] = useState("");
  const [matches, setMatches] = useState([]);
  const [message, setMessage] = useState("");
  const [title, setTitle] = useState("");
  const [creating, setCreating] = useState(false);
  const [tab, setTab] = useState("record");
  const [banner, setBanner] = useState("");
  const [busy, setBusy] = useState(false);
  const [playbook, setPlaybook] = useState("");
  const [version, setVersion] = useState("");
  const current = users.find(user => user.id === actor);
  const isAdmin = current?.role === "admin";

  const api = useCallback(async (path, options = {}) => {
    const response = await fetch("/api" + path, {
      ...options,
      headers: { "X-User": actor, ...(options.body ? { "Content-Type": "application/json" } : {}), ...options.headers },
    });
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(typeof data.detail === "string" ? data.detail : "Request failed (" + response.status + ")");
    }
    return response.headers.get("content-type")?.includes("json") ? response.json() : response.text();
  }, [actor]);

  const refresh = useCallback(async () => {
    const [people, sim, rows, reviews, metrics] = await Promise.all([
      api("/users"), api("/clock"), api("/cases"), api("/approvals"), api("/insights"),
    ]);
    setUsers(people); setClock(sim.time); setCases(rows); setApprovals(reviews); setInsights(metrics);
    select(id => rows.some(row => row.id === id) ? id : rows[0]?.id || null);
  }, [api]);

  const refreshCase = useCallback(async () => {
    if (!selected) return;
    const root = "/cases/" + selected;
    const [currentCase, history, record, timeline, prds, tickets, prs, conflicts] = await Promise.all([
      api(root), api(root + "/messages"), api(root + "/case.md"), api(root + "/timeline"),
      api(root + "/prd"), api(root + "/tickets"), api(root + "/prs"), api(root + "/conflicts"),
    ]);
    setDetails(currentCase); setMessages(history); setNotes(record); setEvents(timeline);
    setDelivery({ prds, tickets, prs, conflicts });
  }, [api, selected]);

  useEffect(() => {
    refresh().catch(error => setBanner(error.message));
    const timer = setInterval(() => refresh().catch(error => setBanner(error.message)), 6000);
    return () => clearInterval(timer);
  }, [refresh]);

  useEffect(() => {
    setDetails(null); setNotes(""); setMessages([]); setEvents([]); setArtifact("");
    if (!selected) return;
    const controller = new AbortController();
    const update = () => refreshCase().catch(error => !controller.signal.aborted && setBanner(error.message));
    update();
    async function subscribe() {
      let cursor = 0;
      try {
        const response = await fetch("/api/cases/" + selected + "/events", {
          headers: { "X-User": actor }, signal: controller.signal,
        });
        if (!response.ok || !response.body) return;
        const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
        let pending = "";
        while (!controller.signal.aborted) {
          const { value, done } = await reader.read();
          if (done) return;
          pending += value;
          const last = pending.lastIndexOf("\n\n");
          if (last < 0) continue;
          const batch = pending.slice(0, last);
          pending = pending.slice(last + 2);
          const ids = [...batch.matchAll(/^id: (\d+)$/gm)].map(match => Number(match[1]));
          const next = Math.max(cursor, ...ids);
          if (next > cursor) {
            cursor = next;
            await update();
          }
        }
      } catch (error) { if (!controller.signal.aborted) setBanner(error.message); }
    }
    subscribe();
    return () => controller.abort();
  }, [selected, actor, refreshCase]);

  useEffect(() => {
    if (screen === "insights" && current && current.role !== "requester") {
      api("/evaluations").then(setEvaluations).catch(() => setEvaluations(null));
    }
  }, [api, screen, current?.role]);

  async function action(operation) {
    setBusy(true); setBanner("");
    try { await operation(); await refresh(); if (selected) await refreshCase(); }
    catch (error) { setBanner(error.message); }
    finally { setBusy(false); }
  }

  function send(event) {
    event.preventDefault();
    const text = message.trim();
    if (!text) return;
    action(async () => {
      if (creating || !selected) {
        const row = await api("/cases", { method: "POST", body: JSON.stringify({ title: title.trim() || text.slice(0, 100), text }) });
        select(row.id); setCreating(false); setTitle("");
      } else {
        await api("/cases/" + selected + "/messages", { method: "POST", body: JSON.stringify({ text }) });
      }
      setMessage("");
    });
  }

  function approve(row, approved) {
    action(() => api("/approvals/" + row.id, { method: "POST", body: JSON.stringify({ approved, comment: "" }) }));
  }

  const pending = approvals.filter(row => row.status === "pending");
  const record = details || cases.find(row => row.id === selected);
  const waiting = record?.waiting_on;
  const caseApprovals = pending.filter(row => row.case_id === selected);

  function approvalCard(row) {
    const canDecide = isAdmin || current?.role === row.required_role;
    const proposal = JSON.parse(row.payload);
    return <article className="approval-card" key={row.id}>
      <div><h3>{label(row.kind)}</h3><p>Approval {row.id} · {label(row.required_role)}</p></div>
      <Tag value={row.status} />
      <details className="proposal"><summary>Review proposed action</summary><pre>{JSON.stringify(proposal.args, null, 2)}</pre></details>
      {canDecide && row.status === "pending" && <div className="approval-actions">
        <button disabled={busy} onClick={() => approve(row, false)}>Reject</button>
        <button className="primary" disabled={busy} onClick={() => approve(row, true)}>Approve</button>
      </div>}
    </article>;
  }

  return <div className="app">
    <aside className="rail">
      <div className="brand"><span className="mark">T</span><div><strong>Triage OS</strong><small>Collections operations</small></div></div>
      <nav aria-label="Workspace">
        {NAV.map(([id, name, icon]) => <button key={id} className={screen === id ? "active" : ""}
          onClick={() => { setScreen(id); setBanner(""); }}>{<span aria-hidden="true">{icon}</span>}{name}
          {id === "approvals" && pending.length > 0 && <b>{pending.length}</b>}</button>)}
      </nav>
      <div className="rail-foot"><span className="dot" /> Local workspace</div>
    </aside>
    <main className="main">
      <header className="top"><div><p className="context">Workspace / {NAV.find(([id]) => id === screen)?.[1]}</p>
        <h1>{NAV.find(([id]) => id === screen)?.[1]}</h1></div>
      <div className="controls"><div className="sim"><span>Simulated time</span><strong>{clock ? clock.slice(0, 16).replace("T", " ") + " IST" : "–"}</strong></div>
      {isAdmin && <button className="quiet" disabled={busy} onClick={() => action(() => api("/clock", {
        method: "POST", body: JSON.stringify({ hours: 24 }),
      }))}>+1 day</button>}
      <label className="role">View as<select value={actor} onChange={event => {
        sessionStorage.setItem("triage-role", event.target.value); setActor(event.target.value); select(null);
      }}>{users.map(user => <option key={user.id} value={user.id}>{user.name} · {label(user.role)}</option>)}</select></label></div></header>
      {banner && <div className="error" role="alert">{banner}</div>}
      {screen === "workspace" && <div className="workspace">
        <section className="case-list">
          <div className="section-head"><h2>Cases</h2><button className="primary" onClick={() => {
            setCreating(true); setMessage(""); setTitle("");
          }}>New case</button></div>
          {cases.length === 0 && <Blank>No cases yet.</Blank>}
          {cases.map(row => <button className={"case-row " + (row.id === selected && !creating ? "selected" : "")}
            onClick={() => { select(row.id); setCreating(false); setMessage(""); }} key={row.id}>
            <strong>{row.title}</strong><span>{label(row.phase)} <Tag value={row.status} /></span>
          </button>)}
        </section>
        <section className="conversation">
          <div className="section-head conversation-head"><div><p className="context">Collections Ops Console</p>
            <h2>{creating || !record ? "Describe an issue" : record.title}</h2></div>
            {record && !creating && <Tag value={record.status} />}</div>
          <div className="transcript">
            {creating || !record ? <Blank>Include what you expected, what happened, and an example if you have one.</Blank>
              : messages.map((item, index) => <article className={"message " + item.role} key={index}>
                <h3>{item.role === "agent" ? "Triage Agent" : "Requester"}</h3><div>{item.text}</div>
              </article>)}
            {busy && <p className="working" role="status">Submitting to the Triage Agent…</p>}
          </div>
          {caseApprovals.length > 0 && !creating && <div className="inline-approvals">{caseApprovals.map(approvalCard)}</div>}
          {record?.phase === "validation" && (isAdmin || record.requester_id === actor) && !creating &&
            <div className="inline-approvals validation"><strong>Does the outcome address your report?</strong>
              {[false, true].map(approved => <button key={String(approved)} className={approved ? "primary" : ""}
                onClick={() => action(() => api("/cases/" + selected + "/validate", { method: "POST",
                  body: JSON.stringify({ approved, comment: approved ? "Confirmed by requester" : "Still broken" }),
                }))}>{approved ? "Confirm resolution" : "Still broken"}</button>)}</div>}
          {record?.status !== "closed" || creating ? <form className="composer" onSubmit={send}>
            {(creating || !record) && <input value={title} onChange={event => setTitle(event.target.value)}
              aria-label="Case title" placeholder="Case title" maxLength={140} />}
            <textarea value={message} onChange={event => setMessage(event.target.value)} rows={3}
              aria-label="Case message" placeholder={creating || !record ? "What is happening?" : "Reply to the Triage Agent"}
              disabled={busy || !creating && (waiting === "approval" || waiting === "conflict")} maxLength={3000} />
            <button className="primary" disabled={busy || !message.trim() || !creating && ["approval", "conflict"].includes(waiting)}>
              {creating || !record ? "Create case" : "Send reply"}</button>
          </form> : (isAdmin || record.requester_id === actor) && <form className="composer" onSubmit={event => {
            event.preventDefault(); action(async () => {
              await api("/cases/" + selected + "/reopen", { method: "POST", body: JSON.stringify({ text: message.trim() }) });
              setMessage("");
            });
          }}><textarea rows={2} aria-label="Reopen reason" placeholder="Describe what is still broken" value={message}
            onChange={event => setMessage(event.target.value)} /><button disabled={!message.trim() || busy}>Reopen case</button></form>}
        </section>
        <aside className="case-detail">
          <div className="section-head"><h2>Case details</h2></div>
          <div className="tabs">{[["record", "Record"], ["timeline", "Timeline"], ["delivery", "Delivery"]].map(([id, name]) =>
            <button className={id === tab ? "chosen" : ""} key={id} onClick={() => setTab(id)}>{name}</button>)}</div>
          {creating || !record ? <Blank>Select a case to view its details.</Blank> : tab === "record" ? <MarkdownView text={notes} />
            : tab === "timeline" ? <ol className="timeline">{events.slice().reverse().map(event => <li key={event.id}>
              <strong>{label(event.type)}</strong><span>{event.actor} · event {event.id}</span>
              {event.payload.reason && <p>{event.payload.reason}</p>}
            </li>)}</ol> : <div className="delivery">
              {delivery.prds.length > 0 && <details><summary>PRD v{delivery.prds.at(-1).version} · {delivery.prds.at(-1).status}</summary>
                <MarkdownView text={delivery.prds.at(-1).markdown} /></details>}
              {delivery.tickets.map(ticket => <article key={ticket.id}><h3>{ticket.title}</h3><Tag value={ticket.status} />
                <p>{ticket.blocker || ticket.description}</p></article>)}
              {delivery.prs.map(pr => <article key={pr.id}><h3>{pr.title}</h3><Tag value={pr.status} />
                <p>PR {pr.id} · {pr.commit_sha.slice(0, 8)}</p>
                {[["Diff", pr.diff_artifact], ["Tests", pr.test_artifact]].filter(([, id]) => id).map(([name, id]) =>
                  <button key={name} onClick={() => action(async () =>
                    setArtifact(await api("/cases/" + selected + "/artifacts/" + id)))}>{name}</button>)}</article>)}
              {delivery.conflicts.map(conflict => <article key={conflict.id}><h3>Requirement conflict {conflict.id}</h3>
                <Tag value={conflict.status} /><p>{conflict.alternative}</p></article>)}
              {Object.values(delivery).every(rows => !rows.length) && <Blank>No delivery records yet.</Blank>}
              {artifact && <details open><summary>Evidence artifact</summary><pre>{artifact}</pre></details>}
            </div>}
        </aside>
      </div>}
      {screen === "approvals" && <section className="content"><div className="section-head"><h2>Review queue</h2></div>
        {approvals.length ? approvals.map(approvalCard) : <Blank>No approval requests yet.</Blank>}</section>}
      {screen === "insights" && <section className="content"><div className="section-head"><h2>Model usage</h2></div>
        <div className="metrics">{[
          ["Estimated spend", money(insights?.cost_nanos / 1e9)], ["Global limit", money(Number(insights?.global_cap_usd))],
          ["Model calls", insights?.calls ?? "–"], ["Reserved spend", money(insights?.reserved_nanos / 1e9)],
        ].map(([name, value]) => <article key={name}><span>{name}</span><strong>{value}</strong></article>)}</div>
        {evaluations && <><h2>Evaluation results</h2><p>{evaluations.correct_classifications} of {evaluations.evaluated_cases}
          {" "}classified correctly · {evaluations.completed_resolution_paths} complete resolution paths</p></>}
      </section>}
      {screen === "knowledge" && <section className="content">
        <div className="section-head"><h2>Search product knowledge</h2></div>
        <form className="knowledge-search" onSubmit={event => {
          event.preventDefault(); action(async () => setMatches(await api("/knowledge?q=" + encodeURIComponent(query))));
        }}><input aria-label="Knowledge query" value={query} onChange={event => setQuery(event.target.value)}
          placeholder="Search calling hours, templates, or past cases" />
          <button className="primary" disabled={busy || !query.trim()}>Search</button></form>
        {matches.map((row, index) => <article className="knowledge-result" key={row.source + index}>
          <Tag value={row.authority} /><h3>{row.source}</h3><p>{row.excerpt}</p></article>)}
        {isAdmin && <div className="playbook"><h2>Edit a playbook</h2>
          <div className="knowledge-search"><select aria-label="Playbook" value={version} onChange={event => {
            setVersion(event.target.value);
            if (event.target.value) action(async () => setPlaybook(await api("/playbooks/" + event.target.value)));
            else setPlaybook("");
          }}><option value="">Choose playbook</option>{["intake", "bug_investigation", "fix_attempt", "validation", "prd_discovery"]
            .map(name => <option value={name} key={name}>{label(name)}</option>)}</select></div>
          {version && <><textarea rows={12} aria-label="Playbook content" value={playbook}
            onChange={event => setPlaybook(event.target.value)} /><button className="primary" disabled={busy || !playbook}
            onClick={() => action(() => api("/playbooks/" + version, { method: "PUT", body: JSON.stringify({ markdown: playbook }) }))}>
            Save playbook</button></>}</div>}
      </section>}
    </main>
  </div>;
}

createRoot(document.getElementById("root")).render(<App />);
