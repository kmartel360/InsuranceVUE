<template>
  <Dialog
    v-model:visible="isVisible"
    :header="dialogTitle"
    :style="{ width: '680px', maxWidth: '95vw' }"
    modal
    :closable="!loading"
    @hide="resetForm"
  >
    <div class="space-y-4 pt-1">
      <!-- Row 1: Client + Policy -->
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Client
            <span class="text-surface-400 font-normal normal-case">(optional)</span></label
          >
          <AutoComplete
            v-model="clientSearch"
            :suggestions="clientSuggestions"
            option-label="label"
            placeholder="Search client or leave blank for general task…"
            :disabled="isSystemActivity || !!prefilledClientCode"
            :loading="loadingClients"
            force-selection
            class="w-full"
            @complete="searchClients"
            @option-select="onClientSelect"
            @clear="onClientClear"
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Related Policy</label
          >
          <Select
            v-model="form.related_policy_id"
            :options="policyOptions"
            option-label="label"
            option-value="value"
            placeholder="Select policy (optional)"
            :disabled="isSystemActivity || !!prefilledPolicyId || !form.client_customer_code"
            :loading="loadingPolicies"
            show-clear
            class="w-full"
          />
        </div>
      </div>

      <!-- Row 2: Type + Priority -->
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Activity Type <span class="text-red-500">*</span></label
          >
          <Select
            v-model="form.activity_type"
            :options="typeOptions"
            option-label="label"
            option-value="value"
            :disabled="isSystemActivity"
            class="w-full"
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Priority <span class="text-red-500">*</span></label
          >
          <Select
            v-model="form.priority"
            :options="priorityOptions"
            option-label="label"
            option-value="value"
            class="w-full"
          >
            <template #value="{ value }">
              <Tag
                v-if="value"
                :value="value.charAt(0).toUpperCase() + value.slice(1)"
                :severity="prioritySeverity(value)"
              />
              <span v-else class="text-surface-400">Select priority</span>
            </template>
            <template #option="{ option }">
              <Tag :value="option.label" :severity="prioritySeverity(option.value)" />
            </template>
          </Select>
        </div>
      </div>

      <!-- Row 3: Status + Follow-up date -->
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Status <span class="text-red-500">*</span></label
          >
          <Select
            v-model="form.status"
            :options="statusOptions"
            option-label="label"
            option-value="value"
            class="w-full"
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Follow-up Date</label
          >
          <DatePicker
            v-model="followUpDateObj"
            date-format="yy-mm-dd"
            placeholder="Optional"
            show-clear
            class="w-full"
          />
        </div>
      </div>

      <!-- Row 4: Title -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
          >Title <span class="text-red-500">*</span></label
        >
        <InputText
          v-model="form.title"
          :disabled="isSystemActivity"
          maxlength="200"
          class="w-full"
          :class="{ 'p-invalid': titleError }"
          @blur="validateTitle"
        />
        <small v-if="titleError" class="text-red-500 text-xs mt-0.5 block">{{ titleError }}</small>
      </div>

      <!-- Row 5: Description -->
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
          >Description / Notes</label
        >
        <Textarea
          v-model="form.description"
          rows="4"
          maxlength="1000"
          class="w-full"
          :auto-resize="false"
        />
      </div>

      <!-- Google Calendar Sync toggle -->
      <div
        v-if="hasGoogleCalendar"
        class="flex items-center justify-between rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-2.5"
      >
        <div>
          <label for="activity-sync-gcal" class="text-sm font-semibold text-surface-900 block">
            Sync to Google Calendar
          </label>
          <p class="text-xs text-surface-500 m-0">
            {{
              form.follow_up_date
                ? "Adds or updates an all-day reminder on your connected Google Calendar."
                : "Set a follow-up date above to sync this task to Google Calendar."
            }}
          </p>
        </div>
        <ToggleSwitch
          v-model="syncToGoogle"
          input-id="activity-sync-gcal"
          :disabled="!form.follow_up_date && !props.activity?.google_event_id"
        />
      </div>

      <!-- System activity notice -->
      <div
        v-if="isSystemActivity"
        class="flex items-start gap-2 p-3 bg-surface-50 rounded-[2px] border border-surface-200"
      >
        <i class="pi pi-info-circle text-surface-400 mt-0.5 shrink-0" />
        <p class="text-sm text-surface-700 m-0">
          This is a system-generated activity. Only status, priority, follow-up date, and
          description can be edited.
        </p>
      </div>
    </div>

    <template #footer>
      <div class="flex justify-end gap-2">
        <Button label="Cancel" severity="secondary" :disabled="loading" @click="close" />
        <Button
          :label="isEditMode ? 'Update' : 'Create'"
          icon="pi pi-check"
          :loading="loading"
          :disabled="!canSave"
          @click="handleSave"
        />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { useToast } from "primevue/usetoast";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import AutoComplete from "primevue/autocomplete";
