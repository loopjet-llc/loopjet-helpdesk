from html import escape

import frappe
from frappe import _
from frappe.model import no_value_fields
from frappe.utils import now

from helpdesk.consts import NEVER_CUSTOMER_VISIBLE_FIELDS, SERVER_COMPUTED_FIELDS
from helpdesk.ticket_comment_visibility import (
    INTERNAL_COMMUNICATION_FIELD,
    PUBLIC_NOTE_FIELD,
    ticket_note,
)
from helpdesk.ticket_fields import TicketFields

SUBSCRIPTION = "HD Ticket Subscription"
PORTAL_FIELDS = {
    "subject",
    "description",
    "status",
    "priority",
    "ticket_type",
    "customer",
    "customer_assignee",
    "feedback",
    "feedback_extra",
    "feedback_rating",
}
MESSAGE_LABELS = {
    "new_message": "New public reply or comment",
    "edited_message": "Public reply or comment updated",
    "removed_message": "Public reply or comment removed",
    "attachment": "Public attachments updated",
}


def is_portal_subscriber(user):
    if user in frappe.STANDARD_USERS:
        return False
    account = frappe.get_cached_value(
        "User", user, ["enabled", "user_type"], as_dict=True
    )
    return bool(account and account.enabled and account.user_type == "Website User")


def subscription_state(ticket):
    user = frappe.session.user
    if not is_portal_subscriber(user):
        return None
    return bool(frappe.db.exists(SUBSCRIPTION, {"ticket": ticket, "subscriber": user}))


@frappe.whitelist(methods=["POST"])
def set_subscription(ticket: str, subscribed: bool) -> dict:
    user = frappe.session.user
    if not is_portal_subscriber(user):
        frappe.throw(
            _("Only customers can subscribe to ticket updates."), frappe.PermissionError
        )

    doc = frappe.get_doc("HD Ticket", ticket, for_update=True)
    doc.check_permission("read")
    filters = {"ticket": ticket, "subscriber": user}
    subscription = frappe.db.get_value(SUBSCRIPTION, filters, "name", for_update=True)
    if subscribed and not subscription:
        frappe.get_doc({"doctype": SUBSCRIPTION, **filters}).insert(
            ignore_permissions=True
        )
    elif not subscribed and subscription:
        frappe.db.delete(SUBSCRIPTION, filters)
    return {"subscribed": subscribed}


def delete_subscriptions(doc, method=None):
    field = "ticket" if doc.doctype == "HD Ticket" else "subscriber"
    if frappe.db.table_exists(SUBSCRIPTION):
        frappe.db.delete(SUBSCRIPTION, {field: doc.name})


def record_ticket_change(doc, method=None):
    before = doc.get_doc_before_save()
    if not before:
        return

    changed = [
        df.fieldname
        for df in doc.meta.fields
        if df.fieldtype not in no_value_fields
        and df.fieldname not in SERVER_COMPUTED_FIELDS
        and doc.has_value_changed(df.fieldname)
    ]
    if changed:
        record_change(doc.name, fields=changed)


def is_public_message(doc):
    if doc.reference_doctype != "HD Ticket" or not doc.reference_name:
        return False
    if doc.doctype == "Comment":
        return ticket_note(doc) and bool(doc.get(PUBLIC_NOTE_FIELD))
    return doc.communication_type == "Communication" and not doc.get(
        INTERNAL_COMMUNICATION_FIELD
    )


def record_message(doc, method=None):
    if not is_public_message(doc) or doc.flags.initial_ticket_message:
        return
    if method == "on_update":
        if doc.get_doc_before_save() and doc.has_value_changed("content"):
            record_change(doc.reference_name, event="edited_message")
    elif method == "on_trash":
        record_change(doc.reference_name, event="removed_message")
    else:
        record_change(
            doc.reference_name,
            event="new_message",
            communication=doc.name if doc.doctype == "Communication" else None,
        )


def record_attachment(doc, method=None):
    if (
        doc.attached_to_doctype not in ("Communication", "Comment")
        or not doc.attached_to_name
    ):
        return
    if not frappe.db.exists(doc.attached_to_doctype, doc.attached_to_name):
        return
    message = frappe.get_doc(doc.attached_to_doctype, doc.attached_to_name)
    if is_public_message(message):
        record_change(message.reference_name, event="attachment")


