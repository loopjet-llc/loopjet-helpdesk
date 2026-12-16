<template>
  <Teleport to="body">
    <div class="fixed inset-0 z-40 bg-black/15" @click="emit('close')" />
    <aside
      class="fixed inset-y-0 right-0 z-50 flex w-full flex-col border-l border-outline-gray-2 bg-surface-base shadow-2xl"
      :style="drawerStyle"
      role="dialog"
      aria-modal="true"
      :aria-label="__('Ticketdetails')"
    >
      <button
        v-if="!isMobileDrawer"
        type="button"
        class="group absolute inset-y-0 left-0 z-20 w-3 -translate-x-1/2 cursor-col-resize focus:outline-none"
        role="separator"
        aria-orientation="vertical"
        :aria-label="__('Panelbreite ändern')"
        :aria-valuemin="minimumDrawerWidth"
        :aria-valuemax="maximumDrawerWidth"
        :aria-valuenow="drawerWidth"
        @pointerdown="startResize"
        @dblclick="toggleMaximized"
        @keydown.left.prevent="resizeBy(48)"
        @keydown.right.prevent="resizeBy(-48)"
      >
        <span
          class="absolute left-1/2 top-1/2 h-12 w-1 -translate-x-1/2 -translate-y-1/2 rounded-full bg-surface-gray-4 opacity-0 transition group-hover:opacity-100 group-focus:opacity-100"
          :class="{ 'opacity-100': isResizing }"
        />
      </button>

      <div class="flex items-start justify-between gap-4 border-b px-5 py-4">
        <div class="min-w-0">
          <p class="text-p-xs font-medium text-ink-gray-5">
            #{{ ticketId }}
            <span v-if="displayTicket?.customer && !isCustomerPortal">
              · {{ displayTicket.customer }}</span
            >
          </p>
          <div v-if="isCustomerPortal && displayTicket?.customer" class="mt-1">
            <TicketProjectTag
              :label="
                projectLabels?.[displayTicket.customer] ||
                displayTicket.customer
              "
            />
          </div>
          <h2 class="mt-1 truncate text-lg font-semibold text-ink-gray-9">
            {{ displayTicket?.subject || __("Ticket wird geladen …") }}
          </h2>
        </div>
        <div class="flex shrink-0 items-center gap-1">
          <Button
            v-if="!isMobileDrawer"
            variant="ghost"
            :tooltip="
              isMaximized ? __('Panel verkleinern') : __('Panel vergrößern')
            "
            :aria-label="
              isMaximized ? __('Panel verkleinern') : __('Panel vergrößern')
            "
            @click="toggleMaximized"
          >
            <template #icon>
              <LucideMinimize2 v-if="isMaximized" class="size-4" />
              <LucideMaximize2 v-else class="size-4" />
            </template>
          </Button>
          <Button
            variant="ghost"
            :aria-label="__('Ticket schließen')"
            @click="emit('close')"
          >
            <template #icon>
              <LucideX class="size-4" />
            </template>
          </Button>
        </div>
      </div>

      <div
        v-if="
          isCustomerPortal &&
          (customerTicket.data?.can_resolve ||
            customerTicket.data?.can_reopen ||
            customerTicket.data?.subscription != null)
        "
        class="flex flex-wrap gap-2 border-b px-4 py-3"
      >
        <TicketSubscriptionButton
          v-if="customerTicket.data.subscription != null"
          v-model:subscribed="customerTicket.data.subscription"
          :ticket-id="ticketId"
        />
        <Button
          v-if="customerTicket.data.can_resolve"
          :label="__('Mark as resolved')"
          variant="solid"
          :disabled="customerSend.loading"
          :loading="customerResolve.loading"
          @click="customerResolve.submit()"
        />
        <Button
          v-else-if="customerTicket.data.can_reopen"
          :label="__('Ticket wieder öffnen')"
          variant="solid"
          :loading="customerReopen.loading"
          @click="customerReopen.submit()"
        />
      </div>

      <div
        v-if="displayTicket"
        class="grid grid-cols-3 divide-x border-b bg-surface-gray-1"
      >
        <div class="min-w-0 px-4 py-3">
          <span class="text-p-xs text-ink-gray-5">{{ __("Status") }}</span>
          <select
            v-if="!isCustomerPortal"
            :value="displayTicket.status"
            class="mt-1 block w-full truncate border-0 bg-transparent p-0 text-sm font-medium text-ink-gray-8 focus:ring-0"
            @change="
              updateAgentField(
                'status',
                ($event.target as HTMLSelectElement).value
              )
            "
          >
            <option
              v-for="status in enabledStatuses"
              :key="status.label_agent"
              :value="status.label_agent"
            >
              {{ status.label_agent }}
            </option>
          </select>
          <p v-else class="mt-1 truncate text-sm font-medium text-ink-gray-8">
            {{ customerStatusLabel(displayTicket.status) }}
          </p>
        </div>
        <div class="min-w-0 px-4 py-3">
          <span class="text-p-xs text-ink-gray-5">{{ __("Priorität") }}</span>
          <select
            v-if="!isCustomerPortal"
            :value="displayTicket.priority || ''"
            class="mt-1 block w-full truncate border-0 bg-transparent p-0 text-sm font-medium text-ink-gray-8 focus:ring-0"
            @change="
              updateAgentField(
                'priority',
                ($event.target as HTMLSelectElement).value
              )
            "
          >
            <option
              v-if="
                displayTicket.priority &&
                !priorityOptions.includes(displayTicket.priority)
              "
              :value="displayTicket.priority"
            >
              {{ displayTicket.priority }}
            </option>
            <option
              v-for="priority in priorityOptions"
              :key="priority"
              :value="priority"
            >
              {{ __(priority) }}
            </option>
          </select>
          <TicketPrioritySelect
            v-else
            :ticket-id="ticketId"
            :model-value="displayTicket.priority"
            :disabled="
              !canManageAgentAssignment &&
              (displayTicket.status === 'Closed' ||
                !!displayTicket.feedback_rating)
            "
            class="mt-1 w-full text-sm"
            @updated="handleCustomerPriorityUpdated"
          />
        </div>
        <div class="min-w-0 px-4 py-3">
          <span class="text-p-xs text-ink-gray-5">{{
            isCustomerPortal ? __("Kundenzuständig") : __("Zugewiesen")
          }}</span>
          <AssignTo
            v-if="!isCustomerPortal"
            class="mt-1"
            hide-label
            @updated="handleAssigneesUpdated"
          />
          <TicketCustomerAssigneeSelect
            v-else-if="displayTicket.customer"
            :ticket-id="ticketId"
            :model-value="displayTicket.customer_assignee"
            :disabled="
              !canManageAgentAssignment &&
              (displayTicket.status === 'Closed' ||
                !!displayTicket.feedback_rating)
            "
            class="mt-1 w-full text-sm"
            @updated="handleCustomerPriorityUpdated"
          />
        </div>
      </div>

      <div
        v-if="isCustomerPortal && canManageAgentAssignment && displayTicket"
        class="flex items-center gap-4 border-b px-4 py-3"
      >
        <span class="w-28 shrink-0 text-p-xs text-ink-gray-5">{{
          __("Bearbeiter")
        }}</span>
        <AssignTo class="min-w-0 flex-1" hide-label @updated="handleAssigneesUpdated" />
      </div>

      <div v-if="!displayTicket" class="grid flex-1 place-items-center">
        <LoadingIndicator class="size-6 text-ink-gray-4" />
      </div>

      <div
        v-else-if="!isCustomerPortal"
        class="flex min-h-0 flex-1 flex-col overflow-hidden"
      >
        <TicketActivityPanel />
      </div>

      <template v-else>
        <TicketConversation class="min-h-0 flex-1" :show-header="false" />
        <div
          v-if="displayTicket.status !== 'Closed'"
          class="border-t p-4"
          @keydown.ctrl.enter.capture.stop="sendCustomerComment"
          @keydown.meta.enter.capture.stop="sendCustomerComment"
        >
          <TicketTextEditor
            ref="customerEditor"
            v-model:attachments="customerAttachments"
            v-model:content="customerContent"
            v-model:expand="customerEditorExpanded"
            :placeholder="__('Kommentar schreiben …')"
            :mentions="customerMentionOptions"
            :upload-function="
              (file) => uploadFunction(file, 'HD Ticket', ticketId)
            "
          >
            <template #bottom-right>
              <Button
                :label="
                  customerTicket.data.can_resolve
                    ? __('Send and reopen')
                    : __('Kommentar senden')
                "
                variant="solid"
                :disabled="
                  isContentEmpty(customerContent) ||
                  customerSend.loading ||
                  customerResolve.loading
                "
                :loading="customerSend.loading"
                @click="sendCustomerComment"
              />
            </template>
          </TicketTextEditor>
        </div>
      </template>
    </aside>
  </Teleport>