import DatePicker from "primevue/datepicker";
import Tag from "primevue/tag";
import ToggleSwitch from "primevue/toggleswitch";
import {
  activitiesApi,
  type ClientActivity,
  type ActivityType,
  type ActivityStatus,
  type ActivityPriority,
} from "@/services/activitiesApi";
import { accountsApi } from "@/services/accountsApi";
import { policyRewriteApi } from "@/services/policyRewriteApi";
import { api } from "@/services/api";

// ─── Props / emits ───────────────────────────────────────────────────────────

interface Props {
  visible: boolean;
  activity?: ClientActivity | null;
  prefilledClientCode?: string | null;
  prefilledPolicyId?: number | null;
  prefilledFollowUpDate?: string | null;
  gcalConnected?: boolean | null;
}

const props = withDefaults(defineProps<Props>(), {
  activity: null,
  prefilledClientCode: null,
  prefilledPolicyId: null,
  prefilledFollowUpDate: null,
  gcalConnected: null,
});

const emit = defineEmits<{
  "update:visible": [value: boolean];
  saved: [activity: ClientActivity];
}>();

const toast = useToast();

// ─── Computed visibility passthrough ────────────────────────────────────────

const isVisible = computed({
  get: () => props.visible,
  set: (v) => emit("update:visible", v),
});

// ─── Form shape ──────────────────────────────────────────────────────────────

interface FormData {
  activity_type: ActivityType;
  title: string;
  description: string;
  priority: ActivityPriority;
  status: ActivityStatus;
  client_customer_code: string;
  related_policy_id: number | null;
  related_document_id: number | null;
  follow_up_date: string | null;
}

const defaultForm = (): FormData => ({
  activity_type: "manual",
  title: "",
  description: "",
  priority: "medium",
  status: "open",
  client_customer_code: "",
  related_policy_id: null,
  related_document_id: null,
  follow_up_date: null,
});

const form = ref<FormData>(defaultForm());
const loading = ref(false);
const titleError = ref<string | null>(null);
const syncToGoogle = ref(false);

const hasGoogleCalendar = computed(() => {
  if (props.gcalConnected != null) return props.gcalConnected;
  try {
    const raw = localStorage.getItem("gcal_state");
    return raw ? !!JSON.parse(raw).connected : false;
  } catch {
    return false;
  }
});

// Client autocomplete
const clientSearch = ref<string | { label: string; value: string } | null>(null);
const clientSuggestions = ref<{ label: string; value: string }[]>([]);
const loadingClients = ref(false);

// Policy options
const policyOptions = ref<{ label: string; value: number | null }[]>([]);
const loadingPolicies = ref(false);

// Follow-up date as a local Date object for DatePicker (avoids UTC day-shift)
const followUpDateObj = computed({
  get: () => {
    if (!form.value.follow_up_date) return null;
    const [y, m, d] = form.value.follow_up_date.split("-").map(Number);
    if (!y || !m || !d) return null;
    return new Date(y, m - 1, d);
  },
  set: (d: Date | null) => {
    if (!d) {
      form.value.follow_up_date = null;
      return;
    }
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    form.value.follow_up_date = `${y}-${m}-${day}`;
  },
});

