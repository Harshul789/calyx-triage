import React, { useState } from "react";
import { ApprovalDetail } from "./Cases.jsx";
import { useApprovalTimeline } from "./connected.js";
import { approvalProgress } from "./approvalProgress.js";
import { Badge, Button, Empty, Icon, Link, Tabs, useRouter } from "./ui.jsx";
import { demoTime, money } from "./workspace.js";

const REVIEW_TABS = [["mine", "Waiting on me"], ["all", "All open"], ["decisions", "Decisions"], ["reminders", "Reminders"]];
const INSIGHTS_TABS = [["quality", "Quality"], ["spend", "Spend"], ["learning", "Learning"], ["controls", "Controls"]];

export function Approvals({ state, actor, dispatch }) {
  const { search, navigate } = useRouter();
  const [tab, setTab] = useState("mine");
  const approvalId = new URLSearchParams(search).get("review");
  const caseFor = id => state.cases.find(record => record.id === id);
  const visible = state.approvals.filter(item => caseFor(item.caseId));
  const decisions = visible.filter(item => item.status !== "pending");
  const rows = tab === "decisions" ? decisions : visible.filter(item => item.status === "pending" && (tab === "all" || item.role === actor));
  const reminders = state.reminders.filter(item => item.role === actor && caseFor(item.caseId));
  const selected = visible.find(item => item.id === approvalId) || rows[0] || decisions.find(item => item.decidedBy === actor);
  const timeline = useApprovalTimeline(actor, tab === "reminders" ? null : selected?.caseId);
  const progress = selected && approvalProgress(selected, timeline?.events || []);
  const counts = { mine: visible.filter(item => item.status === "pending" && item.role === actor).length,
    all: visible.filter(item => item.status === "pending").length, decisions: decisions.length, reminders: reminders.length };
  function select(item) {
    navigate("/approvals?review=" + item.id, { scroll: false });
  }
  return <main className="app-width review-page" id="main">
    <div className="page-heading"><h1>Approvals</h1><p>Review proposed changes and decisions for {state.people.find(profile => profile.id === actor)?.name}.</p></div>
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
            key={item.id} onClick={() => select(item)}>
            <span>{item.caseId} · {item.kind}</span><strong>{item.title}</strong>
            <small>{item.reviewerName} · {item.status === "pending" ? "Awaiting decision" : item.decidedByName || "Decision recorded"}</small>
          </button>) : <Empty title={{ mine: "Nothing waiting on you", all: "No open approvals", decisions: "No decisions yet" }[tab]}>
            {!selected && "New proposals will appear in the approval queue."}
          </Empty>}
        </aside>
        {selected ? <ApprovalDetail key={selected.id} approval={selected} record={caseFor(selected.caseId)} actor={actor}
          dispatch={action => { select(selected); return dispatch(action); }}>
          <section className="approval-progress" aria-labelledby="approval-progress-heading">
            <h3 id="approval-progress-heading">Case progress</h3>
            <div aria-live="polite">
              {timeline?.error ? <p className="muted">Couldn’t refresh case progress. {timeline.error}</p> : !timeline ? <p className="muted">Checking case progress…</p> :
                <ol className="case-timeline">{progress.map(item => <li key={item.id}>
                  <span className="timeline-dot" aria-hidden="true" />
                  <div><strong>{item.title}</strong>{item.detail && <p>{item.detail}</p>}</div>
                </li>)}</ol>}
            </div>
          </section>
        </ApprovalDetail>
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

function Quality({ state }) {
  const verified = state.cases.filter(record => record.phase === "closed").length;
  const evaluations = state.evaluations;
  return <Metrics entries={[[String(verified), "Closed cases visible to you"],
    ...(evaluations ? [[String(evaluations.evaluated_cases ?? 0), "Evaluated cases"],
      [String(evaluations.correct_classifications ?? 0), "Correct classifications"]] : [])]} />;
}

function Spend({ state }) {
  const used = state.metrics.cost_nanos / 1e6;
  const budget = state.metrics.global_cap_usd == null ? null : Number(state.metrics.global_cap_usd) * 1000;
  const entries = [[money(used), "Recorded model spend"]];
  if (budget !== null) entries.push([money(budget), "Workspace budget"], [money(Math.max(0, budget - used)), "Remaining"]);
  return <>
    <Metrics entries={entries} />
    <section className="panel insight-card"><div className="panel-title"><div><h2>Cost per case</h2>
      <p>Model usage recorded by Triage OS</p></div></div>
      <div className="table-wrap"><table><thead><tr><th scope="col">Case</th><th scope="col">Status</th><th scope="col">Usage</th></tr></thead>
        <tbody>{state.cases.map(record => <tr key={record.id}>
          <td><Link className="text-link" to={"/cases/" + record.id}>{record.id}</Link><small>{record.title}</small></td>
          <td><Badge>{record.stage}</Badge></td><td className="numeric">{money(record.spend)}</td>
        </tr>)}</tbody></table></div>
    </section>
  </>;
}

function Learning({ state, actor, dispatch }) {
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

  </>;
}

function Controls({ state, actor, dispatch }) {
  return <>
    <Metrics entries={[[demoTime(state.clock), "Simulated date"], [state.reminders.length, "Reminders created"]]} />
    <section className="panel insight-card"><div className="panel-title"><div><h2>Demo controls</h2>
      <p>Rehearse how the workspace behaves when an operation fails.</p></div></div>
      <div className="control-row"><div><strong>Advance the demo clock</strong><p>Move forward one day to generate any due reminders.</p></div>
        <Button variant="secondary" onClick={() => dispatch({ type: "advance", actor })}>+1 day</Button></div>
    </section>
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
      {active === "quality" && <Quality state={state} />}
      {active === "spend" && <Spend state={state} />}
      {active === "learning" && <Learning state={state} actor={actor} dispatch={dispatch} />}
      {active === "controls" && <Controls state={state} actor={actor} dispatch={dispatch} />}
    </div>
  </main>;
}