</template>

<script setup lang="ts">
import TicketActivityPanel from "@/components/ticket-agent/TicketActivityPanel.vue";
import TicketSubscriptionButton from "@/components/ticket/TicketSubscriptionButton.vue";
import AssignTo from "@/components/ticket-agent/AssignTo.vue";
import { reloadTicketFeed, useTicket } from "@/composables/useTicket";
import {
  PRIORITY_DISPLAY_ORDER,
  useTicketPriorityStore,
} from "@/stores/ticketPriority";
import { useTicketStatusStore } from "@/stores/ticketStatus";
import { useAuthStore } from "@/stores/auth";
import { __ } from "@/translation";
import { AssigneeSymbol, TicketSymbol } from "@/types";
import { isContentEmpty, uploadFunction } from "@/utils";
import { useCustomerReviewResolution } from "@/composables/useCustomerReviewResolution";
import { useStorage } from "@vueuse/core";
import { Button, createResource, LoadingIndicator, toast } from "frappe-ui";
import { computed, onMounted, onUnmounted, provide, ref } from "vue";
import TicketConversation from "@/pages/ticket/TicketConversation.vue";
import TicketTextEditor from "@/pages/ticket/TicketTextEditor.vue";
import TicketPrioritySelect from "@/components/ticket/TicketPrioritySelect.vue";
import TicketCustomerAssigneeSelect from "@/components/ticket/TicketCustomerAssigneeSelect.vue";
import TicketProjectTag from "@/components/ticket/TicketProjectTag.vue";
import { ITicket } from "@/pages/ticket/symbols";
import LucideMaximize2 from "~icons/lucide/maximize-2";
import LucideMinimize2 from "~icons/lucide/minimize-2";
import LucideX from "~icons/lucide/x";

