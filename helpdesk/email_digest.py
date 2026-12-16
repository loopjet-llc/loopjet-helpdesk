from collections import defaultdict
from email.utils import parseaddr
from html import escape
from urllib.parse import quote

import frappe

ITEM = "HD Ticket Digest Item"
ENABLED = {"email_digest_enabled": 1, "is_active": 1}
TICKET_FIELDS = (
    "subject",
    "description",
    "status",
    "priority",
    "ticket_type",
    "agent_group",
    "customer",
    "contact",
    "customer_assignee",
    "resolution_details",
    "is_merged",
)
EVENT_LABELS = {
    "new": "Neu",
    "update": "Geändert",
    "message": "Antwort oder Kommentar",
    "assignment": "Zuweisung geändert",
    "mention": "Erwähnung",
    "share": "Ticket freigegeben",
}


def active_digest_agents(users=None):
    if frappe.flags.in_install or frappe.flags.in_migrate:
        return []

    filters = {**ENABLED, "user": ["not in", frappe.STANDARD_USERS]}
    if users is not None:
        filters["user"] = ["in", list(set(users) - set(frappe.STANDARD_USERS))]
    agents = frappe.get_all("HD Agent", filters=filters, pluck="user")
    if not agents:
        return []
    return frappe.get_all(
        "User", filters={"name": ["in", agents], "enabled": 1}, pluck="name"
    )


def digest_enabled(user):
    return bool(active_digest_agents([user]))


def without_digest_agents(recipients):
    addresses = {recipient: parseaddr(recipient)[1].lower() for recipient in recipients}
    digest_agents = (
        set(active_digest_agents(addresses.values())) if addresses else set()
    )
    return [
        recipient
        for recipient in recipients
        if addresses[recipient] not in digest_agents
    ]


class TicketNotificationDigest:
    def get_list_of_recipients(self, doc, context):
        recipients = super().get_list_of_recipients(doc, context)
        if self.channel == "Email" and self.document_type == "HD Ticket":
            return tuple(without_digest_agents(group) for group in recipients)
        return recipients


def record(ticket, event):
    for agent in active_digest_agents():
        record_for_agent(agent, ticket, event)


def record_for_agent(agent, ticket, event):
    frappe.get_doc(
        {"doctype": ITEM, "agent": agent, "ticket": ticket, "event": event}
    ).insert(ignore_permissions=True)


def record_new_ticket(doc, method=None):
    record(doc.name, "new")


def record_ticket_update(doc, method=None):
    if doc.get_doc_before_save() and any(
        doc.has_value_changed(field) for field in TICKET_FIELDS
    ):
        record(doc.name, "update")


def record_message(doc, method=None):
    if (
        doc.reference_doctype != "HD Ticket"
        or not doc.reference_name
        or doc.flags.initial_ticket_message
    ):
        return
    if (
        doc.doctype == "Comment"
        and doc.comment_type == "Comment"
        or doc.doctype == "Communication"
        and doc.communication_type == "Communication"
    ):
        record(doc.reference_name, "message")


def record_message_edit(doc, method=None):
    if doc.get_doc_before_save() and doc.has_value_changed("content"):
        record_message(doc)


def record_assignment(doc, method=None):
    if doc.reference_type != "HD Ticket" or not doc.reference_name:
        return
    is_insert = method == "after_insert"
    updated = doc.get_doc_before_save() and any(
        doc.has_value_changed(field) for field in ("status", "allocated_to")
    )
    if is_insert or updated:
        record(doc.reference_name, "assignment")


def render_digest(tickets):
    rows = []
    for ticket, events in tickets:
        link = frappe.utils.get_url(f"/helpdesk/tickets/{quote(ticket.name, safe='')}")
        name = escape(ticket.name)
        subject = escape(ticket.subject or "Ohne Betreff")
        changes = ", ".join(
            label for event, label in EVENT_LABELS.items() if event in events
        )
        status = escape(ticket.status or "")
        rows.append(
            f'<li><a href="{escape(link, quote=True)}">#{name} {subject}</a>'
            f"<br>{changes} · Status: {status}</li>"
        )
    return (
        '<div lang="de"><h2>Helpdesk-Übersicht</h2>'
        "<p>Neue Tickets und Änderungen seit deiner letzten Sammelmail.</p>"
        f"<ul>{''.join(rows)}</ul></div>"
    )


def send_digests():
    for user in sorted(active_digest_agents()):
        send_digest(user)


def send_digest(user):
    # Serialize deliveries for this agent. The outgoing email and the removal
    # of its activity are committed together by the scheduler transaction.
    agent = frappe.db.get_value(
        "HD Agent",
        user,
        ["email_digest_enabled", "is_active"],
        as_dict=True,
        for_update=True,
    )
    if not agent or not agent.email_digest_enabled or not agent.is_active:
        return

    email = frappe.db.get_value("User", {"name": user, "enabled": 1}, "email")
    if not email:
        return

    items = frappe.db.get_values(
        ITEM,
        {"agent": user},
        ["name", "ticket", "event"],
        as_dict=True,
        order_by="creation asc",
        for_update=True,
    )
    if not items:
        return

    activity = defaultdict(set)
    for item in items:
        activity[item.ticket].add(item.event)

    tickets = []
    for ticket, events in activity.items():
        if not frappe.db.exists("HD Ticket", ticket):
            continue
        doc = frappe.get_doc("HD Ticket", ticket)
        if frappe.has_permission("HD Ticket", "read", doc, user=user):
            tickets.append((doc, events))

    if tickets and not frappe.sendmail(
        recipients=[email],
        subject="Helpdesk-Sammelmail · "
        + ("1 Ticket" if len(tickets) == 1 else f"{len(tickets)} Tickets"),
        message=render_digest(tickets),
        add_unsubscribe_link=False,
        add_css=False,
        now=False,
        email_headers={"X-Auto-Generated": "helpdesk-email-digest"},
    ):
        return

    frappe.db.delete(ITEM, {"name": ["in", [item.name for item in items]]})
