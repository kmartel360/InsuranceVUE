<template>
  <Dialog
    v-model:visible="visible"
    :header="dialogTitle"
    :style="{ width: '520px' }"
    modal
    :closable="!loading"
    @hide="onHide"
  >
    <div v-if="policy">
      <!-- Named Insureds -->
      <div v-if="members.length > 0" class="flex flex-col gap-1.5 mb-4">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Named Insureds</label
        >
        <div class="flex flex-col gap-1.5">
          <div
            v-for="m in sortedMembers"
            :key="m.id"
            class="flex items-center gap-3 px-3 py-2 rounded-lg border transition-colors"
            :class="
              selectedMemberIds.includes(m.id)
                ? 'border-primary bg-primary/5'
                : 'border-surface-200 bg-surface-50 hover:border-surface-300'
            "
          >
            <i
              class="pi pi-building text-sm text-surface-400 shrink-0"
              v-if="m.member_type === 'entity'"
            />
            <i class="pi pi-user text-sm text-surface-400 shrink-0" v-else />
            <div class="flex-1 min-w-0">
              <span class="text-sm font-semibold text-surface-900">
                {{
                  m.member_type === "entity"
                    ? (m.company_name ?? "—")
                    : `${m.first_name ?? ""} ${m.last_name ?? ""}`.trim()
                }}
              </span>
              <span
                v-if="m.is_primary"
                class="ml-2 text-xs bg-blue-100 text-blue-700 rounded px-1.5 py-0.5"
                >Primary</span
              >
              <span
                v-if="m.member_type === 'contact'"
                class="ml-2 text-xs bg-surface-100 text-surface-500 rounded px-1.5 py-0.5"
                >Contact</span
              >
              <span v-if="m.relationship" class="ml-1.5 text-xs text-surface-400">{{
                m.relationship
              }}</span>
            </div>
            <Button
              v-if="!selectedMemberIds.includes(m.id)"
              icon="pi pi-plus"
              text
              rounded
              size="small"
              v-tooltip.top="'Add as named insured'"
              @click="toggleMember(m.id)"
            />
            <Button
              v-else
              icon="pi pi-check"
              text
              rounded
              size="small"
              severity="secondary"
              v-tooltip.top="'Remove'"
              @click="toggleMember(m.id)"
            />
          </div>
        </div>
      </div>

      <!-- Policy info banner -->
      <div class="rounded-lg border px-4 py-3 mb-5 text-sm" :class="bannerClass">
        <div class="flex flex-wrap gap-x-6 gap-y-1.5">
          <div>
            <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5">
              Policy
            </p>
            <p class="text-sm font-semibold text-surface-900 m-0">{{ policy.policy_number }}</p>
          </div>
          <div>
            <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5">
              Insurer
            </p>
            <p class="text-sm text-surface-700 m-0">{{ policy.insurance_company ?? "—" }}</p>
          </div>
          <div>
            <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5">
              Current Premium
            </p>
            <p class="text-sm font-semibold text-surface-900 m-0">
              {{ formatCurrency(policy.latest_premium ?? policy.premium) }}
            </p>
          </div>
          <div v-if="policy.expiry_date">
            <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5">
              Expiry
            </p>
            <p class="text-sm text-surface-700 m-0">{{ policy.expiry_date }}</p>
          </div>
        </div>
      </div>

      <div class="flex flex-col gap-4">
        <!-- Effective Date (not for policy_change) -->
        <div v-if="action !== 'policy_change'" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            {{ isEndOfTerm ? "Expiry / Effective Date" : "Effective Date" }} *
          </label>
          <InputText v-model="form.start_date" type="date" class="w-full" />
          <p v-if="isEndOfTerm" class="text-xs text-surface-400 m-0 mt-0.5">
            Date the policy expired or lapsed
          </p>
        </div>

        <!-- New Expiry Date (renewal only) -->
        <div v-if="action === 'renewal'" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >New Expiry Date</label
          >
          <InputText v-model="form.expiry_date" type="date" class="w-full" />
          <p class="text-xs text-surface-400 m-0 mt-0.5">
            Leave empty to auto-calculate (start + 1 year)
          </p>
        </div>

        <!-- Premium -->
        <div v-if="requiresPremium" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            {{ premiumLabel }}{{ action !== "cancel" ? " *" : "" }}
          </label>
          <InputNumber
            v-model="form.premium"
            :min-fraction-digits="2"
            :max-fraction-digits="2"
            :max="action === 'cancel' ? 0 : undefined"
            prefix="$"
            class="w-full"
          />
          <p v-if="action === 'policy_change'" class="text-xs text-surface-400 m-0 mt-0.5">
            Positive for increase, negative for decrease
          </p>
          <p v-else-if="action === 'cancel'" class="text-xs text-surface-400 m-0 mt-0.5">
            Return premium must be 0 or negative (e.g. −$500.00 for a pro-rated refund)
          </p>
        </div>

        <!-- Commission Agreement -->
        <div v-if="showCommissionField" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Commission Agreement
          </label>
          <!-- Renewal: editable — insurer may change agreement for the new term -->
          <Select
            v-if="action === 'renewal'"
            v-model="form.commission_agreement_id"
            :options="agreementOptions"
            option-label="label"
            option-value="value"
            placeholder="Select agreement..."
            class="w-full"
            :loading="loadingAgreements"
            @change="onAgreementChange"
          />
          <p
            v-if="action === 'renewal' && !loadingAgreements && agreementOptions.length === 0"
            class="text-xs text-amber-600 m-0 mt-0.5"
          >
            No agreements found for this insurer / LOB
          </p>
          <!-- Policy change: read-only — agreement is locked for this term -->
          <div
            v-if="action !== 'renewal'"
            class="rounded-md border border-surface-200 bg-surface-50 px-3 py-2 text-sm text-surface-700"
          >
            {{ loadingAgreements ? "Loading…" : currentAgreementLabel }}
          </div>
          <p v-if="action !== 'renewal'" class="text-xs text-surface-400 m-0 mt-0.5">
            Commission agreement is fixed for this policy term
          </p>
        </div>

        <!-- Statement Month + Transaction Date (not for end-of-term) -->
        <div v-if="!isEndOfTerm" class="grid grid-cols-2 gap-4">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              Statement Month{{ action === "policy_change" ? " *" : "" }}
            </label>
            <InputText
              v-model="form.statement_month"
              placeholder="YYYY-MM"
              maxlength="7"
              class="w-full"
              @blur="normalizeStatementMonth"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
              >Transaction Date</label
            >
            <InputText v-model="form.transaction_date" type="date" class="w-full" />
          </div>
        </div>

        <!-- Notes / Reason -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            {{ isEndOfTerm ? "Reason / Notes" : "Notes" }}
          </label>
          <Textarea
            v-model="form.notes"
            :rows="2"
            autoResize
            class="w-full"
            :placeholder="
              isEndOfTerm ? 'e.g. Non-payment, Client declined, Insurer withdrew...' : ''
            "
          />
        </div>

        <!-- Activity logging -->
        <div v-if="clientCustomerCode" class="border-t border-surface-200 pt-4">
          <div class="flex items-center gap-2 mb-3">
            <Checkbox v-model="logActivity" :binary="true" input-id="logActivityAction" />
            <label
              for="logActivityAction"
              class="text-sm text-surface-700 cursor-pointer select-none"
              >Log an activity for this action</label
            >
          </div>
          <div v-if="logActivity" class="flex flex-col gap-3">
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Activity Title</label
              >
              <InputText v-model="activityTitle" class="w-full" maxlength="200" />
            </div>
            <div class="grid grid-cols-2 gap-3">
              <div>
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Priority</label
                >
                <Select
                  v-model="activityPriority"
                  :options="activityPriorityOptions"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                />
              </div>
              <div>
                <label
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                  >Follow-up Date</label
                >
                <DatePicker
                  v-model="activityFollowUpDate"
                  date-format="yy-mm-dd"
                  show-clear
                  class="w-full"
                />
              </div>
            </div>
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Description</label
              >
              <Textarea
                v-model="activityDescription"
                rows="2"
                maxlength="1000"
                class="w-full"
                placeholder="Optional notes about this action..."
              />
            </div>
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" size="small" :disabled="loading" @click="close" />
      <Button
        :label="submitLabel"
        :severity="submitSeverity"
        size="small"
        :loading="loading"
        @click="submit"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import Select from "primevue/select";
