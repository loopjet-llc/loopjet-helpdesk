import frappe
from frappe import _
from frappe.query_builder.functions import Coalesce

from helpdesk.ticket_comment_visibility import (
    ATTACHMENT_ALIASES_FIELD,
    INTERNAL_COMMUNICATION_FIELD,
)
from helpdesk.utils import is_agent


def validate(doc, method: str | None = None):
    if doc.reference_doctype != "HD Ticket" or doc.is_new():
        return
    if any(
        doc.has_value_changed(field)
        for field in (INTERNAL_COMMUNICATION_FIELD, ATTACHMENT_ALIASES_FIELD)
    ):
        frappe.throw(_("Use the comment visibility action."), frappe.PermissionError)


def has_permission(doc, ptype: str, user: str | None = None) -> bool:
    if ptype not in ("read", "select") or not doc.get(INTERNAL_COMMUNICATION_FIELD):
        return True
    return is_agent(user)


def permission_query(user: str | None = None, doctype: str | None = None):
    if not is_agent(user):
        communication = frappe.qb.DocType("Communication")
        return Coalesce(communication[INTERNAL_COMMUNICATION_FIELD], 0) == 0


class DigestCommunication:
    def mail_cc(self, is_inbound_mail_communcation=False, include_sender=False):
        recipients = super().mail_cc(is_inbound_mail_communcation, include_sender)
        if is_inbound_mail_communcation and self.reference_doctype == "HD Ticket":
            from helpdesk.email_digest import without_digest_agents

            return without_digest_agents(recipients)
        return recipients
