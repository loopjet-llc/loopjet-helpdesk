<template>
  <Button
    :label="
      subscribed ? __('Unsubscribe from ticket') : __('Subscribe to ticket')
    "
    :aria-pressed="subscribed"
    :loading="subscription.loading"
    variant="outline"
    @click="subscription.submit()"
  >
    <template #prefix>
      <LucideBellOff v-if="subscribed" class="size-4" />
      <LucideBell v-else class="size-4" />
    </template>
  </Button>
</template>

<script setup lang="ts">
import { __ } from "@/translation";
import {
  Button,
  createResource,
  toast,
  type FrappeResourceError,
} from "frappe-ui";
import LucideBell from "~icons/lucide/bell";
import LucideBellOff from "~icons/lucide/bell-off";

const props = defineProps<{ ticketId: string; subscribed: boolean }>();
const emit = defineEmits<{
  (event: "update:subscribed", value: boolean): void;
}>();

const subscription = createResource({
  url: "helpdesk.ticket_subscriptions.set_subscription",
  makeParams: () => ({
    ticket: props.ticketId,
    subscribed: !props.subscribed,
  }),
  onSuccess: (result) => {
    emit("update:subscribed", result.subscribed);
    toast.success(
      result.subscribed ? __("Ticket subscribed.") : __("Ticket unsubscribed.")
    );
  },
  onError: (error: FrappeResourceError) => {
    toast.error(
      error.messages?.[0] || __("Could not change the ticket subscription.")
    );
  },
});
</script>
