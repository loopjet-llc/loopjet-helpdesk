app_name = "helpdesk"
app_title = "Helpdesk"
app_publisher = "Frappe Technologies"
app_description = "Customer Service Software"
app_icon = "octicon octicon-file-directory"
app_color = "grey"
app_email = "hello@frappe.io"
app_license = "AGPLv3"
required_apps = ["telephony"]
require_type_annotated_api_methods = True

add_to_apps_screen = [
    {
        "name": "helpdesk",
        "logo": "/assets/helpdesk/desk/favicon.svg",
        "title": "Helpdesk",
        "route": "/helpdesk",
        "has_permission": "helpdesk.api.permission.has_app_permission",
    }
]

get_site_info = "helpdesk.activation.get_site_info"

after_install = "helpdesk.setup.install.after_install"
after_migrate = [
    "helpdesk.patches.detach_disabled_ticket_slas.execute",
    "helpdesk.search.build_index_in_background",
    "helpdesk.search.download_corpus",
]

# Full Text Search
# ------------------

sqlite_search = ["helpdesk.search_sqlite.HelpdeskSearch"]

scheduler_events = {
    "cron": {"0 */3 * * *": ["helpdesk.email_digest.send_digests"]},
    "all": [
        "helpdesk.search.build_index_if_not_exists",
        "helpdesk.search.download_corpus",
    ],
    "daily": [
        "helpdesk.helpdesk.doctype.hd_ticket.hd_ticket.close_tickets_after_n_days"
    ],
    "hourly_long": [
        "helpdesk.helpdesk.doctype.hd_ticket.hd_ticket.update_sla_status_in_ticket"
    ],
}


website_route_rules = [
    {
        "from_route": "/helpdesk/<path:app_path>",
        "to_route": "helpdesk",
    },
]

user_invitation = {
    "allowed_roles": {
        "Agent Manager": [
            "Agent",
            "Agent Manager",
            "HD Customer",
            "HD Customer Manager",
        ],
        "System Manager": [
            "Agent",
            "Agent Manager",
            "System Manager",
            "HD Customer",
            "HD Customer Manager",
        ],
    },
    "after_accept": "helpdesk.helpdesk.hooks.user_invitation.after_accept",
    "extra_invite_params": ["customer", "contact"],
}

extend_doctype_class = {
    "Notification": ["helpdesk.email_digest.TicketNotificationDigest"],
    "Notification Log": ["helpdesk.extends.notification_log.DigestNotificationLog"],
    "Communication": ["helpdesk.extends.communication.DigestCommunication"],
}

doc_events = {
    "HD Ticket": {
        "after_insert": "helpdesk.email_digest.record_new_ticket",
        "on_update": [
            "helpdesk.email_digest.record_ticket_update",
            "helpdesk.ticket_subscriptions.record_ticket_change",
        ],
        "on_trash": "helpdesk.ticket_subscriptions.delete_subscriptions",
    },
    "User": {
        "on_trash": "helpdesk.ticket_subscriptions.delete_subscriptions",
    },
    "File": {
        "after_insert": "helpdesk.ticket_subscriptions.record_attachment",
        "on_trash": "helpdesk.ticket_subscriptions.record_attachment",
    },
    "ToDo": {
        "after_insert": "helpdesk.email_digest.record_assignment",
        "on_update": "helpdesk.email_digest.record_assignment",
    },
    "Assignment Rule": {
        "on_trash": "helpdesk.extends.assignment_rule.on_assignment_rule_trash",
        "validate": "helpdesk.extends.assignment_rule.on_assignment_rule_validate",
    },
    "Customer": {
        "after_insert": "helpdesk.integrations.erpnext.customer.after_insert",
        "on_update": "helpdesk.integrations.erpnext.customer.on_update",
        "before_rename": "helpdesk.integrations.erpnext.customer.before_rename",
        "after_rename": "helpdesk.integrations.erpnext.customer.after_rename",
        "on_trash": "helpdesk.integrations.erpnext.customer.on_trash",
    },
    "User Permission": {
        "before_validate": "helpdesk.integrations.erpnext.user_permission.before_validate",
        "after_insert": "helpdesk.integrations.erpnext.user_permission.after_insert",
        "on_update": "helpdesk.integrations.erpnext.user_permission.on_update",
        "on_trash": "helpdesk.integrations.erpnext.user_permission.on_trash",
    },
    "DocShare": {
        "before_validate": "helpdesk.integrations.erpnext.doc_share.before_validate",
        "after_insert": "helpdesk.integrations.erpnext.doc_share.after_insert",
        "on_update": "helpdesk.integrations.erpnext.doc_share.on_update",
        "on_trash": "helpdesk.integrations.erpnext.doc_share.on_trash",
    },
    "Notification Log": {
        "before_insert": "helpdesk.extends.notification_log.before_insert",
    },
    "Communication": {
        "validate": "helpdesk.extends.communication.validate",
        "on_trash": "helpdesk.ticket_subscriptions.record_message",
        "after_insert": [
            "helpdesk.email_digest.record_message",
            "helpdesk.ticket_subscriptions.record_message",
        ],
        "on_update": [
            "helpdesk.email_digest.record_message_edit",
            "helpdesk.ticket_subscriptions.record_message",
        ],
    },
    "Comment": {
        "before_insert": "helpdesk.extends.comment.before_insert",
        "after_insert": [
            "helpdesk.email_digest.record_message",
            "helpdesk.ticket_subscriptions.record_message",
        ],
        "on_update": [
            "helpdesk.email_digest.record_message_edit",
            "helpdesk.ticket_subscriptions.record_message",
        ],
        "validate": "helpdesk.extends.comment.validate",
        "on_trash": [
            "helpdesk.extends.comment.on_trash",
            "helpdesk.ticket_subscriptions.record_message",
        ],
    },
}

