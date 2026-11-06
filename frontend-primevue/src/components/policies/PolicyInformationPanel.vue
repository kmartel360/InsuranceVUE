<template>
  <div v-if="!policy && !modelValue" class="py-10 text-center text-surface-400 text-sm">
    <i class="pi pi-exclamation-circle text-2xl mb-2 block" />
    This quote was created without a linked policy record yet. Issue or bind the policy to enable
    Policy Information editing.
  </div>

  <div
    v-else
    class="policy-information-panel flex flex-col gap-5"
    :class="{ 'policy-information-compact': compact }"
  >
    <div
      v-if="locked"
      class="rounded-lg border border-surface-200 bg-surface-50 px-4 py-2.5 text-sm text-surface-700 flex items-center gap-2"
    >
      <i class="pi pi-lock" />
      Insurer, insurance agreement, dates, premium and writing assignment are locked after issue.
      Policy number, addresses and named insureds remain editable.
    </div>

    <div class="policy-information-columns">
      <section class="policy-people-pane min-w-0">
        <h4 v-if="compact" class="m-0 mb-3 text-xs font-semibold uppercase text-surface-500">
          Named Insureds
        </h4>
        <!-- Named Insureds -->
        <div class="policy-insured-fields flex flex-col gap-1.5">
          <label
            v-if="!compact"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Named Insureds</label
          >
          <div v-if="eligibleMembers.length === 0" class="text-sm text-surface-400 py-1">
            No eligible members on this account.
          </div>
          <div v-else class="flex flex-col gap-1.5">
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
              </div>
              <Button
                v-if="!readonly && !selectedMemberIds.includes(m.id)"
                icon="pi pi-plus"
                text
                rounded
                size="small"
                v-tooltip.top="'Add as named insured'"
                @click="toggleMember(m.id)"
              />
              <Button
                v-else-if="!readonly"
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
      </section>
      <section class="policy-details-pane min-w-0">
        <h4 v-if="compact" class="m-0 mb-3 text-xs font-semibold uppercase text-surface-500">
          Policy Details
        </h4>
        <div class="policy-details-fields">
          <div class="policy-field-row flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
              >Policy Number</label
            >
            <InputText v-model="form.policy_number" class="w-full" :disabled="readonly" />
          </div>

          <!-- Insurance Company + dates + premium (locked after issue) -->
          <div class="policy-field-row flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
              >Insurance Company</label
            >
            <Select
              v-model="form.insurance_company_id"
              :options="companyOptions"
              option-label="name"
              option-value="id"
              placeholder="Select company..."
              class="w-full"
              filter
              :loading="loadingCompanies"
              :disabled="readonly || locked"
              v-tooltip.top="locked ? 'Locked after issue' : ''"
            />
            <p
              v-if="
                !modelValue && !locked && form.insurance_company_id !== policy?.insurance_company_id
              "
              class="text-sm text-surface-500 m-0"
            >
              Changing the insurer clears this quote's commission agreement. Select a matching
              agreement before issue.
            </p>
          </div>
          <div class="policy-agreement-field">
            <slot name="agreement">
              <div v-if="!modelValue" class="flex flex-col gap-1">
                <label
                  for="policy-agreement"
                  class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Insurance Agreement</label
                >
                <Select
                  v-model="agreementId"
                  input-id="policy-agreement"
                  :options="agreementOptions"
                  option-label="label"
                  option-value="id"
                  option-disabled="disabled"
                  placeholder="Select agreement"
                  class="w-full"
                  show-clear
                  :loading="loadingAgreements"
                  :disabled="
                    readonly ||
                    locked ||
                    !form.insurance_company_id ||
                    !lineOfBusinessId ||
                    loadingAgreements ||
                    !!agreementError
                  "
                />
                <p v-if="agreementError" class="m-0 text-sm text-red-600" role="alert">
                  {{ agreementError }}
                </p>
                <Button
                  v-if="agreementError && !readonly && !locked"
                  label="Retry agreements"
                  icon="pi pi-refresh"
                  text
                  size="small"
                  @click="loadAgreements"
                />
                <p
                  v-else-if="
                    !locked &&
                    form.insurance_company_id &&
                    lineOfBusinessId &&
                    !loadingAgreements &&
                    !agreementOptions.length
                  "
                  class="m-0 text-sm text-surface-500"
                >
                  No agreement matches this insurer, line of business and start date.
                </p>
              </div>
            </slot>
          </div>

          <div class="policy-date-fields grid grid-cols-2 gap-4">
            <div class="policy-field-row flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                >Start Date</label
              >
              <DatePicker
                v-model="startDateObj"
                date-format="yy-mm-dd"
                class="w-full"
                :disabled="readonly || locked"
                v-tooltip.top="locked ? 'Locked after issue' : ''"
              />
            </div>
            <div class="policy-field-row flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                >Expiry Date</label
              >
              <DatePicker
                v-model="expiryDateObj"
                date-format="yy-mm-dd"
                class="w-full"
                :disabled="readonly || locked"
                v-tooltip.top="locked ? 'Locked after issue' : ''"
              />
            </div>
          </div>

          <div class="policy-field-row flex flex-col gap-1 max-w-60">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
              >Premium</label
            >
            <InputNumber
              v-model="form.premium"
              mode="currency"
              currency="CAD"
              locale="en-CA"
              :min-fraction-digits="2"
              class="w-full"
              :disabled="readonly || locked"
              v-tooltip.top="locked ? 'Locked after issue' : ''"
            />
          </div>
        </div>
      </section>
      <section class="policy-address-pane min-w-0">
        <h4 v-if="compact" class="m-0 mb-3 text-xs font-semibold uppercase text-surface-500">
          Addresses
        </h4>
        <div class="policy-address-fields">
          <!-- Mailing Address -->
          <div class="flex flex-col gap-2 pt-2 border-t border-surface-100">
            <div class="flex items-center gap-2">
              <Checkbox
                v-model="form.mailing_same_as_account"
                binary
                input-id="mailing-same"
                :disabled="readonly"
              />
              <label for="mailing-same" class="text-sm text-surface-700"
                >Mailing address same as account</label
              >
            </div>
            <div v-if="!form.mailing_same_as_account" class="grid grid-cols-2 gap-4">
              <div class="flex flex-col gap-1 col-span-2">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Address Line 1</label
                >
                <InputText v-model="form.mailing_address1" class="w-full" :disabled="readonly" />
              </div>
              <div class="flex flex-col gap-1 col-span-2">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Address Line 2</label
                >
                <InputText v-model="form.mailing_address2" class="w-full" :disabled="readonly" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >City</label
                >
                <InputText v-model="form.mailing_city" class="w-full" :disabled="readonly" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Province</label
                >
                <InputText v-model="form.mailing_province" class="w-full" :disabled="readonly" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Postal Code</label
                >
                <InputText v-model="form.mailing_postal_code" class="w-full" :disabled="readonly" />
              </div>
            </div>
            <div v-else class="text-sm text-surface-500">
              {{ accountAddressDisplay }}
            </div>
          </div>

          <!-- Risk Address -->
          <div class="flex flex-col gap-2 pt-2 border-t border-surface-100">
            <div class="flex items-center gap-2">
              <Checkbox
                v-model="form.risk_same_as_mailing"
                binary
                input-id="risk-same"
                :disabled="readonly"
              />
              <label for="risk-same" class="text-sm text-surface-700"
                >Risk address same as mailing address</label
              >
            </div>
            <div v-if="!form.risk_same_as_mailing" class="grid grid-cols-2 gap-4">
              <div class="flex flex-col gap-1 col-span-2">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Address Line 1</label
                >
                <InputText v-model="form.risk_address1" class="w-full" :disabled="readonly" />
              </div>
              <div class="flex flex-col gap-1 col-span-2">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Address Line 2</label
                >
                <InputText v-model="form.risk_address2" class="w-full" :disabled="readonly" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >City</label
                >
                <InputText v-model="form.risk_city" class="w-full" :disabled="readonly" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Province</label
                >
                <InputText v-model="form.risk_province" class="w-full" :disabled="readonly" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Postal Code</label
                >
                <InputText v-model="form.risk_postal_code" class="w-full" :disabled="readonly" />
              </div>
            </div>
            <div v-else class="text-sm text-surface-500">{{ resolvedMailingDisplay }}</div>
          </div>
        </div>
      </section>
    </div>
    <div v-if="!readonly">
      <Button
        :label="saveLabel ?? 'Save'"
        icon="pi pi-check"
        :loading="saving || saveLoading"
        :disabled="!modelValue && !locked && (loadingAgreements || !!agreementError)"
        @click="save"
      />
    </div>
    <slot />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Select from "primevue/select";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import DatePicker from "primevue/datepicker";
