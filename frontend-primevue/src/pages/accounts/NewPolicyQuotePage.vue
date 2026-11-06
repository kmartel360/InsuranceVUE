<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import Button from "primevue/button";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import Select from "primevue/select";
import { useToast } from "primevue/usetoast";
import PolicyInformationPanel from "@/components/policies/PolicyInformationPanel.vue";
import { accountsApi, type Account, type AccountMember, type PolicyInformationDraft } from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import { policiesApi, type PolicyCreatePayload } from "@/services/policiesApi";
import { commissionsApi, type CompanyAgreement, type LineOfBusiness } from "@/services/commissionsApi";
import { useTabStore } from "@/stores/tabs";

const props = defineProps<{ customerCode: string; lineOfBusinessId: string }>();
const route = useRoute();
const router = useRouter();
const tabStore = useTabStore();
const toast = useToast();
const pageKey = route.fullPath;
const requestedReturn = typeof route.query.returnTo === "string" ? route.query.returnTo : "";
const resolvedReturn = requestedReturn.startsWith("/accounts/") ? router.resolve(requestedReturn) : null;
const returnTo = resolvedReturn?.name === "account-detail" && resolvedReturn.params.id === props.customerCode
  ? requestedReturn
  : `/accounts/${encodeURIComponent(props.customerCode)}?tab=quotes`;
const account = ref<Account | null>(null);
const members = ref<AccountMember[]>([]);
const lineOfBusiness = ref<LineOfBusiness | null>(null);
const quote = ref<PolicyInformationDraft | null>(null);
const loading = ref(true);
const saving = ref(false);
const pageError = ref("");
const optionError = ref("");
const loadingAgreements = ref(false);
const agreementId = ref<number | null>(null);
const agreements = ref<CompanyAgreement[]>([]);
let agreementRequest = 0;

const selectedAgreement = computed(() => agreements.value.find((row) => row.id === agreementId.value) ?? null);
const agreementOptions = computed(() => agreements.value.map((row) => ({
  value: row.id,
  label: `${row.label || "Commission agreement"} — ${(Number(row.commission_rate) * 100).toFixed(2)}%${row.effective_date ? ` · from ${row.effective_date}` : ""}`,
})));

function emptyQuote(): PolicyInformationDraft {
  const start = new Date();
  const expiry = new Date(start);
  expiry.setFullYear(expiry.getFullYear() + 1);
  const iso = (value: Date) => `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, "0")}-${String(value.getDate()).padStart(2, "0")}`;
  return {
    policy_number: "",
    billing_type: "company_bill",
    insurance_company_id: null,
    start_date: iso(start),
    expiry_date: iso(expiry),
    premium: null,
    named_insured_ids: [],
    mailing_same_as_account: true,
    mailing_address1: null,
    mailing_address2: null,
    mailing_city: null,
    mailing_province: null,
    mailing_postal_code: null,
    risk_same_as_mailing: true,
    risk_address1: null,
    risk_address2: null,
    risk_city: null,
    risk_province: null,
    risk_postal_code: null,
  };
}

async function load() {
  loading.value = true;
  pageError.value = "";
  try {
    const id = Number(props.lineOfBusinessId);
    if (!Number.isSafeInteger(id) || id < 1) throw new Error("Choose a valid line of business.");
    const [loadedAccount, loadedMembers, lobs] = await Promise.all([
      accountsApi.get(props.customerCode),
      membersApi.listForAccount(props.customerCode),
      commissionsApi.getLinesOfBusiness(),
    ]);
    const selected = lobs.find((row) => row.id === id);
    if (!selected) throw new Error("This line of business is unavailable. Return and choose another.");
    account.value = loadedAccount;
    members.value = loadedMembers;
    lineOfBusiness.value = selected;
    const initial = emptyQuote();
    initial.named_insured_ids = loadedMembers
      .filter((member) => member.member_type === "entity" || member.member_type === "insured")
      .map((member) => member.id);
    quote.value = initial;
    tabStore.setTitle(pageKey, `New ${selected.name} Quote · ${loadedAccount.name}`);
  } catch (error) {
    const response = error as { response?: { data?: { message?: string } } };
    pageError.value = response.response?.data?.message ?? (error instanceof Error ? error.message : "Could not load quote details.");
  } finally {
    loading.value = false;
  }
}

async function loadAgreements() {
  const requestId = ++agreementRequest;
  const companyId = quote.value?.insurance_company_id;
  const lobId = lineOfBusiness.value?.id;
  const effective = quote.value?.start_date;
  agreements.value = [];
  if (!companyId || !lobId) {
    agreementId.value = null;
    return;
  }
  loadingAgreements.value = true;
  optionError.value = "";
  try {
    const rows = await commissionsApi.getAgreements({
      insurance_company_id: companyId,
      line_of_business_id: lobId,
      is_active: true,
    });
    if (requestId !== agreementRequest) return;
    agreements.value = rows.filter((row) =>
      (!effective || row.effective_date <= effective) && (!row.end_date || row.end_date >= effective!),
    );
    agreementId.value = agreements.value.length === 1 ? agreements.value[0]!.id : null;
  } catch (error) {
    const response = error as { response?: { data?: { message?: string } } };
    optionError.value = response.response?.data?.message ?? "Could not load commission agreements.";
  } finally {
    if (requestId === agreementRequest) loadingAgreements.value = false;
  }
}

