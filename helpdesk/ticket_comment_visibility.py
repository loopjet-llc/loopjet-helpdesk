from urllib.parse import urlencode

import frappe
from bs4 import BeautifulSoup

PUBLIC_NOTE_FIELD = "hd_portal_visible"
INTERNAL_COMMUNICATION_FIELD = "hd_portal_internal"
ATTACHMENT_ALIASES_FIELD = "hd_portal_attachment_aliases"
VISIBILITY_CHANGED_EVENT = "helpdesk:comment-visibility-update"


def ticket_note(doc) -> bool:
    return doc.reference_doctype == "HD Ticket" and doc.comment_type == "Comment"


def ticket_comment_communication(doc) -> bool:
    # Older posts use the author's identity. Mail sent from a separate account
    # and incoming messages keep their normal email actions.
    return (
        doc.reference_doctype == "HD Ticket"
        and doc.communication_type == "Communication"
        and doc.sent_or_received == "Sent"
        and doc.sender == doc.owner
        and not doc.bcc
    )


def private_communication_names(names: list[str]) -> set[str]:
    if not names:
        return set()
    return set(
        frappe.get_all(
            "Communication",
            filters={
                "name": ["in", names],
                INTERNAL_COMMUNICATION_FIELD: 1,
            },
            pluck="name",
        )
    )


def portal_notes(ticket: str) -> list[dict]:
    # The caller has already checked ticket read. Comment permissions stay agent-only.
    notes = frappe.get_all(
        "Comment",
        filters={
            "reference_doctype": "HD Ticket",
            "reference_name": ticket,
            "comment_type": "Comment",
            PUBLIC_NOTE_FIELD: 1,
        },
        fields=["name", "owner", "content", "creation"],
    )
    for note in notes:
        note.sender = note.owner
        note.user = frappe.utils.get_user_info_for_avatar(note.pop("owner"))
        note.content, note.attachments = portal_entry_content(
            "Comment", note.name, note.content
        )
    return notes


def portal_entry_content(
    doctype: str, name: str, content: str
) -> tuple[str, list[dict]]:
    from helpdesk.helpdesk.doctype.hd_ticket.hd_ticket import get_site_file_url

    files = frappe.get_all(
        "File",
        filters={"attached_to_doctype": doctype, "attached_to_name": name},
        fields=["name", "file_name", "file_url", "is_private"],
    )
    if not files:
        return content, []

    urls = {get_site_file_url(file.file_url) or file.file_url: file for file in files}
    soup = BeautifulSoup(content or "", "html.parser")
    embedded = set()
    for node in soup.find_all(["a", "img", "video", "audio", "source"]):
        attribute = "href" if node.name == "a" else "src"
        path = get_site_file_url(node.get(attribute) or "")
        if file := urls.get(path):
            node[attribute] = portal_attachment_url(doctype, name, file)
            embedded.add(file.name)
    return str(soup), [
        {
            "name": file.name,
            "file_name": file.file_name,
            "file_url": portal_attachment_url(doctype, name, file),
        }
        for file in urls.values()
        if doctype != "Comment" or file.name not in embedded
    ]


def portal_attachment_url(doctype: str, name: str, file) -> str:
    if not file.is_private:
        return file.file_url
    query = urlencode({"doctype": doctype, "name": name, "file": file.name})
    return f"/api/method/helpdesk.api.comment.download_portal_attachment?{query}"


def set_communication_visibility(doc, public: bool) -> None:
    if public:
        aliases = frappe.parse_json(doc.get(ATTACHMENT_ALIASES_FIELD)) or []
        if aliases:
            frappe.db.set_value(
                "File",
                {
                    "name": ["in", aliases],
                    "attached_to_doctype": "Communication",
                    "attached_to_name": doc.name,
                },
                {
                    "attached_to_doctype": "HD Ticket",
                    "attached_to_name": doc.reference_name,
                },
            )
    else:
        aliases = move_ticket_attachment_aliases(doc)
    doc.db_set(
        {
            INTERNAL_COMMUNICATION_FIELD: int(not public),
            ATTACHMENT_ALIASES_FIELD: frappe.as_json(aliases)
            if not public and aliases
            else None,
        }
    )


def move_ticket_attachment_aliases(doc) -> list[str]:
    from helpdesk.helpdesk.doctype.hd_ticket.hd_ticket import get_site_file_url

    urls = frappe.get_all(
        "File",
        filters={
            "attached_to_doctype": "Communication",
            "attached_to_name": doc.name,
            "is_private": 1,
        },
        pluck="file_url",
    )
    inline_urls = {
        get_site_file_url(node.get("src") or node.get("href") or "")
        for node in BeautifulSoup(doc.content or "", "html.parser").find_all(
            ["a", "img", "video", "audio", "source"]
        )
    }
    # Inline uploads can live only on the ticket. Claim the author's own uploads.
    owned_urls = (
        frappe.get_all(
            "File",
            filters={
                "owner": doc.owner,
                "is_private": 1,
                "file_url": ["in", sorted(inline_urls - {None})],
                "attached_to_doctype": "HD Ticket",
                "attached_to_name": doc.reference_name,
            },
            pluck="file_url",
        )
        if inline_urls - {None}
        else []
    )
    urls = sorted(set(urls + owned_urls))
    if not urls:
        return []
    ticket_files = {
        "attached_to_doctype": "HD Ticket",
        "attached_to_name": doc.reference_name,
        "is_private": 1,
        "file_url": ["in", urls],
    }
    aliases = [
        row.name
        for row in frappe.db.get_values(
            "File", ticket_files, "name", as_dict=True, for_update=True
        )
    ]
    if aliases:
        frappe.db.set_value(
            "File",
            {**ticket_files, "name": ["in", aliases]},
            {"attached_to_doctype": "Communication", "attached_to_name": doc.name},
        )
    return aliases
