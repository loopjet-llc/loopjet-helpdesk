import frappe
from pypika import Criterion

from helpdesk.helpdesk.doctype.hd_service_level_agreement.utils import (
    disabled_ticket_sla_values,
    ticket_sla_disabled,
)


def execute():
    if not ticket_sla_disabled():
        return

    ticket = frappe.qb.DocType("HD Ticket")
    values = disabled_ticket_sla_values()
    query = frappe.qb.update(ticket).where(
        Criterion.any(
            ticket[field].isnotnull() if value is None else ticket[field] != value
            for field, value in values.items()
        )
    )
    for field, value in values.items():
        query = query.set(ticket[field], value)
    query.run()