watch(
  () => [quote.value?.insurance_company_id, quote.value?.start_date, lineOfBusiness.value?.id],
  () => void loadAgreements(),
);

async function saveQuote() {
  if (!account.value || !quote.value || !lineOfBusiness.value) return;
  const draft = quote.value;
  if (!draft.policy_number.trim()) {
    pageError.value = "Policy number is required.";
    return;
  }
  if (!draft.insurance_company_id) {
    pageError.value = "Select an insurance company on the Policy Information page.";
    return;
  }
  if (!draft.start_date || !draft.expiry_date || draft.expiry_date <= draft.start_date) {
    pageError.value = "Enter a valid policy term; expiry must be after the effective date.";
    return;
  }
  if (agreementId.value && !selectedAgreement.value) {
    pageError.value = "The selected commission agreement is no longer available. Reload the agreements and review.";
    return;
  }
  saving.value = true;
  pageError.value = "";
  try {
    const payload: PolicyCreatePayload = {
      client_customer_code: props.customerCode,
      policy_number: draft.policy_number.trim(),
      billing_type: draft.billing_type,
      insurance_company_id: draft.insurance_company_id,
      line_of_business_id: lineOfBusiness.value.id,
      start_date: draft.start_date,
      expiry_date: draft.expiry_date,
      premium: draft.premium,
      commission_agreement_id: selectedAgreement.value?.id ?? null,
      commission_rate: selectedAgreement.value ? Number(selectedAgreement.value.commission_rate) : null,
      named_insured_ids: [...draft.named_insured_ids],
      mailing_same_as_account: draft.mailing_same_as_account,
      mailing_address1: draft.mailing_address1,
      mailing_address2: draft.mailing_address2,
      mailing_city: draft.mailing_city,
      mailing_province: draft.mailing_province,
      mailing_postal_code: draft.mailing_postal_code,
      risk_same_as_mailing: draft.risk_same_as_mailing,
      risk_address1: draft.risk_address1,
      risk_address2: draft.risk_address2,
      risk_city: draft.risk_city,
      risk_province: draft.risk_province,
      risk_postal_code: draft.risk_postal_code,
    };
    await policiesApi.create(payload);
    toast.add({ severity: "success", summary: "Quote created", detail: "The quote is ready to review.", life: 3500 });
    await returnToAccount();
  } catch (error) {
    const response = error as { response?: { data?: { error?: string; message?: string } } };
    pageError.value = response.response?.data?.message ?? response.response?.data?.error ?? (error instanceof Error ? error.message : "Could not create quote.");
  } finally {
    saving.value = false;
  }
}

async function returnToAccount() {
  await router.push(returnTo);
  tabStore.close(pageKey);
}

onMounted(load);
</script>

<template>
  <main class="mx-auto max-w-6xl p-4 md:p-5">
    <header class="mb-5 flex flex-wrap items-start justify-between gap-4">
      <div class="flex items-center gap-3">
        <Button icon="pi pi-arrow-left" text rounded severity="secondary" aria-label="Back to account" :disabled="saving" @click="returnToAccount" />
        <div>
          <h2 class="m-0 text-2xl font-bold text-surface-900">New Quote</h2>
          <p class="m-0 mt-0.5 text-sm text-surface-500">
            {{ account?.name ?? customerCode }}<span v-if="lineOfBusiness"> · {{ lineOfBusiness.name }}</span>
          </p>
        </div>
      </div>
    </header>

    <Message v-if="pageError" severity="error" :closable="false" class="mb-4">{{ pageError }}</Message>
    <div v-if="loading" class="space-y-4">
      <Skeleton height="3rem" />
      <Skeleton height="24rem" />
    </div>
    <Tabs v-else-if="quote && lineOfBusiness" value="policy-information">
      <TabList><Tab value="policy-information">Policy Information</Tab></TabList>
      <TabPanels>
        <TabPanel value="policy-information" class="pt-4">
          <PolicyInformationPanel
            v-model="quote"
            :policy="null"
            :account="account"
            :members="members"
            :line-of-business-id="lineOfBusiness.id"
            save-label="Save Quote"
            :save-loading="saving"
            @save-draft="saveQuote"
          >
            <div class="mt-1 flex flex-col gap-1.5">
              <label for="quote-commission-agreement" class="text-xs font-semibold uppercase tracking-wider text-surface-500">
                Commission Agreement
              </label>
              <Select
                id="quote-commission-agreement"
                v-model="agreementId"
                :options="agreementOptions"
                option-label="label"
                option-value="value"
                placeholder="Select agreement (optional)"
                :loading="loadingAgreements"
                :disabled="!quote.insurance_company_id || loadingAgreements || saving"
                class="w-full"
              />
              <Message v-if="optionError" severity="error" :closable="false">{{ optionError }}</Message>
              <p v-else-if="quote.insurance_company_id && !loadingAgreements && !agreementOptions.length" class="m-0 text-sm text-amber-700">
                No active agreement matches this insurer, line of business, and effective date. You can still save the quote and resolve commission before issue.
              </p>
            </div>
          </PolicyInformationPanel>
        </TabPanel>
      </TabPanels>
    </Tabs>
  </main>
</template>