// ─── Derived state ───────────────────────────────────────────────────────────

const isEditMode = computed(() => !!props.activity?.id);
const isSystemActivity = computed(() => props.activity?.source === "system");
const dialogTitle = computed(() => {
  if (isEditMode.value) return isSystemActivity.value ? "View Activity" : "Edit Activity";
  return "New Activity / Task";
});

const canSave = computed(() => !!form.value.title.trim() && !loading.value);

// ─── Options ─────────────────────────────────────────────────────────────────

const typeOptions = [
  { label: "Manual Activity", value: "manual" },
  { label: "Follow Up", value: "follow_up" },
  { label: "Phone Call", value: "call" },
  { label: "Meeting", value: "meeting" },
  { label: "Note", value: "note" },
  { label: "Email Sent", value: "email_sent" },
];

const priorityOptions = [
  { label: "Low", value: "low" },
  { label: "Medium", value: "medium" },
  { label: "High", value: "high" },
  { label: "Urgent", value: "urgent" },
];

const statusOptions = [
  { label: "Open", value: "open" },
  { label: "Closed", value: "closed" },
];

function prioritySeverity(p: string): string {
  switch (p) {
    case "urgent":
      return "danger";
    case "high":
      return "warn";
    case "medium":
      return "info";
    case "low":
      return "success";
    default:
      return "secondary";
  }
}

// ─── Watchers ────────────────────────────────────────────────────────────────

watch(
  () => props.visible,
  async (opened) => {
    if (!opened) return;
    resetForm();

    if (props.activity) {
      const a = props.activity;
      form.value = {
        activity_type: (a.activity_type as ActivityType) ?? "manual",
        title: a.title ?? "",
        description: a.description ?? "",
        priority: (a.priority ?? "medium") as ActivityPriority,
        status: (a.status ?? "open") as ActivityStatus,
        client_customer_code: a.client_customer_code ?? "",
        related_policy_id: a.related_policy_id ?? null,
        related_document_id: a.related_document_id ?? null,
        follow_up_date: a.follow_up_date ?? null,
      };
      syncToGoogle.value = !!a.google_event_id;
      if (a.client_customer_code) {
        await populateClient(a.client_customer_code, a.client_name);
      }
    } else {
      syncToGoogle.value = false;
      if (props.prefilledClientCode) {
        form.value.client_customer_code = props.prefilledClientCode;
        await populateClient(props.prefilledClientCode);
      }
      if (props.prefilledPolicyId) {
        form.value.related_policy_id = props.prefilledPolicyId;
      }
      if (props.prefilledFollowUpDate) {
        form.value.follow_up_date = props.prefilledFollowUpDate;
        if (hasGoogleCalendar.value) syncToGoogle.value = true;
      }
    }
  },
);

watch(
  () => form.value.client_customer_code,
  async (code) => {
    if (code) await loadPolicies(code);
    else {
      policyOptions.value = [];
      form.value.related_policy_id = null;
    }
  },
);

// ─── Client search ───────────────────────────────────────────────────────────

async function searchClients(event: { query: string }) {
  if (event.query.length < 2) {
    clientSuggestions.value = [];
    return;
  }
  loadingClients.value = true;
  try {
    const { data } = await api.get<{ clients: { customer_code: string; name: string }[] }>(
      "/search",
      { params: { q: event.query } },
    );
    clientSuggestions.value = (data.clients ?? []).map((c) => ({
      label: `${c.customer_code} — ${c.name}`,
      value: c.customer_code,
    }));
  } catch {
    clientSuggestions.value = [];
  } finally {
    loadingClients.value = false;
  }
}

function onClientSelect(event: { value: { label: string; value: string } }) {
  form.value.client_customer_code = event.value.value;
  form.value.related_policy_id = null;
  loadPolicies(event.value.value);
}

