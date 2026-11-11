<script setup lang="ts">
import { computed, onActivated, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import Button from "primevue/button";
import DatePicker from "primevue/datepicker";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import MultiSelect from "primevue/multiselect";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import Textarea from "primevue/textarea";
import { accountsApi, type Account, type AccountMember } from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import {
  policyRewriteApi,
  type PolicyRewriteAgreementOption,
  type PolicyRewriteFormBundle,
  type PolicyRewriteFormContract,
  type PolicyRewriteQuote,
  type PolicyRewriteQuoteOptions,
} from "@/services/policyRewriteApi";
import { useTabStore } from "@/stores/tabs";
import PolicyRewriteCoverageFormEditor from "../components/PolicyRewriteCoverageFormEditor.vue";

const props = defineProps<{ customerCode: string; quoteId?: string }>();
const route = useRoute();
const router = useRouter();
const tabs = useTabStore();
const pageKey = route.fullPath;
const requestedReturn = typeof route.query.returnTo === "string" ? route.query.returnTo : "";
const resolvedReturn = requestedReturn.startsWith("/accounts/")
  ? router.resolve(requestedReturn)
  : null;
const returnTo =
  resolvedReturn?.name === "account-detail" && resolvedReturn.params.id === props.customerCode
    ? requestedReturn
    : `/accounts/${encodeURIComponent(props.customerCode)}?tab=quotes`;

const account = ref<Account | null>(null);
const members = ref<AccountMember[]>([]);
const quote = ref<PolicyRewriteQuote<PolicyRewriteFormContract> | null>(null);
const options = ref<PolicyRewriteQuoteOptions | null>(null);
const bundle = ref<PolicyRewriteFormBundle | null>(null);
const contract = ref<PolicyRewriteFormContract | null>(null);
const lineOfBusinessId = ref<number | null>(null);
const agreementId = ref<number | null>(null);
const startDate = ref<Date>(new Date());
const expiryDate = ref<Date>(new Date());
const policyNumber = ref("");
const premium = ref<number | null>(null);
const namedInsuredIds = ref<number[]>([]);
const notes = ref("");
const loading = ref(true);
const saving = ref(false);
const error = ref("");
const formError = ref("");
let completed = false;
let formRequest = 0;

const agreements = computed(() => options.value?.agreements ?? []);
const selectedAgreement = computed<PolicyRewriteAgreementOption | null>(
  () => agreements.value.find((item) => item.id === agreementId.value) ?? null,
);
const lineOptions = computed(() => options.value?.lines_of_business ?? []);
const insuredOptions = computed(() =>
  members.value.map((member) => ({
    id: member.id,
    label:
      member.company_name ||
      [member.first_name, member.last_name].filter(Boolean).join(" ") ||
      `Member ${member.id}`,
  })),
);
const agreementOptions = computed(() =>
  agreements.value
    .filter((agreement) => agreement.line_of_business_id === lineOfBusinessId.value)
    .map((agreement) => ({
      ...agreement,
      display: `${agreement.insurance_company_name ?? "Insurer"} · ${agreement.label ?? "Agreement"} · ${(agreement.commission_rate * 100).toFixed(2)}%${agreement.eligible ? "" : " · unavailable"}`,
    })),
);

function dateToIso(value: Date | null) {
  if (!value || Number.isNaN(value.getTime())) return "";
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}
function isoToDate(value: string) {
  const [year, month, day] = value.split("-").map(Number);
  return new Date(year, month - 1, day);
}
function today() {
  const now = new Date();
  return new Date(now.getFullYear(), now.getMonth(), now.getDate());
}
function oneYearAfter(date: Date) {
  const result = new Date(date);
  result.setFullYear(result.getFullYear() + 1);
  return result;
}
function emptyContract(form: PolicyRewriteFormBundle["form"]): PolicyRewriteFormContract {
  return {
    schema_version: 1,
    form_id: form.id,
    form_version: form.version,
    policy_answers: {},
    policy_specialty_pages: [],
    locations: [
      {
        location_id: crypto.randomUUID(),
        address: {
          address1: null,
          address2: null,
          city: null,
          province: null,
          postal_code: null,
        },
        answers: {},
        specialty_pages: [],
      },
    ],
  };
}
async function loadOptions(forDate: Date) {
  options.value = await policyRewriteApi.quoteOptions(
    props.customerCode,
    dateToIso(forDate),
    "form",
  );
  const matching = agreements.value.find(
    (item) => item.id === agreementId.value && item.line_of_business_id === lineOfBusinessId.value,
  );
  if (!matching) {
    agreementId.value =
      agreements.value.find(
        (item) => item.line_of_business_id === lineOfBusinessId.value && item.eligible,
      )?.id ?? null;
  }
}
async function loadLineForm(lineId: number) {
  const request = ++formRequest;
  bundle.value = null;
  contract.value = null;
  formError.value = "";
  try {
    const loaded = await policyRewriteApi.getLineCoverageForm(props.customerCode, lineId);
    if (request !== formRequest) return;
    bundle.value = loaded;
    contract.value = loaded.contract_data ?? emptyContract(loaded.form);
  } catch (cause) {
    if (request !== formRequest) return;
    const response = cause as { response?: { data?: { message?: string } } };
    formError.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "The assigned form could not be loaded.");
  }
}
async function load() {
  loading.value = true;
  error.value = "";
  try {
    const quoteId = props.quoteId == null ? null : Number(props.quoteId);
    if (quoteId != null && (!Number.isSafeInteger(quoteId) || quoteId < 1)) {
      throw new Error("This policy quote link is invalid.");
    }
    const [loadedAccount, loadedMembers] = await Promise.all([
      accountsApi.get(props.customerCode),
      membersApi.listForAccount(props.customerCode),
    ]);
    account.value = loadedAccount;
    members.value = loadedMembers;
    if (quoteId === null) {
      if (!loadedAccount.policy_rewrite_available) {
        throw new Error(
          "Starting a Coverage Builder Rewrite quote requires account enrollment and the global policy-rewrite switch.",
        );
      }
      const start = today();
      startDate.value = start;
      expiryDate.value = oneYearAfter(start);
      quote.value = null;
      await loadOptions(start);
      bundle.value = null;
      contract.value = null;
    } else {
      const [loadedQuote, formBundle] = await Promise.all([
        policyRewriteApi.getQuote<PolicyRewriteFormContract>(props.customerCode, quoteId),
        policyRewriteApi.getQuoteCoverageForm(quoteId),
      ]);
      if (loadedQuote.contract_type !== "form") {
        throw new Error("This quote does not use a Coverage Builder Rewrite form.");
      }
      if (loadedQuote.status !== "quote") {
        throw new Error("Only unissued Coverage Builder Rewrite quotes can be edited.");
      }
      quote.value = loadedQuote;
      bundle.value = formBundle;
      contract.value = formBundle.contract_data ?? loadedQuote.contract_data;
      lineOfBusinessId.value = loadedQuote.line_of_business_id;
      agreementId.value = loadedQuote.commission_agreement_id;
      startDate.value = isoToDate(loadedQuote.start_date);
      expiryDate.value = isoToDate(loadedQuote.expiry_date);
      policyNumber.value = loadedQuote.policy_number ?? "";
      premium.value = loadedQuote.premium;
      namedInsuredIds.value = loadedQuote.named_insureds.map((row) => row.member_id);
      notes.value = loadedQuote.notes ?? "";
      await loadOptions(startDate.value);
    }
    tabs.setTitle(pageKey, `${quote.value ? "Edit" : "New"} Commercial Quote · ${loadedAccount.name}`);
  } catch (cause) {
    const response = cause as { response?: { data?: { message?: string } } };
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not load the policy quote workspace.");
  } finally {
    loading.value = false;
  }
}
async function lineChanged(id: number | null) {
  lineOfBusinessId.value = id;
  if (id == null) {
    formRequest += 1;
    bundle.value = null;
    contract.value = null;
    return;
  }
  await loadLineForm(id);
}
async function startDateChanged(
  value: Date | Date[] | (Date | null)[] | null | undefined,
) {
  if (!(value instanceof Date) || Number.isNaN(value.getTime())) return;
  startDate.value = value;
  if (!expiryDate.value || expiryDate.value <= value) expiryDate.value = oneYearAfter(value);
  try {
    await loadOptions(value);
  } catch (cause) {
    const response = cause as { response?: { data?: { message?: string } } };
    formError.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Quote options could not be refreshed.");
  }
}
function payload() {
  const selected = selectedAgreement.value;
  if (!selected || !lineOfBusinessId.value || !contract.value) return null;
  return {
    insurance_company_id: selected.insurance_company_id,
    line_of_business_id: lineOfBusinessId.value,
    commission_agreement_id: selected.id,
    start_date: dateToIso(startDate.value),
    expiry_date: dateToIso(expiryDate.value),
    named_insured_ids: namedInsuredIds.value,
    contract_data: contract.value,
    policy_number: policyNumber.value.trim() || null,
    premium: premium.value,
    notes: notes.value.trim() || null,
  };
}
async function save() {
  error.value = "";
  formError.value = "";
  const data = payload();
  if (!data) {
    formError.value = "Choose a line, an eligible insurer agreement, and load its form.";
    return;
  }
  if (namedInsuredIds.value.length === 0) {
    formError.value = "Select at least one named insured.";
    return;
  }
  saving.value = true;
  try {
    if (quote.value) {
      await policyRewriteApi.updateQuote(props.customerCode, quote.value.id, {
        ...data,
        version: quote.value.version,
      });
    } else {
      await policyRewriteApi.createQuote(props.customerCode, data);
    }
    await returnToAccount();
  } catch (cause) {
    const response = cause as { response?: { data?: { message?: string } } };
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "The quote could not be saved.");
  } finally {
    saving.value = false;
  }
}
async function returnToAccount() {
  completed = true;
  await router.push(returnTo);
  tabs.close(pageKey);
}

