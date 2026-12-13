from contextlib import closing
from itertools import islice
import json
from pathlib import Path
import re
import sqlite3
import subprocess
from urllib.parse import urlsplit

import httpx


SOURCE = {"app", "tests", "seed"}
TOP_LEVEL = {"business_rules.md", "config.yaml", "README.md", "requirements.txt"}
SOURCE_READ_CHARS = 20_000
INLINE_EVIDENCE_BYTES = 20_000
EVIDENCE_PREVIEW_BYTES = 12_000
GET_PATHS = re.compile(r"^/api/(?:health|meta|kpis|daily|ledger|dpd-buckets|leaderboard|loans|whatsapp/log|customers/[A-Za-z0-9_-]+)$")
SQL_FUNCTIONS = {"abs", "avg", "coalesce", "count", "date", "datetime", "glob", "instr", "julianday", "length",
                 "like", "lower", "max", "min", "nullif", "round", "strftime", "substr", "sum", "total", "upper"}


class Sandbox:
    def __init__(self, root, origin="http://127.0.0.1:8100"):
        self.root = Path(root).resolve()
        url = urlsplit(origin)
        if url.scheme != "http" or url.hostname != "127.0.0.1" or not url.port or url.path or url.query or url.fragment or url.username:
            raise ValueError("Sandbox origin must be a registered loopback address.")
        self.origin = origin

    def path(self, relative, *, source=False):
        path = Path(relative)
        if path.is_absolute() or path.anchor or not path.parts or any(part in ("..", ".git") for part in path.parts):
            raise ValueError("Use a relative public sandbox path.")
        allowed = path.parts[0] in SOURCE or len(path.parts) == 1 and path.name in TOP_LEVEL
        if not source:
            allowed = allowed or path.as_posix() in ("data/collections.db", "logs/app.log")
        resolved = self.root.joinpath(path).resolve()
        if not allowed or resolved != self.root.joinpath(path):
            raise ValueError("Path is outside the allowed sandbox files.")
        return resolved

    def read(self, relative, *, start_line=1, end_line=None):
        path = self.path(relative, source=True)
        if start_line < 1 or (end_line is not None and end_line < start_line):
            raise ValueError("Provide a valid inclusive line range starting at line 1.")
        with path.open(encoding="utf-8") as handle:
            if start_line == 1 and end_line is None:
                return handle.read(SOURCE_READ_CHARS)
            remaining = SOURCE_READ_CHARS
            chunks = []
            for line in islice(handle, start_line - 1, end_line):
                chunks.append(line[:remaining])
                remaining -= len(chunks[-1])
                if remaining == 0:
                    break
            return "".join(chunks)

    def search(self, text, *, logs=False):
        if not text:
            raise ValueError("Enter text to search for.")
        if logs:
            paths = [self.path("logs/app.log")]
        else:
            paths = sorted((self.root / "app").rglob("*"))
        matches = []
        for candidate in paths:
            if candidate.suffix not in (".py", ".yaml", ".html", ".js", ".css", ".log"):
                continue
            path = self.path(candidate.relative_to(self.root))
            with path.open(encoding="utf-8", errors="replace") as handle:
                for line_number, line in enumerate(handle, 1):
                    if text.casefold() in line.casefold():
                        matches.append({"file": path.relative_to(self.root).as_posix(), "line": line_number,
                                        "text": line.strip()[:300]})
                        if len(matches) == 40:
                            return matches
        return matches

    def query(self, sql):
        path = self.path("data/collections.db")
        if len(sql) > 2000 or not re.match(r"^\s*(SELECT|WITH)\b", sql, re.I):
            raise ValueError("Supply a single SELECT with up to 2,000 characters.")
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA query_only=ON")
            ticks = 0

            def bounded():
                nonlocal ticks
                ticks += 1
                return int(ticks > 1500)

            def authorize(action, first, second, _db, _trigger):
                if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ):
                    return sqlite3.SQLITE_OK
                if action == sqlite3.SQLITE_FUNCTION and second in SQL_FUNCTIONS:
                    return sqlite3.SQLITE_OK
                return sqlite3.SQLITE_DENY

            db.set_authorizer(authorize)
            db.set_progress_handler(bounded, 500)
            try:
                result = db.execute(sql)
                rows = [dict(row) for row in result.fetchmany(41)]
            except sqlite3.Error as error:
                raise ValueError(f"Read-only query refused or invalid: {error}") from None
            return {"rows": rows[:40], "truncated": len(rows) > 40}

    def _send(self, method, path, **kwargs):
        try:
            with httpx.Client(timeout=8, follow_redirects=False, trust_env=False) as client:
                response = client.request(method, self.origin + path, **kwargs)
        except httpx.HTTPError as error:
            raise ValueError(f"Sandbox request failed ({type(error).__name__}).") from None
        if response.status_code == 200:
            return {"status": 200, "body": response.json()}
        return {"status": response.status_code, "body": response.text[:300]}

    def call(self, path, params=None):
        if not GET_PATHS.fullmatch(path):
            raise ValueError("Only registered read-only API paths are available.")
        return self._send("GET", path, params=params)

    def simulate_dialer(self, loan_id, call_type, at):
        if (not re.fullmatch(r"LN-[0-9]{1,8}", loan_id) or call_type not in ("collection", "customer_callback")
                or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", at)):
            raise ValueError("Choose a synthetic loan, call type and explicit IST time.")
        return self._send("POST", "/api/dialer/call", json={"loan_id": loan_id, "call_type": call_type, "at": at})

    def approved_templates(self):
        path = self.root / "data" / "provider_state.json"
        if path.resolve() != path:
            raise ValueError("Provider data must belong to the registered sandbox.")
        state = json.loads(path.read_text(encoding="utf-8"))
        return {"approved_templates": state["approved_templates"]}

    def history(self, mode, path):
        self.path(path, source=True)
        if mode not in ("log", "blame"):
            raise ValueError("Choose log or blame.")
        args = ["log", "-n", "12", "--oneline"] if mode == "log" else ["blame", "--line-porcelain", "HEAD"]
        result = subprocess.run(["git", "--no-pager", *args, "--", path], cwd=self.root, capture_output=True,
                                timeout=10, encoding="utf-8", errors="replace")
        if result.returncode:
            raise ValueError("Git could not read the requested source history.")
        return result.stdout[:9000]


def bounded_result(cases, case_id, result):
    data = json.dumps(result, ensure_ascii=False)
    artifact = cases.add_artifact(case_id, data)
    encoded = data.encode("utf-8")
    if len(encoded) <= INLINE_EVIDENCE_BYTES:
        return {"evidence": result, "artifact_id": artifact}
    preview = encoded[:EVIDENCE_PREVIEW_BYTES].decode("utf-8", errors="ignore")
    return {"preview": preview, "artifact_id": artifact, "truncated": True}
