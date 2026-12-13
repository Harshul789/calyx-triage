import React, { useEffect, useId, useRef, useState } from "react";
import { Badge, Button, Empty, Icon, Link, Tabs, useRouter } from "./ui.jsx";
import { plainReply } from "./plainText.js";
import { EXAMPLES, canDecide, demoTime, hasCaseFile } from "./workspace.js";

function readRemovedChats(key) {
  try {
    const ids = JSON.parse(localStorage.getItem(key) || "[]");
    return Array.isArray(ids) ? ids : [];
  } catch {
    return [];
  }
}

function RecentChats({ state, actor, active, newChat }) {
  const key = "calyx-removed-chats:" + actor;
  const [removed, setRemoved] = useState(() => readRemovedChats(key));
  const [lastRemoved, setLastRemoved] = useState(null);
  const [showFiles, setShowFiles] = useState(false);
  const label = showFiles ? "Case files" : "Recent chats";
  const rows = state.cases.filter(record => showFiles ? hasCaseFile(record) : !removed.includes(record.id))
    .toSorted((a, b) => b.updated - a.updated).slice(0, 10);
  function updateRemoved(id, hide) {
    const ids = new Set([...removed, ...readRemovedChats(key)]);
    if (hide) ids.add(id);
    else ids.delete(id);
    const next = [...ids];
    try { localStorage.setItem(key, JSON.stringify(next)); } catch { /* Keep the current view usable. */ }
    setRemoved(next);
    setLastRemoved(hide ? id : null);
  }
  return <aside className="panel recent-chats" aria-label="Workspace history">
    <div className="panel-title">
      <Button to={newChat ? undefined : "/start"} onClick={newChat && (() => {
        setShowFiles(false);
        newChat();
      })}><Icon name="plus" /> New chat</Button>
    </div>
    <div className="history-switch" role="group" aria-label="History view">
      <button type="button" aria-pressed={!showFiles} onClick={() => setShowFiles(false)}>Recent chats</button>
      <button type="button" aria-pressed={showFiles} onClick={() => setShowFiles(true)}>Case files</button>
    </div>
    {rows.length ? <nav className="recent-list" aria-label={label}>
      {rows.map(record => <div className="recent-entry" key={record.id}>
        <Link to={(showFiles ? "/cases/" : "/workspace/") + record.id} className="recent-row"
          aria-current={!showFiles && active === record.id ? "page" : undefined}>
          <div><small>{record.id.slice(0, 8)}</small>
            <Badge tone={record.phase === "closed" ? "green" : "neutral"}>
              {record.phase === "closed" ? "Closed" : hasCaseFile(record) ? record.type : "Intake"}
            </Badge>
          </div>
          <strong>{record.title}</strong><small>{record.waitingText}</small>
        </Link>
        {!showFiles && <button type="button" className="icon-button remove-chat"
          aria-label={"Delete chat: " + record.title} title="Remove from recent chats"
          onClick={() => updateRemoved(record.id, true)}><Icon name="trash" size={16} /></button>}
      </div>)}
    </nav> : <Empty title={showFiles ? "No case files yet" : "No recent chats"} />}
    {!showFiles && lastRemoved && <div className="chat-removal">
      <span role="status">Chat removed from this list.</span>
      <button className="text-link" type="button" onClick={() => updateRemoved(lastRemoved, false)}>Undo</button>
    </div>}
  </aside>;
}

