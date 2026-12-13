import React, { useCallback, useEffect, useReducer, useState } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/crimson-pro";
import "./styles.css";
import { Account, Landing, WorkspaceSetup } from "./Entry.jsx";
import { CaseRoom, Start, Workspace } from "./Cases.jsx";
import { Approvals, Insights } from "./Review.jsx";
import { AppHeader, Button, Empty, Router } from "./ui.jsx";
import { canSeeCase, demoReducer, loadActor, loadDemo, saveActor, saveDemo } from "./demo.js";

function currentLocation() {
  return { pathname: window.location.pathname, search: window.location.search };
}

function App() {
  const [location, setLocation] = useState(currentLocation);
  const [state, dispatch] = useReducer(demoReducer, undefined, loadDemo);
  const [actor, setActor] = useState(loadActor);
  const navigate = useCallback((to, options = {}) => {
    const method = options.replace ? "replaceState" : "pushState";
    if (window.location.pathname + window.location.search + window.location.hash !== to) {
      window.history[method](null, "", to);
    }
    setLocation(currentLocation());
    if (options.scroll !== false) window.scrollTo({ top: 0, behavior: "instant" });
  }, []);

  useEffect(() => {
    const pop = () => setLocation(currentLocation());
    window.addEventListener("popstate", pop);
    return () => window.removeEventListener("popstate", pop);
  }, []);
  useEffect(() => { saveDemo(state); }, [state]);
  useEffect(() => {
    const due = state.cases.map(record => record.due).filter(Number.isFinite);
    if (!due.length) return;
    const timer = window.setTimeout(() => dispatch({ type: "tick", now: Date.now() }),
      Math.max(0, Math.min(...due) - Date.now()));
    return () => window.clearTimeout(timer);
  }, [state.cases]);

  const path = location.pathname.replace(/\/$/, "") || "/";
  const isEntry = path === "/" || path === "/account" || path === "/workspaces/new";
  useEffect(() => {
    if (!actor && !isEntry) navigate("/?workspace=1", { replace: true });
    document.title = path === "/" ? "Calyx · Lending operations" : "Calyx · Demo Workspace";
  }, [actor, isEntry, path, navigate]);

  function changeActor(id) { setActor(id); saveActor(id); }
  function enter(member) {
    changeActor(member);
    navigate("/start");
  }
  const router = { ...location, pathname: path, navigate };
  if (path === "/") return <Router.Provider value={router}><Landing key={location.search} /></Router.Provider>;
  if (path === "/account") return <Router.Provider value={router}><Account enter={enter} /></Router.Provider>;
  if (path === "/workspaces/new") return <Router.Provider value={router}><WorkspaceSetup /></Router.Provider>;
  if (!actor) return null;

  const match = path.match(/^\/(cases|workspace)\/(CLX-\d+)$/);
  const record = match ? state.cases.find(item => item.id === match[2]) : null;
  let page;
  if (path === "/start") page = <Start key={actor} state={state} actor={actor} dispatch={dispatch} />;
  else if (path === "/approvals") page = <Approvals state={state} actor={actor} dispatch={dispatch} />;
  else if (path === "/insights") page = <Insights state={state} actor={actor} dispatch={dispatch} />;
  else if (match && canSeeCase(record, actor)) {
    const Page = match[1] === "workspace" ? Workspace : CaseRoom;
    page = <Page key={actor + ":" + record.id} state={state} record={record} actor={actor} dispatch={dispatch} />;
  } else {
    page = <main id="main" className="app-width missing">
      <Empty title={match ? "Case unavailable" : "Page unavailable"}>
        {match ? "This case doesn’t exist in this demo or is unavailable to the selected role." : "Go back to the workspace to continue."}
      </Empty>
      <Button to="/start" variant="secondary">Back to Start</Button>
    </main>;
  }

  return <Router.Provider value={router}>
    <a className="skip-link" href="#main">Skip to content</a>
    <AppHeader state={state} actor={actor} changeActor={changeActor} />
    {page}
  </Router.Provider>;
}

createRoot(document.getElementById("root")).render(<App />);