onMounted(() => void load());
onActivated(() => {
  if (completed) void load();
});
</script>

<template>
  <div class="space-y-5">
    <div v-if="loading" class="space-y-4" role="status" aria-label="Loading commercial quote">
      <Skeleton height="3rem" />
      <Skeleton height="22rem" />
    </div>
    <div v-else-if="error" class="space-y-3">
      <Message severity="error" :closable="false">{{ error }}</Message>
      <div class="flex flex-wrap gap-2">
        <Button label="Back to quotes" severity="secondary" @click="returnToAccount" />
        <Button label="Retry" icon="pi pi-refresh" severity="secondary" @click="load" />
      </div>
    </div>
    <template v-else-if="account">
      <header class="flex items-start gap-3">
        <Button
          icon="pi pi-arrow-left"
          aria-label="Back to account quotes"
          text
          rounded
          severity="secondary"
          size="small"
          :disabled="saving"
          @click="returnToAccount"
        />
        <div>
          <h2 class="text-2xl font-bold text-surface-900 m-0">
            {{ quote ? "Edit Commercial Quote" : "New Commercial Quote" }}
          </h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            Coverage Builder Rewrite · {{ account.name }}
          </p>
        </div>
      </header>

      <Message v-if="formError" severity="error" :closable="false">{{ formError }}</Message>

      <section class="rounded-lg border border-surface-200 p-4 sm:p-5" aria-labelledby="quote-title">
        <h3 id="quote-title" class="text-base font-semibold text-surface-900 m-0 mb-4">
          Policy and insurer
        </h3>
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div class="flex flex-col gap-1">
            <label for="rewrite-form-line" class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Line of business</label
            >
            <Select
              input-id="rewrite-form-line"
              :model-value="lineOfBusinessId"
              :options="lineOptions"
              option-label="name"
              option-value="id"
              placeholder="Choose a line"
              class="w-full"
              @update:model-value="lineChanged"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label for="rewrite-form-agreement" class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Insurer agreement</label
            >
            <Select
              input-id="rewrite-form-agreement"
              v-model="agreementId"
              :options="agreementOptions"
              option-label="display"
              option-value="id"
              placeholder="Choose an eligible agreement"
              class="w-full"
            />
            <small v-if="selectedAgreement && !selectedAgreement.eligible" class="text-red-600">
              {{ selectedAgreement.eligibility_error }}
            </small>
          </div>
          <div class="flex flex-col gap-1">
            <label for="rewrite-form-number" class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Policy number</label
            >
            <InputText id="rewrite-form-number" v-model="policyNumber" class="w-full" />
          </div>
          <div class="flex flex-col gap-1">
            <label for="rewrite-form-start" class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Effective date</label
            >
            <DatePicker
              input-id="rewrite-form-start"
              :model-value="startDate"
              date-format="yy-mm-dd"
              class="w-full"
              @update:model-value="startDateChanged"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label for="rewrite-form-expiry" class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Expiry date</label
            >
            <DatePicker
              input-id="rewrite-form-expiry"
              v-model="expiryDate"
              date-format="yy-mm-dd"
              class="w-full"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label for="rewrite-form-premium" class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Total policy premium</label
            >
            <InputNumber
              input-id="rewrite-form-premium"
              v-model="premium"
              mode="currency"
              currency="CAD"
              locale="en-CA"
              :min="0"
              class="w-full"
            />
          </div>
          <div class="flex flex-col gap-1 sm:col-span-2 lg:col-span-3">
            <label for="rewrite-form-insureds" class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Named insureds</label
            >
            <MultiSelect
              input-id="rewrite-form-insureds"
              v-model="namedInsuredIds"
              :options="insuredOptions"
              option-label="label"
              option-value="id"
              placeholder="Select one or more named insureds"
              display="chip"
              class="w-full"
            />
          </div>
          <div class="flex flex-col gap-1 sm:col-span-2 lg:col-span-3">
            <label for="rewrite-form-notes" class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Internal notes</label
            >
            <Textarea id="rewrite-form-notes" v-model="notes" rows="3" class="w-full" />
          </div>
        </div>
      </section>

      <PolicyRewriteCoverageFormEditor
        v-if="bundle && contract"
        v-model="contract"
        :form="bundle.form"
        :source-context="bundle.source_context"
      />
      <Message v-else-if="lineOfBusinessId && !formError" severity="info" :closable="false">
        Loading the published form…
      </Message>

      <div class="flex flex-wrap justify-end gap-2">
        <Button label="Cancel" severity="secondary" :disabled="saving" @click="returnToAccount" />
        <Button
          label="Save quote"
          icon="pi pi-check"
          :loading="saving"
          :disabled="!bundle || !contract || !selectedAgreement?.eligible"
          @click="save"
        />
      </div>
    </template>
  </div>
</template>
