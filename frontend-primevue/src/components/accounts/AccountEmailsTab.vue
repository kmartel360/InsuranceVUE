<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import Button from "primevue/button";
import IconField from "primevue/iconfield";
import InputIcon from "primevue/inputicon";
import InputText from "primevue/inputtext";
import Skeleton from "primevue/skeleton";

import { emailTemplatesApi, type EmailLogItem } from "@/services/emailTemplatesApi";
import { fmtDateTime } from "@/utils/datetime";

export interface ReuseEmailDraft {
  to: string;
  subject: string;
  body: string;
  policyId?: number | null;
}

const props = defineProps<{
  customerCode: string;
  canWrite?: boolean;
}>();

const emit = defineEmits<{
  compose: [];
  reuse: [draft: ReuseEmailDraft];
}>();

const loading = ref(false);
const error = ref("");
const items = ref<EmailLogItem[]>([]);
const search = ref("");
const expandedId = ref<number | null>(null);

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const res = await emailTemplatesApi.getHistory({
      customer_code: props.customerCode,
      limit: 100,
    });
    items.value = res.data.data ?? [];
  } catch {
    error.value = "Could not load email history for this account.";
    items.value = [];
  } finally {
    loading.value = false;
  }
}

watch(
  () => props.customerCode,
  () => {
    expandedId.value = null;
    void load();
  },
);

onMounted(() => {
  void load();
});

defineExpose({
  load,
  count: computed(() => items.value.length),
});

const filteredItems = computed(() => {
  const q = search.value.trim().toLowerCase();
  if (!q) return items.value;
  return items.value.filter(
    (row) =>
      (row.subject || "").toLowerCase().includes(q) ||
      (row.to_email || "").toLowerCase().includes(q) ||
      (row.body_text || "").toLowerCase().includes(q),
  );
});

function deliveryMeta(method: string): { label: string; dotClass: string } {
  switch (method) {
    case "smtp":
      return { label: "Sent In-App", dotClass: "bg-emerald-600" };
    case "outlook_eml":
      return { label: "Outlook Draft (.eml)", dotClass: "bg-primary-600" };
    case "outlook_web":
      return { label: "Outlook Web", dotClass: "bg-primary-600" };
    case "outlook_desktop":
      return { label: "Outlook Desktop", dotClass: "bg-primary-600" };
    case "mailto":
      return { label: "Mail App", dotClass: "bg-surface-500" };
    case "copied":
      return { label: "Copied", dotClass: "bg-surface-400" };
    default:
      return { label: method, dotClass: "bg-surface-400" };
  }
}

function attachmentNames(row: EmailLogItem): string[] {
  const raw = row.attachments ?? [];
  return raw
    .map((item) => (typeof item?.filename === "string" ? item.filename : ""))
    .filter(Boolean);
}

function toggleExpand(id: number) {
  expandedId.value = expandedId.value === id ? null : id;
}

function reuseEmail(row: EmailLogItem) {
  emit("reuse", {
    to: row.to_email === "(draft)" || row.to_email === "(external)" ? "" : row.to_email,
    subject: row.subject,
    body: row.body_text || "",
    policyId: row.policy_id ?? null,
  });
}
</script>

