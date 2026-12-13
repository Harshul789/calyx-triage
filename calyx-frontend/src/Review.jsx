import React, { useEffect, useState } from "react";
import { ApprovalDetail } from "./Cases.jsx";
import { Badge, Button, Empty, Icon, Link, Modal, Tabs, useRouter } from "./ui.jsx";
import { canSeeCase, demoTime, money, person } from "./demo.js";

const REVIEW_TABS = [["mine", "Waiting on me"], ["all", "All open"], ["reminders", "Reminders"]];
const INSIGHTS_TABS = [["quality", "Quality"], ["spend", "Spend"], ["learning", "Learning"], ["controls", "Controls"]];

export function Approvals({ state, actor, dispatch }) {
  const { search, navigate } = useRouter();
  const [tab, setTab] = useState("mine");
  const approvalId = new URLSearchParams(search).get("review");
  const caseFor = id => state.cases.find(record => record.id === id);
  const visible = state.approvals.filter(item => canSeeCase(caseFor(item.caseId), actor));
  const rows = visible.filter(item => item.status === "pending" && (tab === "all" || item.role === actor));
  const reminders = state.reminders.filter(item => item.role === actor && canSeeCase(caseFor(item.caseId), actor));
  const selected = visible.find(item => item.id === approvalId) || rows[0];
  const counts = { mine: visible.filter(item => item.status === "pending" && item.role === actor).length,
    all: visible.filter(item => item.status === "pending").length, reminders: reminders.length };
  return <main className="app-width review-page" id="main">
    <div className="page-heading"><h1>Approvals</h1><p>Review proposed changes and decisions for {(state.people || []).find(profile => profile.id === actor)?.name || person(actor)?.name}.</p></div>
    <Tabs items={REVIEW_TABS.map(([id, title]) => [id, title + " (" + counts[id] + ")"])} active={tab} label="Approval queues"
      change={id => { setTab(id); if (approvalId) navigate("/approvals", { replace: true, scroll: false }); }} />
    <div className="review-body" role="tabpanel" id={tab + "-panel"} aria-labelledby={tab + "-tab"}>
      {tab === "reminders" ? <section className="panel reminders">
        {reminders.length ? reminders.toReversed().map(item => <article key={item.approvalId}>
          <span className="workflow-icon"><Icon name="clock" /></span>
          <div><h3>{item.text}</h3><p>{item.caseId} · {demoTime(item.time)}</p></div>
          <Link className="text-link" to={"/cases/" + item.caseId}>Open case <Icon name="arrow" size={15} /></Link>
        </article>) : <Empty title="No reminders for this role">Follow-ups appear here when the simulated clock advances.</Empty>}
      </section> : <div className="approval-grid">
        <aside className="panel approval-list" aria-label="Approval list">
          {rows.length ? rows.map(item => <button type="button" className={"approval-row " + (selected?.id === item.id ? "selected" : "")}
            key={item.id} onClick={() => navigate("/approvals?review=" + item.id, { scroll: false })}>
            <span>{item.caseId} · {item.kind}</span><strong>{item.title}</strong>
            <small>{item.reviewerName || person(item.role)?.role} · {item.created >= state.clock - 86_400_000 ? "Less than a day" : "Waiting " + Math.floor((state.clock - item.created) / 86_400_000) + "d"}</small>
          </button>) : <Empty title={tab === "mine" ? "Nothing waiting on you" : "No open approvals"}>
            {tab === "mine" ? "Open the full queue to see who is reviewing a case." : "New proposals will appear here."}
          </Empty>}
        </aside>
        {selected ? <ApprovalDetail key={selected.id} approval={selected} record={caseFor(selected.caseId)} actor={actor} dispatch={dispatch} />
          : <section className="panel"><Empty title="Select an approval">Review the exact proposal before deciding.</Empty></section>}
      </div>}
    </div>
  </main>;
}

function Metrics({ entries }) {
  return <div className="insight-metrics">{entries.map(([value, name]) => <article key={name}>
    <strong>{value}</strong><span>{name}</span>
  </article>)}</div>;
}