interface Props {
  ticketId: string;
  isCustomerPortal?: boolean;
  projectLabels?: Record<string, string>;
}

const props = withDefaults(defineProps<Props>(), { isCustomerPortal: false });
const emit = defineEmits<{ close: []; updated: [] }>();
const auth = useAuthStore();
const canManageAgentAssignment = computed(() => auth.isAdmin || auth.isManager);
const { statuses, getStatus } = useTicketStatusStore();
const enabledStatuses = computed(() =>
  (statuses.data || []).filter((status) => status.enabled)
);

const agentTicketComposable = props.isCustomerPortal && !canManageAgentAssignment.value
  ? null
  : useTicket(props.ticketId);
const agentTicket = computed(() => agentTicketComposable?.ticket);
const agentAssignees = computed(() => agentTicketComposable?.assignees);
provide(TicketSymbol, agentTicket as any);
provide(AssigneeSymbol, agentAssignees as any);

const priorities = props.isCustomerPortal
  ? null
  : useTicketPriorityStore().priorities;
const priorityOptions = computed<string[]>(() =>
  (priorities?.data || [])
    .filter((priority) => !priority.disabled)
    .sort(
      (a, b) =>
        (PRIORITY_DISPLAY_ORDER[b.level] ?? -1) -
        (PRIORITY_DISPLAY_ORDER[a.level] ?? -1)
    )
    .map((priority) => priority.name)
);

const viewportWidth = ref(window.innerWidth);
const isResizing = ref(false);
const drawerWidth = useStorage<number>("helpdesk-ticket-drawer-width", 720);
const previousDrawerWidth = ref(drawerWidth.value);
const isMobileDrawer = computed(() => viewportWidth.value < 640);
const minimumDrawerWidth = computed(() =>
  Math.min(520, Math.max(320, viewportWidth.value))
);
const maximumDrawerWidth = computed(() =>
  Math.max(minimumDrawerWidth.value, Math.min(1120, viewportWidth.value - 48))
);
const isMaximized = computed(
  () => drawerWidth.value >= maximumDrawerWidth.value - 2
);
const drawerStyle = computed(() => ({
  width: isMobileDrawer.value ? "100%" : `${drawerWidth.value}px`,
}));

let resizeStartX = 0;
let resizeStartWidth = 0;

function clampDrawerWidth(width: number) {
  return Math.min(
    maximumDrawerWidth.value,
    Math.max(minimumDrawerWidth.value, width)
  );
}

function resizeBy(delta: number) {
  drawerWidth.value = clampDrawerWidth(drawerWidth.value + delta);
}