import Checkbox from "primevue/checkbox";
import Tag from "primevue/tag";
import { policiesApi, type Policy, type PolicyUpdatePayload } from "@/services/policiesApi";
import { insuranceCompaniesApi, type InsuranceCompany } from "@/services/insuranceCompaniesApi";
import { commissionsApi, type CompanyAgreement } from "@/services/commissionsApi";
import type { Account, AccountMember, PolicyInformationDraft } from "@/services/accountsApi";

const props = withDefaults(
  defineProps<{
    policy: Policy | null;
    account: Account | null;
    members?: AccountMember[];
    lineOfBusinessId: number | null;
    readonly?: boolean;
    modelValue?: PolicyInformationDraft;
    companyChoices?: { id: number; name: string }[];
    saveLabel?: string;
    saveLoading?: boolean;
    compact?: boolean;
  }>(),
  { readonly: false, compact: false },
);

const emit = defineEmits<{
  saved: [policy: Policy];
  "update:modelValue": [value: PolicyInformationDraft];
  "save-draft": [];
}>();

const toast = useToast();
const saving = ref(false);
const loadingCompanies = ref(false);
const companyOptions = ref<{ id: number; name: string }[]>([]);
const allCompanies = ref<InsuranceCompany[]>([]);
const selectedMemberIds = ref<number[]>([]);

