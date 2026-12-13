from backend.memory.retrieval import lookup, refresh
from backend.runtime.learning import publish_wiki, save_candidate
from .registry import TEXT, Tool, arguments


def tools(settings):
    def search(cases, case_id, args, similar):
        refresh(settings, cases)
        return {"matches": lookup(cases, args["query"], similar=similar)}

    return {
        "search_knowledge": Tool("Search product sources, dated wiki notes and approved lessons. Prefer immutable sources.",
                                 arguments({"query": TEXT}), lambda cases, case, args: search(cases, case, args, False)),
        "find_similar_cases": Tool("Find related closed reports. Ask the requester before classifying a duplicate.",
                                   arguments({"query": TEXT}), lambda cases, case, args: search(cases, case, args, True)),
        "propose_lesson": Tool("Create a lesson candidate for an Admin to review.",
                               arguments({"text": TEXT, "tags": {"type": "array", "items": TEXT, "maxItems": 6}}),
                               lambda cases, case, args: {"lesson_id": save_candidate(cases, case, **args)}),
        "propose_wiki_update": Tool("Commit a wiki note with explicit source and case provenance.",
                                    arguments({"slug": TEXT, "body": {"type": "string", "maxLength": 4000},
                                               "source": TEXT}),
                                    lambda cases, case, args: publish_wiki(settings, cases, case, **args)),
    }