# For List View
permission_query_conditions = {
    "Communication": "helpdesk.extends.communication.permission_query",
    "HD Ticket": "helpdesk.helpdesk.doctype.hd_ticket.hd_ticket.permission_query",
    "HD Saved Reply": "helpdesk.helpdesk.doctype.hd_saved_reply.hd_saved_reply.permission_query",
    "HD Customer": "helpdesk.helpdesk.doctype.hd_customer.hd_customer.permission_query",
}


has_permission = {
    "HD Agent": "helpdesk.helpdesk.doctype.hd_agent.hd_agent.has_permission",
    "HD Ticket": "helpdesk.helpdesk.doctype.hd_ticket.hd_ticket.has_permission",
    "HD Saved Reply": "helpdesk.helpdesk.doctype.hd_saved_reply.hd_saved_reply.has_permission",
    "HD Customer": "helpdesk.helpdesk.doctype.hd_customer.hd_customer.has_permission",
    "Comment": "helpdesk.extends.comment.has_permission",
    "Communication": "helpdesk.extends.communication.has_permission",
}

override_whitelisted_methods = {
    "frappe.desk.form.load.getdoc": "helpdesk.overrides.desk_activity.getdoc",
    "frappe.desk.form.load.get_docinfo": "helpdesk.overrides.desk_activity.get_docinfo",
    "frappe.desk.form.load.get_communications": "helpdesk.overrides.desk_activity.get_communications",
    "frappe.desk.form.activity.get_activity_timeline": "helpdesk.overrides.desk_activity.get_activity_timeline",
    "frappe.desk.form.activity.get_more_email_activities": "helpdesk.overrides.desk_activity.get_more_email_activities",
    "frappe.realtime.has_permission": "helpdesk.overrides.realtime.has_permission",
    "frappe.realtime.can_subscribe_doc": "helpdesk.overrides.realtime.can_subscribe_doc",
}


notification_skip_email_types = [
    "Reaction",
    "Ticket Reopened",
]


# DocType Class
# ---------------
# Override standard doctype classes
override_doctype_class = {
    "Email Account": "helpdesk.overrides.email_account.CustomEmailAccount",
    "Assignment Rule": "helpdesk.overrides.assignment_rule.HelpdeskAssignmentRule",
    "User Invitation": "helpdesk.overrides.user_invitation.HelpdeskUserInvitation",
}

ignore_links_on_delete = [
    "HD Notification",
    "HD Ticket Comment",
]

# setup wizard
# setup_wizard_requires = "assets/helpdesk/js/setup_wizard.js"
# setup_wizard_stages = "helpdesk.setup.setup_wizard.get_setup_stages"
setup_wizard_complete = "helpdesk.setup.setup_wizard.setup_complete"


# Testing
# ---------------

before_tests = "helpdesk.test_utils.before_tests"
auth_hooks = ["helpdesk.auth.authenticate"]