const locked = computed(() => !!props.policy?.issued_at);
const agreementId = ref(props.policy?.commission_agreement_id ?? null);
const agreements = ref<CompanyAgreement[]>([]);
const loadingAgreements = ref(false);
const agreementError = ref("");
let agreementRequest = 0;

function eligibleAgreement(agreement: CompanyAgreement) {
  return (
    agreement.insurance_company_id === form.value.insurance_company_id &&
    agreement.line_of_business_id === props.lineOfBusinessId &&
    (!form.value.start_date ||
      (agreement.effective_date <= form.value.start_date &&
        (!agreement.end_date || agreement.end_date >= form.value.start_date)))
  );
}
const agreementOptions = computed(() => {
  const options = agreements.value
    .filter((agreement) => eligibleAgreement(agreement) || agreement.id === agreementId.value)
    .map((agreement) => ({
      id: agreement.id,
      label: `${agreement.label || `Agreement #${agreement.id}`} — ${(Number(agreement.commission_rate) * 100).toFixed(2)}%${eligibleAgreement(agreement) ? "" : " (recorded; outside current dates)"}`,
      disabled: !eligibleAgreement(agreement),
    }));
  if (agreementId.value != null && !options.some((option) => option.id === agreementId.value)) {
    options.push({
      id: agreementId.value,
      label: `Agreement #${agreementId.value} (recorded)`,
      disabled: true,
    });
  }
  return options;
});

async function loadAgreements() {
  const request = ++agreementRequest;
  agreements.value = [];
  agreementError.value = "";
  loadingAgreements.value = false;
  if (props.modelValue || !form.value.insurance_company_id || !props.lineOfBusinessId) return;
  loadingAgreements.value = true;
  try {
    const rows = await commissionsApi.getAgreements({
      insurance_company_id: form.value.insurance_company_id,
      line_of_business_id: props.lineOfBusinessId,
    });
    if (request === agreementRequest) agreements.value = rows;
  } catch {
    if (request === agreementRequest) agreementError.value = "Could not load insurance agreements.";
  } finally {
    if (request === agreementRequest) loadingAgreements.value = false;
  }
}

// Entity first, then insured only — contacts are never named insureds
const eligibleMembers = computed(() => [
  ...(props.members ?? []).filter((m) => m.member_type === "entity"),
  ...(props.members ?? []).filter((m) => m.member_type === "insured"),
]);

