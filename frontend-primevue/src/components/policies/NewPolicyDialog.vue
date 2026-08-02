<template>
  <Dialog
    v-model:visible="visible"
    header="New Policy (Quote)"
    :style="{ width: '600px' }"
    modal
    :closable="!loading"
    @hide="onHide"
  >
    <div class="flex flex-col gap-4">
      <!-- Info banner -->
      <div class="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
        This creates an <strong>unissued quote</strong>. All details can be edited before the policy
        is formally issued. Commission and statement details are set at issue time.
      </div>

      <!-- Named Insureds (first-class, top of form) -->
      <div v-if="eligibleMembers.length > 0" class="flex flex-col gap-1.5">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Named Insureds</label
        >
        <div class="flex flex-col gap-1.5">
          <div
            v-for="m in eligibleMembers"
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
              <Tag v-if="m.is_primary" value="Primary" severity="info" class="ml-2 text-xs!" />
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

      <!-- Row 1: Policy number + Billing type -->
      <div class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Policy Number *</label
          >
          <InputText v-model="form.policy_number" class="w-full" placeholder="e.g. AB-123456" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Billing Type</label
          >
          <Select
            v-model="form.billing_type"
            :options="billingTypeOptions"
            option-label="label"
            option-value="value"
            class="w-full"
          />
        </div>
      </div>

      <!-- Row 2: Insurer + LOB -->
      <div class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Insurance Company *</label
          >
          <Select
            v-model="form.insurance_company_id"
            :options="insuranceCompanies"
            option-label="name"
            option-value="id"
            placeholder="Select company..."
            class="w-full"
            :loading="loadingLookup"
            filter
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Line of Business *</label
          >
          <Select
            v-model="form.line_of_business_id"
            :options="filteredLOBs"
            option-label="name"
            option-value="id"
            placeholder="Select LOB..."
            class="w-full"
            :loading="loadingLookup || loadingLobs"
            :disabled="!form.insurance_company_id && !loadingLookup"
            filter
          />
          <p
            v-if="form.insurance_company_id && filteredLOBs.length === 0 && !loadingLobs"
            class="text-xs text-surface-400 m-0 mt-0.5"
          >
            No agreements on file for this insurer — all LOBs shown
          </p>
        </div>
      </div>

      <!-- Commission Agreement (shown when both company + LOB selected) -->
      <div v-if="showAgreementField" class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
          >Commission Agreement</label
        >
        <Select
          v-model="form.commission_agreement_id"
          :options="agreementOptions"
          option-label="label"
          option-value="value"
          placeholder="Select agreement..."
          class="w-full"
          :loading="loadingAgreements"
        />
        <p
          v-if="!loadingAgreements && agreementOptions.length === 0"
          class="text-xs text-amber-600 m-0 mt-0.5"
        >
          No active agreements found for this insurer + LOB combination
        </p>
      </div>

      <!-- Row 3: Start date + Expiry date -->
      <div class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Start Date *</label
          >
          <InputText v-model="form.start_date" type="date" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Expiry Date *</label
          >
          <InputText v-model="form.expiry_date" type="date" class="w-full" />
        </div>
      </div>

      <!-- Row 4: Premium (half width) -->
      <div class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Estimated Premium</label
          >
          <InputNumber
            v-model="form.premium"
            :min="0"
            :min-fraction-digits="2"
            :max-fraction-digits="2"
            prefix="$"
            placeholder="0.00"
            class="w-full"
          />
        </div>
      </div>

      <!-- Validation error -->
      <p v-if="validationError" class="text-sm text-red-600 m-0">{{ validationError }}</p>
    </div>

    <template #footer>
      <Button label="Cancel" severity="secondary" size="small" :disabled="loading" @click="close" />
      <Button
        label="Save Quote"
        icon="pi pi-save"
        severity="success"
        size="small"
        :loading="loading"
        @click="submit"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from "vue";
import { api } from "@/services/api";
import type { Client, AccountMember } from "@/services/clientsApi";
import Dialog from "primevue/dialog";
import Select from "primevue/select";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Button from "primevue/button";
import Tag from "primevue/tag";

interface AgreementOption {
  label: string;
  value: number;
}

