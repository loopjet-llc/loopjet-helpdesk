# Ticket status duration

The agent's ticket activity feed shows status changes between comments and
emails. Each change includes the time spent in the previous status, including
when a ticket revisits an earlier status. The current status time appears below
the feed and includes nights, weekends and holidays. Edits to other fields
leave the start time intact.

New tickets record their first status at creation. The migration recovers the
most recent continuous chain of changes recorded in Frappe's Version log. The
first retained change establishes when the prior status ended. Its start and
duration may be unknown. If the current status has no recorded start, the
migration starts tracking it at cutover and displays a minimum duration.

## Enabling status time in place of SLAs

Set `disable_helpdesk_ticket_sla` to 1 in the site configuration before
running the upgrade migration. Migration detaches the SLA and clears its
targets, breach result and counters on existing tickets. SLA policy records
remain available in settings. New tickets use the Helpdesk default and reopen
statuses and skip SLA calculation. The actual first reply and resolution
timestamps are still available.
