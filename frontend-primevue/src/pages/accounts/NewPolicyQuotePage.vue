<script setup lang="ts">
import { computed, onActivated, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import Button from "primevue/button";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import Select from "primevue/select";
import { useToast } from "primevue/usetoast";
import PolicyInformationPanel from "@/components/policies/PolicyInformationPanel.vue";
import AutoPolicyWorkspace from "@/modules/auto-policy/components/AutoPolicyWorkspace.vue";
import MemberFinderDialog from "@/components/members/MemberFinderDialog.vue";
import { useAutoCoverageCatalogue } from "@/modules/auto-policy/composables/useAutoCoverageCatalogue";
import { useAddDriverViaMemberFinder } from "@/modules/auto-policy/composables/useAddDriverViaMemberFinder";
import { autoApi, newVehicle, type AutoVehicle, type AutoDriver } from "@/services/autoPolicyApi";
import {
  newCatalogueCoverages,
  catalogueCoverageErrors,
} from "@/services/autoCoverageCompatibility";
import {
  removeVehicleAssignments,
  validateDriverAssignments,
} from "@/services/autoDriverAssignments";
import {
  accountsApi,
  type Account,
  type AccountMember,
  type PolicyInformationDraft,
} from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import { policiesApi, type Policy, type PolicyCreatePayload } from "@/services/policiesApi";
import {
  commissionsApi,
  type CompanyAgreement,
  type LineOfBusiness,
} from "@/services/commissionsApi";
import { useTabStore } from "@/stores/tabs";

const props = defineProps<{ customerCode: string; lineOfBusinessId: string }>();
const route = useRoute();
const router = useRouter();
const tabStore = useTabStore();
const toast = useToast();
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
let completed = false;
const activeTab = ref("policy-information");
const vehicles = ref<AutoVehicle[]>([]);
const drivers = ref<AutoDriver[]>([]);
const createdPolicy = ref<Policy | null>(null);
const isAuto = computed(
  () =>
    lineOfBusiness.value?.coverage_type === "auto" ||
    (!lineOfBusiness.value?.coverage_type &&
      /auto|fleet|garage/i.test(lineOfBusiness.value?.name ?? "")),
);
const {
  catalogue,
  loading: loadingCatalogue,
  error: catalogueError,
  retry: retryCatalogue,
} = useAutoCoverageCatalogue(() => (isAuto.value ? (quote.value?.start_date ?? "") : ""));
const { showFinder, openFinder, onMemberSelected } = useAddDriverViaMemberFinder((driver) =>
  drivers.value.push(driver),
);

function addVehicle() {
  if (!catalogue.value) {
    pageError.value = "Load the coverage catalogue before adding a vehicle.";
    return;
  }
  const vehicle = newVehicle();
  vehicle.coverages = newCatalogueCoverages(catalogue.value, vehicle.ownership);
  vehicles.value.push(vehicle);
}

function removeVehicle(index: number) {
  const key = vehicles.value[index]?.vehicle_uuid;
  if (key) drivers.value = removeVehicleAssignments(drivers.value, vehicles.value, key);
  vehicles.value.splice(index, 1);
}

async function saveAutoAssets() {
  if (!createdPolicy.value) return;
  const autoPolicyId =
    createdPolicy.value.auto_policy_id ?? (await autoApi.convertLegacy(createdPolicy.value.id)).id;
  createdPolicy.value.auto_policy_id = autoPolicyId;
  await autoApi.updateAssets(autoPolicyId, vehicles.value, drivers.value);
}

const selectedAgreement = computed(
  () => agreements.value.find((row) => row.id === agreementId.value) ?? null,
);
const agreementOptions = computed(() =>
  agreements.value.map((row) => ({
    value: row.id,
    label: `${row.label || "Commission agreement"} — ${(Number(row.commission_rate) * 100).toFixed(2)}%${row.effective_date ? ` · from ${row.effective_date}` : ""}`,
  })),
);

function emptyQuote(): PolicyInformationDraft {
  const start = new Date();
  const expiry = new Date(start);
  expiry.setFullYear(expiry.getFullYear() + 1);
  const iso = (value: Date) =>
    `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, "0")}-${String(value.getDate()).padStart(2, "0")}`;
  return {
    policy_number: "",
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
  quote.value = null;
  vehicles.value = [];
  drivers.value = [];
  createdPolicy.value = null;
  activeTab.value = "policy-information";
  agreementId.value = null;
  agreements.value = [];
  completed = false;
  try {
    const id = Number(props.lineOfBusinessId);
    if (!Number.isSafeInteger(id) || id < 1) throw new Error("Choose a valid line of business.");
    const [loadedAccount, loadedMembers, lobs] = await Promise.all([
      accountsApi.get(props.customerCode),
      membersApi.listForAccount(props.customerCode),
      commissionsApi.getLinesOfBusiness(),
    ]);
    const selected = lobs.find((row) => row.id === id);
    if (!selected)
      throw new Error("This line of business is unavailable. Return and choose another.");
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
    pageError.value =
      response.response?.data?.message ??
      (error instanceof Error ? error.message : "Could not load quote details.");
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
  agreementId.value = null;
  loadingAgreements.value = false;
  optionError.value = "";
  if (!companyId || !lobId) {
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
    agreements.value = rows.filter(
      (row) =>
        (!effective || row.effective_date <= effective) &&
        (!row.end_date || row.end_date >= effective!),
    );
    agreementId.value = agreements.value.length === 1 ? agreements.value[0]!.id : null;
  } catch (error) {
    if (requestId !== agreementRequest) return;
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
  if (saving.value || !account.value || !quote.value || !lineOfBusiness.value) return;
  const draft = quote.value;
  if (!createdPolicy.value && (loadingAgreements.value || optionError.value)) {
    pageError.value = loadingAgreements.value
      ? "Wait for commission agreements to finish loading before saving."
      : "Resolve the commission agreement loading error before saving.";
    return;
  }
  if (isAuto.value) {
    try {
      if (!catalogue.value)
        throw new Error("Load the coverage catalogue before saving the Auto quote.");
      for (const [index, vehicle] of vehicles.value.entries()) {
        if (!vehicle.year || !vehicle.make.trim() || !vehicle.model.trim())
          throw new Error(`Vehicle ${index + 1}: enter the year, make, and model.`);
        const errors = catalogueCoverageErrors(
          vehicle.coverages,
          catalogue.value,
          vehicle.ownership,
        );
        if (errors.length) throw new Error(errors.join(" "));
      }
      for (const [index, driver] of drivers.value.entries()) {
        if (!driver.member_id || !driver.first_name.trim() || !driver.last_name.trim())
          throw new Error(
            `Driver ${index + 1}: select an existing member and complete their name.`,
          );
      }
      validateDriverAssignments(vehicles.value, drivers.value);
    } catch (error) {
      pageError.value =
        error instanceof Error ? error.message : "Review Auto quote details before saving.";
      return;
    }
  }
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
    pageError.value =
      "The selected commission agreement is no longer available. Reload the agreements and review.";
    return;
  }
  saving.value = true;
  pageError.value = "";
  try {
    const payload: PolicyCreatePayload = {
      client_customer_code: props.customerCode,
      policy_number: draft.policy_number.trim(),
      insurance_company_id: draft.insurance_company_id,
      line_of_business_id: lineOfBusiness.value.id,
      start_date: draft.start_date,
      expiry_date: draft.expiry_date,
      premium: draft.premium,
      commission_agreement_id: selectedAgreement.value?.id ?? null,
      commission_rate: selectedAgreement.value
        ? Number(selectedAgreement.value.commission_rate)
        : null,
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
    if (!createdPolicy.value) createdPolicy.value = await policiesApi.create(payload);
    if (isAuto.value) await saveAutoAssets();
    toast.add({
      severity: "success",
      summary: "Quote created",
      detail: "The quote is ready to review.",
      life: 3500,
    });
    await returnToAccount();
  } catch (error) {
    const response = error as { response?: { data?: { error?: string; message?: string } } };
    pageError.value =
      response.response?.data?.message ??
      response.response?.data?.error ??
      (error instanceof Error ? error.message : "Could not create quote.");
  } finally {
    saving.value = false;
  }
}

async function returnToAccount() {
  completed = true;
  await router.push(returnTo);
  tabStore.close(pageKey);
}

onMounted(load);
onActivated(() => {
  if (completed) void load();
});
</script>

<template>
  <main class="mx-auto max-w-6xl p-4 md:p-5">
    <header class="mb-5 flex flex-wrap items-start justify-between gap-4">
      <div class="flex items-center gap-3">
        <Button
          icon="pi pi-arrow-left"
          text
          rounded
          severity="secondary"
          aria-label="Back to account"
          :disabled="saving"
          @click="returnToAccount"
        />
        <div>
          <h2 class="m-0 text-2xl font-bold text-surface-900">
            New {{ isAuto ? "Auto " : "" }}Quote
          </h2>
          <p class="m-0 mt-0.5 text-sm text-surface-500">
            {{ account?.name ?? customerCode
            }}<span v-if="lineOfBusiness"> · {{ lineOfBusiness.name }}</span>
          </p>
        </div>
      </div>
      <Button
        v-if="quote"
        :label="createdPolicy ? 'Retry Saving Assets' : 'Save Quote'"
        icon="pi pi-check"
        :loading="saving"
        @click="saveQuote"
      />
    </header>

    <Message v-if="pageError" severity="error" :closable="false" class="mb-4">{{
      pageError
    }}</Message>
    <Message v-if="createdPolicy" severity="warn" :closable="false" class="mb-4">
      Quote {{ createdPolicy.policy_number }} has been created. Vehicle/driver saving did not
      finish. Policy information is preserved and locked here. Retry saving assets or return to the
      account to open the existing quote.
    </Message>
    <Message v-if="isAuto && catalogueError" severity="error" :closable="false" class="mb-4">
      {{ catalogueError }} <Button label="Retry catalogue" text @click="retryCatalogue" />
    </Message>
    <div v-if="loading" class="space-y-4">
      <Skeleton height="3rem" />
      <Skeleton height="24rem" />
    </div>
    <fieldset
      v-else-if="quote && lineOfBusiness"
      :disabled="saving"
      class="m-0 min-w-0 border-0 p-0"
    >
      <component
        :is="isAuto ? AutoPolicyWorkspace : 'div'"
        v-model:active-tab="activeTab"
        v-model:vehicles="vehicles"
        v-model:drivers="drivers"
        :effective-date="quote.start_date"
        :catalogue="catalogue"
        :loading-catalogue="loadingCatalogue"
        :coverage-ready="!!catalogue"
        @add-vehicle="addVehicle"
        @remove-vehicle="removeVehicle"
        @add-driver="openFinder"
        @remove-driver="drivers.splice($event, 1)"
      >
        <template v-if="isAuto" #policy-information>
          <PolicyInformationPanel
            compact
            v-model="quote"
            :policy="null"
            :account="account"
            :members="members"
            :line-of-business-id="lineOfBusiness.id"
            :readonly="!!createdPolicy"
            save-label="Save Quote"
            :save-loading="saving"
            @save-draft="saveQuote"
          >
            <template #agreement>
              <div class="flex flex-col gap-1">
                <label
                  for="auto-quote-commission"
                  class="text-xs font-semibold uppercase tracking-wider text-surface-500"
                  >Commission Agreement</label
                >
                <Select
                  id="auto-quote-commission"
                  v-model="agreementId"
                  :options="agreementOptions"
                  option-label="label"
                  option-value="value"
                  placeholder="Select agreement (optional)"
                  :loading="loadingAgreements"
                  :disabled="
                    !quote.insurance_company_id || loadingAgreements || saving || !!createdPolicy
                  "
                  class="w-full"
                />
                <Message v-if="optionError" severity="error" :closable="false">{{
                  optionError
                }}</Message>
                <Button
                  v-if="optionError"
                  label="Retry agreements"
                  text
                  size="small"
                  @click="loadAgreements"
                />
              </div>
            </template>
          </PolicyInformationPanel>
        </template>
        <template v-else #default>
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
              <label
                for="quote-commission-agreement"
                class="text-xs font-semibold uppercase tracking-wider text-surface-500"
              >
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
              <Message v-if="optionError" severity="error" :closable="false">{{
                optionError
              }}</Message>
              <p
                v-else-if="
                  quote.insurance_company_id && !loadingAgreements && !agreementOptions.length
                "
                class="m-0 text-sm text-amber-700"
              >
                No active agreement matches this insurer, line of business, and effective date. You
                can still save the quote and resolve commission before issue.
              </p>
            </div>
          </PolicyInformationPanel>
        </template>
      </component>
    </fieldset>
    <MemberFinderDialog
      v-model="showFinder"
      title="Add driver"
      :allow-create="false"
      @select="onMemberSelected"
    />
  </main>
</template>
