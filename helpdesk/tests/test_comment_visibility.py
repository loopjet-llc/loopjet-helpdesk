import frappe
from frappe.tests.utils import change_settings

from helpdesk.api.comment import set_visibility
from helpdesk.api.timeline import get_comment_extras
from helpdesk.helpdesk.doctype.hd_ticket.api import get_one
from helpdesk.overrides import desk_activity
from helpdesk.test_utils import make_ticket
from helpdesk.tests.test_core_comments import (
    AGENT_ONE,
    AGENT_TWO,
    CUSTOMER,
    CoreCommentsTestCase,
)
from helpdesk.ticket_comment_visibility import PUBLIC_NOTE_FIELD


class TestCommentVisibility(CoreCommentsTestCase):
    def test_note_round_trip_keeps_identity_and_does_not_send_email(self):
        ticket = make_ticket(raised_by=CUSTOMER, via_customer_portal=True)
        note = self.make_comment(ticket, "Agent note selected for the portal")
        initial_status = ticket.status
        email_count = frappe.db.count("Email Queue")

        frappe.set_user(CUSTOMER)
        self.assertNotIn(
            note.name, [row.name for row in get_one(ticket.name)["communications"]]
        )

        frappe.set_user(AGENT_ONE)
        set_visibility("Comment", note.name, True)
        self.assertTrue(
            get_comment_extras(ticket.name)["comments"][note.name]["visibility"][
                "public"
            ]
        )

        frappe.set_user(CUSTOMER)
        result = get_one(ticket.name)
        published = next(
            row for row in result["communications"] if row.name == note.name
        )
        self.assertEqual(published.content, note.content)
        self.assertEqual(published.creation, note.creation)
        self.assertEqual(published.sender, note.owner)
        self.assertFalse(frappe.has_permission("Comment", "read", note.name))

        frappe.set_user(AGENT_ONE)
        set_visibility("Comment", note.name, False)
        frappe.set_user(CUSTOMER)
        self.assertNotIn(
            note.name, [row.name for row in get_one(ticket.name)["communications"]]
        )
        self.assertEqual(frappe.db.count("Email Queue"), email_count)
        self.assertEqual(ticket.reload().status, initial_status)
        self.assertEqual(note.reload().content, published.content)

    def test_other_users_cannot_change_a_notes_visibility(self):
        ticket = make_ticket(raised_by=CUSTOMER, via_customer_portal=True)
        note = self.make_comment(ticket, "Agent-owned draft")
        for user in (CUSTOMER, AGENT_TWO):
            with self.set_user(user):
                with self.assertRaises(frappe.PermissionError):
                    set_visibility("Comment", note.name, True)

        with self.set_user(AGENT_ONE):
            note.set(PUBLIC_NOTE_FIELD, 1)
            with self.assertRaises(frappe.PermissionError):
                note.save()
        self.assertFalse(frappe.db.get_value("Comment", note.name, PUBLIC_NOTE_FIELD))

    def test_legacy_public_comment_is_hidden_on_portal_and_desk_timeline(self):
        ticket = make_ticket(raised_by=CUSTOMER, via_customer_portal=True)
        with change_settings("HD Settings", {"skip_email_workflow": 1}):
            with self.set_user(AGENT_ONE):
                communication = ticket.reload().post_public_comment(
                    "Original public post"
                )

        with self.set_user(CUSTOMER):
            self.assertIn(
                communication,
                [row.name for row in get_one(ticket.name)["communications"]],
            )

        with self.set_user(AGENT_TWO):
            with self.assertRaises(frappe.PermissionError):
                set_visibility("Communication", communication, False)

        with self.set_user(AGENT_ONE):
            set_visibility("Communication", communication, False)
            self.assertFalse(
                get_comment_extras(ticket.name)["communication_visibility"][
                    communication
                ]["public"]
            )
        with self.set_user(CUSTOMER):
            self.assertNotIn(
                communication,
                [row.name for row in get_one(ticket.name)["communications"]],
            )
            self.assertNotIn(
                communication,
                [
                    row.name
                    for row in desk_activity.get_communications(
                        "HD Ticket", ticket.name
                    )
                ],
            )
            rows = desk_activity.get_activity_timeline(
                "HD Ticket", ticket.name, ["email"]
            )["activities"]
            self.assertNotIn(f"email:{communication}", [row["key"] for row in rows])

        with self.set_user(AGENT_ONE):
            set_visibility("Communication", communication, True)
        with self.set_user(CUSTOMER):
            self.assertIn(
                communication,
                [row.name for row in get_one(ticket.name)["communications"]],
            )
