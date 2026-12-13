from datetime import date, timedelta, time
from pathlib import Path
from time import perf_counter
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints

from . import customers, dashboard, dialer, ledger, notifications, reports
from .db import connect
from .logging_setup import elapsed_ms, setup_logging
from .settings import DEFAULT_DATE, FIRST_DATE, ROOT, load_settings


DEFAULT_DAY = date.fromisoformat(DEFAULT_DATE)
FIRST_DAY = date.fromisoformat(FIRST_DATE)
STATIC = Path(__file__).with_name("static")


class LoanRequest(BaseModel):
    loan_id: str


class CallRequest(LoanRequest):
    call_type: Literal["collection", "customer_callback"]
    at: Annotated[str, StringConstraints(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")] | None = None


def create_app(root=ROOT):
    app = FastAPI(title="Collections Ops Console", openapi_url=None)
    settings = load_settings(root)
    zone = ZoneInfo(settings["business"]["timezone"])
    log = setup_logging(root / settings["app"]["log_path"])
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    def database():
        with connect(root / settings["app"]["db_path"]) as db:
            yield db

    def require_loan(db, loan_id):
        loan = db.execute("SELECT id, phone FROM loans WHERE id = ?", (loan_id,)).fetchone()
        if loan is None:
            raise HTTPException(404, "Loan not found")
        return loan

    @app.middleware("http")
    async def request_log(request, call_next):
        start = perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        except Exception:
            log.exception("request failed path=%s", request.url.path)
            raise
        finally:
            if request.url.path.startswith("/api/"):
                log.info("request method=%s path=%s status=%d duration_ms=%d",
                         request.method, request.url.path, status, elapsed_ms(start))

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/meta")
    def meta(db=Depends(database)):
        dates = [(FIRST_DAY + timedelta(days=i)).isoformat() for i in range((DEFAULT_DAY - FIRST_DAY).days + 1)]
        return {"branches": [row["name"] for row in db.execute("SELECT name FROM branches ORDER BY id")],
                "dates": dates, "timezone": zone.key, "default_date": DEFAULT_DATE}

    @app.get("/api/kpis")
    def kpis(date: date = DEFAULT_DAY, branch: str | None = None, db=Depends(database)):
        return dashboard.kpis(db, date, branch, zone, log)

    @app.get("/api/daily")
    def daily(end_date: date = DEFAULT_DAY, days: int = Query(7, ge=1, le=90),
              branch: str | None = None, db=Depends(database)):
        return dashboard.daily(db, end_date, days, branch, zone, log)

    @app.get("/api/ledger")
    def payments(date: date = DEFAULT_DAY, page: int = Query(1, ge=1),
                 page_size: int = Query(settings["ledger"]["page_size"], ge=1, le=500),
                 q: str = "", branch: str | None = None, db=Depends(database)):
        return ledger.ledger(db, date, page, page_size, q, branch, zone)

    @app.get("/api/dpd-buckets")
    def dpd_buckets(branch: str | None = None, db=Depends(database)):
        return reports.dpd_buckets(db, branch)

    @app.get("/api/leaderboard")
    def leaderboard(date: date = DEFAULT_DAY, db=Depends(database)):
        return reports.leaderboard(db, date, zone)

    @app.get("/api/loans")
    def loans(branch: str | None = None, db=Depends(database)):
        return customers.loans(db, branch)

    @app.post("/api/dialer/call")
    def call(body: CallRequest, db=Depends(database)):
        at = time.fromisoformat(body.at) if body.at else None
        return dialer.call(db, require_loan(db, body.loan_id), body.call_type, at, settings, log)

    @app.post("/api/whatsapp/send")
    def send(body: LoanRequest, db=Depends(database)):
        require_loan(db, body.loan_id)
        return notifications.send(db, body.loan_id, settings["whatsapp"]["reminder_template"],
                                  root / "data/provider_state.json", log)

    @app.get("/api/whatsapp/log")
    def delivery_log(db=Depends(database)):
        return notifications.delivery_log(db)

    @app.get("/api/customers/{loan_id}")
    def customer(loan_id: str, db=Depends(database)):
        detail = customers.customer(db, loan_id)
        if detail is None:
            raise HTTPException(404, "Loan not found")
        return detail

    return app


app = create_app()