import Checkbox from "primevue/checkbox";
import DatePicker from "primevue/datepicker";
import { api } from "@/services/api";
import { activitiesApi, type ActivityType, type ActivityPriority } from "@/services/activitiesApi";
import type { Policy, AccountMember } from "@/services/clientsApi";

type PolicyAction = "renewal" | "policy_change" | "cancel" | "reinstate" | "non_renew" | "lapse";

interface AgreementOption {
  label: string;
  value: number;
  rate: number;
}

interface FormData {
  start_date: string;
  expiry_date: string;
  premium: number | null;
  commission_agreement_id: number | null;
  commission_rate: number | null;
  statement_month: string;
  transaction_date: string;
  notes: string;
}

const props = withDefaults(
  defineProps<{
    modelValue: boolean;
    policy: Policy | null;
    action?: PolicyAction;
    clientCustomerCode?: string;
    members?: AccountMember[];
  }>(),
  {
    action: "renewal",
    members: () => [],
  },
);

const selectedMemberIds = ref<number[]>([]);

// Entity first, then insured, then contacts (contacts can be named on commercial policies, e.g. owner on commercial auto)
const sortedMembers = computed(() => [
  ...props.members.filter((m) => m.member_type === "entity"),
  ...props.members.filter((m) => m.member_type === "insured"),
  ...props.members.filter((m) => m.member_type === "contact"),
]);

