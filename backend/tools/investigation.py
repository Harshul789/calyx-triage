from backend.connectors.sandbox import Sandbox, bounded_result
from .registry import TEXT, Tool, arguments


def tools(settings):
    sandbox = Sandbox(settings.runtime / "sandbox")

    def evidence(action):
        def execute(cases, case_id, args):
            return bounded_result(cases, case_id, action(args))
        return execute

    return {
        "read_file": Tool("Read sandbox source or policy. Small files are returned in full. For a larger file, use inclusive 1-based start_line and end_line.",
                          arguments({"path": TEXT, "start_line": {"type": "integer", "minimum": 1},
                                     "end_line": {"type": "integer", "minimum": 1}}, ["path"]),
                          evidence(lambda args: sandbox.read(args["path"], start_line=args.get("start_line", 1),
                                                             end_line=args.get("end_line")))),
        "read_config": Tool("Read the live sandbox configuration.", arguments({}),
                            evidence(lambda _: sandbox.read("config.yaml"))),
        "query_db": Tool("Run a read-only SQLite query. Tables include payments, reversals, loans, branches and call_attempts.",
                         arguments({"sql": {"type": "string", "minLength": 1, "maxLength": 2000}}),
                         evidence(lambda args: sandbox.query(args["sql"]))),
        "search_logs": Tool("Search local sandbox logs for evidence.", arguments({"text": TEXT}),
                            evidence(lambda args: sandbox.search(args["text"], logs=True))),
        "search_code": Tool("Search application source for a literal text string.", arguments({"text": TEXT}),
                            evidence(lambda args: sandbox.search(args["text"]))),
        "git_history": Tool("Read the log or blame of an allowed sandbox file.",
                            arguments({"mode": {"type": "string", "enum": ["log", "blame"]}, "path": TEXT}),
                            evidence(lambda args: sandbox.history(args["mode"], args["path"]))),
        "call_app": Tool("Read sandbox API responses. Use a registered /api path and GET query parameters.",
                         arguments({"path": TEXT, "params": {"type": "object",
                                   "additionalProperties": {"type": ["string", "integer"]}}}, ["path"]),
                         evidence(lambda args: sandbox.call(args["path"], args.get("params")))),
        "simulate_dialer": Tool("Simulate a call permission check with a synthetic loan and explicit IST time.",
                                arguments({"loan_id": TEXT, "call_type": {
                                    "type": "string", "enum": ["collection", "customer_callback"]}, "at": TEXT}),
                                evidence(lambda args: sandbox.simulate_dialer(**args))),
        "approved_templates": Tool("Read provider-approved identifiers from the local mock without sending a message.",
                                   arguments({}), evidence(lambda _: sandbox.approved_templates())),
    }
