from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from helpdesk.api.comment import set_visibility
from helpdesk.api.customer_team import get_mention_targets
from helpdesk.customer_team import PORTAL_SUPPORT_MENTION, mentioned_users, team_members
from helpdesk.helpdesk.doctype.hd_ticket.api import get_one
from helpdesk.test_utils import (
    create_agent,
    create_contact,
    create_customer,
    make_ticket,
)
from helpdesk.ticket_subscriptions import (
    SUBSCRIPTION,
    clear_updates,
    send_notifications,
    set_subscription,
)


class TestTicketSubscriptions(FrappeTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.customer = create_contact("Subscriber", "subscription-reader@example.com")
        self.colleague = create_contact(
            "Colleague", "subscription-colleague@example.com"
        )
        self.outsider = create_contact(
            "Other company", "subscription-outsider@example.com"
        )
        self.project = create_customer(
            "Subscription project",
            [
                {"contact_name": self.customer["contact"]},
                {"contact_name": self.colleague["contact"]},
            ],
        )
        self.project.collaboration_team = self.project.name
        self.project.save()
        self.ticket = make_ticket(
            raised_by=self.customer["user"],
            via_customer_portal=True,
            customer=self.project.name,
        ).reload()
        clear_updates()

    def tearDown(self):
        clear_updates()
        frappe.set_user("Administrator")

    def test_only_a_reader_can_subscribe_and_unsubscribe(self):
        name = self.ticket.name
        with self.set_user(self.outsider["user"]):
            with self.assertRaises(frappe.PermissionError):
                set_subscription(name, True)

        with self.set_user(self.colleague["user"]):
            self.assertFalse(get_one(name)["subscription"])
            set_subscription(name, True)
            set_subscription(name, True)
            self.assertTrue(get_one(name)["subscription"])
            self.assertEqual(frappe.db.count(SUBSCRIPTION, {"ticket": name}), 1)
            set_subscription(name, False)
            set_subscription(name, False)
            self.assertFalse(get_one(name)["subscription"])
            self.assertFalse(frappe.db.count(SUBSCRIPTION, {"ticket": name}))

    def test_subscribers_receive_one_notice_for_visible_changes_only(self):
        with self.set_user(self.colleague["user"]):
            set_subscription(self.ticket.name, True)

        agent = "subscription-support@example.com"
        create_agent(agent)
        with self.set_user(agent):
            note = self.ticket.new_comment("private content must never enter an email")
            self.assertEqual(clear_updates(), {})

            self.ticket.reload()
            self.ticket.priority = "Low" if self.ticket.priority == "High" else "High"
            self.ticket.status = "Resolved"
            self.ticket.save()
            set_visibility("Comment", note, True)

        updates = clear_updates()
        with patch("frappe.sendmail") as mail:
            send_notifications(updates)
        kwargs = mail.call_args.kwargs
        self.assertEqual(mail.call_count, 1)
        self.assertEqual(kwargs["recipients"], [self.colleague["user"]])
        self.assertIn("Priority", kwargs["message"])
        self.assertIn("Status", kwargs["message"])
        self.assertIn("New public reply or comment", kwargs["message"])
        self.assertNotIn("private content", kwargs["message"])
        self.assertIn(f"/helpdesk/my-tickets/{self.ticket.name}", kwargs["message"])

        with self.set_user(self.colleague["user"]):
            set_subscription(self.ticket.name, False)
        with patch("frappe.sendmail") as mail:
            send_notifications(updates)
        mail.assert_not_called()

    def test_support_mention_is_available_without_adding_an_assignee(self):
        create_agent(PORTAL_SUPPORT_MENTION)
        name = self.ticket.name
        mention = f'<p><span class="mention" data-type="mention" data-id="{PORTAL_SUPPORT_MENTION}">@Support</span></p>'
        invalid = '<span class="mention" data-type="mention" data-id="subscription-outsider@example.com">@Other</span>'
        with self.set_user(self.customer["user"]):
            self.assertIn(
                PORTAL_SUPPORT_MENTION,
                {row["user"] for row in get_mention_targets(name)},
            )
            self.assertNotIn(
                PORTAL_SUPPORT_MENTION,
                {row["user"] for row in team_members(self.project.name)},
            )
            with self.assertRaises(frappe.PermissionError):
                mentioned_users(self.ticket, invalid)
            with patch(
                "helpdesk.helpdesk.doctype.hd_ticket.hd_ticket.notify_portal_mention"
            ) as notify:
                entry = frappe.get_doc(
                    "HD Ticket", name
                ).create_communication_via_contact(mention)
            notify.assert_called_once_with(name, entry, PORTAL_SUPPORT_MENTION)

        with self.set_user(self.outsider["user"]):
            with self.assertRaises(frappe.PermissionError):
                get_mention_targets(name)