function toggleMember(id: number) {
  const idx = selectedMemberIds.value.indexOf(id);
  if (idx === -1) selectedMemberIds.value.push(id);
  else selectedMemberIds.value.splice(idx, 1);
}

interface FormState {
  policy_number: string;
  insurance_company_id: number | null;
  start_date: string | null;
  expiry_date: string | null;
  premium: number | null;
  mailing_same_as_account: boolean;
  mailing_address1: string | null;
  mailing_address2: string | null;
  mailing_city: string | null;
  mailing_province: string | null;
  mailing_postal_code: string | null;
  risk_same_as_mailing: boolean;
  risk_address1: string | null;
  risk_address2: string | null;
  risk_city: string | null;
  risk_province: string | null;
  risk_postal_code: string | null;
}

function fromPolicy(p: Policy | null): FormState {
  return {
    policy_number: p?.policy_number ?? "",
    insurance_company_id: p?.insurance_company_id ?? null,
    start_date: p?.start_date ?? null,
    expiry_date: p?.expiry_date ?? null,
    premium: p?.premium != null ? Number(p.premium) : null,
    mailing_same_as_account: p?.mailing_same_as_account ?? true,
    mailing_address1: p?.mailing_address1 ?? null,
    mailing_address2: p?.mailing_address2 ?? null,
    mailing_city: p?.mailing_city ?? null,
    mailing_province: p?.mailing_province ?? null,
    mailing_postal_code: p?.mailing_postal_code ?? null,
    risk_same_as_mailing: p?.risk_same_as_mailing ?? true,
    risk_address1: p?.risk_address1 ?? null,
    risk_address2: p?.risk_address2 ?? null,
    risk_city: p?.risk_city ?? null,
    risk_province: p?.risk_province ?? null,
    risk_postal_code: p?.risk_postal_code ?? null,
  };
}

const form = ref<FormState>(props.modelValue ? { ...props.modelValue } : fromPolicy(props.policy));
let syncingFromProps = false;
watch(
  () => props.modelValue,
  (value) => {
    if (!value) return;
    const { named_insured_ids, ...fields } = value;
    syncingFromProps = true;
    if (JSON.stringify(form.value) !== JSON.stringify(fields)) form.value = { ...fields };
    if (JSON.stringify(selectedMemberIds.value) !== JSON.stringify(named_insured_ids))
      selectedMemberIds.value = [...named_insured_ids];
    syncingFromProps = false;
  },
  { immediate: true, deep: true, flush: "sync" },
);
watch(
  [form, selectedMemberIds],
  () => {
    if (!props.modelValue || syncingFromProps) return;
    const value = { ...form.value, named_insured_ids: [...selectedMemberIds.value] };
    if (JSON.stringify(value) !== JSON.stringify(props.modelValue))
      emit("update:modelValue", value);
  },
  { deep: true, flush: "sync" },
);

watch(
  () => props.policy?.id,
  () => {
    if (props.modelValue) return;
    form.value = fromPolicy(props.policy);
    selectedMemberIds.value = (props.policy?.policy_insureds ?? []).map((pi) => pi.member_id);
  },
  { immediate: true },
);

watch(
  [
    () => props.policy?.id,
    () => form.value.insurance_company_id,
    () => props.lineOfBusinessId,
    () => form.value.start_date,
    () => !!props.modelValue,
  ],
  (_, previous) => {
    if (props.modelValue) return;
    agreementId.value =
      previous?.[0] === props.policy?.id ? null : (props.policy?.commission_agreement_id ?? null);
    void loadAgreements();
  },
  { immediate: true },
);

const startDateObj = computed({
  get: () => (form.value.start_date ? new Date(`${form.value.start_date}T00:00:00`) : null),
  set: (d: Date | null) => {
    form.value.start_date = d ? toIso(d) : null;
  },
});
const expiryDateObj = computed({
  get: () => (form.value.expiry_date ? new Date(`${form.value.expiry_date}T00:00:00`) : null),
  set: (d: Date | null) => {
    form.value.expiry_date = d ? toIso(d) : null;
  },
});
function toIso(d: Date) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

const accountAddressDisplay = computed(() => {
  const a = props.account;
  if (!a) return "—";
  const parts = [
    a.address1,
    a.address2,
    [a.city, a.province].filter(Boolean).join(", "),
    a.postal_code,
  ].filter(Boolean);
  return parts.length ? parts.join(" · ") : "No address on file for this account.";
});

