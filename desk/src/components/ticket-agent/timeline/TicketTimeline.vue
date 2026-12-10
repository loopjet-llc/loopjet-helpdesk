<template>
  <div class="relative flex min-h-0 flex-1 flex-col">
    <!-- floats over the feed, so pins coming and going never move the rows -->
    <PinnedCommentsBar
      class="absolute inset-x-0 top-0 z-10"
      :comments="pinnedComments"
      :jump="goToPinned"
    />
    <TimelineContainer ref="timelineContainer">
      <ActivityTimeline
        ref="timelineRef"
        class="px-5 pb-6"
        :class="pinnedComments.length ? 'scroll-pt-14 pt-14' : 'pt-5'"
        :activities="filtered"
        :loading="_loading"
        :paginate="paginate"
      >
        <template #empty>
          <div
            class="flex h-full flex-col items-center justify-center gap-2 text-ink-gray-4"
          >
            <component :is="emptyIcon" class="size-6" />
            <p class="text-p-base text-ink-gray-5">
              {{ __("No {0} yet", [tabLabel]) }}
            </p>
          </div>
        </template>

        <template #icon-status-period>
          <LucideClock class="size-4 text-ink-gray-5" />
        </template>
        <template #item-status-period="{ activity }">
          <div
            class="flex w-full flex-wrap items-baseline justify-between gap-x-3 gap-y-1 py-1 text-p-sm"
          >
            <span class="text-ink-gray-8">
              {{ statusChangeText(activity.data as StatusChange) }}
            </span>
            <span class="text-p-xs text-ink-gray-5">
              {{ dayjsLocal(activity.timestamp).format("L LT") }}
            </span>
          </div>
        </template>

        <!-- reuse the framework row, bolding tag names alongside the actor -->
        <template #item-log="{ activity }">
          <LogItem :activity="withTagNamesBold(activity)" />
        </template>

        <template #item-comment="{ activity }">
          <TimelineCommentRow
            :activity="activity"
            :extras="extrasFor(activity)"
            :pinned="pinnedNames.has(activity.data.name)"
            :pin-count="pinnedNames.size"
            @update="refresh"
            @change-visibility="
              (visibility) =>
                openVisibilityDialog('Comment', activity.data.name, visibility)
            "
          />
        </template>

        <template #item-email="{ activity }">
          <EmailItem :email="withEmailFixups(activity)">
            <template #actions>
              <Badge
                v-if="communicationVisibility(activity)"
                theme="gray"
                :label="
                  communicationIsInternal(activity)
                    ? __('Internal')
                    : __('Public')
                "
              />
              <Button
                v-if="!communicationIsInternal(activity)"
                variant="ghost"
                :tooltip="__('Reply')"
                @click="reply(activity)"
              >
                <template #icon><ReplyIcon class="text-ink-gray-7" /></template>
              </Button>
              <Button
                v-if="!communicationIsInternal(activity)"
                variant="ghost"
                :tooltip="__('Reply All')"
                @click="replyAll(activity)"
              >
                <template #icon
                  ><ReplyAllIcon class="text-ink-gray-7"
                /></template>
              </Button>
              <Dropdown align="end" :options="emailOptions(activity)">
                <Button
                  icon="lucide-more-horizontal"
                  :aria-label="__('Comment actions')"
                  class="!text-ink-gray-7"
                  variant="ghost"
                />
              </Dropdown>
            </template>
          </EmailItem>
        </template>

        <template #item-call="{ activity }">
          <CallArea :activity="activity.data" />
        </template>
        <template #icon-call="{ activity }">
          <LucidePhoneIncoming
            v-if="activity.data.call_type === 'Incoming'"
            class="size-4 text-ink-gray-5"
          />
          <LucidePhoneOutgoing v-else class="size-4 text-ink-gray-5" />
        </template>
      </ActivityTimeline>
    </TimelineContainer>
    <div
      v-if="currentPeriod"
      class="flex shrink-0 flex-wrap items-baseline gap-x-2 gap-y-1 border-t border-outline-gray-1 px-5 py-2 text-p-sm"
    >
      <span class="text-ink-gray-6">{{ __("Time in current status") }}</span>
      <span class="font-medium tabular-nums text-ink-gray-9">
        {{ __(ticket.doc?.status || currentPeriod.status) }} ·
        {{ periodDuration(currentPeriod, now) }}
      </span>
    </div>
  </div>
  <Dialog
    v-model:open="showVisibilityDialog"
    :title="
      visibilityAction?.public
        ? __('Make comment internal?')
        : __('Make comment public?')
    "
  >
    <template #default>
      <p class="text-base text-ink-gray-7">
        {{
          visibilityAction?.public
            ? __(
                "The comment will disappear from the customer portal. Recipients keep any emails already sent."
              )
            : __(
                "Anyone with access to the ticket in the customer portal can read this comment. No email will be sent."
              )
        }}
      </p>
    </template>
    <template #actions>
      <Button :label="__('Cancel')" @click="showVisibilityDialog = false" />
      <Button
        variant="solid"
        :label="
          visibilityAction?.public ? __('Make internal') : __('Make public')
        "
        :loading="changeVisibility.loading"
        @click="submitVisibility"
      />
    </template>
  </Dialog>
  <TicketSplitModal
    :modelValue="Boolean(splitCommunication)"
    @update:modelValue="splitCommunication = ''"
    :ticket_id="ticketId"
    :communication_id="splitCommunication"
  />