function toggleMember(id: number) {
  const idx = selectedMemberIds.value.indexOf(id);
  if (idx === -1) selectedMemberIds.value.push(id);
  else selectedMemberIds.value.splice(idx, 1);
}

const emit = defineEmits<{
  "update:modelValue": [value: boolean];
  success: [];
  error: [message: string];
}>();

const loading = ref(false);
const agreementOptions = ref<AgreementOption[]>([]);
const loadingAgreements = ref(false);

// ── Activity logging ──────────────────────────────────────────────────────────
const logActivity = ref(false);
const activityTitle = ref("");
const activityPriority = ref<ActivityPriority>("medium");
const activityFollowUpDate = ref<Date | null>(null);
const activityDescription = ref("");

const activityPriorityOptions = [
  { label: "Low", value: "low" },
  { label: "Medium", value: "medium" },
  { label: "High", value: "high" },
  { label: "Urgent", value: "urgent" },
];

function activityTypeForAction(a: PolicyAction): ActivityType {
  switch (a) {
    case "renewal":
      return "policy_renewal";
    case "policy_change":
      return "policy_change";
    case "cancel":
      return "policy_cancellation";
    default:
      return "manual";
  }
}

function defaultActivityTitle(a: PolicyAction, policyNumber: string): string {
  const titles: Record<PolicyAction, string> = {
    renewal: `Policy Renewed — ${policyNumber}`,
    policy_change: `Policy Change — ${policyNumber}`,
    cancel: `Policy Cancelled — ${policyNumber}`,
    reinstate: `Policy Reinstated — ${policyNumber}`,
    non_renew: `Non-Renewal — ${policyNumber}`,
    lapse: `Policy Lapsed — ${policyNumber}`,
  };
  return titles[a] ?? `Policy Action — ${policyNumber}`;
}

const form = ref<FormData>({
  start_date: "",
  expiry_date: "",
  premium: null,
  commission_agreement_id: null,
  commission_rate: null,
  statement_month: "",
  transaction_date: "",
  notes: "",
});

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit("update:modelValue", v),
});

const isEndOfTerm = computed(() => ["non_renew", "lapse"].includes(props.action));
const requiresPremium = computed(() =>
  ["renewal", "policy_change", "cancel", "reinstate"].includes(props.action),
);
const showCommissionField = computed(() => ["renewal", "policy_change"].includes(props.action));

const currentAgreementLabel = computed(() => {
  if (!form.value.commission_agreement_id) return "No agreement set";
  const found = agreementOptions.value.find((x) => x.value === form.value.commission_agreement_id);
  return found?.label ?? `Agreement #${form.value.commission_agreement_id}`;
});

const dialogTitle = computed(() => {
  const titles: Record<PolicyAction, string> = {
    renewal: "Renew Policy",
    policy_change: "Policy Change",
    cancel: "Cancel Policy",
    reinstate: "Reinstate Policy",
    non_renew: "Non-Renewal",
    lapse: "Mark as Lapsed",
  };
  return titles[props.action] ?? "Policy Action";
});

