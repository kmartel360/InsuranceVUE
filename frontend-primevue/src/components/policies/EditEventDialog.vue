<template>
  <Dialog
    v-model:visible="visible"
    :header="`Edit ${event?.transaction_type ?? ''} Event`"
    :style="{ width: '560px' }"
    modal
    :closable="!loading"
    @hide="onHide"
  >
    <div class="flex flex-col gap-4 pt-1">
      <Message severity="info" :closable="false" class="text-sm">
        Updating the policy number also updates the parent policy, not other transaction snapshots.
        Transaction type and commission rate cannot be changed.
      </Message>
      <Message v-if="!isNonfinancial" severity="info" :closable="false" class="text-sm">
        Leave unknown premium blank; enter $0 only for a confirmed zero amount. On an issued policy,
        premium and statement month together confirm the transaction and calculate commissions.
        Confirmed inputs cannot be cleared.
      </Message>

      <!-- Named Insureds (NBS / RWL only) -->
      <div v-if="isRootEvent && sortedMembers.length > 0" class="flex flex-col gap-2">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
          >Named Insureds</label
        >
        <div class="flex flex-wrap gap-2">
          <button
            v-for="m in sortedMembers"
            :key="m.id"
            type="button"
            class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-sm border transition-colors cursor-pointer"
            :class="
              selectedMemberIds.includes(m.id)
                ? 'bg-primary/10 border-primary text-primary font-semibold'
                : 'bg-surface-50 border-surface-200 text-surface-600 hover:border-surface-400'
            "
            @click="toggleMember(m.id)"
          >
            <i class="pi pi-building text-xs" v-if="m.member_type === 'entity'" />
            <i class="pi pi-user text-xs" v-else />
            <span v-if="m.member_type === 'entity'">{{ m.company_name ?? "—" }}</span>
            <span v-else>{{ m.first_name }} {{ m.last_name ?? "" }}</span>
            <Tag
              v-if="m.is_primary && m.member_type !== 'entity'"
              value="Primary"
              severity="info"
              class="text-xs! ml-0.5"
            />
            <i
              v-if="m.google_contact_id"
              class="pi pi-google text-xs opacity-60"
              v-tooltip.top="'Linked to Google Contact'"
            />
          </button>
        </div>
        <p class="text-xs text-surface-400 m-0">Named insureds assigned to this policy.</p>
      </div>

      <!-- Policy Number -->
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
          >Policy Number *</label
        >
        <InputText v-model="form.policy_number" class="w-full" :disabled="loading" />
      </div>

      <!-- Start / Expiry -->
      <div class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Start Date *</label
          >
          <InputText v-model="form.start_date" type="date" class="w-full" :disabled="loading" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Expiry Date</label
          >
          <InputText v-model="form.expiry_date" type="date" class="w-full" :disabled="loading" />
        </div>
      </div>

      <!-- Premium / Statement Month -->
      <div class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Premium</label
          >
          <InputNumber
            v-model="form.premium"
            class="w-full"
            :disabled="loading"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :min-fraction-digits="2"
            :max-fraction-digits="2"
            :allow-empty="true"
          />
          <small v-if="event?.transaction_type === 'XLC'" class="text-surface-400 mt-0.5"
            >Use negative value for cancellation refunds</small
          >
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Statement Month</label
          >
          <DatePicker
            v-model="statementMonthDate"
            view="month"
            date-format="yy-mm"
            placeholder="Select month"
            show-icon
            icon-display="input"
            class="w-full"
            :disabled="loading"
          />
        </div>
      </div>

      <!-- Transaction Date -->
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
          >Transaction Date</label
        >
        <InputText v-model="form.transaction_date" type="date" class="w-full" :disabled="loading" />
      </div>

      <!-- Notes -->
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
          >Notes</label
        >
        <Textarea v-model="form.notes" class="w-full" :rows="2" :disabled="loading" />
      </div>
    </div>

    <template #footer>
      <Button
        label="Cancel"
        severity="secondary"
        size="small"
        :disabled="loading"
        @click="visible = false"
      />
      <Button
        label="Save Changes"
        icon="pi pi-check"
        severity="primary"
        size="small"
        :loading="loading"
        @click="submit"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import Dialog from "primevue/dialog";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import DatePicker from "primevue/datepicker";
import Textarea from "primevue/textarea";
import Message from "primevue/message";
import Tag from "primevue/tag";
import { policiesApi, type PolicyEventUpdatePayload } from "@/services/policiesApi";
import type { PolicyEvent, AccountMember } from "@/services/clientsApi";
import { statementMonthToDate, dateToStatementMonth } from "@/utils/statementMonth";

interface Props {
  modelValue: boolean;
  event: PolicyEvent | null;
  members?: AccountMember[];
}