export function Start({ state, actor, dispatch }) {
  const { navigate } = useRouter();
  const [text, setText] = useState("");
  const prompt = useRef(null);
  const submitted = useRef(false);
  async function submit(event) {
    event.preventDefault();
    if (!text.trim() || submitted.current) return;
    submitted.current = true;
    const result = await dispatch({ type: "start", actor, text });
    if (result) navigate("/workspace/" + result.id);
    else submitted.current = false;
  }
  return <main className="app-width workspace-page workspace-grid" id="main">
    <RecentChats state={state} actor={actor} newChat={() => { setText(""); prompt.current.focus(); }} />
    <section className="panel conversation intake-panel" aria-labelledby="start-title">
      <header className="panel-title chat-header"><h1 id="start-title">New chat</h1></header>
      <div className="intake-body">
        <p>Describe what happened in your own words. Calyx will gather the details and guide the next step.</p>
        <div className="example-chips" aria-label="Example reports">
          {EXAMPLES.map(example => <button type="button" onClick={() => { setText(example.text); prompt.current.focus(); }}
            key={example.id}>{example.label}</button>)}
        </div>
      </div>
      <div className="chat-composer">
        <form className="start-form" onSubmit={submit}>
          <label className="sr-only" htmlFor="report">Describe the issue</label>
          <textarea id="report" ref={prompt} rows={3} value={text} maxLength={1800} onChange={event => setText(event.target.value)}
            aria-describedby="start-hint" placeholder="Describe what happened, what you expected, and an example if you have one…" />
          <div><small id="start-hint">Type a report or select an example to start.</small>
            <Button type="submit" disabled={!text.trim()}>Start <Icon name="arrow" /></Button></div>
        </form>
      </div>
    </section>
  </main>;
}

function AgentActivity({ entries, running }) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  if (!entries.length && !running) return null;
  return <div className="agent-activity">
    <Button className="agent-activity-trigger" variant="secondary" aria-expanded={open} aria-controls={panelId}
      onClick={() => setOpen(value => !value)}>Agent activity <Icon name="chevron" size={14} /></Button>
    <div id={panelId} className="agent-activity-panel" role="region" aria-label="Agent activity" hidden={!open}>
      {entries.length ? <ol aria-label="Recent agent activity">
        {entries.map(entry => <li key={entry.id}>
          <strong>{entry.title}</strong>
          {entry.detail && <p>{plainReply(entry.detail)}</p>}
          {entry.sources?.length > 0 && <ul>{entry.sources.map(source => <li key={source}>{source}</li>)}</ul>}
        </li>)}
      </ol> : <p className="muted">Waiting for the first update…</p>}
    </div>
  </div>;
}

export function Conversation({ record, actor, dispatch, action, workspace = false }) {
  const [reply, setReply] = useState("");
  const stream = useRef(null);
  const previous = useRef(0);
  useEffect(() => {
    if (record.messages.length > previous.current) {
      stream.current?.scrollTo({ top: stream.current.scrollHeight, behavior: "instant" });
    }
    previous.current = record.messages.length;
  }, [record.messages.length]);
  const canReply = record.waiting === "requester";
  async function send(event) {
    event.preventDefault();
    if (!canReply || !reply.trim()) return;
    const result = await dispatch({ type: "reply", actor, caseId: record.id, text: reply });
    if (result) setReply("");
  }
  return <section className="conversation panel" aria-labelledby="conversation-heading">
    <header className="panel-title chat-header">
      <div>{workspace ? <><p className="eyebrow">Connected workspace</p>
        <h1 id="conversation-heading">{record.title}</h1></> : <h2 id="conversation-heading">Conversation</h2>}
        <p>{record.waitingText}</p></div>
      {workspace && hasCaseFile(record) && <Button to={"/cases/" + record.id} variant="secondary">Open in Case Room <Icon name="arrow" /></Button>}
    </header>
    <div className="messages" ref={stream} role="log" aria-label="Case messages">
      {record.messages.map((entry, index) => <article key={index} className={"message " + entry.role}>
        <span className={"message-avatar " + entry.role} aria-hidden="true">{entry.role === "agent" ? "C" : (entry.profile || record.ownerProfile)?.initials}</span>
        <div className="message-body">
          <strong>{entry.role === "agent" ? "Calyx" : (entry.profile || record.ownerProfile)?.name || "Requester"}</strong>
          <p>{entry.role === "agent" ? plainReply(entry.text) : entry.text}</p>
        </div>
      </article>)}
      {record.waiting === "agent" && <div className="thinking" role="status">
        Waiting for Gemini…</div>}
      {record.escalationReason && <div className="chat-stop" role="status">
        <strong>Gemini stopped this investigation</strong>
        <p>Recorded reason: {record.escalationReason}</p>
      </div>}
    </div>
    <AgentActivity entries={record.activity} running={record.waiting === "agent"} />
    {action && <div className="conversation-action">{action}</div>}
    <form className="reply-form" onSubmit={send}>
      <label htmlFor="reply" className="sr-only">Reply to Calyx</label>
      <textarea id="reply" rows={2} value={reply} maxLength={1000} onChange={event => setReply(event.target.value)}
        placeholder={canReply ? "Reply to Calyx…" : record.phase === "closed" ? "This case is closed" : "Replies are available when the case is waiting on you"}
        disabled={!canReply} />
      <Button type="submit" disabled={!canReply || !reply.trim()}>Send <Icon name="send" size={15} /></Button>
    </form>
  </section>;
}

