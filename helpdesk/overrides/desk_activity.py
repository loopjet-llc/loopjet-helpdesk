"""Keep hidden ticket messages out of Frappe's unfiltered Desk timeline data."""

import frappe
from frappe.desk.form import activity, load
from frappe.model.document import Document

from helpdesk.ticket_comment_visibility import private_communication_names
from helpdesk.utils import is_agent


def filter_communications(rows):
    if is_agent():
        return rows
    hidden = private_communication_names([row.name for row in rows])
    return [row for row in rows if row.name not in hidden]


def filter_activity(response, key):
    if not is_agent():
        rows = response[key]
        hidden = private_communication_names(
            [row["data"]["name"] for row in rows if row["type"] == "email"]
        )
        response[key] = [
            row
            for row in rows
            if row["type"] != "email" or row["data"]["name"] not in hidden
        ]
    return response


def filter_docinfo():
    if docinfo := frappe.response.get("docinfo"):
        docinfo.communications = filter_communications(docinfo.communications)


@frappe.whitelist()
def getdoc(doctype: str, name: str | int):
    result = load.getdoc(doctype, name)
    filter_docinfo()
    return result


@frappe.whitelist()
def get_docinfo(
    doc: Document | dict | str | None = None,
    doctype: str | None = None,
    name: str | int | None = None,
):
    result = load.get_docinfo(doc=doc, doctype=doctype, name=name)
    filter_docinfo()
    return result


@frappe.whitelist()
def get_communications(
    doctype: str, name: str | int, start: str | int = 0, limit: str | int = 20
):
    return filter_communications(load.get_communications(doctype, name, start, limit))


@frappe.whitelist()
def get_activity_timeline(
    doctype: str,
    name: str | int,
    visible_types: list[str | dict[str, list[str]]] | str | None = None,
) -> dict:
    return filter_activity(
        activity.get_activity_timeline(doctype, name, visible_types), "activities"
    )


@frappe.whitelist()
def get_more_email_activities(doctype: str, name: str | int, start: int) -> dict:
    return filter_activity(
        activity.get_more_email_activities(doctype, name, start), "activities"
    )
