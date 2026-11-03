<template>
  <Dialog
    v-model:visible="visible"
    header="Edit Quote"
    :style="{ width: '600px' }"
    modal
    :closable="!loading"
    @hide="onHide"
  >
    <div class="flex flex-col gap-4">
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
            @change="onCompanyChange"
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
            @change="onLobChange"
          />
        </div>
      </div>

      <!-- Commission Agreement -->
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
import { ref, computed, watch, onMounted } from "vue";
import { api } from "@/services/api";
import { policiesApi, type PolicyUpdatePayload } from "@/services/policiesApi";
import type { Policy } from "@/services/clientsApi";
import Dialog from "primevue/dialog";
import Select from "primevue/select";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Button from "primevue/button";

interface InsuranceCompany {
  id: number;
  name: string;
}
interface LOB {
  id: number;
  name: string;
}
interface AgreementOption {
  label: string;
  value: number;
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

const props = defineProps<{
  modelValue: boolean;
  quote: Policy;
}>();

const emit = defineEmits<{
  "update:modelValue": [value: boolean];
  success: [];
  error: [message: string];
}>();

const billingTypeOptions = [
  { label: "Direct Bill (Insurer Collects)", value: "company_bill" },
  { label: "Agency Bill (We Collect)", value: "agency_bill" },
];

const loading = ref(false);
const loadingLookup = ref(false);
const loadingLobs = ref(false);
const loadingAgreements = ref(false);
const insuranceCompanies = ref<InsuranceCompany[]>([]);
const allLOBs = ref<LOB[]>([]);
const agreementOptions = ref<AgreementOption[]>([]);
const lobIdsForCompany = ref<Set<number> | null>(null);
const validationError = ref("");

const form = ref<FormData>({
  policy_number: "",
  billing_type: "company_bill",
  insurance_company_id: null,
  line_of_business_id: null,
  commission_agreement_id: null,
  start_date: "",
  expiry_date: "",
  premium: null,
});

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit("update:modelValue", v),
});

const filteredLOBs = computed(() => {
  if (lobIdsForCompany.value === null) return allLOBs.value;
  return lobIdsForCompany.value.size > 0
    ? allLOBs.value.filter((l) => lobIdsForCompany.value!.has(l.id))
    : allLOBs.value;
});

const showAgreementField = computed(
  () => !!form.value.insurance_company_id && !!form.value.line_of_business_id,
);

// When dialog opens: pre-fill form from quote, load related lookup data
watch(
  () => props.modelValue,
  async (open) => {
    if (!open) return;
    const q = props.quote;
    form.value = {
      policy_number: q.policy_number,
      billing_type: q.billing_type ?? "company_bill",
      insurance_company_id: q.insurance_company_id,
      line_of_business_id: q.line_of_business_id,
      commission_agreement_id: q.commission_agreement_id,
      start_date: q.start_date ?? "",
      expiry_date: q.expiry_date ?? "",
      premium: q.premium != null ? Number(q.premium) : null,
    };
    lobIdsForCompany.value = null;
    agreementOptions.value = [];
    validationError.value = "";

    // Load LOBs & agreements for the existing insurer/LOB combination
    if (q.insurance_company_id) {
      await loadLobsForCompany(q.insurance_company_id);
      if (q.line_of_business_id) {
        await loadAgreementsForCombination(
          q.insurance_company_id,
          q.line_of_business_id,
          q.commission_agreement_id,
        );
      }
    }
  },
  { immediate: true },
);

async function onCompanyChange() {
  form.value.commission_agreement_id = null;
  form.value.line_of_business_id = null;
  agreementOptions.value = [];
  lobIdsForCompany.value = null;
  if (form.value.insurance_company_id) {
    await loadLobsForCompany(form.value.insurance_company_id);
  }
}

async function onLobChange() {
  form.value.commission_agreement_id = null;
  agreementOptions.value = [];
  const { insurance_company_id: cid, line_of_business_id: lobId } = form.value;
  if (cid && lobId) {
    await loadAgreementsForCombination(cid, lobId, null);
  }
}

// ── Data loaders ────────────────────────────────────────────────────────────

async function loadLobsForCompany(companyId: number) {
  loadingLobs.value = true;
  try {
    const { data } = await api.get("/commissions/agreements", {
      params: { insurance_company_id: companyId, per_page: 500 },
    });
    const rows: any[] = data.agreements ?? data.data ?? [];
    lobIdsForCompany.value = new Set(rows.map((a: any) => Number(a.line_of_business_id)));
  } catch {
    lobIdsForCompany.value = null;
  } finally {
    loadingLobs.value = false;
  }
}

async function loadAgreementsForCombination(
  companyId: number,
  lobId: number,
  currentAgreementId: number | null,
) {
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
    // Keep existing selection if still valid; otherwise auto-select if only one
    const stillValid =
      currentAgreementId && agreementOptions.value.some((o) => o.value === currentAgreementId);
    if (!stillValid && agreementOptions.value.length === 1) {
      form.value.commission_agreement_id = agreementOptions.value[0]!.value;
    }
  } catch {
    agreementOptions.value = [];
  } finally {
    loadingAgreements.value = false;
  }
}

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
    console.error("[EditQuoteDialog] Failed to load lookup data:", e);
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
    const payload: PolicyUpdatePayload = {
      version: props.quote.version,
      policy_number: f.policy_number.trim(),
      billing_type: f.billing_type,
      insurance_company_id: f.insurance_company_id,
      line_of_business_id: f.line_of_business_id,
      start_date: f.start_date,
      expiry_date: f.expiry_date,
      premium: f.premium,
      commission_agreement_id: f.commission_agreement_id,
    };

    await policiesApi.update(props.quote.id, payload);
    emit("success");
    close();
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response
      ?.data;
    emit("error", resp?.error ?? resp?.message ?? "Failed to update quote");
  } finally {
    loading.value = false;
  }
}
</script>
