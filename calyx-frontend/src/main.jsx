import React, { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/crimson-pro";
import "./styles.css";
import { Account, Landing, WorkspaceSetup } from "./Entry.jsx";
import { CaseRoom, Start, Workspace } from "./Cases.jsx";
import { Approvals, Insights } from "./Review.jsx";
import { AppHeader, Button, Empty, Router } from "./ui.jsx";
import { canViewInsights, hasCaseFile } from "./workspace.js";
import { sendAction, useConnectedWorkspace } from "./connected.js";

function currentLocation() {
  return { pathname: window.location.pathname, search: window.location.search };
}

function App() {
  const [location, setLocation] = useState(currentLocation);
  const [actor, setActor] = useState(() => sessionStorage.getItem("calyx-connected-account"));
  const [actionError, setActionError] = useState("");
  const pendingAction = useRef(false);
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
  const path = location.pathname.replace(/\/$/, "") || "/";
  const match = path.match(/^\/(cases|workspace)\/([0-9a-f]{32})$/);
  const backend = useConnectedWorkspace(actor, match?.[2], path);
  const isEntry = path === "/" || path === "/account" || path === "/workspaces/new";
  const profile = backend.people.find(person => person.id === actor);
  const hideInsights = path === "/insights" && profile && !canViewInsights(profile);
  useEffect(() => {
    if (!actor && !isEntry) navigate("/?workspace=1", { replace: true });
    if (hideInsights) navigate("/start", { replace: true });
    document.title = path === "/" ? "Calyx · Lending operations" : "Calyx · Demo Workspace";
  }, [actor, isEntry, hideInsights, path, navigate]);

  function changeActor(id) {
    setActor(id);
    setActionError("");
    sessionStorage.setItem("calyx-connected-account", id);
  }
  async function dispatch(action) {
    if (pendingAction.current) return null;
    pendingAction.current = true;
    setActionError("");
    try {
      return await sendAction(action);
    } catch (error) {
      setActionError(error.message);
      return null;
    } finally {
      pendingAction.current = false;
    }
  }
  function enter(member) {
    changeActor(member);
    navigate("/start");
  }
  const router = { ...location, pathname: path, navigate };
  const people = backend.people;
  if (path === "/") return <Router.Provider value={router}><Landing key={location.search} people={people} /></Router.Provider>;
  if (path === "/account") return <Router.Provider value={router}><Account enter={enter} people={people} error={backend.error} /></Router.Provider>;
  if (path === "/workspaces/new") return <Router.Provider value={router}><WorkspaceSetup /></Router.Provider>;
  if (!actor) return null;

  const state = backend.state;
  const record = match ? state?.cases.find(item => item.id === match[2]) : null;
  let page;
  if (!state) page = <main id="main" className="app-width missing" role="status">
    {backend.error || backend.requestError || "Loading workspace…"}
  </main>;
  else if (path === "/start") page = <Start key={actor} state={state} actor={actor} dispatch={dispatch} />;
  else if (path === "/approvals") page = <Approvals state={state} actor={actor} dispatch={dispatch} />;
  else if (path === "/insights" && canViewInsights(profile)) page = <Insights state={state} />;
  else if (match?.[1] === "cases" && record && !hasCaseFile(record)) {
    page = <main id="main" className="app-width missing">
      <Empty title="Case file pending">The case file opens after triage identifies work to track or the case closes.</Empty>
      <Button to={"/workspace/" + record.id} variant="secondary">Open chat</Button>
    </main>;
  }
  else if (record) {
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
    {people.some(person => person.id === actor) &&
      <AppHeader state={state} actor={actor} changeActor={changeActor} people={people} />}
    {state && (actionError || backend.requestError) && <div className="app-width api-notice" role="alert">{actionError || backend.requestError}</div>}
    {page}
  </Router.Provider>;
}

createRoot(document.getElementById("root")).render(<App />);