</template>

<script lang="ts">
import type { VisibleTypes } from "@framework/ui/ActivityTimeline";

// the only field changes worth a feed row; everything else is noise the old
// feed never showed
const VERSION_FIELDS = [
  "status",
  "priority",
  "agent_group",
  "ticket_type",
  "sla",
];

// one key for every tab: the composable caches resources per visibleTypes, so
// all tab instances share a single fetch; tabs filter client-side
// live rows already patched with their files; module-level so force-mounted
// tab instances don't refetch the same row
const enrichedRows = new Set<string>();

// clicking the pinned bar scrolls the feed to that comment over this long
const PIN_JUMP_MS = 300;

export const SHARED_VISIBLE_TYPES: VisibleTypes = [
  "email",
  "comment",
  "log",
  { version: VERSION_FIELDS },
];
</script>

<script setup lang="ts">
import CallArea from "@/components/CallArea.vue";
import { formatSeconds } from "@/components/ticket-agent/analytics/utils";
import {
  ActivityIcon,
  CommentIcon,
  EmailIcon,
  PhoneIcon,
  ReplyAllIcon,
  ReplyIcon,
} from "@/components/icons";
import TicketSplitModal from "@/components/ticket/TicketSplitModal.vue";
import {
  registerTicketFeed,
  useTicket,
  type PinnedComment,
} from "@/composables/useTicket";
import { useAuthStore } from "@/stores/auth";
import { useConfigStore } from "@/stores/config";
import { globalStore } from "@/stores/globalStore";
import { useUserStore } from "@/stores/user";
import { __ } from "@/translation";
import { TicketSymbol } from "@/types";
import { copyActivityLink } from "@/utils";
import {
  ActivityTimeline,
  EmailItem,
  LogItem,
  TimelineContainer,
  useActivityTimeline,
  type Activity,
  type CommentActivity,
  type CustomActivity,
  type EmailActivity,
  type LogActivity,
} from "@framework/ui/ActivityTimeline";
import { useTimestamp } from "@vueuse/core";
import {
  Badge,
  Button,
  Dialog,
  Dropdown,
  call,
  createResource,
  dayjsLocal,
  toast,
} from "frappe-ui";
import {
  computed,
  inject,
  nextTick,
  onBeforeUnmount,
  onMounted,
  ref,
  useTemplateRef,
  watch,
} from "vue";
import { useRoute, useRouter } from "vue-router";
import LucideClock from "~icons/lucide/clock";
import LucideSplit from "~icons/lucide/split";
import { glideToRow } from "./glideToRow";
import PinnedCommentsBar from "./PinnedCommentsBar.vue";
import TimelineCommentRow, {
  type CommentExtras,
  type CommentVisibility,
} from "./TimelineCommentRow.vue";

