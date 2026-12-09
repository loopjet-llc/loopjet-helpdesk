from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import get_datetime, now_datetime

from helpdesk.helpdesk.doctype.hd_ticket.api import reopen
from helpdesk.patches.detach_disabled_ticket_slas import execute as detach_ticket_slas
from helpdesk.test_utils import make_ticket
from helpdesk.ticket_status_history import backfilled_periods


class TestStatusPeriods(FrappeTestCase):
    def test_reopening_starts_a_new_period_and_subject_edits_keep_it(self):
        with patch.dict(frappe.conf, disable_helpdesk_ticket_sla=1):
            with self.freeze_time("2026-01-05 10:00:00"):
                ticket = make_ticket().reload()
            with self.freeze_time("2026-01-05 11:00:00"):
                ticket.status = "Resolved"
                ticket.save()
            with self.freeze_time("2026-01-05 12:30:00"):
                reopen(ticket.name)
                ticket.reload()
                original = frappe.parse_json(ticket.status_periods)
            with self.freeze_time("2026-01-05 12:45:00"):
                ticket.subject = "Edit subject after reopening"
                ticket.save()
                ticket.reload()

        self.assertFalse(ticket.sla)
        self.assertFalse(ticket.response_by)
        self.assertFalse(ticket.agreement_status)
        self.assertEqual(frappe.parse_json(ticket.status_periods), original)
        self.assertEqual([p["status"] for p in original], ["Open", "Resolved", "Open"])
        self.assertEqual(
            [get_datetime(p["started_at"]) for p in original],
            [
                get_datetime("2026-01-05 10:00:00"),
                get_datetime("2026-01-05 11:00:00"),
                get_datetime("2026-01-05 12:30:00"),
            ],
        )

    def test_existing_ticket_keeps_recovered_history_when_sla_is_detached(self):
        with patch.dict(frappe.conf, disable_helpdesk_ticket_sla=0):
            ticket = make_ticket().reload()
            self.assertTrue(ticket.sla)
            ticket.status = "Resolved"
            ticket.save(ignore_version=False)
            ticket.reload()

        resolved_on = ticket.resolution_date
        with patch.dict(frappe.conf, disable_helpdesk_ticket_sla=1):
            detach_ticket_slas()
        ticket.reload()
        self.assertFalse(ticket.sla)
        self.assertFalse(ticket.agreement_status)
        self.assertEqual(ticket.resolution_date, resolved_on)

        periods = backfilled_periods(ticket, now_datetime())
        self.assertEqual([p["status"] for p in periods], ["Open", "Resolved"])
        self.assertIsNone(periods[0]["started_at"])
        self.assertIsNotNone(periods[1]["started_at"])
