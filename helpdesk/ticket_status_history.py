from collections.abc import Iterable

from frappe.utils import get_datetime

from helpdesk.api.ticket_analytics import version_changes


def status_period(status: str, started_at, *, tracking_from=False) -> dict:
    return {
        "status": status,
        "started_at": str(started_at) if started_at is not None else None,
        "tracking_from": tracking_from,
    }


def backfilled_periods(ticket, tracked_at) -> list[dict]:
    changes = [
        (version.creation, old, new)
        for version in version_changes(ticket.name)
        for field, old, new in version.changed
        if field == "status" and old and new and old != new
    ]
    return periods_from_changes(ticket, tracked_at, reversed(changes))


def periods_from_changes(
    ticket, tracked_at, latest_first: Iterable[tuple]
) -> list[dict]:
    """Recover the chain of recorded changes that ends in the current status."""
    periods = []
    status = ticket.status
    for timestamp, previous_status, new_status in latest_first:
        if new_status != status or get_datetime(timestamp) < get_datetime(
            ticket.creation
        ):
            break
        periods.append(status_period(status, timestamp))
        status = previous_status

    if not periods:
        return [status_period(status, tracked_at, tracking_from=True)]

    # The first retained change establishes when the previous phase ended.
    periods.append(status_period(status, None))
    return list(reversed(periods))