function onClientClear() {
  form.value.client_customer_code = "";
  form.value.related_policy_id = null;
  policyOptions.value = [];
}

watch(clientSearch, (val) => {
  if (!val || (typeof val === "string" && !val.trim())) {
    if (form.value.client_customer_code && !props.prefilledClientCode) {
      form.value.client_customer_code = "";
      form.value.related_policy_id = null;
    }
  }
});

async function populateClient(code: string, name?: string | null) {
  if (name) {
    clientSearch.value = { label: `${code} — ${name}`, value: code };
    clientSuggestions.value = [{ label: `${code} — ${name}`, value: code }];
  } else {
    try {
      const client = await accountsApi.get(code);
      const label = `${code} — ${client.name ?? ""}`;
      clientSearch.value = { label, value: code };
      clientSuggestions.value = [{ label, value: code }];
    } catch {
      clientSearch.value = { label: code, value: code };
    }
  }
  await loadPolicies(code);
}

// ─── Policy loader ───────────────────────────────────────────────────────────

async function loadPolicies(customerCode: string) {
  if (!customerCode) return;
  loadingPolicies.value = true;
  try {
    const quotes = await policyRewriteApi.listQuotes(customerCode);
    const issued = quotes.filter((p) => p.status === "issued");
    policyOptions.value = [
      { label: "None", value: null },
      ...issued.map((p) => ({
        label: `${p.policy_number ?? `Policy #${p.id}`}${p.line_of_business_name ? ` (${p.line_of_business_name})` : ""}`,
        value: p.id,
      })),
    ];
  } catch {
    policyOptions.value = [];
  } finally {
    loadingPolicies.value = false;
  }
}

// ─── Validation ──────────────────────────────────────────────────────────────

function validateTitle() {
  if (!form.value.title.trim()) titleError.value = "Title is required";
  else if (form.value.title.length < 3) titleError.value = "Minimum 3 characters";
  else titleError.value = null;
}

// ─── Save ────────────────────────────────────────────────────────────────────

async function handleSave() {
  validateTitle();
  if (titleError.value) return;

  loading.value = true;
  try {
    const clientCode = form.value.client_customer_code || null;
    const syncFlag = hasGoogleCalendar.value ? syncToGoogle.value : undefined;
    let saved: ClientActivity;
    if (isEditMode.value) {
      saved = await activitiesApi.update(props.activity!.id, {
        ...(props.activity?.source === "manual" ? { activity_type: form.value.activity_type } : {}),
        title: form.value.title,
        client_customer_code: clientCode,
        description: form.value.description || null,
        status: form.value.status,
        priority: form.value.priority,
        follow_up_date: form.value.follow_up_date,
        related_policy_id: clientCode ? form.value.related_policy_id : null,
        ...(syncFlag !== undefined ? { sync_to_google: syncFlag } : {}),
      });
    } else {
      saved = await activitiesApi.create({
        activity_type: form.value.activity_type,
        title: form.value.title,
        client_customer_code: clientCode,
        description: form.value.description || null,
        status: form.value.status,
        priority: form.value.priority,
        follow_up_date: form.value.follow_up_date,
        related_policy_id: clientCode ? form.value.related_policy_id : null,
        ...(syncFlag !== undefined ? { sync_to_google: syncFlag } : {}),
      });
    }
    toast.add({
      severity: "success",
      summary: "Saved",
      detail: `Activity ${isEditMode.value ? "updated" : "created"}`,
      life: 3000,
    });
    emit("saved", saved);
    close();
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to save activity",
      life: 3000,
    });
  } finally {
    loading.value = false;
  }
}

function close() {
  emit("update:visible", false);
}

function resetForm() {
  form.value = defaultForm();
  titleError.value = null;
  syncToGoogle.value = false;
  clientSearch.value = null;
  clientSuggestions.value = [];
  policyOptions.value = [];
}
</script>