const props = defineProps<{
  ticketId: string;
  tab: string;
  tabLabel: string;
}>();
const emit = defineEmits<{ "email:reply": [payload: object] }>();

const route = useRoute();
const router = useRouter();
const authStore = useAuthStore();
const { getUser } = useUserStore();
const { $socket } = globalStore();
const ticket = inject(TicketSymbol)!;

const splitCommunication = ref("");
const timelineRef =
  useTemplateRef<InstanceType<typeof ActivityTimeline>>("timelineRef");
const timelineContainer =
  useTemplateRef<InstanceType<typeof TimelineContainer>>("timelineContainer");

const { activities, loading, paginate, reload } = useActivityTimeline(
  "HD Ticket",
  props.ticketId,
  SHARED_VISIBLE_TYPES
);

const { calls, commentExtras: extras } = useTicket(props.ticketId);
const pinnedNames = computed(() => new Set(extras.data?.pinned_comments ?? []));
// the feed already holds every comment, so the bar reads their text from it
const pinnedComments = computed<PinnedComment[]>(() => {
  const contents = new Map(
    activities.value
      .filter(
        (activity): activity is CommentActivity => activity.type === "comment"
      )
      .map((activity) => [activity.data.name, activity.data.content])
  );
  return (extras.data?.pinned_comments ?? [])
    .filter((name) => contents.has(name))
    .map((name) => ({ name, content: contents.get(name) as string }));
});

const _loading = computed(() => loading.value || calls.loading);

type StatusPeriod = {
  status: string;
  started_at: string | null;
  tracking_from: boolean;
};

type StatusChange = {
  previous: StatusPeriod;
  next: StatusPeriod;
};

const configStore = useConfigStore();
const now = useTimestamp({ interval: 1000 });
const statusPeriods = computed<StatusPeriod[]>(() => {
  if (props.tab !== "activity" || !configStore.config.disable_ticket_sla) {
    return [];
  }
  const periods = ticket.value.doc?.status_periods;
  return periods ? JSON.parse(periods) : [];
});
const currentPeriod = computed(() => statusPeriods.value.at(-1));

function periodDuration(period: StatusPeriod, end: number) {
  if (!period.started_at) return __("Unknown duration");
  const start = dayjsLocal(period.started_at).valueOf();
  const seconds = Math.max(0, Math.floor((end - start) / 1000));
  const duration =
    seconds < 60 ? __("{0} s", [seconds]) : formatSeconds(seconds)!;
  return period.tracking_from ? __("At least {0}", [duration]) : duration;
}

function statusChangeText({ previous, next }: StatusChange) {
  return __("{0} ({1}) → {2}", [
    __(previous.status),
    periodDuration(previous, dayjsLocal(next.started_at!).valueOf()),
    __(next.status),
  ]);
}

const feed = computed<Array<Activity | CustomActivity>>(() => {
  const callRows: CustomActivity[] = (calls.data ?? []).map((call: any) => ({
    type: "call",
    key: `call:${call.name}`,
    timestamp: call.creation,
    data: { ...call, call_type: call.type },
  }));
  const statusRows: CustomActivity[] = statusPeriods.value
    .slice(1)
    .map((next, index) => ({
      type: "status-period",
      key: `status-period:${index}`,
      timestamp: next.started_at!,
      data: { previous: statusPeriods.value[index], next },
    }));
  const visibleActivities = activities.value.filter((activity) => {
    if (activity.type === "log") {
      return !["edited", "created"].includes(activity.data?.subtype);
    }
    return !(
      configStore.config.disable_ticket_sla &&
      activity.type === "version" &&
      (activity.data.fieldname === "sla" ||
        (statusPeriods.value.length > 0 &&
          activity.data.fieldname === "status"))
    );
  });
  return [...visibleActivities, ...callRows, ...statusRows].sort((a, b) =>
    (a.timestamp ?? "").localeCompare(b.timestamp ?? "")
  );
});