const resolvedMailingDisplay = computed(() => {
  if (!form.value.mailing_same_as_account) {
    const parts = [
      form.value.mailing_address1,
      form.value.mailing_address2,
      [form.value.mailing_city, form.value.mailing_province].filter(Boolean).join(", "),
      form.value.mailing_postal_code,
    ].filter(Boolean);
    return parts.length ? parts.join(" · ") : "—";
  }
  return accountAddressDisplay.value;
});

async function loadCompanies() {
  if (props.companyChoices) {
    companyOptions.value = props.companyChoices;
    return;
  }
  loadingCompanies.value = true;
  try {
    allCompanies.value = await insuranceCompaniesApi.list();
    if (props.lineOfBusinessId) {
      const agreements = await commissionsApi.getAgreements({
        line_of_business_id: props.lineOfBusinessId,
        is_active: true,
      });
      const allowedIds = new Set(agreements.map((a) => a.insurance_company_id));
      // Always keep the currently-assigned company visible even if it has no active agreement
      if (form.value.insurance_company_id) allowedIds.add(form.value.insurance_company_id);
      companyOptions.value =
        allowedIds.size > 0
          ? allCompanies.value.filter((c) => allowedIds.has(c.id))
          : allCompanies.value;
    } else {
      companyOptions.value = allCompanies.value;
    }
  } catch {
    companyOptions.value = [];
  } finally {
    loadingCompanies.value = false;
  }
}

watch(() => [props.lineOfBusinessId, props.companyChoices], loadCompanies, { immediate: true });

async function save() {
  if (props.modelValue) {
    emit("save-draft");
    return;
  }
  if (!props.policy || props.readonly) return;
  const agreementChanged =
    agreementId.value !== props.policy.commission_agreement_id ||
    form.value.insurance_company_id !== props.policy.insurance_company_id ||
    form.value.start_date !== props.policy.start_date;
  const selectedAgreement = agreements.value.find(
    (agreement) => agreement.id === agreementId.value && eligibleAgreement(agreement),
  );
  if (
    !locked.value &&
    (loadingAgreements.value ||
      agreementError.value ||
      (agreementChanged && agreementId.value != null && !selectedAgreement))
  ) {
    toast.add({
      severity: "error",
      summary: "Review the insurance agreement before saving.",
      life: 4000,
    });
    return;
  }
  saving.value = true;
  try {
    const payload: PolicyUpdatePayload = {
      policy_number: form.value.policy_number,
      mailing_same_as_account: form.value.mailing_same_as_account,
      mailing_address1: form.value.mailing_same_as_account ? null : form.value.mailing_address1,
      mailing_address2: form.value.mailing_same_as_account ? null : form.value.mailing_address2,
      mailing_city: form.value.mailing_same_as_account ? null : form.value.mailing_city,
      mailing_province: form.value.mailing_same_as_account ? null : form.value.mailing_province,
      mailing_postal_code: form.value.mailing_same_as_account
        ? null
        : form.value.mailing_postal_code,
      risk_same_as_mailing: form.value.risk_same_as_mailing,
      risk_address1: form.value.risk_same_as_mailing ? null : form.value.risk_address1,
      risk_address2: form.value.risk_same_as_mailing ? null : form.value.risk_address2,
      risk_city: form.value.risk_same_as_mailing ? null : form.value.risk_city,
      risk_province: form.value.risk_same_as_mailing ? null : form.value.risk_province,
      risk_postal_code: form.value.risk_same_as_mailing ? null : form.value.risk_postal_code,
      version: props.policy.version,
    };
    if (!locked.value) {
      payload.insurance_company_id = form.value.insurance_company_id;
      if (agreementChanged) {
        payload.commission_agreement_id = selectedAgreement?.id ?? null;
        payload.commission_rate = selectedAgreement
          ? Number(selectedAgreement.commission_rate)
          : null;
      }
      payload.start_date = form.value.start_date;
      payload.expiry_date = form.value.expiry_date;
      payload.premium = form.value.premium;
    }

    const updatedPolicy = await policiesApi.update(props.policy.id, payload);
    const insuredsResult = await policiesApi.setInsureds(
      props.policy.id,
      selectedMemberIds.value,
      updatedPolicy.version,
    );
    if (insuredsResult.failed.length > 0) {
      toast.add({
        severity: "warn",
        summary: `${insuredsResult.failed.length} named insured(s) could not be saved.`,
        life: 4000,
      });
    }
    const refreshed = await policiesApi.get(props.policy.id);
    emit("saved", refreshed);
    toast.add({ severity: "success", summary: "Policy information saved", life: 3000 });
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response
      ?.data;
    toast.add({
      severity: "error",
      summary: resp?.error ?? resp?.message ?? "Failed to save policy information",
      life: 5000,
    });
  } finally {
    saving.value = false;
  }
}

