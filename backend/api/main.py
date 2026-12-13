import asyncio
from contextlib import asynccontextmanager
import json
import logging
from time import time
from typing import Annotated
import yaml

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.cli import model_client
from backend.config import Settings
from backend.connectors.git_ops import git
from backend.engine.loop import work_one
from backend.engine.playbooks import load_playbook
from backend.llm.cost import Metered
from backend.memory.artifacts import atomic_write, case_directory
from backend.memory.cases import Cases
from backend.memory.knowledge import initialise_knowledge, read_knowledge
from backend.runtime.learning import decide as decide_lesson, override_classification
from backend.runtime.ownership import reopen, update_ticket
from backend.runtime.product import ProductWork
from backend.runtime.validation import confirm
from backend.runtime.workflow import Workflow


Actor = Annotated[str, Header(alias="X-User")]
log = logging.getLogger(__name__)


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=3000)


class Create(Text):
    title: str = Field(min_length=1, max_length=140)


class Review(BaseModel):
    approved: bool
    comment: str = Field(default="", max_length=600)


class ClockAdvance(BaseModel):
    hours: int = Field(ge=1, le=8760)


class TicketUpdate(BaseModel):
    status: str
    blocker: str = Field(default="", max_length=600)


class ConflictResolution(BaseModel):
    resolution: str = Field(min_length=1, max_length=600)
    reason: str = Field(min_length=1, max_length=600)


class Override(BaseModel):
    category: str
    reason: str = Field(min_length=1, max_length=600)


class PlaybookEdit(BaseModel):
    markdown: str = Field(min_length=1, max_length=8000)


class Reset(BaseModel):
    confirmation: str