const submitLabel = computed(() => {
  const labels: Record<PolicyAction, string> = {
    renewal: "Renew Policy",
    policy_change: "Submit Change",
    cancel: "Cancel Policy",
    reinstate: "Reinstate Policy",
    non_renew: "Mark Non-Renewal",
    lapse: "Mark as Lapsed",
  };
  return labels[props.action] ?? "Submit";
});

const submitSeverity = computed((): "success" | "warn" | "danger" | "info" | "secondary" => {
  switch (props.action) {
    case "renewal":
      return "success";
    case "policy_change":
      return "warn";
    case "cancel":
      return "danger";
    case "reinstate":
      return "info";
    case "non_renew":
      return "warn";
    case "lapse":
      return "secondary";
    default:
      return "secondary";
  }
});

const bannerClass = computed(() => {
  switch (props.action) {
    case "renewal":
      return "border-green-200 bg-green-50";
    case "policy_change":
      return "border-amber-200 bg-amber-50";
    case "cancel":
      return "border-red-200 bg-red-50";
    case "reinstate":
      return "border-blue-200 bg-blue-50";
    case "non_renew":
      return "border-amber-200 bg-amber-50";
    case "lapse":
      return "border-surface-200 bg-surface-50";
    default:
      return "border-surface-200 bg-surface-50";
  }
});

const premiumLabel = computed(() => {
  switch (props.action) {
    case "policy_change":
      return "Premium Change Amount";
    case "cancel":
      return "Refund / Return Premium";
    case "reinstate":
      return "Reinstatement Premium";
    default:
      return "New Premium";
  }
});

// Reset form when dialog opens or action/policy changes
watch(
  () => [props.modelValue, props.policy?.id, props.action] as const,
  async () => {
    if (!props.modelValue || !props.policy) return;

    let start_date = new Date().toISOString().split("T")[0] ?? "";
    let expiry_date = "";

    if (props.action === "renewal" && props.policy.expiry_date) {
      start_date = props.policy.expiry_date;
      const d = new Date(props.policy.expiry_date);
      d.setFullYear(d.getFullYear() + 1);
      expiry_date = d.toISOString().split("T")[0] ?? "";
    }

    if (["non_renew", "lapse"].includes(props.action) && props.policy.expiry_date) {
      start_date = props.policy.expiry_date;
    }

    if (props.action === "policy_change") {
      start_date = "";
    }

    form.value = {
      start_date,
      expiry_date,
      premium:
        props.action === "renewal"
          ? Number(props.policy.latest_premium ?? props.policy.premium) || null
          : null,
      commission_agreement_id: props.policy.commission_agreement_id ?? null,
      commission_rate: null,
      statement_month: "",
      transaction_date: "",
      notes: "",
    };

    // Pre-populate named insureds from existing policy_insureds
    selectedMemberIds.value = (props.policy.policy_insureds ?? []).map((pi) => pi.member_id);

    // Reset activity fields
    logActivity.value = false;
    activityTitle.value = defaultActivityTitle(props.action, props.policy.policy_number);
    activityPriority.value = "medium";
    activityFollowUpDate.value = null;
    activityDescription.value = "";

    agreementOptions.value = [];

    if (showCommissionField.value) {
      const cid = props.policy.insurance_company_id;
      const lobId = props.policy.line_of_business_id;
      if (!cid || !lobId) {
        // Policy lacks insurer/LOB — can't auto-load agreements
        agreementOptions.value = [];
      } else {
        loadingAgreements.value = true;
        try {
          const { data } = await api.get("/commissions/agreements", {
            params: {
              insurance_company_id: cid,
              line_of_business_id: lobId,
              // No is_active filter — include all so the current policy agreement
              // is always present in the list regardless of its end_date
            },
          });
          const raw: any[] = data.agreements ?? data.data ?? [];
          agreementOptions.value = raw.map((a) => ({
            label: a.label
              ? `${a.label} — ${(Number(a.commission_rate) * 100).toFixed(2)}%`
              : `${(Number(a.commission_rate) * 100).toFixed(2)}%`,
            value: a.id,
            rate: Number(a.commission_rate),
          }));
          const pre = agreementOptions.value.find(
            (x) => x.value === form.value.commission_agreement_id,
          );
          if (pre) form.value.commission_rate = pre.rate * 100;
        } catch (err) {
          console.error("[PolicyActionDialog] Failed to load agreements:", err);
          agreementOptions.value = [];
        } finally {
          loadingAgreements.value = false;
        }
      }
    }
  },
  { immediate: true },
);