const filtered = computed(() =>
  props.tab === "activity"
    ? feed.value
    : feed.value.filter((activity) => activity.type === props.tab)
);

const emptyIcon = computed(
  () =>
    ({
      email: EmailIcon,
      comment: CommentIcon,
      call: PhoneIcon,
    }[props.tab] ?? ActivityIcon)
);

function communicationVisibility(activity: EmailActivity) {
  return extras.data?.communication_visibility?.[activity.data.name];
}

function communicationIsInternal(activity: EmailActivity) {
  return communicationVisibility(activity)?.public === false;
}

const visibilityAction = ref<{
  doctype: "Comment" | "Communication";
  name: string;
  public: boolean;
}>();
const showVisibilityDialog = computed({
  get: () => Boolean(visibilityAction.value),
  set: (open) => {
    if (!open) visibilityAction.value = undefined;
  },
});
const changeVisibility = createResource({
  url: "helpdesk.api.comment.set_visibility",
  onError: () => {},
});

function openVisibilityDialog(
  doctype: "Comment" | "Communication",
  name: string,
  visibility: CommentVisibility
) {
  visibilityAction.value = { doctype, name, public: visibility.public };
}

async function submitVisibility() {
  const action = visibilityAction.value;
  if (!action || changeVisibility.loading) return;
  try {
    await changeVisibility.submit({ ...action, public: !action.public });
    showVisibilityDialog.value = false;
    refresh();
    toast.success(
      action.public ? __("Comment is internal") : __("Comment is public")
    );
  } catch (error) {
    toast.error(
      error?.messages?.[0] ?? __("Could not change comment visibility")
    );
  }
}

function emailOptions(activity: EmailActivity) {
  const visibility = communicationVisibility(activity);
  return [
    {
      label: __("Copy link"),
      icon: "lucide-link",
      onClick: () => copyActivityLink("communication", activity.data.name),
    },
    ...(visibility?.can_change
      ? [
          {
            label: visibility.public ? __("Make internal") : __("Make public"),
            icon: visibility.public ? "lucide-lock" : "lucide-lock-open",
            onClick: () =>
              openVisibilityDialog(
                "Communication",
                activity.data.name,
                visibility
              ),
          },
        ]
      : []),
    ...(!communicationIsInternal(activity) && showSplitOption(activity)
      ? [
          {
            label: __("Split Ticket"),
            icon: LucideSplit,
            onClick: () => (splitCommunication.value = activity.data.name),
          },
        ]
      : []),
  ];
}

function extrasFor(activity: CommentActivity): CommentExtras {
  // a pending comment has no name yet, so its attachments ride on the row
  if (activity.pending)
    return { reactions: [], attachments: activity.data.attachments ?? [] };
  return (
    extras.data?.comments[activity.data.name] ?? {
      reactions: [],
      attachments: [],
    }
  );
}

function refresh() {
  reload();
  extras.reload();
}

// Emails and Calls feeds hold no comments, so the jump lands on Comments
// resolves once the row is on screen, so the pinned bar advances after the jump
async function goToPinned(name: string) {
  const scroller = feedScroller();
  // Emails and Calls feeds hold no comments; the Comments tab takes the deep link
  if (!["activity", "comment"].includes(props.tab) || !scroller) {
    router.replace({
      query: { ...route.query, highlight: `comment-${name}` },
      hash: "#comment",
    });
    return;
  }
  await glideToRow(scroller, `comment:${name}`, PIN_JUMP_MS);
  timelineRef.value?.scrollToRow(`comment:${name}`);
}

function feedScroller() {
  const container = timelineContainer.value?.$el as HTMLElement | undefined;
  return container?.querySelector<HTMLElement>(".activity-timeline");
}

