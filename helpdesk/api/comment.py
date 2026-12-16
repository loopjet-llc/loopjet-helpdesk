import frappe
from frappe import _
from frappe.utils import cint

from helpdesk import notifications
from helpdesk.ticket_comment_visibility import (
    INTERNAL_COMMUNICATION_FIELD,
    PUBLIC_NOTE_FIELD,
    VISIBILITY_CHANGED_EVENT,
    set_communication_visibility,
    ticket_comment_communication,
    ticket_note,
)
from helpdesk.utils import agent_only, get_doc_room, publish_event

PRESET_EMOJIS = ["👍", "👎", "❤️", "🎉", "👀", "✅"]


@frappe.whitelist()
def toggle_reaction(comment: str, emoji: str) -> dict | None:
    doc = frappe.get_doc("Comment", comment)
    if doc.reference_doctype != "HD Ticket":
        frappe.throw(_("Reactions are only supported on ticket comments"))
    frappe.has_permission("Comment", "read", doc, throw=True)
    frappe.has_permission("HD Ticket", "write", doc.reference_name, throw=True)

    if not frappe.db.get_single_value("HD Settings", "enable_comment_reactions"):
        return

    if emoji not in PRESET_EMOJIS:
        frappe.throw(
            _("Invalid emoji. Only preset emojis are allowed: {0}").format(
                ", ".join(PRESET_EMOJIS)
            )
        )

    user = frappe.session.user
    # serialise concurrent toggles on this comment so two requests can't both insert
    frappe.db.get_value("Comment", comment, "name", for_update=True)
    existing = frappe.db.get_value(
        "HD Comment Reaction",
        {"parenttype": "Comment", "parent": comment, "user": user},
        ["name", "emoji"],
        as_dict=True,
        for_update=True,  # locking read sees the row a just-committed toggle inserted
    )
    # child rows are written directly: a doc.save() would restamp the
    # comment, rewrite the ticket's _comments cache and race other reactors
    if existing and existing.emoji == emoji:
        frappe.db.delete("HD Comment Reaction", {"name": existing.name})
        action = "removed"
    elif existing:
        frappe.db.set_value("HD Comment Reaction", existing.name, "emoji", emoji)
        action = "changed"
    else:
        frappe.get_doc(
            {
                "doctype": "HD Comment Reaction",
                "parenttype": "Comment",
                "parent": comment,
                "parentfield": "reactions",
                "emoji": emoji,
                "user": user,
            }
        ).insert(ignore_permissions=True)
        action = "added"

    doc.reload()
    notifications.notify_reaction(doc, user)

    publish_event(
        "helpdesk:comment-reaction-update",
        room=get_doc_room("HD Ticket", doc.reference_name),
        data={"comment": comment, "ticket_id": doc.reference_name},
    )

    return {"action": action, "emoji": emoji}


@frappe.whitelist()
def get_reactions(comment: str) -> list[dict]:
    if not frappe.db.get_single_value("HD Settings", "enable_comment_reactions"):
        return []

    doc = frappe.get_doc("Comment", comment)
    frappe.has_permission("Comment", "read", doc, throw=True)
    current_user = frappe.session.user

    reactions_map = {}
    for r in doc.reactions:
        if r.emoji not in reactions_map:
            reactions_map[r.emoji] = {
                "emoji": r.emoji,
                "users": [],
                "current_user_reacted": False,
            }

        user_info = frappe.get_cached_doc("User", r.user)
        reactions_map[r.emoji]["users"].append(
            {"user": r.user, "full_name": user_info.full_name or r.user}
        )

        if r.user == current_user:
            reactions_map[r.emoji]["current_user_reacted"] = True

    for emoji in reactions_map:
        reactions_map[emoji]["count"] = len(reactions_map[emoji]["users"])

    return list(reactions_map.values())


@frappe.whitelist()
def get_preset_emojis() -> list[str]:
    return PRESET_EMOJIS


@frappe.whitelist(methods=["POST"])
@agent_only
def set_visibility(doctype: str, name: str, public: bool) -> dict:
    """Change portal visibility of an agent's own ticket entry."""
    if doctype not in ("Comment", "Communication"):
        frappe.throw(
            _("Only ticket comments can change visibility."), frappe.PermissionError
        )

    doc = frappe.get_doc(doctype, name, for_update=True)
    allowed_type = (
        ticket_note(doc) if doctype == "Comment" else ticket_comment_communication(doc)
    )
    if not allowed_type or doc.owner != frappe.session.user:
        frappe.throw(
            _("You can only change the visibility of your own comments."),
            frappe.PermissionError,
        )
    frappe.has_permission("HD Ticket", "write", doc.reference_name, throw=True)

    public = bool(cint(public))
    current = (
        bool(doc.get(PUBLIC_NOTE_FIELD))
        if doctype == "Comment"
        else not doc.get(INTERNAL_COMMUNICATION_FIELD)
    )
    if current == public:
        return {"public": public}

    if doctype == "Comment":
        doc.db_set(PUBLIC_NOTE_FIELD, int(public))
    else:
        from helpdesk.helpdesk.doctype.hd_ticket.api import get_attachments

        set_communication_visibility(doc, public)
        frappe.db.after_commit.add(get_attachments.clear_cache)

    from helpdesk.ticket_subscriptions import record_change

    record_change(doc.reference_name, event="new_message" if public else "removed_message")
    publish_event(
        VISIBILITY_CHANGED_EVENT,
        room=get_doc_room("HD Ticket", doc.reference_name),
        data={"ticket_id": doc.reference_name},
    )
    return {"public": public}


@frappe.whitelist(methods=["GET"])
def download_portal_attachment(doctype: str, name: str, file: str):
    """Serve an attachment to readers of the entry's ticket while it is public."""
    from frappe.utils.response import send_private_file

    if doctype not in ("Comment", "Communication"):
        frappe.throw(_("Not permitted"), frappe.PermissionError)
    entry = frappe.get_doc(doctype, name)
    if doctype == "Comment":
        public = ticket_note(entry) and entry.get(PUBLIC_NOTE_FIELD)
    else:
        public = entry.reference_doctype == "HD Ticket" and not entry.get(
            INTERNAL_COMMUNICATION_FIELD
        )
    if not public:
        frappe.throw(_("Not permitted"), frappe.PermissionError)
    frappe.has_permission("HD Ticket", "read", entry.reference_name, throw=True)
    attachment = frappe.db.get_value(
        "File",
        {
            "name": file,
            "attached_to_doctype": entry.doctype,
            "attached_to_name": entry.name,
            "is_private": 1,
        },
        ["file_url", "file_name"],
        as_dict=True,
    )
    if not attachment or not (attachment.file_url or "").startswith("/private/files/"):
        frappe.throw(_("Not permitted"), frappe.PermissionError)
    response = send_private_file(
        attachment.file_url.removeprefix("/private"), filename=attachment.file_name
    )
    response.headers["Cache-Control"] = "private, no-store"
    return response
