import frappe


def before_insert(doc, method=None):
    if doc.document_type == "HD Ticket" and doc.document_name:
        doc.link = frappe.utils.get_url("/helpdesk/tickets/" + str(doc.document_name))


class DigestNotificationLog:
    def after_insert(self):
        from frappe.desk.doctype.notification_log.notification_log import (
            set_notifications_as_unseen,
        )

        from helpdesk.email_digest import digest_enabled, record_for_agent

        if self.document_type != "HD Ticket" or not digest_enabled(self.for_user):
            return super().after_insert()

        if self.document_name:
            if self.type == "Share":
                record_for_agent(self.for_user, self.document_name, "share")
            elif self.type == "Mention" and self.source_doctype == "Communication":
                record_for_agent(self.for_user, self.document_name, "mention")
        frappe.publish_realtime("notification", after_commit=True, user=self.for_user)
        set_notifications_as_unseen(self.for_user)
