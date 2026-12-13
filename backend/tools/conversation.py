from .registry import TEXT, Tool, arguments


def ask_user(cases, case_id, args):
    questions = args["questions"]
    text = "\n".join(f"{index}. {question.strip()}" for index, question in enumerate(questions, 1))
    cases.message(case_id, "agent", "agent", text, waiting=True)
    return {"asked": len(questions), "message": text}


def check_questions(args):
    if any(not question.strip() for question in args["questions"]):
        return "Each question must contain text."
    return None


def send_update(cases, case_id, args):
    text = args["text"].strip()
    if not text:
        raise ValueError("Enter a message.")
    cases.message(case_id, "agent", "agent", text)
    return {"message": text}


def tools():
    return {
        "ask_user": Tool(
            "Send one to three specific questions to the requester and wait for a reply.",
            arguments({"questions": {"type": "array", "items": TEXT, "minItems": 1, "maxItems": 3}}),
            ask_user, check_questions, ends_run=True,
        ),
        "send_update": Tool("Send interim progress while handling a case. Use the final answer for a completed summary.",
                            arguments({"text": TEXT}), send_update),
    }
