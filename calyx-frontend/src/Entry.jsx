import React, { useState } from "react";
import { Flower } from "./Flower.jsx";
import { Badge, Brand, Button, FloatingHeader, Icon, Link, Modal, useRouter } from "./ui.jsx";
import { PEOPLE, SYSTEM, WORKSPACE } from "./demo.js";

function WorkspacePicker({ close, proceed, people }) {
  return <Modal title="Choose your workspace" close={close}>
    <p className="muted">Open the demo or preview how to add your own workspace.</p>
    <div className="workspace-option"><span className="system-icon"><Icon name="layers" size={22} /></span>
      <div><strong>{WORKSPACE}</strong><p>{SYSTEM}{people.length > 0 && ` · ${people.length} demo members`}</p>
        <p>Demo preview at {window.location.host}</p></div>
      <Badge tone="green">Available</Badge>
    </div>
    <div className="workspace-picker-actions">
      <Button className="wide" autoFocus onClick={proceed}>Choose demo user <Icon name="arrow" /></Button>
      <Button className="wide" variant="secondary" to="/workspaces/new">Add your own workspace</Button>
    </div>
  </Modal>;
}

const WORKFLOW = [
  { number: "01", icon: "file", title: "Capture plain-language complaints", text: "Start with the borrower or operations team’s own words. Calyx asks for the details needed to understand the report." },
  { number: "02", icon: "layers", title: "Separate bugs from feature requests", text: "Follow the evidence, review the proposed classification, and route the work to the right person." },
  { number: "03", icon: "shield", title: "Drive every issue to closure", text: "Review the proposed change, track the decision, and ask the requester to confirm the result." },
];

export function Landing({ people = PEOPLE }) {
  const { navigate, search } = useRouter();
  const [picker, setPicker] = useState(search.includes("workspace=1"));
  function close() {
    if (search.includes("workspace=1")) navigate("/", { replace: true, scroll: false });
    setPicker(false);
  }
  return <div className="landing">
    <a className="skip-link" href="#main">Skip to content</a>
    <FloatingHeader navigationLabel="Landing navigation">
      <Brand />
      <Button onClick={() => setPicker(true)}>Sign in</Button>
    </FloatingHeader>
    <main id="main">
      <section className="hero content-width" aria-labelledby="hero-title">
        <div className="hero-copy">
          <h1 id="hero-title">Turn borrower<br className="desktop-break" /> complaints into<br className="desktop-break" /> shipped fixes.</h1>
          <p>Calyx is the AI-native operations platform for lending teams. Ingest plain-language complaints across servicing channels, separate bugs from feature requests, and drive every issue to verified closure.</p>
          <div className="hero-actions">
            <Button onClick={() => setPicker(true)}>Request a demo</Button>
          </div>
          <div className="outcomes">
            <div><strong>94.2%</strong><span>Auto-triage precision</span></div>
            <div><strong>3.4×</strong><span>Faster issue closure</span></div>
            <div><strong>100%</strong><span>Audit-ready trail</span></div>
          </div>
          <small className="sample-note">Illustrative demo metrics</small>
        </div>
        <div className="hero-visual"><Flower animate /></div>
      </section>
      <div className="landing-divider" aria-hidden="true" />
      <section className="marketing-workflow content-width" id="workflow">
        <h2>From raw complaint<br /> to verified closure.</h2>
        <p>Give operations, compliance, and engineering a shared record of what happened and what needs to change.</p>
        <div className="workflow-grid">{WORKFLOW.map(item => <article key={item.number}>
          <span className="workflow-icon"><Icon name={item.icon} size={24} /></span>
          <h3>{item.title}</h3><p>{item.text}</p>
        </article>)}</div>
      </section>
    </main>
    <footer className="marketing-footer"><div className="content-width"><Brand /><span>Standalone demo for lending operations</span></div></footer>
    {picker && <WorkspacePicker close={close} proceed={() => navigate("/account")} people={people} />}
  </div>;
}

function AccountLayout({ children }) {
  return <main className="account">
    <FloatingHeader navigationLabel="Account navigation">
      <Brand /><Button to="/?workspace=1" variant="secondary"><Icon name="back" /> Change workspace</Button>
    </FloatingHeader>
    <section className="account-layout">
      <div className="account-aside">
        <h2>A shared record for every borrower issue.</h2>
        <span>Follow a synthetic collections case from the first report through review and validation.</span>
      </div>
      <div className="account-card">{children}</div>
    </section>
  </main>;
}

export function Account({ enter, people = PEOPLE, error }) {
  const [selected, setMember] = useState(null);
  const member = selected || people.find(profile => profile.role === "Requester")?.id;
  return <AccountLayout>
    <h1>Sign in to {WORKSPACE}</h1>
    <p className="muted">Choose a demo member to see the workspace from their role.</p>
    {member ? <form className="account-form" onSubmit={event => {
      event.preventDefault();
      enter(member);
    }}>
      <fieldset className="demo-members">
        <legend>Workspace members</legend>
        {people.map(profile => <label className="demo-member" key={profile.id}>
          <input type="radio" name="demo-member" value={profile.id}
            checked={member === profile.id} onChange={() => setMember(profile.id)} />
          <span className="avatar" aria-hidden="true">{profile.initials}</span>
          <strong>{profile.name}</strong>
          <span className="muted">{profile.role}</span>
        </label>)}
      </fieldset>
      <Button className="wide" type="submit">Enter demo workspace <Icon name="arrow" /></Button>
    </form> : <p className="muted" role="status">{error || "Loading workspace members…"}</p>}
  </AccountLayout>;
}

export function WorkspaceSetup() {
  return <AccountLayout>
    <Badge tone="amber">In development</Badge>
    <h1>Add your own workspace</h1>
    <p className="muted">Preview the details you’ll provide when workspace setup is available. Sample details stay on this page.</p>
    <div className="account-form workspace-setup">
      <label>Workspace name <input type="text" placeholder="Example Lending" /></label>
      <label>Local app URL <input type="url" placeholder="http://localhost:8100" /></label>
      <p className="muted">Include the port your app runs on. Workspace admins will be able to invite members and assign roles after setup.</p>
      <Button className="wide" to="/account">Try the demo workspace <Icon name="arrow" /></Button>
    </div>
  </AccountLayout>;
}