interface Emits {
  (e: "update:modelValue", value: boolean): void;
  (e: "success"): void;
  (e: "error", message: string): void;
}

interface EventForm {
  policy_number: string;
  start_date: string;
  expiry_date: string;
  premium: number | null;
  statement_month: string;
  transaction_date: string;
  notes: string;
}

const props = withDefaults(defineProps<Props>(), {
  event: null,
  members: () => [],
});

const emit = defineEmits<Emits>();

const loading = ref(false);
const selectedMemberIds = ref<number[]>([]);

// Only NBS and RWL events are root events — they define the policy's insured list
const isRootEvent = computed(
  () => props.event?.transaction_type === "NBS" || props.event?.transaction_type === "RWL",
);
const isNonfinancial = computed(
  () => props.event?.transaction_type === "NRW" || props.event?.transaction_type === "LAP",
);

// Entity first, then insured only — contacts are never named insureds
const sortedMembers = computed(() => [
  ...(props.members ?? []).filter((m) => m.member_type === "entity"),
  ...(props.members ?? []).filter((m) => m.member_type === "insured"),
]);

function toggleMember(id: number) {
  const idx = selectedMemberIds.value.indexOf(id);
  if (idx === -1) selectedMemberIds.value.push(id);
  else selectedMemberIds.value.splice(idx, 1);
}

const form = ref<EventForm>({
  policy_number: "",
  start_date: "",
  expiry_date: "",
  premium: null,
  statement_month: "",
  transaction_date: "",
  notes: "",
});

const statementMonthDate = computed<Date | null>({
  get: () => statementMonthToDate(form.value.statement_month),
  set: (val) => {
    form.value.statement_month = dateToStatementMonth(val);
  },
});

const visible = ref(props.modelValue);

watch(
  () => props.modelValue,
  (v) => {
    visible.value = v;
  },
);

watch(visible, (v) => {
  emit("update:modelValue", v);
});

// Pre-fill form when dialog opens or event changes
watch(
  () => [props.modelValue, props.event] as const,
  async ([open, ev]) => {
    if (open && ev) {
      form.value = {
        policy_number: ev.policy_number ?? "",
        start_date: ev.start_date ? ev.start_date.split("T")[0] : "",
        expiry_date: ev.expiry_date ? ev.expiry_date.split("T")[0] : "",
        premium: ev.premium != null ? Number(ev.premium) : null,
        statement_month: ev.statement_month ? ev.statement_month.substring(0, 7) : "",
        transaction_date: ev.transaction_date ? ev.transaction_date.split("T")[0] : "",
        notes: ev.notes ?? "",
      };
      // Load existing insured assignments for root events
      if (ev.transaction_type === "NBS" || ev.transaction_type === "RWL") {
        try {
          const rows = await policiesApi.getInsureds(ev.policy_id);
          selectedMemberIds.value = rows.map((r) => r.member_id);
        } catch {
          selectedMemberIds.value = [];
        }
      } else {
        selectedMemberIds.value = [];
      }
    }
  },
  { immediate: true },
);

function onHide() {
  emit("update:modelValue", false);
}

async function submit() {
  if (!props.event) return;

  if (!form.value.policy_number.trim()) {
    emit("error", "Policy number is required");
    return;
  }
  if (!form.value.start_date) {
    emit("error", "Start date is required");
    return;
  }

  if (
    !isNonfinancial.value &&
    (props.event.status === "confirmed" || props.event.status === "paid") &&
    (form.value.premium == null || !form.value.statement_month)
  ) {
    emit("error", "Confirmed premium and statement month cannot be cleared.");
    return;
  }

  const policyVersion = props.event.policy_version;
  if (policyVersion == null) {
    emit("error", "The policy version is unavailable. Reload the policy and review your changes.");
    return;
  }
  const payload: PolicyEventUpdatePayload = { version: policyVersion };
  if (isRootEvent.value) payload.member_ids = selectedMemberIds.value;
  if (form.value.policy_number) payload.policy_number = form.value.policy_number;
  if (form.value.start_date) payload.start_date = form.value.start_date;
  if (form.value.expiry_date) payload.expiry_date = form.value.expiry_date;
  payload.premium = form.value.premium;
  payload.statement_month = form.value.statement_month
    ? form.value.statement_month.slice(0, 7)
    : null;
  if (form.value.transaction_date) payload.transaction_date = form.value.transaction_date;
  // Always include notes so it can be cleared
  payload.notes = form.value.notes || null;

  loading.value = true;
  try {
    await policiesApi.updateEvent(props.event.id, payload);
    emit("success");
    visible.value = false;
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response
      ?.data;
    const msg = resp?.error ?? resp?.message ?? "Failed to update event";
    emit("error", msg);
  } finally {
    loading.value = false;
  }
}
</script>
