from __future__ import annotations

from typing import Any


def collect_actions(tool_name: str, result: dict[str, Any]) -> list[dict[str, Any]]:
    """Turn a successful tool result into frontend-friendly side effects."""
    actions: list[dict[str, Any]] = []
    if not isinstance(result, dict) or not result.get("ok", False):
        return actions
    if result.get("deleted"):
        actions.append(
            {
                "type": "deleted",
                "tool": tool_name,
                "event_id": result.get("event_id"),
                "plan_id": result.get("plan_id"),
            }
        )
    if result.get("event"):
        action_type = "event_deleted" if tool_name == "delete_event" else "event"
        actions.append({"type": action_type, "tool": tool_name, "event": result["event"]})
    if result.get("plan"):
        actions.append({"type": "plan", "tool": tool_name, "plan": result["plan"]})
    if result.get("reminder"):
        actions.append({"type": "reminder", "tool": tool_name, "reminder": result["reminder"]})
    if result.get("guest"):
        actions.append({"type": "guest", "tool": tool_name, "guest": result["guest"]})
    if result.get("task"):
        actions.append({"type": "task", "tool": tool_name, "task": result["task"]})
    if result.get("item") and isinstance(result["item"], dict) and result["item"].get("id"):
        actions.append({"type": "shopping", "tool": tool_name, "item": result["item"]})
    if result.get("gift"):
        actions.append({"type": "gift", "tool": tool_name, "gift": result["gift"]})
    if result.get("expense"):
        actions.append({"type": "expense", "tool": tool_name, "expense": result["expense"]})
    if result.get("memory"):
        actions.append({"type": "memory", "tool": tool_name, "memory": result["memory"]})
    if result.get("preferences"):
        actions.append({"type": "preferences", "tool": tool_name, "preferences": result["preferences"]})
    if result.get("report"):
        actions.append({"type": "report", "tool": tool_name, "report": result["report"]})
    if tool_name in {"generate_guest_invitations", "list_guest_invitations"} and result.get("invitations"):
        actions.append({"type": "invitations", "tool": tool_name, "invitations": result["invitations"]})
    if tool_name == "send_invitations" and result.get("sent") is not None:
        actions.append({"type": "invitations_sent", "tool": tool_name, "sent": result.get("sent"), "skipped": result.get("skipped", 0), "results": result.get("results", [])})
    if tool_name == "generate_invitation" and result.get("html"):
        actions.append(
            {
                "type": "invitation",
                "plan_id": result.get("plan_id"),
                "text": result.get("text"),
                "html": result.get("html"),
                "template": result.get("template"),
            }
        )
    return actions