function Quality({ state, actor }) {
  const visible = state.cases.filter(record => canSeeCase(record, actor));
  const verified = visible.filter(record => record.phase === "closed").length;
  if (state.connected) {
    const evaluations = state.evaluations;
    return <Metrics entries={[[String(verified), "Closed cases visible to you"],
      ...(evaluations ? [[String(evaluations.evaluated_cases ?? 0), "Evaluated cases"],
        [String(evaluations.correct_classifications ?? 0), "Correct classifications"]] : [])]} />;
  }
  const rows = [
    ["Reporting", "Dashboard totals", "Expected issue identified", "Demo fixture"],
    ["Telephony", "Collection calling hours", "Expected behavior distinguished", "Demo fixture"],
    ["Product", "Split ACH request", "Feature request identified", "Demo fixture"],
    ["Configuration", "Reminder template", "Setting change proposed", "Demo fixture"],
  ];
  return <>
    <Metrics entries={[["94.2%", "Sample classification accuracy"], [String(verified), "Cases verified in this demo"], ["4", "Sample evaluation scenarios"]]} />
    <section className="panel insight-card"><div className="panel-title"><div><h2>Evaluation scenarios</h2><p>Illustrative evaluation results</p></div><Badge>Demo data</Badge></div>
      <div className="table-wrap"><table><thead><tr>{["Area", "Scenario", "Outcome", "Source"].map(value => <th key={value} scope="col">{value}</th>)}</tr></thead>
        <tbody>{rows.map(row => <tr key={row[0]}>{row.map((value, index) => <td key={index}>{value}</td>)}</tr>)}</tbody></table></div>
    </section>
  </>;
}

function Spend({ state, actor }) {
  const scoped = state.cases.filter(record => canSeeCase(record, actor));
  const used = state.connected ? state.metrics.cost_nanos / 1e6 : 194 + state.cases.reduce((sum, item) => sum + item.spend, 0);
  const budget = state.connected ? Number(state.metrics.global_cap_usd) * 1000 : 5000;
  return <>
    <Metrics entries={[[money(used), state.connected ? "Recorded model spend" : "Estimated demo spend"],
      [money(budget), "Workspace budget"], [money(Math.max(0, budget - used)), "Remaining"]]} />
    <section className="panel insight-card"><div className="panel-title"><div><h2>Cost per case</h2>
      <p>{state.connected ? "Model usage recorded by Triage OS" : "Simulated model usage accumulated in this browser"}</p></div></div>
      <div className="table-wrap"><table><thead><tr><th scope="col">Case</th><th scope="col">Status</th><th scope="col">Usage</th></tr></thead>
        <tbody>{scoped.map(record => <tr key={record.id}>
          <td><Link className="text-link" to={"/cases/" + record.id}>{record.id}</Link><small>{record.title}</small></td>
          <td><Badge>{record.stage}</Badge></td><td className="numeric">{money(record.spend)}</td>
        </tr>)}</tbody></table></div>
    </section>
  </>;
}

function Learning({ state, actor, dispatch }) {
  const [instructions, setInstructions] = useState(state.instructions);
  const [saved, setSaved] = useState(false);
  useEffect(() => { setInstructions(state.instructions); }, [state.instructions]);
  const lessons = actor === "admin" ? state.lessons : state.lessons.filter(lesson => lesson.status === "approved");
  return <>
    <Metrics entries={[[state.lessons.filter(lesson => lesson.status === "pending").length, "Awaiting review"],
      [state.lessons.filter(lesson => lesson.status === "approved").length, "Approved lessons"]]} />
    <section className="panel insight-card"><div className="panel-title"><div><h2>Lessons</h2><p>Suggestions from synthetic cases</p></div></div>
      {lessons.length ? lessons.map(lesson => <article className="lesson" key={lesson.id}>
        <div><Badge>{lesson.status}</Badge><h3>{lesson.title}</h3><p>{lesson.text}</p><small>Source · {lesson.source}</small></div>
        {actor === "admin" && lesson.status === "pending" && <div className="action-buttons">
          <Button variant="secondary" onClick={() => dispatch({ type: "lesson", actor, id: lesson.id, approved: false })}>Dismiss</Button>
          <Button onClick={() => dispatch({ type: "lesson", actor, id: lesson.id, approved: true })}>Approve lesson</Button>
        </div>}
      </article>) : <Empty title="No approved lessons">Approved lessons appear here after an Admin reviews them.</Empty>}
    </section>
    {actor === "admin" && !state.connected && <section className="panel insight-card"><div className="panel-title"><h2>Working instructions</h2></div>
      <form className="instruction-form" onSubmit={event => {
        event.preventDefault();
        if (instructions.trim()) { dispatch({ type: "instructions", actor, text: instructions }); setSaved(true); }
      }}>
        <label className="sr-only" htmlFor="instructions">Working instructions</label>
        <textarea id="instructions" value={instructions} rows={5} maxLength={1600}
          onChange={event => { setInstructions(event.target.value); setSaved(false); }} />
        <div className="action-buttons"><span role="status">{saved ? "Instructions saved locally." : ""}</span>
          <Button type="submit" disabled={!instructions.trim() || instructions.trim() === state.instructions}>Save instructions</Button></div>
      </form>
    </section>}
  </>;
}

