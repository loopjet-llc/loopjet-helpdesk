import { __ } from "@/translation";
import { createResource, toast, type FrappeResourceError } from "frappe-ui";

export function useCustomerReviewResolution(
  ticketId: () => string,
  refresh: () => void
) {
  return createResource({
    url: "helpdesk.helpdesk.doctype.hd_ticket.api.resolve_customer_review",
    makeParams: () => ({ name: ticketId() }),
    onSuccess: () => {
      refresh();
      toast.success(__("Ticket marked as resolved."));
    },
    onError: (error: FrappeResourceError) => {
      refresh();
      toast.error(
        error.messages?.[0] || __("Could not mark the ticket as resolved.")
      );
    },
  });
}
