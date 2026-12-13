import React, { useEffect, useRef, useState } from "react";
import { Badge, Button, Empty, Icon, Link, Modal, Tabs, useRouter } from "./ui.jsx";
import { Flower } from "./Flower.jsx";
import { EXAMPLES, SYSTEM, canDecide, canSeeCase, demoTime, person, waitingLabel } from "./demo.js";

export function SystemCard({ compact = false }) {
  const [preview, setPreview] = useState(false);
  return <>
    <div className={"system-card " + (compact ? "compact" : "")}>
      <span className="system-icon"><Icon name="system" size={22} /></span>
      <div className="system-copy"><strong>{SYSTEM}</strong><p>Collections dashboard, payments, and borrower follow-ups.</p></div>
      <Badge tone="green">Demo system</Badge>
      <button type="button" className="text-link" onClick={() => setPreview(true)}>Open system <Icon name="external" size={14} /></button>
    </div>
    {preview && <Modal title={SYSTEM} close={() => setPreview(false)}>
      <p className="muted">Synthetic system preview</p>
      <div className="system-stats">
        <div><span>Dashboard total</span><strong>₹64,750</strong></div>
        <div><span>Payments ledger</span><strong>₹71,000</strong></div>
      </div>
      <p className="muted">Illustrative totals for Pune on 10 December 2026.</p>
      <Button variant="secondary" className="wide" autoFocus onClick={() => setPreview(false)}>Back to workspace</Button>
    </Modal>}
  </>;
}

export function RecentCases({ state, actor, compact = false, active }) {
  const rows = state.cases.filter(record => canSeeCase(record, actor))
    .toSorted((a, b) => b.updated - a.updated).slice(0, compact ? 5 : 10);
  return <div className={"recent-list " + (compact ? "compact" : "")}>
    {rows.length ? rows.map(record => <Link to={"/cases/" + record.id} className={"recent-row " + (active === record.id ? "current" : "")} key={record.id}>
      <div className="recent-main"><small>{record.id}</small><strong>{record.title}</strong>
        {compact && <small>{waitingLabel(record)}</small>}
      </div>
      <div className="recent-meta"><Badge>{record.type}</Badge>
        {!compact && <><Badge tone={record.phase === "closed" ? "green" : "violet"}>{record.stage}</Badge>
          <span>{waitingLabel(record)}</span><time dateTime={new Date(record.updated).toISOString()}>{demoTime(record.updated)}</time></>}
      </div>
    </Link>) : <Empty title="No cases yet">Cases you start will appear here.</Empty>}
  </div>;
}

export function Start({ state, actor, dispatch }) {
  const { navigate } = useRouter();
  const [text, setText] = useState("");
  const prompt = useRef(null);
  const submitted = useRef(false);
  function submit(event) {
    event.preventDefault();
    if (!text.trim() || submitted.current) return;
    submitted.current = true;
    const id = "CLX-" + state.nextCase;
    dispatch({ type: "start", actor, id, text, now: Date.now() });
    navigate("/workspace/" + id);
  }
  return <main className="start-page app-width" id="main">
    <div className="start-intro">
      <Flower small stage={3} />
      <h1>What’s going wrong?</h1>
      <p>Describe what happened in your own words. Calyx will gather the details and guide the next step.</p>
    </div>
    <div className="start-content">
      <section aria-labelledby="systems-heading"><h2 className="eyebrow" id="systems-heading">Connected system</h2><SystemCard /></section>
      <form className="start-form" onSubmit={submit}>
        <label className="sr-only" htmlFor="report">Describe the issue</label>
        <textarea id="report" ref={prompt} rows={4} value={text} maxLength={1800} onChange={event => setText(event.target.value)}
          placeholder="Describe what happened, what you expected, and an example if you have one…" />
        <div><Button type="submit" disabled={!text.trim()}>Start <Icon name="arrow" /></Button></div>
      </form>
      <div className="example-chips" aria-label="Example reports">
        {EXAMPLES.map(example => <button type="button" onClick={() => { setText(example.text); prompt.current.focus(); }}
          key={example.id}>{example.label}</button>)}
      </div>
    </div>
    <section className="recent-section" aria-labelledby="recent-heading">
      <div className="section-heading"><h2 id="recent-heading">Recent cases</h2></div>
      <RecentCases state={state} actor={actor} />
    </section>
  </main>;
}