export function ApprovalDetail({ approval, record, actor, dispatch, inline = false, children }) {
  const [comment, setComment] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const reviewer = approval.reviewerName;
  const statusLabels = { pending: "Pending", approved: "Approved · processing", executed: "Completed", failed: "Action failed", rejected: "Rejected" };
  async function decide(approved) {
    setSubmitting(true);
    const result = await dispatch({ type: "decide", approvalId: approval.id, approved, actor, comment });
    if (!result) setSubmitting(false);
  }
  return <article className={"approval-detail " + (inline ? "inline" : "panel")}>
    <div className="approval-detail-head">
      <div><p className="eyebrow">{approval.kind} · {approval.caseId}</p><h2>{approval.title}</h2></div>
      <Badge tone={["approved", "executed"].includes(approval.status) ? "green" : approval.status === "pending" ? "violet" : "amber"}>{statusLabels[approval.status] || approval.status}</Badge>
    </div>
    <p className="muted">{approval.why}</p>
    <h3>Proposed changes</h3>
    <ul>{approval.changes.map(change => <li key={change}>{change}</li>)}</ul>
    {!inline && record && hasCaseFile(record) && <Link className="text-link" to={"/cases/" + record.id}>Open Case Room <Icon name="arrow" size={15} /></Link>}
    {canDecide(approval, actor) ? <div className="approval-actions">
      <label>Comment <span className="muted">(optional)</span>
        <input maxLength={400} value={comment} onChange={event => setComment(event.target.value)} placeholder="Add a note to the timeline" />
      </label>
      <div className="action-buttons">
        <Button variant="secondary" disabled={submitting} onClick={() => decide(false)}>Reject</Button>
        <Button disabled={submitting} onClick={() => decide(true)}>Approve</Button>
        {submitting && <span role="status">Recording decision…</span>}
      </div>
    </div> : <p className="approval-note">
      {approval.status === "pending" ? "Waiting on " + reviewer :
        "Decision recorded by " + (approval.decidedByName || "the reviewer")}
      {approval.comment ? " · " + approval.comment : ""}
    </p>}
    {children}
  </article>;
}

function CaseAction({ state, record, actor, dispatch }) {
  const approval = state.approvals.find(item => item.id === record.approvalId);
  if (approval?.status === "pending") return <ApprovalDetail key={approval.id} approval={approval} record={record} actor={actor} dispatch={dispatch} inline />;
  if (record.failed) return <div className="validation-card">
    <p>{record.failed}</p><Button variant="secondary" onClick={() => dispatch({ type: "retry", caseId: record.id, actor })}>Retry investigation</Button>
  </div>;
  if (record.phase === "validate" && (actor === record.owner || actor === "admin")) {
    return <div className="validation-card">
      <h3>Does the outcome address your report?</h3>
      <div className="action-buttons">
        <Button variant="secondary" onClick={() => dispatch({ type: "validate", caseId: record.id, actor, accepted: false })}>Still broken</Button>
        <Button onClick={() => dispatch({ type: "validate", caseId: record.id, actor, accepted: true })}>Confirm resolution</Button>
      </div>
    </div>;
  }
  return null;
}

export function Workspace({ state, record, actor, dispatch }) {
  return <main className="app-width workspace-page workspace-grid" id="main">
    <RecentChats state={state} actor={actor} active={record.id} />
    <Conversation workspace record={record} actor={actor} dispatch={dispatch}
      action={<CaseAction state={state} record={record} actor={actor} dispatch={dispatch} />} />
  </main>;
}

const CASE_TABS = [["overview", "Overview"], ["evidence", "Evidence"], ["resolution", "Resolution"], ["timeline", "Timeline"]];