function startResize(event: PointerEvent) {
  if (event.button !== 0) return;
  event.preventDefault();
  isResizing.value = true;
  resizeStartX = event.clientX;
  resizeStartWidth = drawerWidth.value;
  document.body.classList.add("select-none", "cursor-col-resize");
  window.addEventListener("pointermove", resizeDrawer);
  window.addEventListener("pointerup", stopResize, { once: true });
}

function resizeDrawer(event: PointerEvent) {
  drawerWidth.value = clampDrawerWidth(
    resizeStartWidth + resizeStartX - event.clientX
  );
}

function stopResize() {
  isResizing.value = false;
  document.body.classList.remove("select-none", "cursor-col-resize");
  window.removeEventListener("pointermove", resizeDrawer);
}

function toggleMaximized() {
  if (isMaximized.value) {
    drawerWidth.value = clampDrawerWidth(previousDrawerWidth.value || 720);
    return;
  }
  previousDrawerWidth.value = drawerWidth.value;
  drawerWidth.value = maximumDrawerWidth.value;
}

function handleViewportResize() {
  viewportWidth.value = window.innerWidth;
  if (!isMobileDrawer.value) {
    drawerWidth.value = clampDrawerWidth(drawerWidth.value);
  }
}

const customerTicket = createResource({
  url: "helpdesk.helpdesk.doctype.hd_ticket.api.get_one",
  params: { name: props.ticketId },
  auto: props.isCustomerPortal,
  onError: () => toast.error(__("Ticket konnte nicht geladen werden.")),
});
const customerReopen = createResource({
  url: "helpdesk.helpdesk.doctype.hd_ticket.api.reopen",
  makeParams: () => ({ name: props.ticketId }),
  onSuccess: () => {
    customerTicket.reload();
    emit("updated");
    toast.success(__("Ticket wieder geöffnet."));
  },
  onError: () => {
    customerTicket.reload();
    toast.error(__("Ticket konnte nicht wieder geöffnet werden."));
  },
});
const customerResolve = useCustomerReviewResolution(
  () => props.ticketId,
  () => {
    customerTicket.reload();
    emit("updated");
  }
);
provide(ITicket, customerTicket as any);
const customerMentionTargets = createResource({
  url: "helpdesk.api.customer_team.get_mention_targets",
  params: { ticket: props.ticketId },
  cache: ["Ticket Mention Targets", props.ticketId],
  auto: props.isCustomerPortal,
});
const customerMentionOptions = computed(() =>
  (customerMentionTargets.data || []).map((member) => ({
    label: member.label,
    value: member.user,
    image: member.image,
  }))
);

const displayTicket = computed(() =>
  props.isCustomerPortal ? customerTicket.data : agentTicket.value?.doc
);

function customerStatusLabel(status: string) {
  const record = getStatus(status);
  return record?.label_customer || record?.label_agent || status;
}

function updateAgentField(field: string, value: string) {
  if (!agentTicket.value || displayTicket.value?.[field] === value) return;
  agentTicket.value.setValue.submit(
    { [field]: value },
    {
      onSuccess: () => {
        reloadTicketFeed(props.ticketId);
        emit("updated");
      },
    }
  );
}

function handleCustomerPriorityUpdated() {
  customerTicket.reload();
  emit("updated");
}

function handleAssigneesUpdated() {
  agentTicket.value?.reload();
  reloadTicketFeed(props.ticketId);
  emit("updated");
}

const customerEditor = ref(null);
const customerContent = ref("");
const customerAttachments = ref([]);
const customerEditorExpanded = ref(true);
const customerSend = createResource({
  url: "run_doc_method",
  debounce: 300,
  makeParams: () => ({
    dt: "HD Ticket",
    dn: props.ticketId,
    method: "create_communication_via_contact",
    args: {
      message: customerContent.value,
      attachments: customerAttachments.value,
    },
  }),
  onSuccess: () => {
    customerEditor.value?.editor?.commands?.clearContent(true);
    customerContent.value = "";
    customerAttachments.value = [];
    customerTicket.reload();
    emit("updated");
  },
});

function sendCustomerComment() {
  if (
    isContentEmpty(customerContent.value) ||
    customerSend.loading ||
    customerResolve.loading
  ) return;
  customerSend.submit();
}

function handleKeydown(event: KeyboardEvent) {
  if (event.key === "Escape") emit("close");
}

onMounted(() => {
  handleViewportResize();
  window.addEventListener("keydown", handleKeydown);
  window.addEventListener("resize", handleViewportResize);
});
onUnmounted(() => {
  stopResize();
  window.removeEventListener("keydown", handleKeydown);
  window.removeEventListener("resize", handleViewportResize);
});
</script>