const draftStartDate = computed(() => form.value.start_date);
defineExpose({ save, draftStartDate });
</script>

<style scoped>
.policy-information-panel {
  max-width: 48rem;
}
.policy-information-columns,
.policy-details-fields,
.policy-address-fields {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}
.policy-information-compact {
  max-width: none;
  padding: 1rem;
  background: var(--p-surface-50);
}
.policy-information-compact .policy-information-columns {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  grid-template-areas: "details" "insureds" "addresses";
  align-items: start;
  gap: 1.5rem;
}
.policy-information-compact .policy-details-pane {
  grid-area: details;
}
.policy-information-compact .policy-people-pane {
  grid-area: insureds;
}
.policy-information-compact .policy-address-pane {
  grid-area: addresses;
}
.policy-information-compact .policy-details-fields,
.policy-information-compact .policy-insured-fields,
.policy-information-compact .policy-address-fields {
  min-width: 0;
  gap: 0;
  border: 1px solid var(--p-surface-200);
  border-radius: 6px;
  background: var(--p-content-background);
}
.policy-information-compact .policy-insured-fields,
.policy-information-compact .policy-address-fields {
  padding: 0.65rem;
}
.policy-information-compact .policy-field-row,
.policy-information-compact .policy-agreement-field :deep(.flex-col),
.policy-information-compact .policy-address-fields .grid > div {
  display: grid;
  grid-template-columns: minmax(0, 40%) minmax(0, 1fr);
  align-items: center;
  gap: 0.75rem;
  min-width: 0;
  max-width: none;
  min-height: 38px;
  padding: 0.4rem 0.65rem;
  border-bottom: 1px solid var(--p-surface-100);
}
.policy-information-compact .policy-field-row > label,
.policy-information-compact .policy-agreement-field :deep(label),
.policy-information-compact .policy-address-fields .grid label {
  margin: 0;
  font-size: 0.8rem;
  font-weight: 400;
  text-transform: none;
  letter-spacing: 0;
  color: var(--p-surface-700);
}
.policy-information-compact .policy-field-row > p,
.policy-information-compact .policy-agreement-field :deep(p),
.policy-information-compact .policy-agreement-field :deep(.p-message),
.policy-information-compact .policy-agreement-field :deep(button) {
  grid-column: 1 / -1;
}
.policy-information-compact .policy-date-fields {
  display: contents;
}
.policy-information-compact .policy-details-fields > :last-child {
  border-bottom: 0;
}
.policy-information-compact .policy-address-fields > div {
  padding-block: 0.65rem;
}
.policy-information-compact .policy-address-fields > div:first-child {
  padding-top: 0;
  border-top: 0;
}
.policy-information-compact .policy-address-fields > div:last-child {
  padding-bottom: 0;
}
.policy-information-compact .policy-address-fields .grid {
  display: flex;
  flex-direction: column;
  gap: 0;
}
.policy-information-compact :deep(.p-inputtext),
.policy-information-compact :deep(.p-select-label) {
  min-width: 0;
  padding: 0.3rem 0.45rem;
  font-size: 0.8rem;
}
.policy-information-compact :deep(.p-inputnumber),
.policy-information-compact :deep(.p-datepicker) {
  min-width: 0;
  width: 100%;
}
.policy-information-compact :deep(.p-select-dropdown) {
  width: 1.8rem;
}
@media (min-width: 1280px) {
  .policy-information-compact .policy-information-columns {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    grid-template-areas: "details insureds" "details addresses";
  }
}
</style>