interface InsuranceCompany {
  id: number;
  name: string;
}
interface LOB {
  id: number;
  name: string;
}

interface FormData {
  policy_number: string;
  billing_type: string;
  insurance_company_id: number | null;
  line_of_business_id: number | null;
  commission_agreement_id: number | null;
  start_date: string;
  expiry_date: string;
  premium: number | null;
}

const props = withDefaults(
  defineProps<{
    modelValue: boolean;
    client: Client;
    members?: AccountMember[];
  }>(),
  {
    members: () => [],
  },
);

const emit = defineEmits<{
  "update:modelValue": [value: boolean];
  success: [];
  error: [message: string];
  "insured-warning": [message: string];
}>();

// Direct Bill = insurer collects premium from client and remits commission to broker
// Agency Bill = broker collects premium from client and remits net to insurer
const billingTypeOptions = [
  { label: "Direct Bill (Insurer Collects)", value: "company_bill" },
  { label: "Agency Bill (We Collect)", value: "agency_bill" },
];

const selectedMemberIds = ref<number[]>([]);
// Entity first, then insured only — contacts are never named insureds
const eligibleMembers = computed(() => [
  ...(props.members ?? []).filter((m) => m.member_type === "entity"),
  ...(props.members ?? []).filter((m) => m.member_type === "insured"),
]);
const loading = ref(false);
const loadingLookup = ref(false);
const loadingLobs = ref(false);
const loadingAgreements = ref(false);
const insuranceCompanies = ref<InsuranceCompany[]>([]);
const allLOBs = ref<LOB[]>([]);
const agreementOptions = ref<AgreementOption[]>([]);
const lobIdsForCompany = ref<Set<number> | null>(null);
const validationError = ref("");

const form = ref<FormData>(emptyForm());

function emptyForm(): FormData {
  const today = new Date().toISOString().split("T")[0] ?? "";
  const d = new Date();
  d.setFullYear(d.getFullYear() + 1);
  const nextYear = d.toISOString().split("T")[0] ?? "";
  return {
    policy_number: "",
    billing_type: "company_bill",
    insurance_company_id: null,
    line_of_business_id: null,
    commission_agreement_id: null,
    start_date: today,
    expiry_date: nextYear,
    premium: null,
  };
}

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit("update:modelValue", v),
});

// Show only LOBs that have agreements with this insurer; fall back to all if none found
const filteredLOBs = computed(() => {
  if (lobIdsForCompany.value === null) return allLOBs.value;
  return lobIdsForCompany.value.size > 0
    ? allLOBs.value.filter((l) => lobIdsForCompany.value!.has(l.id))
    : allLOBs.value;
});

const showAgreementField = computed(
  () => !!form.value.insurance_company_id && !!form.value.line_of_business_id,
);

// Reset when dialog opens
watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      form.value = emptyForm();
      lobIdsForCompany.value = null;
      agreementOptions.value = [];
      validationError.value = "";
      // Default: select all eligible members (entity + insured — no contacts)
      selectedMemberIds.value = eligibleMembers.value.map((m) => m.id);
    }
  },
);

function toggleMember(id: number) {
  const idx = selectedMemberIds.value.indexOf(id);
  if (idx === -1) selectedMemberIds.value.push(id);
  else selectedMemberIds.value.splice(idx, 1);
}

// Auto-calc expiry = start + 1 year
watch(
  () => form.value.start_date,
  (d) => {
    if (!d) return;
    const dt = new Date(d);
    dt.setFullYear(dt.getFullYear() + 1);
    form.value.expiry_date = dt.toISOString().split("T")[0] ?? "";
  },
);

// When company changes: fetch which LOBs it has agreements for, clear LOB + agreement
watch(
  () => form.value.insurance_company_id,
  async (companyId) => {
    form.value.line_of_business_id = null;
    form.value.commission_agreement_id = null;
    agreementOptions.value = [];
    lobIdsForCompany.value = null;
    if (!companyId) return;
    loadingLobs.value = true;
    try {
      const { data } = await api.get("/commissions/agreements", {
        params: { insurance_company_id: companyId, per_page: 500 },
      });
      const rows: any[] = data.agreements ?? data.data ?? [];
      lobIdsForCompany.value = new Set(rows.map((a: any) => Number(a.line_of_business_id)));
    } catch {
      lobIdsForCompany.value = null; // fall back: show all LOBs
    } finally {
      loadingLobs.value = false;
    }
  },
);

