import frappe
from frappe.utils import now_datetime

from helpdesk.ticket_status_history import backfilled_periods


def execute():
    tracked_at = now_datetime()
    fields = ["name", "status", "creation"]
    filters = {"status_periods": ["is", "not set"]}
    while tickets := frappe.get_list(
        "HD Ticket",
        filters=filters,
        fields=fields,
        page_length=100,
        ignore_permissions=True,
    ):
        for ticket in tickets:
            frappe.db.set_value(
                "HD Ticket",
                ticket.name,
                "status_periods",
                frappe.as_json(backfilled_periods(ticket, tracked_at), indent=None),
                update_modified=False,
            )
