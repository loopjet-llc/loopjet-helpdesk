from unittest.mock import patch

import frappe
from frappe.tests.utils import change_settings

from helpdesk.email_digest import ITEM, send_digests
from helpdesk.test_utils import make_ticket
from helpdesk.tests.test_core_comments import (
    AGENT_ONE,
    AGENT_TWO,
    CUSTOMER,
    CoreCommentsTestCase,
)


class TestEmailDigest(CoreCommentsTestCase):
    def setUp(self):
        super().setUp()
        frappe.db.set_value("HD Agent", AGENT_ONE, "email_digest_enabled", 1)

    def test_events_are_grouped_per_ticket_and_drained_only_once(self):
        with change_settings("HD Settings", {"skip_email_workflow": 1}):
            ticket = make_ticket(subject="Digest ticket", raised_by=CUSTOMER).reload()
            ticket.priority = "Low" if ticket.priority == "High" else "High"
            ticket.save()
            with self.set_user(AGENT_ONE):
                self.make_comment(ticket, "Private text belongs in the ticket")
                ticket.reload().post_public_comment(
                    "Public reply belongs in the ticket"
                )

        frappe.set_user("Administrator")
        with patch.object(frappe, "sendmail", return_value=True) as sendmail:
            send_digests()
            send_digests()

        sendmail.assert_called_once()
        args = sendmail.call_args.kwargs
        self.assertEqual(args["recipients"], [AGENT_ONE])
        self.assertEqual(args["message"].count("/helpdesk/tickets/"), 1)
        self.assertIn("Digest ticket", args["message"])
        self.assertIn("Neu, Geändert, Antwort oder Kommentar", args["message"])
        self.assertNotIn("Private text belongs in the ticket", args["message"])
        self.assertFalse(frappe.db.exists(ITEM, {"agent": AGENT_ONE}))

    def test_queue_failure_keeps_pending_events(self):
        ticket = make_ticket()
        filters = {"agent": AGENT_ONE, "ticket": ticket.name}
        with patch.object(frappe, "sendmail", return_value=None):
            send_digests()
        self.assertTrue(frappe.db.exists(ITEM, filters))

    def test_digest_excludes_tickets_agent_cannot_read(self):
        with change_settings(
            "HD Settings",
            {
                "restrict_tickets_by_agent_group": 1,
                "do_not_restrict_tickets_without_an_agent_group": 0,
            },
        ):
            ticket = make_ticket(raised_by=CUSTOMER)
            self.assertFalse(
                frappe.has_permission("HD Ticket", "read", ticket, user=AGENT_ONE)
            )
            with patch.object(frappe, "sendmail") as sendmail:
                send_digests()
            sendmail.assert_not_called()

    def test_automated_mails_bypass_only_the_digest_recipient(self):
        ticket = make_ticket(raised_by=CUSTOMER)
        rule = frappe.new_doc("Notification")
        rule.channel = "Email"
        rule.document_type = "HD Ticket"
        rule.append("recipients", {"cc": f"{AGENT_ONE}\n{AGENT_TWO}"})
        self.assertEqual(
            rule.get_list_of_recipients(ticket, {"doc": ticket}), ([], [AGENT_TWO], [])
        )

        with (
            patch.object(ticket, "get_assigned_agents", return_value=None),
            patch.object(frappe, "sendmail") as email,
        ):
            ticket.send_reply_email_to_agent()
        email.assert_not_called()

        with (
            patch.object(
                ticket,
                "get_assigned_agents",
                return_value=[
                    frappe._dict(name=AGENT_ONE),
                    frappe._dict(name=AGENT_TWO),
                ],
            ),
            patch.object(frappe, "sendmail") as email,
        ):
            ticket.send_reply_email_to_agent()
        self.assertEqual(email.call_args.kwargs["recipients"], [AGENT_TWO])

        communication = frappe.new_doc("Communication")
        communication.reference_doctype = "HD Ticket"
        communication._final_cc = [AGENT_ONE, AGENT_TWO]
        self.assertEqual(communication.mail_cc(True), [AGENT_TWO])
        self.assertEqual(communication.mail_cc(False), [AGENT_ONE, AGENT_TWO])

        notification = frappe.new_doc("Notification Log")
        notification.for_user = AGENT_ONE
        notification.document_type = "HD Ticket"
        notification.document_name = ticket.name
        notification.type = "Assignment"
        notification.subject = "Assigned to you"
        with (
            patch.object(frappe, "sendmail") as email,
            patch.object(frappe, "publish_realtime") as realtime,
        ):
            notification.insert(ignore_permissions=True)

        email.assert_not_called()
        realtime.assert_any_call("notification", after_commit=True, user=AGENT_ONE)
