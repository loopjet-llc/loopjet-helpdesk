"""Side data for the framework ActivityTimeline: its payload carries neither
comment reactions nor comment attachments, and calls are helpdesk-only rows."""

import frappe
from frappe import _

from helpdesk.helpdesk.doctype.hd_ticket.api import get_call_logs
from helpdesk.ticket_comment_visibility import (
    INTERNAL_COMMUNICATION_FIELD,
    PUBLIC_NOTE_FIELD,
    ticket_comment_communication,
)
from helpdesk.utils import is_agent


@frappe.whitelist()
def get_comment_extras(ticket: str) -> dict:
    """One batched call per ticket open: {comments: {comment_name: {reactions,
    attachments}}, pinned_comments: [names, oldest first]}.
    Re-fetched by the client on helpdesk:comment-reaction-update."""
    ensure_agent_can_read(ticket)
    rows = frappe.get_list(
        "Comment",
        filters={
            "reference_doctype": "HD Ticket",
            "reference_name": ticket,
            "comment_type": "Comment",
        },
        fields=["name", "owner", "content", "is_pinned", PUBLIC_NOTE_FIELD],
        order_by="creation asc",
        limit_page_length=0,
    )
    can_write = frappe.has_permission("HD Ticket", "write", ticket)
    owner = frappe.session.user
    names = [row.name for row in rows]
    extras = {
        row.name: {
            "reactions": [],
            "attachments": [],
            "visibility": {
                "public": bool(row[PUBLIC_NOTE_FIELD]),
                "can_change": can_write and row.owner == owner,
            },
        }
        for row in rows
    }
    result = {
        "comments": extras,
        "pinned_comments": [row.name for row in rows if row.is_pinned],
        "communication_visibility": get_communication_visibility(ticket, can_write),
    }
    if not names:
        return result
    add_attachments(extras, {row.name: row.content or "" for row in rows})
    if frappe.db.get_single_value("HD Settings", "enable_comment_reactions"):
        add_reactions(extras, names)
    return result


def get_communication_visibility(ticket: str, can_write: bool) -> dict:
    rows = frappe.get_all(
        "Communication",
        filters={
            "reference_doctype": "HD Ticket",
            "reference_name": ticket,
            "sent_or_received": "Sent",
        },
        fields=[
            "name",
            "reference_doctype",
            "communication_type",
            "sent_or_received",
            "sender",
            "owner",
            "bcc",
            INTERNAL_COMMUNICATION_FIELD,
        ],
    )
    return {
        row.name: {
            "public": not row[INTERNAL_COMMUNICATION_FIELD],
            "can_change": can_write and row.owner == frappe.session.user,
        }
        for row in rows
        if ticket_comment_communication(row)
    }


@frappe.whitelist()
def get_ticket_calls(ticket: str) -> list[dict]:
    """Calls merged into the feed as custom rows; loaded on open, no realtime."""
    ensure_agent_can_read(ticket)
    return get_call_logs(ticket)


def ensure_agent_can_read(ticket: str) -> None:
    frappe.has_permission("HD Ticket", "read", ticket, throw=True)
    if not is_agent():
        frappe.throw(_("Not permitted"), frappe.PermissionError)


def add_attachments(extras: dict[str, dict], contents: dict[str, str]) -> None:
    files = frappe.get_all(
        "File",
        filters={
            "attached_to_doctype": "Comment",
            "attached_to_name": ["in", list(contents)],
        },
        fields=["name", "file_url", "file_name", "attached_to_name"],
    )
    for file in files:
        comment = file.pop("attached_to_name")
        # an inline image is attached so readers can load it, but it is not a chip
        if file["file_url"] in contents[comment]:
            continue
        extras[comment]["attachments"].append(file)


def add_reactions(extras: dict[str, dict], names: list[str]) -> None:
    """Same shape CommentBox consumed: one entry per emoji with its users."""
    current_user = frappe.session.user
    rows = frappe.get_all(
        "HD Comment Reaction",
        filters={"parenttype": "Comment", "parent": ["in", names]},
        fields=["parent", "emoji", "user"],
    )
    grouped: dict[tuple[str, str], dict] = {}
    for row in rows:
        entry = grouped.setdefault(
            (row.parent, row.emoji),
            {"emoji": row.emoji, "users": [], "current_user_reacted": False},
        )
        entry["users"].append(
            {"user": row.user, "full_name": frappe.utils.get_fullname(row.user)}
        )
        if row.user == current_user:
            entry["current_user_reacted"] = True
    for (parent, _emoji), entry in grouped.items():
        entry["count"] = len(entry["users"])
        extras[parent]["reactions"].append(entry)