// after send/comment the newest row belongs on screen (old feed parity)
async function refreshAndScroll() {
  await Promise.allSettled([reload(), extras.reload()]);
  nextTick(() => timelineRef.value?.scrollToLatest());
}

// "added tags a, b & removed tag c" -> names into assignees, which splitBold
// renders dark like the actor
function withTagNamesBold(activity: LogActivity): LogActivity {
  if (activity.data?.subtype !== "info") return activity;
  const text = activity.data.text ?? "";
  const names = [...text.matchAll(/(?:added|removed) tags? ([^&]+)/g)]
    .flatMap((m) => m[1].split(","))
    .map((s) => s.trim())
    .filter(Boolean);
  if (!names.length) return activity;
  return {
    ...activity,
    data: {
      ...activity.data,
      assignees: [...(activity.data.assignees ?? []), ...names],
    },
  };
}

function withEmailFixups(activity: EmailActivity): EmailActivity {
  const data = { ...activity.data };
  // portal tickets have no real delivery pipeline; hide the badge
  if (ticket.value?.doc?.via_customer_portal) delete data.deliveryStatus;
  if (communicationIsInternal(activity) && data.attachments?.length) {
    data.attachments = Array.from(
      new Map(
        data.attachments.map((attachment) => [attachment.file_url, attachment])
      ).values()
    );
  }
  if (isPlainText(data.content)) {
    data.content = data.content.replace(/\n/g, "<br>");
  }
  return { ...activity, data };
}

function isPlainText(content: string): boolean {
  return !/<[a-z][\s\S]*>/i.test(content ?? "");
}

function isFirstEmail(activity: EmailActivity): boolean {
  const emails = feed.value.filter((a) => a.type === "email");
  return emails[0]?.key === activity.key;
}

function showSplitOption(activity: EmailActivity): boolean {
  return !isFirstEmail(activity) && ticket.value?.doc?.status !== "Closed";
}

// sender is an email address; userId may be the raw session user
function isSelf(email: string): boolean {
  return (
    authStore.userId === email || getUser(authStore.userId)?.email === email
  );
}

function reply(activity: EmailActivity) {
  const { sender, content } = activity.data;
  emit("email:reply", {
    content,
    to: isSelf(sender) ? activity.data.to : sender,
  });
}

function replyAll(activity: EmailActivity) {
  const { sender, to, cc, bcc, content } = activity.data;
  const exclude = [authStore.userId, getUser(authStore.userId)?.email, sender];
  const filteredTo = splitRecipients(to, exclude);
  const filteredCc = splitRecipients(cc, exclude);
  const filteredBcc = splitRecipients(bcc, exclude);
  const isSender = isSelf(sender);
  emit("email:reply", {
    content,
    to: isSender ? filteredTo.join(", ") : sender,
    cc: isSender ? filteredCc : [...filteredTo, ...filteredCc],
    bcc: filteredBcc,
  });
}

// comma split that respects quoted display names: '"Kapoor, Riya" <r@x>'
function splitRecipients(
  field: string | undefined,
  exclude: string[]
): string[] {
  const parts: string[] = [];
  let current = "";
  let inQuotes = false;
  for (const char of field ?? "") {
    if (char === '"') {
      inQuotes = !inQuotes;
      current += char;
    } else if (char === "," && !inQuotes) {
      parts.push(current.trim());
      current = "";
    } else {
      current += char;
    }
  }
  if (current) parts.push(current.trim());
  return parts.filter(Boolean).filter((item) => !exclude.includes(item));
}

// deep links arrive as ?highlight=comment-<name> / communication-<name>;
// framework row ids are comment:<name> / email:<name>
let highlightTimer: ReturnType<typeof setTimeout> | undefined;

