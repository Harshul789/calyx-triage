import React, { createContext, useContext, useEffect, useId, useRef, useState } from "react";
import { Flower } from "./Flower.jsx";
import { WORKSPACE, canViewInsights } from "./workspace.js";

export const Router = createContext(null);
export function useRouter() { return useContext(Router); }

export function Link({ to, children, onClick, ...props }) {
  const { navigate } = useRouter();
  return <a href={to} {...props} onClick={event => {
    onClick?.(event);
    if (!event.defaultPrevented && event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
      event.preventDefault();
      navigate(to);
    }
  }}>{children}</a>;
}

const icons = {
  arrow: "M5 12h13m-5-5 5 5-5 5",
  external: "M7 17 17 7M8 7h9v9",
  back: "M19 12H6m5 5-5-5 5-5",
  close: "m6 6 12 12M18 6 6 18",
  check: "m5 12 4 4L19 6",
  clock: "M12 7v5l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z",
  system: "M4 5h16v11H4zm3 15h10m-5-4v4M8 12l2-2 2 2 4-4",
  file: "M6 3h8l4 4v14H6zM14 3v5h4M9 12h6m-6 4h6",
  layers: "m12 3 9 5-9 5-9-5 9-5zm-8 9 8 5 8-5m-16 4 8 5 8-5",
  shield: "M12 3c2 2 5 3 8 3v5c0 5-3 8-8 10-5-2-8-5-8-10V6c3 0 6-1 8-3Zm-3 9 2 2 4-4",
  chevron: "m9 6 6 6-6 6",
  send: "m4 12 16-7-5 15-4-6-7-2Zm7 2 9-9",
  dot: "M12 8v.01M12 12v.01M12 16v.01",
  trash: "M4 7h16m-2 0-1 13H7L6 7m3 0V4h6v3m-5 4v5m4-5v5",
  plus: "M12 5v14M5 12h14",
};

export function Icon({ name, size = 17 }) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none"
    stroke="currentColor" strokeWidth="1.55" strokeLinecap="round" strokeLinejoin="round">
    <path d={icons[name]} />
  </svg>;
}
export function Brand() {
  return <Link to="/" className="brand"><span className="brand-mark"><Flower small stage={3} /></span>Calyx</Link>;
}

export function FloatingHeader({ children, navigationLabel, workspace = false }) {
  const Bar = navigationLabel ? "nav" : "div";
  return <header className="floating-header">
    <Bar className={workspace ? "floating-bar workspace-bar" : "floating-bar"} aria-label={navigationLabel}>
      {children}
    </Bar>
  </header>;
}

export function Button({ to, children, variant = "primary", className = "", ...props }) {
  const classes = "button " + variant + " " + className;
  if (to) return <Link to={to} className={classes} {...props}>{children}</Link>;
  return <button className={classes} type="button" {...props}>{children}</button>;
}

export function Badge({ children, tone = "neutral" }) {
  return <span className={"badge " + tone}>{children}</span>;
}
export function Empty({ title, children }) {
  return <div className="empty"><h3>{title}</h3>{children && <p>{children}</p>}</div>;
}

export function Modal({ title, children, close, className = "" }) {
  const dialog = useRef(null);
  useEffect(() => {
    const element = dialog.current;
    element.showModal();
    return () => { if (element.open) element.close(); };
  }, []);
  return <dialog ref={dialog} aria-labelledby="dialog-title" className={"dialog " + className}
    onCancel={event => { event.preventDefault(); close(); }}
    onClick={event => { if (event.target === dialog.current) close(); }}>
    <div className="dialog-content">
      <button className="icon-button dialog-close" onClick={close} aria-label="Close dialog"><Icon name="close" /></button>
      <h2 id="dialog-title">{title}</h2>
      {children}
    </div>
  </dialog>;
}

function AccountSwitcher({ actor, changeActor, people }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const trigger = useRef(null);
  const current = people.find(profile => profile.id === actor);
  function close() {
    trigger.current.focus();
    setOpen(false);
  }
  return <div className="account-switcher"
    onBlur={event => {
      if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
    }}
    onKeyDown={event => {
      if (open && event.key === "Escape") {
        event.preventDefault();
        close();
      }
    }}>
    <button type="button" className="account-trigger" ref={trigger}
      aria-label={`Switch demo account. Current account: ${current.name}, ${current.role}`}
      aria-expanded={open} aria-controls={id} onClick={event => {
        event.currentTarget.focus();
        setOpen(!open);
      }}>
      <span className="avatar" aria-hidden="true">{current.initials}</span>
      <span className="account-trigger-name">{current.name} · {current.role}</span>
      <Icon name="chevron" size={14} />
    </button>
    <div id={id} className="account-options" role="group" aria-label="Demo accounts" hidden={!open}>
      {people.map(profile => <button key={profile.id} type="button" className="account-option"
        aria-pressed={profile.id === actor} onClick={() => {
          changeActor(profile.id);
          close();
        }}>
        <span className="avatar" aria-hidden="true">{profile.initials}</span>
        <span><strong>{profile.name}</strong><small>{profile.role}</small></span>
        {profile.id === actor && <Icon name="check" size={15} />}
      </button>)}
    </div>
  </div>;
}

export function AppHeader({ state, actor, changeActor, people }) {
  const { pathname } = useRouter();
  const reviewCount = state?.approvals.filter(item => item.status === "pending" && item.role === actor).length ?? 0;
  const active = pathname.startsWith("/approvals") ? "approvals" : pathname.startsWith("/insights") ? "insights" : "cases";
  const links = [["cases", "/start", "Cases"], ["approvals", "/approvals", "Approvals"]];
  if (canViewInsights(people.find(person => person.id === actor))) links.push(["insights", "/insights", "Insights"]);
  return <FloatingHeader workspace>
    <div className="app-identity"><Brand /><span className="identity-divider" /><span>{WORKSPACE}</span></div>
    <nav className="app-nav" aria-label="Workspace navigation">
      {links.map(([id, to, name]) => <Link key={id} to={to} aria-current={active === id ? "page" : undefined}>
          {name}{id === "approvals" && reviewCount > 0 && <span className="nav-count">{reviewCount}</span>}
        </Link>)}
    </nav>
    <AccountSwitcher actor={actor} changeActor={changeActor} people={people} />
  </FloatingHeader>;
}

export function Tabs({ items, active, change, label }) {
  const refs = useRef([]);
  return <div className="tabs" role="tablist" aria-label={label}>
    {items.map(([id, name], index) => <button role="tab" type="button" aria-selected={active === id}
      tabIndex={active === id ? 0 : -1} id={id + "-tab"} aria-controls={id + "-panel"}
      ref={element => { refs.current[index] = element; }} key={id}
      onKeyDown={event => {
        let next;
        if (event.key === "ArrowRight") next = (index + 1) % items.length;
        if (event.key === "ArrowLeft") next = (index - 1 + items.length) % items.length;
        if (event.key === "Home") next = 0;
        if (event.key === "End") next = items.length - 1;
        if (next === undefined) return;
        event.preventDefault();
        change(items[next][0]);
        refs.current[next]?.focus();
      }}
      onClick={() => change(id)}>{name}</button>)}
  </div>;
}