function CaseDetails({ state, record, actor, dispatch }) {
  const [tab, changeTab] = useState("overview");
  const [kind, setKind] = useState("");
  const [reason, setReason] = useState("");
  const approval = state.approvals.find(item => item.id === record.approvalId);
  return <section className="panel case-details" aria-labelledby="details-heading">
    <div className="panel-title"><h2 id="details-heading">Case details</h2></div>
    <Tabs items={CASE_TABS} active={tab} change={changeTab} label="Case details" />
    <div className="details-body" role="tabpanel" id={tab + "-panel"} aria-labelledby={tab + "-tab"} tabIndex={0}>
      {tab === "overview" && <>
        <div className="detail-block"><h3>Current stage</h3><Badge tone="violet">{record.stage}</Badge><p>{record.waitingText}</p></div>
        <div className="detail-block"><h3>Classification</h3><Badge>{record.type}</Badge><p>{record.reason}</p></div>
        {["product-owner", "admin"].includes(actor) && <form className="correction" onSubmit={async event => {
          event.preventDefault();
          if (await dispatch({ type: "classify", caseId: record.id, actor, value: kind, reason })) {
            setKind("");
            setReason("");
          }
        }}><label>Correct classification
          <select value={kind} onChange={event => setKind(event.target.value)}>
            <option value="">Choose a type</option>
            {["Bug", "Feature", "Configuration", "Explanation"].map(value => <option key={value}>{value}</option>)}
          </select>
        </label><label>Reason
          <input value={reason} maxLength={600} onChange={event => setReason(event.target.value)} />
        </label><Button type="submit" variant="secondary" disabled={!kind || !reason.trim()}>Update</Button></form>}
      </>}
      {tab === "evidence" && (record.facts.length ? <>
        {record.facts.map((fact, index) => <div className="detail-block" key={index}><h3>Observed fact</h3><p>{fact.text}</p><small>Source · {fact.source}</small></div>)}
        {record.hypothesis && <div className="detail-block"><h3>Hypothesis</h3><p>{record.hypothesis}</p></div>}
      </> : <Empty title="Evidence will appear here">Reply in the conversation when Calyx asks for more detail.</Empty>)}
      {tab === "resolution" && (record.resolution ? <>
        <div className="detail-block"><h3>{approval ? approval.kind : "Outcome"}</h3><p>{record.resolution}</p></div>
        {approval && <div className="detail-block"><h3>Review record</h3><Badge>{approval.status}</Badge>
          <p>{approval.title}</p><ul>{approval.changes.map(change => <li key={change}>{change}</li>)}</ul>
          {approval.comment && <p>Reviewer note · {approval.comment}</p>}</div>}
        {record.events.some(item => item.title === "Regression check failed") && <div className="detail-block">
          <h3>Previous attempt</h3><p>A simulated regression check failed before the proposal was reviewed.</p></div>}
      </> : <Empty title="No proposal yet">The next action will be shown after the investigation.</Empty>)}
      {tab === "timeline" && <ol className="case-timeline">
        {record.events.toReversed().map((item, index) => <li key={index}><span className={"timeline-dot " + item.kind} />
          <div><strong>{item.title}</strong><p>{item.detail}</p><small>{demoTime(item.time)}</small></div></li>)}
      </ol>}
    </div>
  </section>;
}

export function CaseRoom({ state, record, actor, dispatch }) {
  return <main className="app-width case-page" id="main">
    <div className="case-top">
      <div>
        <Link to="/start" className="subtle-link"><Icon name="back" /> Cases</Link>
        <p className="eyebrow">{record.id}</p>
        <h1>{record.title}</h1>
        <div className="case-tags"><Badge>{record.type}</Badge><Badge tone="violet">{record.stage}</Badge><Badge>{record.waitingText}</Badge></div>
      </div>
    </div>
    <div className="case-grid"><Conversation record={record} actor={actor} dispatch={dispatch}
      action={<CaseAction state={state} record={record} actor={actor} dispatch={dispatch} />} />
      <CaseDetails state={state} record={record} actor={actor} dispatch={dispatch} />
    </div>
  </main>;
}