function onAgreementChange(e: { value: number }) {
  const a = agreementOptions.value.find((x) => x.value === e.value);
  form.value.commission_rate = a ? a.rate * 100 : null;
}

function onHide() {
  emit("update:modelValue", false);
}

function close() {
  emit("update:modelValue", false);
}

/** Normalise a loosely-typed statement month entry to YYYY-MM on blur.
 *  Accepts: "06", "6", "06/2026", "2026-06", "Jun 2026", "June 2026", etc.
 *  Leaves the value unchanged if it already matches YYYY-MM or is empty.
 */
function normalizeStatementMonth() {
  const raw = (form.value.statement_month ?? "").trim();
  if (!raw) return;

  // Already correct format
  if (/^\d{4}-\d{2}$/.test(raw)) return;

  const now = new Date();

  // Just a month number: "06" or "6"
  const monthOnly = raw.match(/^(\d{1,2})$/);
  if (monthOnly) {
    const m = String(monthOnly[1]).padStart(2, "0");
    form.value.statement_month = `${now.getFullYear()}-${m}`;
    return;
  }

  // MM/YYYY or MM-YYYY
  const mSlashY = raw.match(/^(\d{1,2})[\/\-](\d{4})$/);
  if (mSlashY) {
    form.value.statement_month = `${mSlashY[2]}-${String(mSlashY[1]).padStart(2, "0")}`;
    return;
  }

  // Month name (Jan/January) + optional year
  const MONTHS: Record<string, string> = {
    jan: "01", feb: "02", mar: "03", apr: "04", may: "05", jun: "06",
    jul: "07", aug: "08", sep: "09", oct: "10", nov: "11", dec: "12",
  };
  const monthName = raw.match(/^([a-zA-Z]+)\s*(\d{4})?$/);
  if (monthName) {
    const key = monthName[1].slice(0, 3).toLowerCase();
    const m = MONTHS[key];
    if (m) {
      const y = monthName[2] ?? String(now.getFullYear());
      form.value.statement_month = `${y}-${m}`;
      return;
    }
  }
}

async function submit() {
  if (!props.policy) return;

  loading.value = true;
  try {
    const f = form.value;
    const payload: Record<string, any> = { action: props.action };

    if (selectedMemberIds.value.length > 0) payload.named_insured_ids = selectedMemberIds.value;

    if (f.start_date) payload.start_date = f.start_date;
    if (f.expiry_date) payload.expiry_date = f.expiry_date;
    if (f.premium != null) payload.premium = f.premium;
    if (f.commission_agreement_id) payload.commission_agreement_id = f.commission_agreement_id;
    if (f.statement_month) payload.statement_month = f.statement_month.slice(0, 7);
    if (f.transaction_date) payload.transaction_date = f.transaction_date;
    if (f.notes?.trim()) payload.notes = f.notes.trim();

    await api.post(`/policies/${props.policy.id}/actions`, payload);

    // Log activity if requested
    if (logActivity.value && props.clientCustomerCode) {
      try {
        await activitiesApi.create({
          activity_type: activityTypeForAction(props.action),
          title:
            activityTitle.value.trim() ||
            defaultActivityTitle(props.action, props.policy.policy_number),
          client_customer_code: props.clientCustomerCode,
          description: activityDescription.value.trim() || form.value.notes.trim() || null,
          status: "closed",
          priority: activityPriority.value,
          follow_up_date: activityFollowUpDate.value
            ? activityFollowUpDate.value.toISOString().slice(0, 10)
            : null,
          related_policy_id: props.policy.id,
        });
      } catch {
        // Non-critical — don't Surface to user
      }
    }

    emit("success");
    close();
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response
      ?.data;
    emit("error", resp?.error ?? resp?.message ?? "Failed to perform action");
  } finally {
    loading.value = false;
  }
}

function formatCurrency(val: string | number | null | undefined): string {
  if (val == null || val === "") return "—";
  const n = Number(val);
  if (isNaN(n)) return "—";
  return new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD" }).format(n);
}
</script>