def record_change(ticket, *, fields=(), event=None, communication=None):
    if frappe.flags.in_install or frappe.flags.in_migrate:
        return
    if not frappe.db.exists(SUBSCRIPTION, {"ticket": ticket}):
        return

    updates = frappe.flags.get("ticket_subscription_updates")
    if updates is None:
        updates = frappe.flags.ticket_subscription_updates = {}
        frappe.db.after_commit.add(enqueue_notifications)
        frappe.db.after_rollback.add(clear_updates)

    entry = updates.setdefault(
        ticket,
        {
            "created_before": now(),
            "fields": [],
            "events": [],
            "communications": [],
            "notified": [],
        },
    )
    entry["fields"].extend(fields)
    if event:
        entry["events"].append(event)
    if communication:
        entry["communications"].append(communication)


def note_direct_notification(ticket, recipient):
    updates = frappe.flags.get("ticket_subscription_updates") or {}
    if ticket in updates:
        updates[ticket]["notified"].append(recipient.casefold())


def clear_updates():
    return frappe.flags.pop("ticket_subscription_updates", {})


def enqueue_notifications():
    updates = clear_updates()
    if updates:
        try:
            frappe.enqueue(send_notifications, updates=updates, queue="short")
        except Exception:
            frappe.log_error(title="Could not queue ticket subscription notifications")


def direct_recipients(communications):
    if not communications:
        return set()
    messages = frappe.get_all(
        "Email Queue",
        filters={"communication": ["in", communications], "status": ["!=", "Error"]},
        pluck="name",
    )
    if not messages:
        return set()
    return {
        address.casefold()
        for address in frappe.get_all(
            "Email Queue Recipient",
            filters={"parent": ["in", messages]},
            pluck="recipient",
        )
    }


def send_notifications(updates):
    for ticket, update in updates.items():
        if not frappe.db.exists("HD Ticket", ticket):
            continue
        doc = frappe.get_doc("HD Ticket", ticket)
        notified = set(update["notified"]) | direct_recipients(update["communications"])
        subscribers = frappe.get_all(
            SUBSCRIPTION,
            filters={"ticket": ticket, "creation": ["<=", update["created_before"]]},
            pluck="subscriber",
        )
        for user in subscribers:
            if is_portal_subscriber(user) and doc.has_permission("read", user=user):
                send_update(doc, user, update, notified)


def send_update(doc, user, update, notified):
    account = frappe.get_cached_value("User", user, ["email", "language"], as_dict=True)
    if not account or not account.email or account.email.casefold() in notified:
        return

    fields = TicketFields(user=user)
    visible_fields = PORTAL_FIELDS | {
        row.fieldname for row in fields.visible_template_rows
    }
    changed = (
        (set(update["fields"]) & visible_fields)
        - fields.hidden_fields
        - set(NEVER_CUSTOMER_VISIBLE_FIELDS)
    )
    labels = [
        _(doc.meta.get_label(field), lang=account.language) for field in sorted(changed)
    ]
    labels.extend(
        _(MESSAGE_LABELS[event], lang=account.language)
        for event in dict.fromkeys(update["events"])
    )
    if not labels:
        return

    heading = _("Ticket #{0} updated", lang=account.language).format(doc.name)
    subject = " ".join((doc.subject or "").split())
    content = "".join(f"<li>{escape(label)}</li>" for label in labels)
    link = _("Open ticket and manage subscription", lang=account.language)
    frappe.sendmail(
        recipients=[account.email],
        subject=f"{heading}: {subject}",
        message=(
            f"<p>{escape(subject)}</p><ul>{content}</ul>"
            f'<p><a href="{escape(doc.portal_uri, quote=True)}">{escape(link)}</a></p>'
        ),
        reference_doctype="HD Ticket",
        reference_name=doc.name,
        add_unsubscribe_link=False,
        add_css=False,
        now=False,
        email_headers={"X-Auto-Generated": "helpdesk-ticket-subscription"},
    )
