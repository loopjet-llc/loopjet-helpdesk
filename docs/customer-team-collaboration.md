# Customer company teams

## Scope

An `HD Customer` may name another `HD Customer` in `collaboration_team`.
Accounts with the same value form one company team. Only a System Manager may
change this link. The customer records and their tickets stay separate.

All signed-in members of a linked account may read and work on tickets in that
company team, including tickets raised by colleagues in another linked project.
Without a company-team link, the existing rule remains: a regular customer
member sees their own tickets; a customer manager sees all tickets of that
customer. Ticket creation still uses one of the creator's own customer accounts.

## Ticket collaboration

The customer portal shows a `Customer Assignee` on existing tickets. The picker
lists enabled website users linked to contacts in the ticket's company team.
This field is separate from Frappe's `_assign`, which continues to route work to
support agents. Assigning the same person again sends no duplicate email.
Closed or rated tickets cannot be reassigned by customers.

The customer reply editor offers the company team after `@`. Customers with
ticket access can also mention the active support agent `a@loopjet.io` when
that agent can read the ticket. The agent receives a Helpdesk mention and
the existing email preferences apply. Mentions and assignments of customer
colleagues retain their direct email and ticket links.

Customers can subscribe from the ticket detail or board panel. Each employee
manages their own subscriptions. Email updates include customer-visible
ticket fields and public conversation activity, including changes to public
attachments and comment visibility. Each email links to the ticket and its
subscription control. The sender checks current ticket access and combines
activity from one save or reply. A recipient already emailed about the same
reply or assignment receives a single message.

Priority changes use the existing `Default` ticket-template permission row.
That row must expose `priority` to Everyone and allow edits after creation.

## Project names and filtering

Each `HD Customer` has an optional System-Manager-owned `project_label`.
The customer portal uses that short name as a tag on ticket cards, list rows,
the board drawer, and the ticket detail. Without a label, it uses the customer
record name. The customer ticket list has an `Alle Projekte` selector and one
option for every project account the signed-in user can see. The selector
filters both board and list on the server, including the total count; it does
not change saved views. The server validates each selected project against
the user's own and explicitly linked company-team accounts.

## Loopjet production configuration

After the release is deployed and migrated, set `collaboration_team` on both
`DHW-ERP` and `Deutsche Hochschulwerbung und -vertriebs GmbH` to the latter
record. That creates one company team for the DHW ERP and CloudMensa project
accounts. The current invoice-only contact without an enabled portal user does
not appear in the assignment or mention picker.

Set `project_label` on `DHW-ERP` to `DHW ERP` and on `Deutsche
Hochschulwerbung und -vertriebs GmbH` to `CloudMensa` after the schema
migration. The two customer records and their tickets remain separate.

## Accepting a ticket resolution

In the customer ticket detail and board panel, a ticket in
`Fertig zur Freigabe` shows **Mark as resolved** to users with write access
to the ticket. The server checks the current status and permission before
setting `Resolved` through the regular ticket lifecycle. Merged tickets
cannot be accepted. A customer who needs more work can use **Send and reopen**.
It submits their comment through the normal reply flow and applies the
configured reopen status.