<template>
  <div class="space-y-3">
    <!-- Toolbar -->
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2 flex-1 min-w-[200px]">
        <IconField class="w-full max-w-xs">
          <InputIcon class="pi pi-search text-xs" />
          <InputText
            v-model="search"
            size="small"
            class="w-full"
            placeholder="Search sent emails…"
          />
        </IconField>
        <span class="text-xs text-surface-500 tabular-nums shrink-0">
          {{ filteredItems.length }} {{ filteredItems.length === 1 ? "email" : "emails" }}
        </span>
      </div>

      <div class="flex items-center gap-1.5">
        <Button
          icon="pi pi-refresh"
          severity="secondary"
          text
          size="small"
          aria-label="Refresh email history"
          :loading="loading"
          @click="load"
        />
        <Button
          v-if="canWrite !== false"
          label="New Email"
          icon="pi pi-envelope"
          size="small"
          @click="emit('compose')"
        />
      </div>
    </div>

    <!-- Loading -->
    <div v-if="loading && items.length === 0" class="space-y-2">
      <Skeleton v-for="n in 3" :key="n" height="60px" border-radius="2px" />
    </div>

    <!-- Error -->
    <div
      v-else-if="error"
      class="rounded-[2px] border border-red-200 bg-red-50 px-3 py-2.5 text-xs text-red-800 flex items-center justify-between gap-2"
    >
      <span>{{ error }}</span>
      <Button label="Retry" severity="secondary" text size="small" @click="load" />
    </div>

    <!-- Empty state -->
    <div
      v-else-if="filteredItems.length === 0"
      class="rounded-[2px] border border-surface-200 bg-surface-50 py-10 px-4 text-center"
    >
      <i class="pi pi-envelope text-2xl text-surface-300 mb-2 block" />
      <p class="m-0 text-sm font-semibold text-surface-800">
        {{ items.length === 0 ? "No emails logged yet" : "No emails match your search" }}
      </p>
      <p class="m-0 mt-1 text-xs text-surface-500">
        {{
          items.length === 0
            ? "Emails sent in-app or exported as Outlook drafts with activity logging enabled appear here."
            : "Try a different subject or recipient filter."
        }}
      </p>
      <Button
        v-if="items.length === 0 && canWrite !== false"
        label="Compose Email"
        icon="pi pi-envelope"
        size="small"
        class="mt-3"
        @click="emit('compose')"
      />
    </div>

    <!-- History list -->
    <div
      v-else
      class="rounded-[2px] border border-surface-200 bg-surface-0 divide-y divide-surface-100 overflow-hidden"
    >
      <div v-for="row in filteredItems" :key="row.id" class="transition-colors">
        <button
          type="button"
          class="w-full text-left px-3.5 py-2.5 border-0 bg-transparent hover:bg-surface-50 cursor-pointer flex flex-col gap-1.5"
          @click="toggleExpand(row.id)"
        >
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="flex items-center gap-2 min-w-0 flex-1">
              <i
                :class="
                  expandedId === row.id ? 'pi pi-chevron-down' : 'pi pi-chevron-right'
                "
                class="text-[10px] text-surface-400 shrink-0"
              />
              <span class="text-sm font-semibold text-surface-900 truncate">
                {{ row.subject || "(No subject)" }}
              </span>
            </div>
            <div class="flex items-center gap-2 shrink-0">
              <span
                class="inline-flex items-center gap-1.5 rounded-[2px] border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-[11px] font-medium text-surface-700"
              >
                <span
                  class="h-1.5 w-1.5 rounded-none shrink-0"
                  :class="deliveryMeta(row.delivery_method).dotClass"
                />
                {{ deliveryMeta(row.delivery_method).label }}
              </span>
              <span class="text-[11px] text-surface-500 tabular-nums">
                {{ row.created_at ? fmtDateTime(row.created_at) : "—" }}
              </span>
            </div>
          </div>

          <div class="flex flex-wrap items-center justify-between gap-2 pl-4 text-xs text-surface-500">
            <div class="truncate">
              <span>To: {{ row.to_email }}</span>
              <span v-if="row.cc_emails?.length" class="ml-2 text-surface-400">
                CC: {{ row.cc_emails.join(", ") }}
              </span>
            </div>
            <div v-if="attachmentNames(row).length" class="flex flex-wrap items-center gap-1">
              <span
                v-for="fname in attachmentNames(row)"
                :key="fname"
                class="inline-flex items-center gap-1 rounded-[2px] border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-[11px] text-surface-600"
              >
                <i class="pi pi-paperclip text-[10px] text-surface-400" />
                <span class="max-w-[160px] truncate">{{ fname }}</span>
              </span>
            </div>
          </div>
        </button>

        <!-- Expanded body + Reuse action -->
        <div
          v-if="expandedId === row.id"
          class="border-t border-surface-100 bg-surface-50 px-4 py-3 space-y-2.5"
        >
          <pre
            class="m-0 whitespace-pre-wrap font-sans text-xs leading-relaxed text-surface-800 rounded-[2px] border border-surface-200 bg-surface-0 p-3"
          >{{ row.body_text || "(Empty message body)" }}</pre>
          <div class="flex items-center justify-end gap-2">
            <Button
              v-if="canWrite !== false"
              label="Reuse in Composer"
              icon="pi pi-replay"
              severity="secondary"
              outlined
              size="small"
              @click.stop="reuseEmail(row)"
            />
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