def create_app(settings=None, model_factory=None):
    settings = settings or Settings.load()
    cases = Cases(settings)
    cases.initialise()
    workflow = Workflow(cases)
    product = ProductWork(workflow)
    @asynccontextmanager
    async def lifespan(_app):
        async def service_queue():
            while not stop.is_set():
                try:
                    await asyncio.to_thread(drain)
                except Exception as error:
                    log.warning("Queue worker iteration failed: %s", type(error).__name__)
                try:
                    await asyncio.wait_for(stop.wait(), timeout=2)
                except TimeoutError:
                    pass

        stop = asyncio.Event()
        worker = asyncio.create_task(service_queue()) if settings.api_key or model_factory else None
        try:
            yield
        finally:
            stop.set()
            if worker is not None:
                await worker

    app = FastAPI(title="Triage OS", docs_url=None, redoc_url=None, lifespan=lifespan)
    connected_frontend = settings.root / "calyx-frontend" / "dist-connected"
    frontend = connected_frontend if (connected_frontend / "index.html").is_file() else settings.root / "frontend" / "dist"
    if (frontend / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=frontend / "assets"), name="assets")

    def role(actor, allowed=None):
        with cases.connect() as db:
            try:
                value = workflow.role(db, actor)
            except ValueError as error:
                raise HTTPException(401, str(error)) from None
        if allowed and value not in (*allowed, "admin"):
            raise HTTPException(403, "This action requires a different role.")
        return value

    def access(case_id, actor):
        role(actor)
        with cases.connect() as db:
            try:
                case = cases.require(db, case_id)
            except ValueError as error:
                raise HTTPException(404, str(error)) from None
            try:
                workflow.case_role(db, case, actor)
            except ValueError as error:
                raise HTTPException(403, str(error)) from None
            cost = db.execute("SELECT COALESCE(SUM(cost_nanos),0) FROM llm_calls WHERE case_id=?",
                              (case_id,)).fetchone()[0]
            return {**dict(case), "cost_nanos": cost}

    def query(sql, parameters=()):
        with cases.connect() as db:
            return [dict(row) for row in db.execute(sql, parameters)]

    def drain(case_id=None):
        if not settings.api_key and model_factory is None:
            return
        if not query("""
            SELECT 1 FROM queue q JOIN cases c ON c.id=q.case_id
            WHERE (q.status='pending' AND c.status='active' AND (? IS NULL OR q.case_id=?))
               OR (q.status='processing' AND q.lease_until<=?)
            LIMIT 1
            """, (case_id, case_id, time())):
            return
        initialise_knowledge(settings)
        model = model_factory() if model_factory else Metered(model_client(settings, "gemini"), cases, settings)
        for _ in range(6):
            result = work_one(settings, cases, model, case_id)
            if not result or result["status"] != "done":
                break

    @app.exception_handler(ValueError)
    async def invalid(_request, error):
        from fastapi.responses import JSONResponse

        return JSONResponse({"detail": str(error)}, status_code=409)

    @app.get("/")
    def home():
        if (frontend / "index.html").is_file():
            return FileResponse(frontend / "index.html")
        return {"status": "ok", "app": "Triage OS API"}

    @app.get("/account", include_in_schema=False)
    @app.get("/workspaces/new", include_in_schema=False)
    @app.get("/start", include_in_schema=False)
    @app.get("/approvals", include_in_schema=False)
    @app.get("/insights", include_in_schema=False)
    @app.get("/workspace/{case_id}", include_in_schema=False)
    @app.get("/cases/{case_id}", include_in_schema=False)
    def calyx_page(case_id: str | None = None):
        if frontend != connected_frontend:
            raise HTTPException(404, "Build the connected Calyx frontend first.")
        return FileResponse(frontend / "index.html")

    @app.get("/bloom-still.webp", include_in_schema=False)
    def calyx_poster():
        if frontend != connected_frontend:
            raise HTTPException(404)
        return FileResponse(frontend / "bloom-still.webp")

    @app.get("/mark.svg", include_in_schema=False)
    def calyx_mark():
        if frontend != connected_frontend:
            raise HTTPException(404)
        return FileResponse(frontend / "mark.svg")

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/users")
    def users(actor: Actor):
        role(actor)
        return query("SELECT id,name,role FROM users ORDER BY id")

    @app.get("/api/products")
    def products(actor: Actor):
        role(actor)
        return query("SELECT id,name FROM products ORDER BY name")

    @app.get("/api/cases")
    def list_cases(actor: Actor):
        actor_role = role(actor)
        return query("""
            SELECT c.*, (SELECT COALESCE(SUM(l.cost_nanos),0) FROM llm_calls l WHERE l.case_id=c.id) AS cost_nanos
            FROM cases c WHERE ?!='requester' OR c.requester_id=?
            OR EXISTS(SELECT 1 FROM case_stakeholders s WHERE s.case_id=c.id AND s.user_id=?)
            ORDER BY c.updated_at DESC LIMIT 100
            """, (actor_role, actor, actor))

    @app.post("/api/cases", status_code=201)
    def create_case(body: Create, actor: Actor, background: BackgroundTasks):
        role(actor)
        case_id = cases.create(body.title, actor)
        workflow.submit(case_id, body.text, actor)
        background.add_task(drain, case_id)
        return access(case_id, actor)

    @app.get("/api/cases/{case_id}")
    def get_case(case_id: str, actor: Actor):
        return access(case_id, actor)

    @app.post("/api/cases/{case_id}/messages", status_code=202)
    def message(case_id: str, body: Text, actor: Actor, background: BackgroundTasks):
        access(case_id, actor)
        event = workflow.submit(case_id, body.text, actor)
        background.add_task(drain, case_id)
        return {"event_id": event}

    @app.post("/api/cases/{case_id}/run", status_code=202)
    def run(case_id: str, actor: Actor, background: BackgroundTasks, retry: bool = False):
        access(case_id, actor)
        if retry:
            workflow.retry(case_id, actor)
        background.add_task(drain, case_id)
        return {"queued": True}

    @app.get("/api/cases/{case_id}/messages")
    def messages(case_id: str, actor: Actor):
        access(case_id, actor)
        return query("SELECT role,text,author_id FROM messages WHERE case_id=? ORDER BY id DESC LIMIT 100", (case_id,))[::-1]

    @app.get("/api/cases/{case_id}/case.md", response_class=PlainTextResponse)
    def case_markdown(case_id: str, actor: Actor):
        access(case_id, actor)
        return cases.render(case_id)

    @app.get("/api/cases/{case_id}/items")
    def items(case_id: str, actor: Actor):
        access(case_id, actor)
        return [{**row, "payload": json.loads(row["payload"])}
                for row in query("SELECT * FROM case_items WHERE case_id=? ORDER BY id", (case_id,))]

    @app.get("/api/cases/{case_id}/timeline")
    def timeline(case_id: str, actor: Actor, after: int = Query(0, ge=0)):
        access(case_id, actor)
        return [event for event in cases.timeline(case_id) if event["id"] > after]

    @app.get("/api/cases/{case_id}/events")
    async def event_stream(case_id: str, request: Request, actor: Actor, after: int = Query(0, ge=0),
                           once: bool = False):
        access(case_id, actor)

        async def stream():
            cursor = after
            while not await request.is_disconnected():
                events = await asyncio.to_thread(cases.timeline, case_id)
                for event in events:
                    if event["id"] > cursor:
                        cursor = event["id"]
                        yield f"id: {cursor}\nevent: case-event\ndata: {json.dumps(event)}\n\n"
                if once:
                    break
                yield ": heartbeat\n\n"
                await asyncio.sleep(1)

        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

    @app.get("/api/cases/{case_id}/artifacts/{artifact_id}")
    def artifact(case_id: str, artifact_id: int, actor: Actor):
        access(case_id, actor)
        rows = query("SELECT filename FROM artifacts WHERE case_id=? AND id=?", (case_id, artifact_id))
        if not rows:
            raise HTTPException(404, "Unknown artifact.")
        path = case_directory(settings.root, case_id) / "artifacts" / rows[0]["filename"]
        if path.resolve() != path or not path.is_file():
            raise HTTPException(404, "Artifact file unavailable.")
        return FileResponse(path, media_type="text/plain")

    @app.get("/api/cases/{case_id}/prd")
    def prd(case_id: str, actor: Actor):
        access(case_id, actor)
        return product.versions(case_id)

    @app.get("/api/cases/{case_id}/tickets")
    def tickets(case_id: str, actor: Actor):
        access(case_id, actor)
        return query("SELECT * FROM tickets WHERE case_id=? ORDER BY id", (case_id,))

    @app.get("/api/cases/{case_id}/prs")
    def prs(case_id: str, actor: Actor):
        access(case_id, actor)
        return query("SELECT * FROM prs WHERE case_id=? ORDER BY id", (case_id,))

    @app.get("/api/cases/{case_id}/conflicts")
    def conflicts(case_id: str, actor: Actor):
        access(case_id, actor)
        return query("SELECT * FROM conflicts WHERE case_id=? ORDER BY id", (case_id,))

    @app.post("/api/cases/{case_id}/stakeholders/{stakeholder}")
    def invite(case_id: str, stakeholder: str, actor: Actor):
        access(case_id, actor)
        product.invite(case_id, actor, stakeholder)
        return {"invited": stakeholder}

    @app.post("/api/conflicts/{conflict_id}")
    def resolve(conflict_id: int, body: ConflictResolution, actor: Actor, background: BackgroundTasks):
        role(actor, ("product_owner",))
        result = product.resolve(conflict_id, actor, body.resolution, body.reason)
        background.add_task(drain, result["case_id"])
        return result

    @app.patch("/api/tickets/{ticket_id}")
    def ticket(ticket_id: int, body: TicketUpdate, actor: Actor, background: BackgroundTasks):
        role(actor, ("engineer", "product_owner"))
        result = update_ticket(workflow, ticket_id, actor, body.status, body.blocker)
        case_id = query("SELECT case_id FROM tickets WHERE id=?", (ticket_id,))[0]["case_id"]
        background.add_task(drain, case_id)
        return result

    @app.get("/api/approvals")
    def approvals(actor: Actor):
        visible = {case["id"] for case in list_cases(actor)}
        return [row for row in query("SELECT * FROM approvals ORDER BY id DESC LIMIT 200") if row["case_id"] in visible]

    @app.post("/api/approvals/{approval_id}")
    def approve(approval_id: int, body: Review, actor: Actor, background: BackgroundTasks):
        actor_role = role(actor)
        matches = query("SELECT required_role FROM approvals WHERE id=?", (approval_id,))
        if not matches:
            raise HTTPException(404, "Unknown approval.")
        if actor_role not in ("admin", matches[0]["required_role"]):
            raise HTTPException(403, "The selected role cannot decide this approval.")
        case_id = workflow.decide(approval_id, actor, body.approved, body.comment)
        background.add_task(drain, case_id)
        return {"case_id": case_id}

    @app.post("/api/cases/{case_id}/validate")
    def validate(case_id: str, body: Review, actor: Actor, background: BackgroundTasks):
        access(case_id, actor)
        result = confirm(workflow, case_id, actor, body.approved, body.comment)
        if not body.approved:
            background.add_task(drain, case_id)
        return result

    @app.post("/api/cases/{case_id}/reopen")
    def reopen_case(case_id: str, body: Text, actor: Actor, background: BackgroundTasks):
        access(case_id, actor)
        result = reopen(workflow, case_id, actor, body.text)
        background.add_task(drain, case_id)
        return result

    @app.post("/api/cases/{case_id}/override")
    def override(case_id: str, body: Override, actor: Actor):
        access(case_id, actor)
        role(actor, ("product_owner",))
        return override_classification(workflow, case_id, actor, body.category, body.reason)

    @app.get("/api/clock")
    def clock(actor: Actor):
        role(actor)
        return query('SELECT "current_time" AS time FROM clock')[0]

    @app.post("/api/clock")
    def advance(body: ClockAdvance, actor: Actor, background: BackgroundTasks):
        if role(actor) != "admin":
            raise HTTPException(403, "Clock control requires Admin.")
        result = workflow.advance(actor, body.hours)
        for case_id in set(result["fired"]):
            background.add_task(drain, case_id)
        return result

    @app.get("/api/notifications")
    def notifications(actor: Actor):
        role(actor)
        return query("SELECT * FROM notifications WHERE recipient=? ORDER BY id DESC LIMIT 100", (actor,))

    @app.get("/api/insights")
    def insights(actor: Actor):
        role(actor)
        return {**cases.cost(), "global_cap_usd": settings.global_cap_usd, "case_cap_usd": settings.case_cap_usd}

    @app.get("/api/llm-calls")
    def llm_calls(actor: Actor):
        role(actor, ("product_owner", "engineer"))
        return query("SELECT * FROM llm_calls ORDER BY id DESC LIMIT 100")

    @app.get("/api/evaluations")
    def evaluations(actor: Actor):
        role(actor, ("product_owner", "engineer"))
        path = settings.runtime / "evals" / "summary.json"
        if not path.is_file():
            return {"evaluated_cases": 0, "correct_classifications": 0, "completed_resolution_paths": 0}
        return json.loads(path.read_text(encoding="utf-8"))

    @app.get("/api/lessons")
    def lessons(actor: Actor):
        current = role(actor)
        return query("SELECT * FROM lessons WHERE status='approved' OR ?='admin' ORDER BY id DESC", (current,))

    @app.post("/api/lessons/{lesson_id}")
    def lesson(lesson_id: int, body: Review, actor: Actor):
        if role(actor) != "admin":
            raise HTTPException(403, "Lesson review requires Admin.")
        return decide_lesson(settings, workflow, lesson_id, actor, body.approved)

    @app.get("/api/playbooks/{name}", response_class=PlainTextResponse)
    def get_playbook(name: str, actor: Actor):
        role(actor, ("product_owner", "engineer"))
        initialise_knowledge(settings)
        try:
            load_playbook(settings, name)
        except FileNotFoundError:
            raise HTTPException(404, "Unknown playbook.") from None
        return read_knowledge(settings, f"playbooks/{name.replace('_', '-')}.md")

    @app.put("/api/playbooks/{name}")
    def put_playbook(name: str, body: PlaybookEdit, actor: Actor):
        if role(actor) != "admin":
            raise HTTPException(403, "Playbook edits require Admin.")
        original = get_playbook(name, actor)
        root = settings.runtime / "knowledge"
        path = root / "playbooks" / (name.replace("_", "-") + ".md")
        atomic_write(path, body.markdown)
        try:
            load_playbook(settings, name)
        except (ValueError, OSError, yaml.YAMLError):
            atomic_write(path, original)
            raise ValueError("Invalid playbook frontmatter. The previous version was restored.") from None
        git(root, "add", "--", str(path))
        if git(root, "status", "--porcelain", "--", str(path)):
            git(root, "commit", "--only", "-m", f"docs(playbook): update {name}", "--", str(path))
        return {"name": name}

    @app.put("/api/admin/fault/{name}")
    def fault(name: str, actor: Actor, enabled: bool = True):
        if role(actor) != "admin":
            raise HTTPException(403, "Failure injection requires Admin.")
        workflow.set_fault(actor, name, enabled)
        return {"enabled": enabled}

    @app.get("/api/knowledge")
    def knowledge(actor: Actor, query_text: str = Query(alias="q", min_length=1, max_length=600)):
        role(actor)
        from backend.memory.retrieval import lookup, refresh

        initialise_knowledge(settings)
        refresh(settings, cases)
        return lookup(cases, query_text)

    @app.post("/api/admin/reset")
    def reset(body: Reset, actor: Actor):
        if role(actor) != "admin":
            raise HTTPException(403, "Platform reset requires Admin.")
        if body.confirmation != "RESET PLATFORM":
            raise ValueError("The reset must explicitly confirm RESET PLATFORM.")
        if query("SELECT 1 FROM runs WHERE status='running' LIMIT 1"):
            raise ValueError("Wait for the active worker before resetting.")
        from scripts.reset_all import reset_platform

        reset_platform(settings)
        return {"reset": "cases and knowledge", "retained": "model spend and sandbox"}

    return app


app = create_app()