function Controls({ state, actor, dispatch }) {
  const [reset, setReset] = useState(false);
  return <>
    <Metrics entries={[[demoTime(state.clock), "Simulated date"], [state.reminders.length, "Reminders created"]]} />
    <section className="panel insight-card"><div className="panel-title"><div><h2>Demo controls</h2>
      <p>Rehearse how the workspace behaves when an operation fails.</p></div></div>
      <div className="control-row"><div><strong>Advance the demo clock</strong><p>Move forward one day to generate any due reminders.</p></div>
        <Button variant="secondary" onClick={() => dispatch({ type: "advance", actor })}>+1 day</Button></div>
      {!state.connected && <>
      {[
        ["slow", "Slow the agent response", "Adds a short delay to scripted investigations."],
        ["test", "Fail the next regression check", "The next bug investigation stops before an approval is requested."],
        ["deploy", "Fail the next deployment", "An approved bug fix rolls back and returns for review."],
      ].map(([key, title, detail]) => <label className="control-row" key={key}>
        <div><strong>{title}</strong><p>{detail}</p></div>
        <input type="checkbox" checked={state.faults[key]} onChange={event => dispatch({ type: "fault", actor, key, value: event.target.checked })} />
      </label>)}
      <div className="control-row"><div><strong>Reset demo environment</strong><p>Restore the original cases, approvals, role fixtures, and clock.</p></div>
        <Button variant="danger" onClick={() => setReset(true)}>Reset demo</Button></div>
      </>}
    </section>
    {reset && <Modal title="Reset Demo Workspace?" close={() => setReset(false)}>
      <p className="muted">This clears the cases, replies, approvals, and changes you made in this browser and restores the sample data.</p>
      <div className="action-buttons">
        <Button variant="secondary" autoFocus onClick={() => setReset(false)}>Cancel</Button>
        <Button variant="danger" onClick={() => { dispatch({ type: "reset", actor }); setReset(false); }}>Reset Demo Workspace</Button>
      </div>
    </Modal>}
  </>;
}

export function Insights({ state, actor, dispatch }) {
  const [tab, setTab] = useState("quality");
  const available = INSIGHTS_TABS.filter(([id]) => id !== "controls" || actor === "admin");
  const active = available.some(([id]) => id === tab) ? tab : "quality";
  return <main className="app-width insights-page" id="main">
    <div className="page-heading"><h1>Insights</h1><p>Review demo quality, model usage, and what the agent has learned.</p></div>
    <Tabs items={available} active={active} change={setTab} label="Insights sections" />
    <div className="insight-body" role="tabpanel" id={active + "-panel"} aria-labelledby={active + "-tab"}>
      {active === "quality" && <Quality state={state} actor={actor} />}
      {active === "spend" && <Spend state={state} actor={actor} />}
      {active === "learning" && <Learning state={state} actor={actor} dispatch={dispatch} />}
      {active === "controls" && <Controls state={state} actor={actor} dispatch={dispatch} />}
    </div>
  </main>;
}
