from backend.runtime.product import ProductWork, SECTIONS
from .registry import TEXT, Tool, arguments


def tools(workflow, actor):
    product = ProductWork(workflow)
    sections = {section: {"type": "string", "minLength": 1, "maxLength": 1800} for section in SECTIONS}
    ticket = arguments({"title": TEXT, "description": TEXT, "assignee": TEXT})
    return {
        "set_requirement": Tool("Record a proposed requirement and its owner.",
                                 arguments({"key": TEXT, "text": TEXT, "owner": TEXT}),
                                 lambda _, case, args: product.set_requirement(case, actor, **args)),
        "raise_conflict": Tool("Preserve both positions and alert the Product Owner.",
                               arguments({"key": TEXT, "alternative": TEXT, "stakeholder": TEXT}),
                               lambda _, case, args: {**product.raise_conflict(case, actor, **args),
                                                      "stop_reason": "waiting for conflict resolution"}, ends_run=True),
        "update_prd_section": Tool("Create a new PRD version by updating the supplied named sections.",
                                   arguments({"sections": arguments(sections, [])}),
                                   lambda _, case, args: product.draft(case, args["sections"], actor)),
        "approve_prd": Tool("Ask the Product Owner to approve the exact PRD version and digest.",
                            arguments({"version": {"type": "integer", "minimum": 1},
                                       "digest": {"type": "string", "pattern": "^[0-9a-f]{64}$"}}),
                            lambda _, case, args: product.approve(case, **args),
                            needs_approval=True, approval_role="product_owner"),
        "create_tickets": Tool("Create local delivery tickets from the approved PRD.",
                               arguments({"tickets": {"type": "array", "items": ticket, "minItems": 1, "maxItems": 8}}),
                               lambda _, case, args: product.tickets(case, args["tickets"])),
    }