// The row can reach the DOM a few renders after the feed resolves, so a single
// attempt lands only if it happens to be the last one. Keep trying instead; the
// link stays in the URL until it does, which is also what stops the retries.
// ponytail: 2s of polling, enough for any feed we render; a MutationObserver on
// the timeline would be the exact version if that ever stops being true.
function scrollToHighlight(attemptsLeft = 20) {
  clearTimeout(highlightTimer);
  const raw = route.query.highlight;
  if (typeof raw !== "string") return;
  const rowId = raw
    .replace(/^comment-/, "comment:")
    .replace(/^communication-/, "email:");
  if (timelineRef.value?.scrollToRow(rowId)) {
    const query = { ...route.query };
    delete query.highlight;
    router.replace({ query, hash: route.hash });
    return;
  }
  if (attemptsLeft)
    highlightTimer = setTimeout(() => scrollToHighlight(attemptsLeft - 1), 100);
}

// opening at the newest row is the timeline's own job (useTimelineScroll).
// immediate + post: a deep link that is already settled on arrival still fires,
// and a fire that follows a render sees the rows it produced.
watch(
  () => [route.query.highlight, _loading.value, filtered.value.length],
  () => {
    if (_loading.value || !route.query.highlight) return;
    scrollToHighlight();
  },
  { flush: "post", immediate: true }
);

onBeforeUnmount(() => clearTimeout(highlightTimer));

// the socket payload can't carry attachments (they live on File, joined
// server-side), so a live comment renders bare; fetch its files and patch
// extras, where our footer renders from. One keyed lookup, deduped across
// tab instances.
async function enrichLiveComment(payload: unknown) {
  const { doc, key, action } = (payload ?? {}) as {
    doc?: Record<string, unknown>;
    key?: string;
    action?: string;
  };
  if (key !== "comments" || action !== "add") return;
  if (
    doc?.reference_doctype !== "HD Ticket" ||
    doc?.reference_name !== props.ticketId
  )
    return;
  const name = doc.name as string;
  if (enrichedRows.has(name)) return;
  enrichedRows.add(name);
  const files = await call("frappe.client.get_list", {
    doctype: "File",
    filters: { attached_to_doctype: "Comment", attached_to_name: name },
    fields: ["file_name", "file_url", "is_private"],
  });
  // an inline image is attached so readers can load it, but it is not a chip
  const content = String(doc.content ?? "");
  const attachments = files?.filter(
    (f: { file_url: string }) => !content.includes(f.file_url)
  );
  if (!attachments?.length || !extras.data) return;
  extras.data.comments[name] = {
    ...(extras.data.comments[name] ?? { reactions: [] }),
    attachments,
  };
}

// another agent pinned, unpinned, edited or deleted a pinned comment
function reloadPinsOnChange(payload: unknown) {
  const { doc, key, action } = (payload ?? {}) as {
    doc?: Record<string, unknown>;
    key?: string;
    action?: string;
  };
  if (key !== "comments" || action === "add") return;
  if (doc?.reference_name !== props.ticketId) return;
  if (doc.is_pinned || pinnedNames.value.has(doc.name as string))
    extras.reload();
}

function refreshOnVisibilityChange({ ticket_id }: { ticket_id: string }) {
  if (ticket_id === props.ticketId) refresh();
}

let unregisterFeed: () => void;

onMounted(() => {
  unregisterFeed = registerTicketFeed(props.ticketId, refreshAndScroll);
  $socket.on(
    "helpdesk:comment-reaction-update",
    (data: { ticket_id: string }) => {
      if (data.ticket_id === props.ticketId) extras.reload();
    }
  );
  $socket.on("helpdesk:comment-visibility-update", refreshOnVisibilityChange);
  $socket.on("docinfo_update", enrichLiveComment);
  $socket.on("docinfo_update", reloadPinsOnChange);
});

onBeforeUnmount(() => {
  unregisterFeed?.();
  $socket.off("helpdesk:comment-reaction-update");
  $socket.off("helpdesk:comment-visibility-update", refreshOnVisibilityChange);
  $socket.off("docinfo_update", enrichLiveComment);
  $socket.off("docinfo_update", reloadPinsOnChange);
});

defineExpose({ reload: refreshAndScroll });
</script>
