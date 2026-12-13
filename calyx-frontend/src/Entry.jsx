import React, { useState } from "react";
import { Flower } from "./Flower.jsx";
import { Brand, Button, Icon, Link, Modal, useRouter } from "./ui.jsx";
import { WORKSPACE } from "./demo.js";

function WorkspacePicker({ close, proceed }) {
  return <Modal title="Choose your workspace" close={close}>
    <p className="muted">Choose the lending operations workspace you want to enter.</p>
    <div className="workspace-option"><span className="system-icon"><Icon name="layers" size={22} /></span>
      <div><strong>{WORKSPACE}</strong><p>Collections operations</p></div>
      <span className="radio-selected" aria-label="Selected"><Icon name="check" size={14} /></span>
    </div>
    <Button className="wide" autoFocus onClick={proceed}>Continue <Icon name="arrow" /></Button>
  </Modal>;
}

const WORKFLOW = [
  { number: "01", icon: "file", title: "Capture plain-language complaints", text: "Start with the borrower or operations team’s own words. Calyx asks for the details needed to understand the report." },
  { number: "02", icon: "layers", title: "Separate bugs from feature requests", text: "Follow the evidence, review the proposed classification, and route the work to the right person." },
  { number: "03", icon: "shield", title: "Drive every issue to closure", text: "Review the proposed change, track the decision, and ask the requester to confirm the result." },
];

export function Landing() {
  const { navigate, search } = useRouter();
  const [picker, setPicker] = useState(search.includes("workspace=1"));
  function close() {
    if (search.includes("workspace=1")) navigate("/", { replace: true, scroll: false });
    setPicker(false);
  }
  return <div className="landing">
    <a className="skip-link" href="#main">Skip to content</a>
    <header className="marketing-header">
      <div className="content-width marketing-bar">
        <Brand />
        <nav aria-label="Landing navigation"><a href="#workflow">Workflow</a><a href="#customers">Customers</a></nav>
        <div className="marketing-actions">
          <Button variant="text" onClick={() => setPicker(true)}>Sign in</Button>
          <Button onClick={() => setPicker(true)}>Request a demo</Button>
        </div>
      </div>
    </header>
    <main id="main">
      <section className="hero content-width" aria-labelledby="hero-title">
        <div className="hero-copy">
          <h1 id="hero-title">Turn borrower<br className="desktop-break" /> complaints into<br className="desktop-break" /> shipped fixes.</h1>
          <p>Calyx is the AI-native operations platform for lending teams. Ingest plain-language complaints across servicing channels, separate bugs from feature requests, and drive every issue to verified closure.</p>
          <div className="hero-actions">
            <Button onClick={() => setPicker(true)}>Request a demo</Button>
            <a className="button secondary" href="#workflow">Explore workflow</a>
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
      <section className="trust-band" id="customers" aria-label="Illustrative customers">
        <div className="content-width trust-inner">
          <span>Illustrative lending teams</span>
          <strong>Meridian Lending</strong><strong>Northstar Credit</strong><strong>Harborline Financial</strong>
          <strong>Crestview Capital</strong><strong>Oakridge Servicing</strong>
        </div>
      </section>
      <section className="marketing-workflow content-width" id="workflow">
        <h2>From raw complaint<br /> to verified closure.</h2>
        <p>Give operations, compliance, and engineering a shared record of what happened and what needs to change.</p>
        <div className="workflow-grid">{WORKFLOW.map(item => <article key={item.number}>
          <span className="workflow-icon"><Icon name={item.icon} size={24} /></span>
          <h3>{item.title}</h3><p>{item.text}</p>
        </article>)}</div>
        <Button onClick={() => setPicker(true)}>Request a demo <Icon name="arrow" /></Button>
      </section>
    </main>
    <footer className="marketing-footer"><div className="content-width"><Brand /><span>Standalone demo for lending operations</span></div></footer>
    {picker && <WorkspacePicker close={close} proceed={() => navigate("/account")} />}
  </div>;
}

export function Account({ enter }) {
  const { search } = useRouter();
  const signup = new URLSearchParams(search).get("mode") === "signup";
  const formTitle = signup ? "Create your account." : "Welcome back to Calyx.";
  return <main className="account">
    <header className="account-header content-width">
      <Brand /><Link to="/?workspace=1" className="subtle-link"><Icon name="back" /> Change workspace</Link>
    </header>
    <section className="account-layout">
      <div className="account-aside">
        <Flower small stage={4} /><p>{WORKSPACE}</p>
        <h2>A shared record for every borrower issue.</h2>
        <span>Follow a synthetic collections case from the first report through review and validation.</span>
      </div>
      <div className="account-card">
        <p className="eyebrow">{WORKSPACE}</p><h1>{formTitle}</h1>
        <p className="muted">Enter a simulated account to explore the workspace.</p>
        <nav className="account-tabs" aria-label="Account options">
          <Link to="/account" className={!signup ? "selected" : ""} aria-current={!signup ? "page" : undefined}>Sign in</Link>
          <Link to="/account?mode=signup" className={signup ? "selected" : ""} aria-current={signup ? "page" : undefined}>Create account</Link>
        </nav>
        <form key={String(signup)} className="account-form" onSubmit={event => {
          event.preventDefault();
          enter();
        }}>
          {signup && <label>Full name<input required type="text" autoComplete="off" placeholder="Demo user" maxLength={80} /></label>}
          <label>Demo email<input required type="email" autoComplete="off" placeholder="requester@calyx.demo" maxLength={120} /></label>
          <label>Demo password<input required type="password" autoComplete={signup ? "new-password" : "off"}
            placeholder="Enter a demo password" minLength={signup ? 8 : 1} maxLength={120} /></label>
          <Button type="submit" className="wide">{signup ? "Create demo account" : "Sign in to workspace"} <Icon name="arrow" /></Button>
        </form>
        <Button variant="secondary" className="wide" onClick={enter}>Use demo account</Button>
      </div>
    </section>
  </main>;
}