export function Conversation({ record, actor, dispatch, action, compact = false }) {
  const [reply, setReply] = useState("");
  const stream = useRef(null);
  const previous = useRef(record.messages.length);
  useEffect(() => {
    if (record.messages.length > previous.current) {
      stream.current?.scrollTo({ top: stream.current.scrollHeight, behavior: "instant" });
    }
    previous.current = record.messages.length;
  }, [record.messages.length]);
  const canReply = actor === record.owner && record.waiting === "requester" &&
    ["clarify", "review", "retry"].includes(record.phase);
  function send(event) {
    event.preventDefault();
    if (!canReply || !reply.trim()) return;
    dispatch({ type: "reply", actor, caseId: record.id, text: reply, now: Date.now() });
    setReply("");
  }
  return <section className={"conversation panel " + (compact ? "room-conversation" : "")} aria-label="Case conversation">
    <div className="panel-title"><div><h2>{compact ? "Conversation" : "Investigation chat"}</h2>
      <p>{waitingLabel(record)}</p></div><Flower small stage={Math.min(record.events.length, 4)} /></div>
    <div className="messages" ref={stream} role="log" aria-label="Case messages">
      {record.messages.map((entry, index) => <article key={index} className={"message " + entry.role}>
        <span className={"message-avatar " + entry.role}>{entry.role === "agent" ? <Flower small /> : person(record.owner).initials}</span>
        <div className="message-body">
          <strong>{entry.role === "agent" ? "Calyx" : person(record.owner).name}</strong>
          <p>{entry.text}</p>
        </div>
      </article>)}
      {record.waiting === "agent" && <div className="thinking" role="status"><span><Flower small stage={1} /></span>
        {record.phase === "new" ? "Reading the report…" : "Checking the demo evidence…"}</div>}
    </div>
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

export function ApprovalDetail({ approval, record, actor, dispatch, inline = false }) {
  const [comment, setComment] = useState("");
  const reviewer = person(approval.role);
  return <article className={"approval-detail " + (inline ? "inline" : "panel")}>
    <div className="approval-detail-head">
      <div><p className="eyebrow">{approval.kind} · {approval.caseId}</p><h2>{approval.title}</h2></div>
      <Badge tone={approval.status === "approved" ? "green" : approval.status === "pending" ? "violet" : "amber"}>{approval.status}</Badge>
    </div>
    <p className="muted">{approval.why}</p>
    <h3>Proposed changes</h3>
    <ul>{approval.changes.map(change => <li key={change}>{change}</li>)}</ul>
    {!inline && record && <Link className="text-link" to={"/cases/" + record.id}>Open Case Room <Icon name="arrow" size={15} /></Link>}
    {canDecide(approval, actor) ? <div className="approval-actions">
      <label>Comment <span className="muted">(optional)</span>
        <input maxLength={400} value={comment} onChange={event => setComment(event.target.value)} placeholder="Add a note to the timeline" />
      </label>
      <div className="action-buttons">
        <Button variant="secondary" onClick={() => dispatch({ type: "decide", approvalId: approval.id, approved: false, actor, comment })}>Reject</Button>
        <Button onClick={() => dispatch({ type: "decide", approvalId: approval.id, approved: true, actor, comment })}>Approve</Button>
      </div>
    </div> : <p className="approval-note">
      {approval.status === "pending" ? "Waiting on " + reviewer.role : "Decision recorded by " + person(approval.decidedBy).name}
      {approval.comment ? " · " + approval.comment : ""}
    </p>}
  </article>;
}

function CaseAction({ state, record, actor, dispatch }) {
  const approval = state.approvals.find(item => item.id === record.approvalId);
  if (approval?.status === "pending") return <ApprovalDetail key={approval.id} approval={approval} record={record} actor={actor} dispatch={dispatch} inline />;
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
  return <main className="app-width workspace-page" id="main">
    <div className="case-top workspace-top">
      <div><Link to="/start" className="subtle-link"><Icon name="back" /> Back to Start</Link>
        <p className="eyebrow">{record.id} · {SYSTEM}</p><h1>Workspace chat</h1><p className="page-context">{record.title}</p></div>
      <Button to={"/cases/" + record.id} variant="secondary">Open in Case Room <Icon name="arrow" /></Button>
    </div>
    <div className="workspace-grid">
      <aside className="workspace-side">
        <div className="side-block"><h2 className="eyebrow">Connected system</h2><SystemCard compact /></div>
        <div className="side-block"><h2 className="eyebrow">Recent cases</h2><RecentCases state={state} actor={actor} active={record.id} compact /></div>
      </aside>
      <Conversation record={record} actor={actor} dispatch={dispatch}
        action={<CaseAction state={state} record={record} actor={actor} dispatch={dispatch} />} />
    </div>
  </main>;
}

const CASE_TABS = [["overview", "Overview"], ["evidence", "Evidence"], ["resolution", "Resolution"], ["timeline", "Timeline"]];

function CaseDetails({ state, record, actor, dispatch }) {
  const [tab, changeTab] = useState("overview");
  const [kind, setKind] = useState("");
  const approval = state.approvals.find(item => item.id === record.approvalId);
  return <section className="panel case-details" aria-labelledby="details-heading">
    <div className="panel-title"><h2 id="details-heading">Case details</h2></div>
    <Tabs items={CASE_TABS} active={tab} change={changeTab} label="Case details" />
    <div className="details-body" role="tabpanel" id={tab + "-panel"} aria-labelledby={tab + "-tab"} tabIndex={0}>
      {tab === "overview" && <>
        <div className="detail-block"><h3>Current stage</h3><Badge tone="violet">{record.stage}</Badge><p>{waitingLabel(record)}</p></div>
        <div className="detail-block"><h3>Classification</h3><Badge>{record.type}</Badge><p>{record.reason}</p></div>
        {["product", "admin"].includes(actor) && <form className="correction" onSubmit={event => {
          event.preventDefault();
          dispatch({ type: "classify", caseId: record.id, actor, value: kind });
          setKind("");
        }}><label>Correct classification
          <select value={kind} onChange={event => setKind(event.target.value)}>
            <option value="">Choose a type</option>
            {["Bug", "Feature", "Configuration", "Explanation"].map(value => <option key={value}>{value}</option>)}
          </select>
        </label><Button type="submit" variant="secondary" disabled={!kind}>Update</Button></form>}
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
        <p className="eyebrow">{record.id} · {SYSTEM}</p>
        <h1>{record.title}</h1>
        <div className="case-tags"><Badge>{record.type}</Badge><Badge tone="violet">{record.stage}</Badge><Badge>{waitingLabel(record)}</Badge></div>
      </div>
      <div className="case-stage"><Flower small stage={Math.min(record.events.length, 4)} /><span>{record.stage}</span></div>
    </div>
    <div className="case-grid"><Conversation compact record={record} actor={actor} dispatch={dispatch}
      action={<CaseAction state={state} record={record} actor={actor} dispatch={dispatch} />} />
      <CaseDetails state={state} record={record} actor={actor} dispatch={dispatch} />
    </div>
  </main>;
}
