DEFAULT_TICKET_TYPE = "Unspecified"
DEFAULT_TICKET_PRIORITY = "Medium"
DEFAULT_TICKET_TEMPLATE = "Default"
DEFAULT_SLA = "Standard"
DEFAULT_ARTICLE_CATEGORY = "General"

# 7 is set as customer-readable, 8 is agent reserved
TICKET_VISIBLE_FIELD_PERMLEVEL = 7
TICKET_INTERNAL_FIELD_PERMLEVEL = 8

# set by the server: customers reads these but never themselves should submit
SERVER_COMPUTED_FIELDS = [
    "last_customer_response",
    "last_agent_response",
    "first_responded_on",
    "sla",
    "response_by",
    "resolution_by",
    "resolution_date",
    "status_category",
    "status_periods",
    "on_hold_since",
    "first_response_time",
    "resolution_time",
    "first_response_failed_by",
    "resolution_failed_by",
]

# the key authenticates guest feedback links; a secret is never display data
NEVER_CUSTOMER_VISIBLE_FIELDS = ("key",)

# SLA targets and performance measurements are internal support information.
CUSTOMER_HIDDEN_SLA_FIELDS = frozenset(
    {
        "sla",
        "agreement_status",
        "response_by",
        "resolution_by",
        "first_responded_on",
        "resolution_date",
        "first_response_time",
        "resolution_time",
        "service_level_agreement_creation",
        "first_response_failed_by",
        "resolution_failed_by",
        "total_hold_time",
        "on_hold_since",
    }
)

TICKET_SLA_FIELDS = CUSTOMER_HIDDEN_SLA_FIELDS - {"first_responded_on", "resolution_date"}

# kept out of the permlevel reset while a customer raises a ticket;
# customer is here because the portal picker sends it and set_customer checks it
PORTAL_INSERT_EXEMPT_FIELDS = [
    "key",
    "raised_by",
    "via_customer_portal",
    "customer",
    "customer_assignee",
]

# a customer may always change these: closing sets status_category, rating the feedback
CUSTOMER_ALWAYS_WRITABLE_FIELDS = (
    "status_category",
    "feedback",
    "feedback_extra",
)

# shown on the agent details tab from meta, whether or not the template lists them
CORE_TICKET_FIELDS = ("priority", "ticket_type", "customer", "agent_group")

# Loopjet workflow status for changes awaiting the customer’s approval.
CUSTOMER_APPROVAL_STATUS = "Fertig zur Freigabe"