// When company + LOB both selected: load commission agreements
watch(
  [() => form.value.insurance_company_id, () => form.value.line_of_business_id],
  async ([companyId, lobId]) => {
    agreementOptions.value = [];
    form.value.commission_agreement_id = null;
    if (!companyId || !lobId) return;
    loadingAgreements.value = true;
    try {
      const { data } = await api.get("/commissions/agreements", {
        params: { insurance_company_id: companyId, line_of_business_id: lobId, is_active: "true" },
      });
      const rows: any[] = data.agreements ?? data.data ?? [];
      agreementOptions.value = rows.map((a: any) => ({
        label: a.label
          ? `${a.label} — ${(Number(a.commission_rate) * 100).toFixed(2)}%`
          : `${(Number(a.commission_rate) * 100).toFixed(2)}%`,
        value: a.id,
      }));
      if (agreementOptions.value.length === 1) {
        form.value.commission_agreement_id = agreementOptions.value[0]!.value;
      }
    } catch {
      agreementOptions.value = [];
    } finally {
      loadingAgreements.value = false;
    }
  },
);

async function loadLookupData() {
  loadingLookup.value = true;
  try {
    const [companies, lobs] = await Promise.all([
      api.get("/insurance-companies"),
      api.get("/policy-types"),
    ]);
    const companiesRaw = companies.data;
    insuranceCompanies.value = Array.isArray(companiesRaw)
      ? companiesRaw
      : (companiesRaw?.data ?? []);

    const lobRaw = lobs.data;
    allLOBs.value = Array.isArray(lobRaw) ? lobRaw : (lobRaw?.data ?? []);
  } catch (e) {
    console.error("[NewPolicyDialog] Failed to load lookup data:", e);
    insuranceCompanies.value = [];
    allLOBs.value = [];
  } finally {
    loadingLookup.value = false;
  }
}

onMounted(loadLookupData);

function validate(): string | null {
  const f = form.value;
  if (!f.policy_number.trim()) return "Policy number is required.";
  if (!f.insurance_company_id) return "Insurance company is required.";
  if (!f.line_of_business_id) return "Line of business is required.";
  if (!f.start_date) return "Start date is required.";
  if (!f.expiry_date) return "Expiry date is required.";
  if (f.expiry_date <= f.start_date) return "Expiry date must be after start date.";
  return null;
}

function onHide() {
  emit("update:modelValue", false);
}
function close() {
  emit("update:modelValue", false);
}

async function submit() {
  validationError.value = "";
  const err = validate();
  if (err) {
    validationError.value = err;
    return;
  }

  loading.value = true;
  try {
    const f = form.value;

    const payload: Record<string, any> = {
      client_customer_code: props.client.customer_code,
      policy_number: f.policy_number.trim(),
      billing_type: f.billing_type,
      insurance_company_id: f.insurance_company_id,
      line_of_business_id: f.line_of_business_id,
      start_date: f.start_date,
      expiry_date: f.expiry_date,
      premium: f.premium ?? 0,
      policy_status: "quote",
    };
    if (f.commission_agreement_id) payload.commission_agreement_id = f.commission_agreement_id;

    const resp = await api.post(`/policies`, payload);
    const policyId: number | undefined = resp.data?.id;
    if (policyId !== undefined && selectedMemberIds.value.length > 0) {
      const insuredsResp = await api.put(`/policies/${policyId}/insureds`, {
        member_ids: selectedMemberIds.value,
      });
      const failed: unknown[] = insuredsResp.data?.failed ?? [];
      if (failed.length > 0) {
        emit("insured-warning", `${failed.length} named insured(s) could not be added.`);
      }
    }
    emit("success");
    close();
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response
      ?.data;
    emit("error", resp?.error ?? resp?.message ?? "Failed to create policy quote");
  } finally {
    loading.value = false;
  }
}
</script>
