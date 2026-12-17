<script setup lang="ts">
import { computed, onMounted, onActivated, ref, toRaw, useId, watch } from "vue";
import { getActivePinia } from "pinia";
import { useRouter } from "vue-router";
import { useAuthStore } from "@/stores/auth";
import Button from "primevue/button";
import Message from "primevue/message";
import Skeleton from "primevue/skeleton";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Textarea from "primevue/textarea";
import RadioButton from "primevue/radiobutton";
import Checkbox from "primevue/checkbox";
import Dialog from "primevue/dialog";
import Select from "primevue/select";
import Tag from "primevue/tag";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import { accountsApi, type Account, type AccountMember } from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";
import {
  policyRewriteApi,
  type PolicyRewriteQuote,
  type PolicyRewriteQuoteInput,
  type PolicyRewriteChanges,
  type PolicyRewriteChangeResult,
  type PolicyRewriteChangeTransaction,
  type RewriteAutoContract,
  type PolicyRewriteFormBundle,
  type PolicyRewriteFormContract,
  type RewritePolicyInformationDraft,
  defaultRewritePolicyInformation,
  rewritePolicyInformationFromDraft,
  isCommercialContract,
  type RewriteCommercialContract,
} from "@/services/policyRewriteApi";
import PolicyRewriteAutoQuoteForm from "@/components/policies/PolicyRewriteAutoQuoteForm.vue";
import RewriteHomeQuoteForm from "../components/RewriteHomeQuoteForm.vue";
import RewriteGarageAutoQuoteForm from "../components/RewriteGarageAutoQuoteForm.vue";
import PolicyRewriteCoverageFormEditor from "../components/PolicyRewriteCoverageFormEditor.vue";
import RewritePolicyInformationPanel from "../components/RewritePolicyInformationPanel.vue";
import RewriteCommercialBrokerDeclaration from "../components/RewriteCommercialBrokerDeclaration.vue";
import RewriteCommercialCustomerInformation from "../components/RewriteCommercialCustomerInformation.vue";
import RewriteCommercialOperations from "../components/RewriteCommercialOperations.vue";
import RewriteCommercialNonLocationCoverages from "../components/RewriteCommercialNonLocationCoverages.vue";
import RewriteCommercialLiability from "../components/RewriteCommercialLiability.vue";
import RewriteCommercialLocations from "../components/RewriteCommercialLocations.vue";
import RewriteHomeContractSnapshot from "../components/RewriteHomeContractSnapshot.vue";
import RewriteGarageAutoContractSnapshot from "../components/RewriteGarageAutoContractSnapshot.vue";
import RewritePolicyInformationSnapshot from "../components/RewritePolicyInformationSnapshot.vue";
import RewriteContractDetails from "../components/RewriteContractDetails.vue";
import RewriteChangeComparison from "../components/RewriteChangeComparison.vue";
import RewritePolicyChangeLetterDialog from "../components/RewritePolicyChangeLetterDialog.vue";
import RewritePolicyServicing from "../components/RewritePolicyServicing.vue";
import {
  policyRewriteDocumentsApi,
  type RewriteGeneratedDocument,
} from "@/services/policyRewriteDocumentsApi";
import { downloadNative, viewNative } from "@/utils/native";
import {
  normalizeRewriteHomeContract,
  isUnrecordedRewriteHomeContract,
  type RewriteHomeContract,
  type RewriteHomeLegacyContract,
  type RewriteHomeUnrecordedContract,
} from "../services/homeReferenceApi";
import {
  isGarageAutoContract,
  normalizeGarageAutoContract,
  type RewriteGarageAutoContract,
} from "../services/garageAutoContract";
import { useTabStore } from "@/stores/tabs";
import { formatCurrency } from "@/utils/formatters";
import { notifyWorkQueueUpdated } from "@/services/workQueueApi";
import { historyEffectiveDate } from "../services/transactionHistory";
import { changeLetterOutcome } from "../services/documentGeneration";
import { snapshotChanges } from "../services/snapshotChanges";

const props = defineProps<{
  customerCode: string;
  quoteId: string;
  newChange?: boolean;
  changeId?: string | (string | null)[] | undefined;
}>();
const router = useRouter();
const tabs = useTabStore();
const authStore = getActivePinia() ? useAuthStore() : null;
const uid = useId();
const pendingRadioId = `${uid}-change-pending`;
const finalizeRadioId = `${uid}-change-finalize`;
const financialRadioName = `${uid}-financial-choice`;
const generateLetterId = `${uid}-change-generate-letter`;
function canStrict(permission: string): boolean {
  if (!authStore) return true;
  return typeof authStore.hasPermission === "function"
    ? authStore.hasPermission(permission)
    : false;
}
const canConfirmFinancials = computed(() => {
  if (!authStore) return true;
  if (typeof authStore.canManageOwned === "function") {
    return authStore.canManageOwned("policies.confirm_financials", quote.value?.writing_user_id);
  }
  return typeof authStore.hasPermission === "function"
    ? authStore.hasPermission("policies.confirm_financials")
    : false;
});
const canServicePolicy = computed(
  () =>
    (canStrict("policies.edit_policy_number") || canStrict("policies.edit_transactions")) &&
    !!quote.value &&
    !quote.value.is_historical_stub,
);
const account = ref<Account | null>(null);
const members = ref<AccountMember[]>([]);
type RewriteLineContract =
  | RewriteAutoContract
  | RewriteHomeContract
  | RewriteGarageAutoContract
  | PolicyRewriteFormContract
  | RewriteCommercialContract;

const quote = ref<PolicyRewriteQuote<RewriteLineContract> | null>(null);
const detail = ref<PolicyRewriteChanges<RewriteLineContract> | null>(null);
const formBundle = ref<PolicyRewriteFormBundle | null>(null);
const formContract = ref<PolicyRewriteFormContract | null>(null);
const commercialContract = ref<RewriteCommercialContract | null>(null);
const formPolicyInformation = ref<RewritePolicyInformationDraft | null>(null);
const refreshAccountAddress = ref(false);
const commercialEffectivePostalAddress = computed(() => {
  const info = formPolicyInformation.value;
  if (info && !info.mailing_same_as_account) {
    return {
      address1: info.mailing_address1,
      address2: info.mailing_address2,
      city: info.mailing_city,
      province: info.mailing_province,
      postal_code: info.mailing_postal_code,
    };
  }
  if (refreshAccountAddress.value && account.value) {
    return {
      address1: account.value.address1 ?? null,
      address2: account.value.address2 ?? null,
      city: account.value.city ?? null,
      province: account.value.province ?? null,
      postal_code: account.value.postal_code ?? null,
    };
  }
  const savedMailing = selected.value?.contract_snapshot.resolved_addresses?.mailing;
  if (savedMailing) {
    return {
      address1: savedMailing.address1 ?? null,
      address2: savedMailing.address2 ?? null,
      city: savedMailing.city ?? null,
      province: savedMailing.province ?? null,
      postal_code: savedMailing.postal_code ?? null,
    };
  }
  return (
    commercialContract.value?.postal_address ?? {
      address1: null,
      address2: null,
      city: null,
      province: null,
      postal_code: null,
    }
  );
});
const selectedId = ref<number | null>(null);
const selected = computed(() => detail.value?.changes.find((row) => row.id === selectedId.value));
const loading = ref(true);
const busy = ref(false);
const editorBusy = ref(false);
const error = ref("");
const dialogError = ref("");
const notice = ref("");
const letterAttention = ref<string[]>([]);
const editing = ref(false);
const detailTab = ref("policy-information");
const commercialEditTab = ref("policy-information");
const commercialLatestTab = ref("policy-information");
const commercialSelectedLocation = ref<string | null>(null);
const commercialLatestLocation = ref<string | null>(null);
const startEffectiveAt = ref("");
const draftEffectiveAt = ref("");
const changePremium = ref<number | null>(null);
const notes = ref("");
const editorKey = ref(0);
const confirmation = ref<"issue" | "reverse" | null>(null);
const financialChoice = ref<"" | "pending" | "finalize">("");
const month = ref("");
const boundAt = ref("");
const generateLetter = ref(true);
const showChangeLetterDialog = ref(false);
const lastGeneratedLetter = ref<RewriteGeneratedDocument | null>(null);
const financialTarget = ref<PolicyRewriteChangeTransaction | null>(null);
const finalPremium = ref<number | null>(null);
const finalMonth = ref("");
const disabled = computed(() => busy.value || editorBusy.value);
const policyCancelled = computed(
  () => detail.value?.recorded_status === "cancelled" || quote.value?.recorded_status === "cancelled",
);
const accountInactive = computed(() => account.value?.active === false);
const historicalStub = computed(() => Boolean(quote.value?.is_historical_stub));
const changesBlockedReason = computed(() => {
  if (historicalStub.value) {
    return "Historical policy stubs are read-only and cannot be changed.";
  }
  if (policyCancelled.value) {
    return "This policy is cancelled. Restore the cancellation before creating, editing, issuing, or reversing changes.";
  }
  if (accountInactive.value) {
    return "This account is deactivated. Reactivate the account before making policy changes.";
  }
  return "";
});
const canMutateChanges = computed(() => !changesBlockedReason.value);
const changeSelectOptions = computed(() =>
  (detail.value?.changes ?? []).map((row) => ({
    id: row.id,
    label: `Change #${row.id} · ${row.status} · ${historyEffectiveDate(row.effective_at)}`,
  })),
);
const currentSource = computed(
  () =>
    selected.value?.source_change_id === detail.value?.latest_change_id &&
    !selected.value?.invalidated_by_cancellation,
);
const baseSnapshot = computed(() => {
  const source = selected.value?.source_change_id;
  return source
    ? detail.value?.changes.find((row) => row.id === source)?.contract_snapshot
    : detail.value?.opening_contract;
});
const isHome = computed(() => quote.value?.coverage_type === "home");
const isGarageAuto = computed(
  () =>
    quote.value?.contract_type === "garage_auto" || quote.value?.coverage_type === "garage_auto",
);
const isForm = computed(() => quote.value?.contract_type === "form");
const isCommercial = computed(() => quote.value?.contract_type === "commercial");
const commercialLatest = computed(() => {
  const contract = detail.value?.latest_contract.contract_data;
  return isCommercial.value && isCommercialContract(contract) ? contract : null;
});
const commercialSelected = computed(() => {
  const contract = selected.value?.contract_snapshot.contract_data;
  return isCommercial.value && isCommercialContract(contract) ? contract : null;
});
const commercialInsuredNames = computed(() =>
  (formPolicyInformation.value?.named_insured_ids ?? []).map((id) => {
    const member = members.value.find((row) => row.id === id);
    return (
      member?.company_name ||
      [member?.first_name, member?.last_name].filter(Boolean).join(" ") ||
      `Member ${id}`
    );
  }),
);
const differences = computed(() => {
  if (!baseSnapshot.value || !selected.value) return [];
  const before = baseSnapshot.value;
  const after = selected.value.contract_snapshot;
  return (
    ["named_insureds", "policy_information", "resolved_addresses", "contract_data"] as const
  ).flatMap((key) => {
    const difference = snapshotChanges(before[key], after[key]);
    return difference
      ? [
          {
            key,
            label:
              key === "contract_data"
                ? `${isForm.value || isCommercial.value ? "Commercial" : isGarageAuto.value ? "Garage Auto" : isHome.value ? "Home" : "Auto"} contract`
                : key.replaceAll("_", " "),
            before: { [key]: difference.before },
            after: { [key]: difference.after },
          },
        ]
      : [];
  });
});
const editorQuote = computed<PolicyRewriteQuote<RewriteLineContract> | null>(() => {
  if (!quote.value || !selected.value || !detail.value) return null;
  const snapshot = selected.value.contract_snapshot;
  return {
    ...quote.value,
    version: detail.value.version,
    named_insureds: snapshot.named_insureds,
    contract_data: snapshot.contract_data,
    policy_information: { ...defaultRewritePolicyInformation(), ...snapshot.policy_information },
    resolved_addresses: snapshot.resolved_addresses,
    commission_basis: snapshot.commission_basis,
  };
});
function isHomeContract(
  value: unknown,
): value is RewriteHomeContract | RewriteHomeLegacyContract | RewriteHomeUnrecordedContract {
  if (isUnrecordedRewriteHomeContract(value)) return true;
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const contract = value as Record<string, unknown>;
  if (
    contract.schema_version === 1 &&
    ["homeowner", "condo", "tenant"].includes(String(contract.policy_type)) &&
    typeof contract.property === "object" &&
    contract.property !== null &&
    Array.isArray(contract.coverages)
  ) {
    return true;
  }
  return (
    contract.schema_version === 2 &&
    Array.isArray(contract.locations) &&
    contract.locations.length > 0 &&
    contract.locations.every(
      (location) =>
        typeof location === "object" &&
        location !== null &&
        !Array.isArray(location) &&
        typeof location.location_id === "string" &&
        ["homeowner", "condo", "tenant"].includes(String(location.policy_type)) &&
        typeof location.property === "object" &&
        location.property !== null &&
        Array.isArray(location.coverages),
    )
  );
}
function isAutoContract(value: unknown): value is RewriteAutoContract {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const contract = value as Record<string, unknown>;
  return Array.isArray(contract.vehicles) && Array.isArray(contract.drivers);
}
const homeEditorQuote = computed(() => {
  const current = editorQuote.value;
  const contract = current?.contract_data;
  if (!current || current.coverage_type !== "home" || !isHomeContract(contract)) return null;
  return { ...current, contract_data: normalizeRewriteHomeContract(contract) };
});
const garageAutoEditorQuote = computed(() => {
  const current = editorQuote.value;
  const contract = current?.contract_data;
  if (
    !current ||
    (current.contract_type !== "garage_auto" && current.coverage_type !== "garage_auto") ||
    !isGarageAutoContract(contract)
  )
    return null;
  return { ...current, contract_data: normalizeGarageAutoContract(contract) };
});
const autoEditorQuote = computed<PolicyRewriteQuote<RewriteAutoContract> | null>(() => {
  const current = editorQuote.value;
  const contract = current?.contract_data;
  if (
    !current ||
    current.coverage_type === "home" ||
    current.coverage_type === "garage_auto" ||
    current.contract_type === "garage_auto" ||
    !isAutoContract(contract)
  )
    return null;
  return { ...current, contract_data: contract };
});
const autoLatestSnapshot = computed(() => {
  const snapshot = detail.value?.latest_contract;
  if (!snapshot || !isAutoContract(snapshot.contract_data)) return null;
  return { ...snapshot, contract_data: snapshot.contract_data };
});
const autoSelectedSnapshot = computed(() => {
  const snapshot = selected.value?.contract_snapshot;
  if (!snapshot || !isAutoContract(snapshot.contract_data)) return null;
  return { ...snapshot, contract_data: snapshot.contract_data };
});
const homeSelectedContract = computed(() => {
  const contract = selected.value?.contract_snapshot.contract_data;
  return isHome.value && isHomeContract(contract) ? normalizeRewriteHomeContract(contract) : null;
});
const garageAutoSelectedContract = computed(() => {
  const contract = selected.value?.contract_snapshot.contract_data;
  return isGarageAuto.value && isGarageAutoContract(contract)
    ? normalizeGarageAutoContract(contract)
    : null;
});
const formLatestContract = computed(() => {
  const contract = detail.value?.latest_contract.contract_data;
  return isForm.value && isFormContract(contract) ? contract : null;
});
const formSelectedContract = computed(() => {
  const contract = selected.value?.contract_snapshot.contract_data;
  return isForm.value && isFormContract(contract) ? contract : null;
});
const homeLatestContract = computed(() => {
  const contract = detail.value?.latest_contract.contract_data;
  return isHome.value && isHomeContract(contract) ? normalizeRewriteHomeContract(contract) : null;
});
const garageAutoLatestContract = computed(() => {
  const contract = detail.value?.latest_contract.contract_data;
  return isGarageAuto.value && isGarageAutoContract(contract)
    ? normalizeGarageAutoContract(contract)
    : null;
});
const canFinalizeAtConfirmation = computed(
  () =>
    canConfirmFinancials.value &&
    (confirmation.value === "issue"
      ? selected.value?.premium != null
      : selected.value?.transactions.find((row) => row.transaction_type === "PCH")?.status ===
        "confirmed"),
);
const reversalOriginal = computed(() =>
  selected.value?.transactions.find((row) => row.id === financialTarget.value?.reversal_of_id),
);
const canGenerateChangeLetter = computed(
  () =>
    canStrict("documents.generate") &&
    !!selected.value &&
    (selected.value.status === "draft" || selected.value.status === "issued"),
);
const selectedHasRemovedDriver = computed(() => {
  const beforeData = baseSnapshot.value?.contract_data;
  const afterData = selected.value?.contract_snapshot.contract_data;
  if (!isAutoContract(beforeData) || !isAutoContract(afterData)) return false;
  const driverKey = (driver: RewriteAutoContract["drivers"][number]) =>
    driver.member_id != null
      ? `m:${driver.member_id}`
      : driver.licence_number
        ? `l:${driver.licence_number.toUpperCase()}`
        : `n:${driver.first_name ?? ""}|${driver.last_name ?? ""}`;
  const afterKeys = new Set(afterData.drivers.map(driverKey));
  return beforeData.drivers.some((driver) => !afterKeys.has(driverKey(driver)));
});
function onChangeLetterGenerated(doc: RewriteGeneratedDocument) {
  lastGeneratedLetter.value = doc;
  setNotice(
    `Policy change letter "${doc.filename}" saved to this policy's Documents folder.`,
    [],
    true,
  );
}
async function viewGeneratedLetter() {
  if (!lastGeneratedLetter.value) return;
  try {
    const blob = await policyRewriteDocumentsApi.viewDocument(lastGeneratedLetter.value.id);
    await viewNative(lastGeneratedLetter.value.filename, blob);
  } catch (cause: unknown) {
    error.value = message(cause);
  }
}
async function downloadGeneratedLetter() {
  if (!lastGeneratedLetter.value) return;
  try {
    const blob = await policyRewriteDocumentsApi.downloadDocument(lastGeneratedLetter.value.id);
    await downloadNative(lastGeneratedLetter.value.filename, blob);
  } catch (cause: unknown) {
    error.value = message(cause);
  }
}
const quoteId = computed(() => Number(props.quoteId));

function message(cause: unknown) {
  const response = cause as { response?: { data?: { message?: string } } };
  return (
    response.response?.data?.message ??
    (cause instanceof Error ? cause.message : "The policy change could not be saved.")
  );
}
function setNotice(text: string, letterNotices: string[] = [], preserveLetter = false) {
  notice.value = text;
  letterAttention.value = letterNotices;
  if (!preserveLetter) lastGeneratedLetter.value = null;
}
function apply(result: PolicyRewriteChangeResult<RewriteLineContract>) {
  if (!detail.value) return;
  const changedVersion = detail.value.version !== result.version;
  detail.value.version = result.version;
  detail.value.changes = [
    result.change,
    ...detail.value.changes
      .filter((row) => row.id !== result.change.id)
      .map((row) => (changedVersion ? { ...row, reviewed: false } : row)),
  ];
  selectedId.value = result.change.id;
}
function edit() {
  if (!selected.value || !canMutateChanges.value) return;
  draftEffectiveAt.value = selected.value.effective_at;
  changePremium.value = selected.value.premium;
  notes.value = selected.value.notes ?? "";
  refreshAccountAddress.value = false;
  commercialEditTab.value = "policy-information";
  commercialSelectedLocation.value = null;
  editorKey.value++;
  const snapshot = selected.value.contract_snapshot;
  const contract = snapshot.contract_data;
  if (isFormContract(contract) || isCommercialContract(contract)) {
    if (isCommercialContract(contract)) commercialContract.value = structuredClone(toRaw(contract));
    else formContract.value = structuredClone(toRaw(contract));
    formPolicyInformation.value = {
      ...defaultRewritePolicyInformation(),
      ...snapshot.policy_information,
      policy_number: snapshot.policy_number ?? "",
      insurance_company_id: snapshot.insurance_company_id,
      start_date: snapshot.start_date,
      expiry_date: snapshot.expiry_date,
      premium: snapshot.premium == null ? null : Number(snapshot.premium),
      named_insured_ids: snapshot.named_insureds.map((row) => row.member_id),
    };
  }
  editing.value = true;
}
function isFormContract(value: unknown): value is PolicyRewriteFormContract {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const contract = value as Record<string, unknown>;
  return (
    contract.schema_version === 1 &&
    typeof contract.form_id === "number" &&
    typeof contract.form_version === "number" &&
    Array.isArray(contract.locations)
  );
}
let loadSeq = 0;
let loadedPolicyKey = "";
let appliedNewChangeKey = "";
async function load() {
  const seq = ++loadSeq;
  const routePath = router.currentRoute.value.fullPath;
  const policyKey = `${props.customerCode}:${props.quoteId}`;
  const switchedPolicy = loadedPolicyKey !== policyKey;
  if (switchedPolicy) {
    loadedPolicyKey = policyKey;
    appliedNewChangeKey = "";
    account.value = null;
    members.value = [];
    quote.value = null;
    detail.value = null;
    formBundle.value = null;
    formContract.value = null;
    commercialContract.value = null;
    formPolicyInformation.value = null;
    selectedId.value = null;
    editing.value = false;
    confirmation.value = null;
    financialTarget.value = null;
    lastGeneratedLetter.value = null;
    notice.value = "";
    letterAttention.value = [];
  }
  loading.value = true;
  error.value = "";
  dialogError.value = "";
  try {
    if (!Number.isSafeInteger(quoteId.value) || quoteId.value < 1)
      throw new Error("This policy link is invalid.");
    const [loadedAccount, loadedMembers, loadedQuote, changes] = await Promise.all([
      accountsApi.get(props.customerCode),
      membersApi.listForAccount(props.customerCode),
      policyRewriteApi.getQuote<RewriteLineContract>(props.customerCode, quoteId.value),
      policyRewriteApi.listChanges<RewriteLineContract>(props.customerCode, quoteId.value),
    ]);
    const loadedForm =
      loadedQuote.contract_type === "form"
        ? await policyRewriteApi.getQuoteCoverageForm(quoteId.value)
        : null;
    if (seq !== loadSeq) return;
    if (
      loadedQuote.coverage_type !== "auto" &&
      loadedQuote.coverage_type !== "home" &&
      loadedQuote.coverage_type !== "garage_auto" &&
      loadedQuote.contract_type !== "garage_auto" &&
      loadedQuote.contract_type !== "form" &&
      loadedQuote.contract_type !== "commercial"
    ) {
      throw new Error("Policy changes are not available for this contract type.");
    }
    if (
      (loadedQuote.coverage_type === "home" && !isHomeContract(loadedQuote.contract_data)) ||
      (loadedQuote.coverage_type === "auto" && !isAutoContract(loadedQuote.contract_data)) ||
      ((loadedQuote.coverage_type === "garage_auto" ||
        loadedQuote.contract_type === "garage_auto") &&
        !isGarageAutoContract(loadedQuote.contract_data))
    ) {
      throw new Error("The saved policy contract is invalid. No changes were loaded.");
    }
    if (
      loadedQuote.contract_type === "form" &&
      (!loadedForm || !isFormContract(changes.latest_contract.contract_data))
    ) {
      throw new Error("The saved Coverage Builder Rewrite contract is invalid.");
    }
    if (
      loadedQuote.contract_type === "commercial" &&
      !isCommercialContract(changes.latest_contract.contract_data)
    ) {
      throw new Error("The saved commercial contract is invalid.");
    }
    account.value = loadedAccount;
    members.value = loadedMembers;
    quote.value = loadedQuote;
    detail.value = changes;
    formBundle.value = loadedForm;
    if (props.newChange && props.changeId === undefined) {
      if (appliedNewChangeKey !== policyKey) {
        selectedId.value = null;
        appliedNewChangeKey = policyKey;
      }
    } else {
      appliedNewChangeKey = "";
    }
    if (!changes.changes.some((row) => row.id === selectedId.value)) selectedId.value = null;
    if (selectedId.value == null && !props.newChange && props.changeId === undefined) {
      selectedId.value = changes.changes[0]?.id ?? null;
    }
    editing.value = false;
    tabs.setTitle(
      routePath,
      `${loadedQuote.policy_number || (["form", "commercial"].includes(loadedQuote.contract_type ?? "") ? "Commercial" : loadedQuote.contract_type === "garage_auto" || loadedQuote.coverage_type === "garage_auto" ? "Garage Auto" : loadedQuote.coverage_type === "home" ? "Home" : "Auto")} · Changes`,
    );
    const today = new Intl.DateTimeFormat("en-CA", {
      timeZone: "America/Toronto",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).format(new Date());
    if (today > loadedQuote.expiry_date) {
      startEffectiveAt.value = "";
    } else {
      startEffectiveAt.value = `${today < loadedQuote.start_date ? loadedQuote.start_date : today}T00:01`;
      const latest = changes.changes.find((row) => row.id === changes.latest_change_id);
      if (latest && startEffectiveAt.value < latest.effective_at) {
        startEffectiveAt.value = latest.effective_at;
      }
    }
    if (props.changeId !== undefined) {
      const id =
        typeof props.changeId === "string" && /^[1-9]\d*$/.test(props.changeId)
          ? Number(props.changeId)
          : NaN;
      const target = changes.changes.find((row) => row.id === id);
      if (!Number.isSafeInteger(id) || !target || target.status === "withdrawn") {
        throw new Error("This change draft is invalid or no longer available.");
      }
      selectedId.value = target.id;
      if (
        target.status === "draft" &&
        target.source_change_id === changes.latest_change_id &&
        !target.invalidated_by_cancellation &&
        changes.recorded_status !== "cancelled" &&
        !loadedQuote.is_historical_stub &&
        loadedAccount.active !== false &&
        canStrict("policies.write")
      ) {
        edit();
      }
    }
  } catch (cause: unknown) {
    if (seq !== loadSeq) return;
    error.value = message(cause);
  } finally {
    if (seq === loadSeq) loading.value = false;
  }
}
async function start() {
  if (!detail.value || disabled.value || !startEffectiveAt.value || !canMutateChanges.value) return;
  busy.value = true;
  error.value = "";
  try {
    apply(
      await policyRewriteApi.startChange<RewriteLineContract>(
        props.customerCode,
        quoteId.value,
        detail.value.version,
        startEffectiveAt.value,
      ),
    );
    edit();
  } catch (cause: unknown) {
    error.value = message(cause);
  } finally {
    busy.value = false;
  }
}
async function withdrawDraft() {
  if (
    !detail.value ||
    !selected.value ||
    selected.value.status !== "draft" ||
    disabled.value ||
    !canMutateChanges.value
  ) {
    return;
  }
  busy.value = true;
  error.value = "";
  try {
    await policyRewriteApi.commandChange<RewriteLineContract>(
      props.customerCode,
      quoteId.value,
      selected.value.id,
      "withdraw",
      { version: detail.value.version },
    );
    selectedId.value = null;
    await load();
    setNotice("Draft change withdrawn.");
    notifyWorkQueueUpdated();
  } catch (cause: unknown) {
    error.value = message(cause);
  } finally {
    busy.value = false;
  }
}
async function saveDraft(
  payload: Pick<
    PolicyRewriteQuoteInput<RewriteLineContract>,
    "named_insured_ids" | "contract_data" | "policy_information" | "refresh_account_address"
  >,
) {
  if (!detail.value || !selected.value) throw new Error("Reload this policy before saving.");
  apply(
    await policyRewriteApi.updateChange<RewriteLineContract>(
      props.customerCode,
      quoteId.value,
      selected.value.id,
      {
        version: detail.value.version,
        effective_at: draftEffectiveAt.value,
        premium: changePremium.value,
        notes: notes.value.trim() || null,
        named_insured_ids: payload.named_insured_ids,
        contract_data: payload.contract_data,
        policy_information: payload.policy_information ?? defaultRewritePolicyInformation(),
        ...(payload.refresh_account_address ? { refresh_account_address: true } : {}),
      },
    ),
  );
}
function saveHomeDraft(
  payload: Pick<
    PolicyRewriteQuoteInput<RewriteHomeContract>,
    "named_insured_ids" | "contract_data" | "policy_information" | "refresh_account_address"
  >,
) {
  return saveDraft(payload);
}
function saveGarageAutoDraft(
  payload: Pick<
    PolicyRewriteQuoteInput<RewriteGarageAutoContract>,
    "named_insured_ids" | "contract_data" | "policy_information" | "refresh_account_address"
  >,
) {
  return saveDraft(payload);
}
async function review() {
  if (!detail.value || !selected.value || disabled.value) return false;
  busy.value = true;
  error.value = "";
  setNotice("");
  try {
    apply(
      await policyRewriteApi.commandChange<RewriteLineContract>(
        props.customerCode,
        quoteId.value,
        selected.value.id,
        "review",
        { version: detail.value.version },
      ),
    );
    setNotice("The saved change is ready to issue.");
    detailTab.value = "changes";
    return true;
  } catch (cause: unknown) {
    error.value = message(cause);
    return false;
  } finally {
    busy.value = false;
  }
}
async function issueSavedChange() {
  if (await review()) confirm("issue");
}
async function prepareIssue(
  payload: Pick<
    PolicyRewriteQuoteInput<RewriteLineContract>,
    "named_insured_ids" | "contract_data" | "policy_information" | "refresh_account_address"
  >,
) {
  await saveDraft(payload);
  if (!detail.value || !selected.value) throw new Error("Reload this policy before issuing.");
  apply(
    await policyRewriteApi.commandChange<RewriteLineContract>(
      props.customerCode,
      quoteId.value,
      selected.value.id,
      "review",
      { version: detail.value.version },
    ),
  );
}
function prepareHomeIssue(payload: PolicyRewriteQuoteInput<RewriteHomeContract>) {
  return prepareIssue(payload);
}
function prepareGarageAutoIssue(payload: PolicyRewriteQuoteInput<RewriteGarageAutoContract>) {
  return prepareIssue(payload);
}
async function saveFormDraft(action: "draft" | "issue" = "draft") {
  const contract = isCommercial.value ? commercialContract.value : formContract.value;
  if (!selected.value || !contract || !formPolicyInformation.value) return;
  const payload = {
    named_insured_ids: formPolicyInformation.value.named_insured_ids,
    contract_data: contract,
    policy_information: rewritePolicyInformationFromDraft(formPolicyInformation.value),
    ...(refreshAccountAddress.value ? { refresh_account_address: true } : {}),
  };
  editorBusy.value = true;
  error.value = "";
  try {
    if (action === "issue") await prepareIssue(payload);
    else await saveDraft(payload);
    draftSaved(action === "issue" ? "issue" : undefined);
  } catch (cause: unknown) {
    error.value = message(cause);
  } finally {
    editorBusy.value = false;
  }
}
function draftSaved(action?: "issue") {
  editorBusy.value = false;
  editing.value = false;
  detailTab.value = "changes";
  if (action === "issue") confirm("issue");
}
function confirm(action: "issue" | "reverse") {
  financialChoice.value = "";
  month.value = "";
  boundAt.value = "";
  generateLetter.value = canStrict("documents.generate");
  dialogError.value = "";
  confirmation.value = action;
}
async function submitConfirmation() {
  if (
    !detail.value ||
    !selected.value ||
    !confirmation.value ||
    !financialChoice.value ||
    disabled.value
  )
    return;
  busy.value = true;
  dialogError.value = "";
  try {
    const result = await policyRewriteApi.commandChange<RewriteLineContract>(
      props.customerCode,
      quoteId.value,
      selected.value.id,
      confirmation.value,
      {
        version: detail.value.version,
        financials: financialChoice.value === "finalize" ? { statement_month: month.value } : null,
        ...(confirmation.value === "issue"
          ? {
              bound_at: boundAt.value || null,
              generate_change_letter: canStrict("documents.generate") && generateLetter.value,
            }
          : {}),
      },
    );
    apply(result);
    confirmation.value = null;
    await load();
    notifyWorkQueueUpdated();
    const letters = changeLetterOutcome(result.documents);
    setNotice(
      result.change.status === "reversed"
        ? "Change reversed. Prior coverage is restored; original history is retained."
        : [
            "Policy change issued. Its effective time and financial status are recorded separately.",
            letters.added,
          ]
            .filter(Boolean)
            .join(" "),
      letters.attention,
    );
  } catch (cause: unknown) {
    dialogError.value = message(cause);
  } finally {
    busy.value = false;
  }
}
function openFinancials(transaction: PolicyRewriteChangeTransaction) {
  financialTarget.value = transaction;
  finalMonth.value = "";
  dialogError.value = "";
  const original = selected.value?.transactions.find(
    (row) => row.id === transaction.reversal_of_id,
  );
  finalPremium.value =
    transaction.transaction_type === "PCH_REV"
      ? original?.premium == null
        ? null
        : -original.premium
      : transaction.premium;
}
async function finalize() {
  if (!detail.value || !financialTarget.value || finalPremium.value == null || disabled.value)
    return;
  busy.value = true;
  dialogError.value = "";
  try {
    await policyRewriteApi.finalizeChangeTransaction(
      props.customerCode,
      quoteId.value,
      financialTarget.value.id,
      {
        version: detail.value.version,
        premium: finalPremium.value,
        statement_month: finalMonth.value,
      },
    );
    financialTarget.value = null;
    await load();
    notifyWorkQueueUpdated();
    setNotice("Financials finalized using the term's saved commission basis.");
  } catch (cause: unknown) {
    dialogError.value = message(cause);
  } finally {
    busy.value = false;
  }
}
function back() {
  return router.push(`/accounts/${encodeURIComponent(props.customerCode)}?tab=policies`);
}
onMounted(() => void load());
watch(
  () => [props.customerCode, props.quoteId, props.changeId, props.newChange],
  () => void load(),
);
let firstActivation = true;
onActivated(() => {
  if (firstActivation) {
    firstActivation = false;
  } else if (!editing.value && !disabled.value && !confirmation.value && !financialTarget.value) {
    void load();
  }
});
</script>

<template>
  <div class="space-y-4">
    <header class="flex flex-wrap items-start justify-between gap-3">
      <div class="flex items-start gap-2.5">
        <Button
          icon="pi pi-arrow-left"
          aria-label="Back to account policies"
          text
          severity="secondary"
          size="small"
          class="h-8! w-8!"
          :disabled="disabled"
          @click="back"
        />
        <div>
          <h2 class="text-xl font-semibold tracking-tight text-surface-900 m-0">
            {{
              quote?.policy_number ||
              `${isForm || isCommercial ? "Commercial" : isGarageAuto ? "Garage Auto" : isHome ? "Home" : "Auto"} policy`
            }}
            ·
            {{ newChange ? "Policy Change" : "Policy changes" }}
          </h2>
          <p class="text-xs text-surface-500 m-0 mt-0.5">
            Draft → issue · All effective and binding times are America/Toronto.
          </p>
        </div>
      </div>
      <div class="flex flex-wrap gap-2">
        <RewritePolicyServicing
          v-if="canServicePolicy && quote && detail && !editing && !busy"
          :customer-code="customerCode"
          :quote-id="quote.id"
          :version="detail.version"
          @saved="load"
        />
        <Button
          label="Reload saved policy"
          icon="pi pi-refresh"
          severity="secondary"
          :disabled="disabled || editing"
          @click="load"
        />
      </div>
    </header>
    <Message v-if="error" severity="error" :closable="false"
      >{{ error }} Reload saved policy and review before retrying a version conflict; inputs are
      never retried automatically.</Message
    >
    <Message v-if="notice" severity="success" :closable="false">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <span>{{ notice }}</span>
        <div v-if="lastGeneratedLetter" class="flex flex-wrap items-center gap-2">
          <Button
            label="View PDF"
            icon="pi pi-eye"
            size="small"
            severity="secondary"
            outlined
            @click="viewGeneratedLetter"
          />
          <Button
            label="Download PDF"
            icon="pi pi-download"
            size="small"
            severity="secondary"
            outlined
            @click="downloadGeneratedLetter"
          />
        </div>
      </div>
    </Message>
    <Message v-if="letterAttention.length" severity="warn" :closable="false">
      <ul class="m-0 pl-4">
        <li v-for="line in letterAttention" :key="line">{{ line }}</li>
      </ul>
      <p class="m-0 mt-2">
        Create any missing letters from the policy's Documents tab with Generate document.
      </p>
    </Message>
    <div v-if="loading && !detail" role="status" aria-label="Loading policy changes">
      <Skeleton height="20rem" border-radius="2px" />
    </div>
    <template v-else-if="detail && quote">
      <Message v-if="changesBlockedReason" severity="warn" :closable="false">
        {{ changesBlockedReason }}
      </Message>
      <div
        class="flex flex-wrap items-center justify-between gap-4 border-b border-surface-200 pb-4"
      >
        <p v-if="!newChange" class="text-sm text-surface-700 m-0">
          Net term premium:
          <strong class="font-semibold tabular-nums text-primary">{{
            detail.premium_complete
              ? formatCurrency(detail.net_term_premium)
              : "Incomplete — premium pending"
          }}</strong
          >. Future changes do not replace coverage applicable today.
        </p>
        <div
          v-if="!editing && canStrict('policies.write') && canMutateChanges"
          class="flex flex-wrap items-end gap-2"
        >
          <label class="flex flex-col gap-1 text-sm text-surface-700"
            >Change effective time (Toronto)<InputText
              v-model="startEffectiveAt"
              type="datetime-local"
              :disabled="disabled"
          /></label>
          <Button
            label="Start policy change"
            icon="pi pi-plus"
            :disabled="disabled || !startEffectiveAt"
            :loading="busy"
            @click="start"
          />
        </div>
      </div>
      <div
        v-if="!newChange && !editing && changeSelectOptions.length > 1"
        class="flex flex-wrap items-center gap-2"
      >
        <label class="text-sm font-medium text-surface-700" :for="`${uid}-change-select`">
          Viewing change
        </label>
        <Select
          :input-id="`${uid}-change-select`"
          v-model="selectedId"
          :options="changeSelectOptions"
          option-label="label"
          option-value="id"
          size="small"
          class="min-w-72"
          aria-label="Select policy change"
          :disabled="disabled"
        />
      </div>
      <Message v-if="!newChange" severity="info" :closable="false"
        >Changes are sequential. To enter an earlier change, explicitly reverse later issued changes
        first, latest first. Drafts never alter coverage.</Message
      >
      <template v-if="!selected">
        <template v-if="commercialLatest">
          <Tabs v-model:value="commercialLatestTab">
            <TabList class="overflow-x-auto">
              <Tab value="policy-information">Policy Information</Tab>
              <Tab value="customer-information">Customer Information</Tab>
              <Tab value="operations">Operations</Tab>
              <Tab value="location-information">Location Information</Tab>
              <Tab value="location-coverage">Location Coverage</Tab>
              <Tab value="non-location-coverages">Non-Location Coverages</Tab>
              <Tab value="liability">Liability</Tab>
            </TabList>
            <TabPanels>
              <TabPanel value="policy-information" class="pt-4">
                <RewritePolicyInformationSnapshot :snapshot="detail.latest_contract" />
                <RewriteCommercialBrokerDeclaration
                  :model-value="commercialLatest.broker_declaration"
                  :broker="
                    detail.latest_contract.document_details?.broker_information ??
                    quote?.broker_information
                  "
                  readonly
                  class="mt-4"
                />
              </TabPanel>
              <TabPanel value="customer-information" class="pt-4">
                <RewriteCommercialCustomerInformation
                  :model-value="commercialLatest"
                  :named-insured-names="
                    detail.latest_contract.named_insureds.map(
                      (row) =>
                        row.company_name || [row.first_name, row.last_name].filter(Boolean).join(' '),
                    )
                  "
                  readonly
                />
              </TabPanel>
              <TabPanel value="operations" class="pt-4">
                <RewriteCommercialOperations :model-value="commercialLatest" readonly />
              </TabPanel>
              <TabPanel value="location-information" class="pt-4">
                <RewriteCommercialLocations
                  :model-value="commercialLatest"
                  v-model:selection="commercialLatestLocation"
                  mode="information"
                  readonly
                />
              </TabPanel>
              <TabPanel value="location-coverage" class="pt-4">
                <RewriteCommercialLocations
                  :model-value="commercialLatest"
                  v-model:selection="commercialLatestLocation"
                  mode="coverage"
                  readonly
                />
              </TabPanel>
              <TabPanel value="non-location-coverages" class="pt-4">
                <RewriteCommercialNonLocationCoverages :model-value="commercialLatest" readonly />
              </TabPanel>
              <TabPanel value="liability" class="pt-4">
                <RewriteCommercialLiability :model-value="commercialLatest" readonly />
              </TabPanel>
            </TabPanels>
          </Tabs>
        </template>
        <template v-else-if="isForm && formLatestContract && formBundle">
          <RewritePolicyInformationSnapshot :snapshot="detail.latest_contract" />
          <PolicyRewriteCoverageFormEditor
            :form="formBundle.form"
            :model-value="formLatestContract"
            :source-context="formBundle.source_context"
            readonly
          />
          <p class="text-sm text-surface-500">
            No change draft selected. Start a draft to make changes.
          </p>
        </template>
        <template v-else-if="isHome && homeLatestContract">
          <RewritePolicyInformationSnapshot :snapshot="detail.latest_contract" />
          <RewriteHomeContractSnapshot :contract="homeLatestContract" />
          <p class="text-sm text-surface-500">
            No change draft selected. Start a draft to make changes.
          </p>
        </template>
        <template v-else-if="isGarageAuto && garageAutoLatestContract">
          <RewritePolicyInformationSnapshot :snapshot="detail.latest_contract" />
          <RewriteGarageAutoContractSnapshot :contract="garageAutoLatestContract" />
          <p class="text-sm text-surface-500">
            No change draft selected. Start a draft to make changes.
          </p>
        </template>
        <RewriteContractDetails v-else-if="autoLatestSnapshot" :snapshot="autoLatestSnapshot">
          <template #changes
            ><p class="text-sm text-surface-500">
              No change draft selected. Start a draft to make changes.
            </p></template
          >
        </RewriteContractDetails>
        <Message v-else severity="error" :closable="false">
          The saved contract snapshot is invalid. No change draft can be edited.
        </Message>
      </template>
      <section
        v-if="selected"
        class="space-y-4 border-t border-surface-200 pt-4"
        aria-label="Selected policy change"
      >
        <div class="flex flex-wrap items-center justify-between gap-3">
          <h3 class="m-0 text-lg font-semibold text-surface-900">
            Change #{{ selected.id }} · {{ selected.status }}
          </h3>
          <div v-if="!editing" class="flex flex-wrap gap-2">
            <Button
              v-if="selected.status === 'draft' && canStrict('policies.write')"
              label="Edit draft"
              icon="pi pi-pencil"
              severity="secondary"
              :disabled="disabled || !currentSource || !canMutateChanges"
              @click="edit"
            />
            <Button
              v-if="selected.status === 'draft' && canStrict('policies.issue')"
              label="Issue Change"
              icon="pi pi-check"
              :disabled="disabled || !currentSource || !canMutateChanges"
              @click="issueSavedChange"
            />
            <Button
              v-if="selected.status === 'draft' && canStrict('policies.write')"
              label="Withdraw draft"
              icon="pi pi-times"
              severity="secondary"
              outlined
              :disabled="disabled || !canMutateChanges"
              @click="withdrawDraft"
            />
            <Button
              v-if="canGenerateChangeLetter"
              label="Generate Change Letter"
              icon="pi pi-file-pdf"
              severity="secondary"
              outlined
              :disabled="disabled"
              @click="showChangeLetterDialog = true"
            />
            <Button
              v-if="
                selected.status === 'issued' &&
                selected.id === detail.latest_change_id &&
                canStrict('policies.issue') &&
                canMutateChanges
              "
              label="Reverse change"
              icon="pi pi-undo"
              severity="danger"
              outlined
              :disabled="disabled"
              @click="confirm('reverse')"
            />
          </div>
        </div>
        <Message
          v-if="selected.status === 'draft' && selected.invalidated_by_cancellation"
          severity="warn"
          :closable="false"
          >This draft was invalidated by a policy cancellation and is retained for reference only.</Message
        >
        <Message
          v-else-if="selected.status === 'draft' && !currentSource"
          severity="warn"
          :closable="false"
          >This draft is based on superseded coverage and is retained for reference. Start a new
          draft from the current contract and reapply the intended changes explicitly.</Message
        >
        <template v-if="editing && account">
          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <label class="flex flex-col gap-1 text-sm text-surface-700"
              >Effective time (Toronto)<InputText
                v-model="draftEffectiveAt"
                type="datetime-local"
                :disabled="editorBusy"
            /></label>
            <label class="flex flex-col gap-1 text-sm text-surface-700"
              >Signed change premium<InputNumber
                v-model="changePremium"
                mode="currency"
                currency="CAD"
                locale="en-CA"
                :disabled="editorBusy"
              /><span class="text-sm text-surface-500"
                >Additional/refund for the remainder of the term; leave blank if unknown. $0 is
                valid.</span
              ></label
            >
            <label class="flex flex-col gap-1 text-sm text-surface-700"
              >Notes (optional)<Textarea v-model="notes" rows="2" :disabled="editorBusy"
            /></label>
          </div>
          <Message severity="info" :closable="false">
            Insurer, policy number, term dates and opening premium are read-only. Named insureds and
            mailing address may be updated on this change. Commission rates are the term's saved
            rates, not current agreement rates.
          </Message>
          <PolicyRewriteAutoQuoteForm
            v-if="autoEditorQuote"
            :key="editorKey"
            :customer-code="customerCode"
            :account="account"
            :members="members"
            :quote="autoEditorQuote"
            :change-draft="{
              effectiveDate: draftEffectiveAt.slice(0, 10),
              save: saveDraft,
              issue: prepareIssue,
            }"
            @busy="editorBusy = $event"
            @saved="draftSaved"
            @cancel="editing = false"
          >
            <template #heading
              ><h3 class="m-0 text-lg font-semibold text-surface-900">
                Edit change draft
              </h3></template
            >
            <template #extra-tabs><Tab value="changes">Changes</Tab></template>
            <template #extra-panels
              ><TabPanel value="changes" class="pt-4"
                ><RewriteChangeComparison
                  :differences="differences"
                  :before="baseSnapshot"
                  :after="selected.contract_snapshot" /></TabPanel
            ></template>
          </PolicyRewriteAutoQuoteForm>
          <RewriteHomeQuoteForm
            v-else-if="homeEditorQuote"
            :key="editorKey"
            :customer-code="customerCode"
            :account="account"
            :members="members"
            :quote="homeEditorQuote"
            :change-draft="{
              save: saveHomeDraft,
              issue: prepareHomeIssue,
            }"
            @busy="editorBusy = $event"
            @saved="draftSaved"
            @cancel="editing = false"
          >
            <template #heading>
              <h3 class="m-0 text-lg font-semibold text-surface-900">Edit Home change draft</h3>
            </template>
            <template #extra-tabs><Tab value="changes">Changes</Tab></template>
            <template #extra-panels>
              <TabPanel value="changes" class="pt-4">
                <RewriteChangeComparison
                  :differences="differences"
                  :before="baseSnapshot"
                  :after="selected.contract_snapshot"
                />
              </TabPanel>
            </template>
          </RewriteHomeQuoteForm>
          <RewriteGarageAutoQuoteForm
            v-else-if="garageAutoEditorQuote"
            :key="editorKey"
            :customer-code="customerCode"
            :account="account"
            :members="members"
            :quote="garageAutoEditorQuote"
            :change-draft="{
              save: saveGarageAutoDraft,
              issue: prepareGarageAutoIssue,
            }"
            @busy="editorBusy = $event"
            @saved="draftSaved"
            @cancel="editing = false"
          >
            <template #heading>
              <h3 class="m-0 text-lg font-semibold text-surface-900">
                Edit Garage Auto change draft
              </h3>
            </template>
            <template #extra-tabs><Tab value="changes">Changes</Tab></template>
            <template #extra-panels>
              <TabPanel value="changes" class="pt-4">
                <RewriteChangeComparison
                  :differences="differences"
                  :before="baseSnapshot"
                  :after="selected.contract_snapshot"
                />
              </TabPanel>
            </template>
          </RewriteGarageAutoQuoteForm>
          <div
            v-else-if="
              (isForm && formBundle && formContract) || (isCommercial && commercialContract)
            "
            class="space-y-4"
          >
            <Tabs v-if="commercialContract && isCommercial" v-model:value="commercialEditTab">
              <TabList class="overflow-x-auto">
                <Tab value="policy-information">Policy Information</Tab>
                <Tab value="customer-information">Customer Information</Tab>
                <Tab value="operations">Operations</Tab>
                <Tab value="location-information">Location Information</Tab>
                <Tab value="location-coverage">Location Coverage</Tab>
                <Tab value="non-location-coverages">Non-Location Coverages</Tab>
                <Tab value="liability">Liability</Tab>
                <Tab value="changes">Changes</Tab>
              </TabList>
              <TabPanels>
                <TabPanel value="policy-information" class="pt-4">
                  <RewritePolicyInformationPanel
                    v-if="formPolicyInformation"
                    v-model="formPolicyInformation"
                    v-model:refresh-account-address="refreshAccountAddress"
                    :account="account"
                    :members="members"
                    :saved-addresses="selected.contract_snapshot.resolved_addresses ?? null"
                    :company-choices="[
                      {
                        id: selected.contract_snapshot.insurance_company_id,
                        name: selected.contract_snapshot.commission_basis.company.name,
                      },
                    ]"
                    locked-identity
                    hide-risk-address
                    :show-save="false"
                    :readonly="editorBusy"
                  >
                    <RewriteCommercialBrokerDeclaration
                      v-model="commercialContract.broker_declaration"
                      :broker="
                        selected.contract_snapshot.document_details?.broker_information ??
                        quote?.broker_information
                      "
                      :readonly="editorBusy"
                    />
                  </RewritePolicyInformationPanel>
                </TabPanel>
                <TabPanel value="customer-information" class="pt-4">
                  <RewriteCommercialCustomerInformation
                    v-model="commercialContract"
                    :named-insured-names="commercialInsuredNames"
                    :postal-address="commercialEffectivePostalAddress"
                    :readonly="editorBusy"
                  />
                </TabPanel>
                <TabPanel value="operations" class="pt-4">
                  <RewriteCommercialOperations
                    v-model="commercialContract"
                    :readonly="editorBusy"
                  />
                </TabPanel>
                <TabPanel value="location-information" class="pt-4">
                  <RewriteCommercialLocations
                    v-model="commercialContract"
                    v-model:selection="commercialSelectedLocation"
                    mode="information"
                    :readonly="editorBusy"
                  />
                </TabPanel>
                <TabPanel value="location-coverage" class="pt-4">
                  <RewriteCommercialLocations
                    v-model="commercialContract"
                    v-model:selection="commercialSelectedLocation"
                    mode="coverage"
                    :readonly="editorBusy"
                  />
                </TabPanel>
                <TabPanel value="non-location-coverages" class="pt-4">
                  <RewriteCommercialNonLocationCoverages
                    v-model="commercialContract"
                    :readonly="editorBusy"
                  />
                </TabPanel>
                <TabPanel value="liability" class="pt-4">
                  <RewriteCommercialLiability
                    v-model="commercialContract"
                    :readonly="editorBusy"
                  />
                </TabPanel>
                <TabPanel value="changes" class="pt-4">
                  <RewriteChangeComparison
                    :differences="differences"
                    :before="baseSnapshot"
                    :after="selected.contract_snapshot"
                  />
                </TabPanel>
              </TabPanels>
            </Tabs>
            <template v-else-if="formBundle && formContract">
              <RewritePolicyInformationPanel
                v-if="formPolicyInformation"
                v-model="formPolicyInformation"
                v-model:refresh-account-address="refreshAccountAddress"
                :account="account"
                :members="members"
                :saved-addresses="selected.contract_snapshot.resolved_addresses ?? null"
                :company-choices="[
                  {
                    id: selected.contract_snapshot.insurance_company_id,
                    name: selected.contract_snapshot.commission_basis.company.name,
                  },
                ]"
                locked-identity
                hide-risk-address
                :show-save="false"
                :readonly="editorBusy"
              />
              <PolicyRewriteCoverageFormEditor
                v-model="formContract"
                :form="formBundle.form"
                :source-context="formBundle.source_context"
                :readonly="editorBusy"
              />
            </template>
            <div class="flex flex-wrap justify-end gap-2 border-t border-surface-200 pt-4">
              <Button
                label="Cancel"
                severity="secondary"
                :disabled="editorBusy"
                @click="editing = false"
              />
              <Button
                label="Save draft"
                icon="pi pi-save"
                severity="secondary"
                :loading="editorBusy"
                :disabled="editorBusy"
                @click="saveFormDraft()"
              />
              <Button
                v-if="canStrict('policies.issue')"
                label="Review and issue"
                icon="pi pi-check"
                :loading="editorBusy"
                :disabled="editorBusy"
                @click="saveFormDraft('issue')"
              />
            </div>
          </div>
          <Message v-else severity="error" :closable="false">
            This contract type is not supported by the change editor.
          </Message>
        </template>
        <template v-else>
          <p class="text-sm text-surface-700">
            Effective {{ historyEffectiveDate(selected.effective_at) }} · Signed quoted change
            premium:
            <strong>{{
              selected.premium == null ? "Pending" : formatCurrency(selected.premium)
            }}</strong
            ><span v-if="selected.bound_at">
              · Bound {{ historyEffectiveDate(selected.bound_at) }}</span
            >
          </p>
          <p v-if="selected.notes" class="text-sm text-surface-700 whitespace-pre-wrap">
            {{ selected.notes }}
          </p>
          <template v-if="isForm || isCommercial">
            <template v-if="commercialSelected || (formSelectedContract && formBundle)">
              <Tabs v-if="commercialSelected" v-model:value="detailTab">
                <TabList class="overflow-x-auto">
                  <Tab value="policy-information">Policy Information</Tab>
                  <Tab value="customer-information">Customer Information</Tab>
                  <Tab value="operations">Operations</Tab>
                  <Tab value="location-information">Location Information</Tab>
                  <Tab value="location-coverage">Location Coverage</Tab>
                  <Tab value="non-location-coverages">Non-Location Coverages</Tab>
                  <Tab value="liability">Liability</Tab>
                  <Tab value="changes">Changes</Tab>
                </TabList>
                <TabPanels>
                  <TabPanel value="policy-information" class="pt-4">
                    <RewritePolicyInformationSnapshot :snapshot="selected.contract_snapshot" />
                    <RewriteCommercialBrokerDeclaration
                      :model-value="commercialSelected.broker_declaration"
                      :broker="
                        selected.contract_snapshot.document_details?.broker_information ??
                        quote?.broker_information
                      "
                      readonly
                      class="mt-4"
                    />
                  </TabPanel>
                  <TabPanel value="customer-information" class="pt-4">
                    <RewriteCommercialCustomerInformation
                      :model-value="commercialSelected"
                      :named-insured-names="
                        selected.contract_snapshot.named_insureds.map(
                          (row) =>
                            row.company_name ||
                            [row.first_name, row.last_name].filter(Boolean).join(' '),
                        )
                      "
                      readonly
                    />
                  </TabPanel>
                  <TabPanel value="operations" class="pt-4">
                    <RewriteCommercialOperations :model-value="commercialSelected" readonly />
                  </TabPanel>
                  <TabPanel value="location-information" class="pt-4">
                    <RewriteCommercialLocations
                      :model-value="commercialSelected"
                      v-model:selection="commercialSelectedLocation"
                      mode="information"
                      readonly
                    />
                  </TabPanel>
                  <TabPanel value="location-coverage" class="pt-4">
                    <RewriteCommercialLocations
                      :model-value="commercialSelected"
                      v-model:selection="commercialSelectedLocation"
                      mode="coverage"
                      readonly
                    />
                  </TabPanel>
                  <TabPanel value="non-location-coverages" class="pt-4">
                    <RewriteCommercialNonLocationCoverages
                      :model-value="commercialSelected"
                      readonly
                    />
                  </TabPanel>
                  <TabPanel value="liability" class="pt-4">
                    <RewriteCommercialLiability :model-value="commercialSelected" readonly />
                  </TabPanel>
                  <TabPanel value="changes" class="pt-4">
                    <section class="space-y-3" aria-label="Policy change comparison">
                      <h4 class="m-0 text-sm font-semibold text-surface-900">Change comparison</h4>
                      <RewriteChangeComparison
                        :differences="differences"
                        :before="baseSnapshot"
                        :after="selected.contract_snapshot"
                      />
                    </section>
                  </TabPanel>
                </TabPanels>
              </Tabs>
              <template v-else-if="formBundle && formSelectedContract">
                <RewritePolicyInformationSnapshot :snapshot="selected.contract_snapshot" />
                <PolicyRewriteCoverageFormEditor
                  :form="formBundle.form"
                  :model-value="formSelectedContract"
                  :source-context="formBundle.source_context"
                  readonly
                />
                <section class="space-y-3" aria-label="Policy change comparison">
                  <h4 class="m-0 text-sm font-semibold text-surface-900">Change comparison</h4>
                  <RewriteChangeComparison
                    :differences="differences"
                    :before="baseSnapshot"
                    :after="selected.contract_snapshot"
                  />
                </section>
              </template>
              <section
                v-if="selected.transactions.length"
                class="space-y-3"
                aria-label="Change financial transactions"
              >
                <h4 class="m-0 text-sm font-semibold text-surface-900">Financial transactions</h4>
                <div
                  v-for="transaction in selected.transactions"
                  :key="transaction.id"
                  class="flex flex-wrap items-center gap-3 border-t border-surface-200 pt-3"
                >
                  <span class="text-sm font-semibold text-surface-900">
                    {{ transaction.transaction_type === "PCH_REV" ? "Reversal" : "Policy change" }}
                    #{{ transaction.id }}
                  </span>
                  <Tag
                    :value="transaction.status === 'confirmed' ? 'Finalized' : 'Pending'"
                    :severity="transaction.status === 'confirmed' ? 'success' : 'warn'"
                  />
                  <span class="text-sm text-surface-700">
                    Premium
                    {{
                      transaction.premium == null ? "Pending" : formatCurrency(transaction.premium)
                    }}
                    · Statement {{ transaction.statement_month || "Pending" }}
                  </span>
                  <span v-if="transaction.status === 'confirmed'" class="text-sm text-surface-700">
                    Gross {{ formatCurrency(transaction.gross_commission) }} · Brokerage
                    {{ formatCurrency(transaction.brokerage_amount) }} · Branch
                    {{ formatCurrency(transaction.branch_amount) }} · Agent
                    {{ formatCurrency(transaction.agent_amount) }}
                  </span>
                  <Button
                    v-else-if="canConfirmFinancials"
                    label="Finalize financials"
                    icon="pi pi-calculator"
                    severity="secondary"
                    size="small"
                    :disabled="disabled"
                    @click="openFinancials(transaction)"
                  />
                </div>
              </section>
            </template>
            <Message v-else severity="error" :closable="false">
              This saved commercial change snapshot is invalid. No contract details are shown.
            </Message>
          </template>
          <template v-else-if="isHome">
            <template v-if="homeSelectedContract">
              <RewritePolicyInformationSnapshot :snapshot="selected.contract_snapshot" />
              <RewriteHomeContractSnapshot :contract="homeSelectedContract" />
              <section class="space-y-3" aria-label="Home policy change comparison">
                <h4 class="m-0 text-sm font-semibold text-surface-900">Change comparison</h4>
                <RewriteChangeComparison
                  :differences="differences"
                  :before="baseSnapshot"
                  :after="selected.contract_snapshot"
                />
              </section>
              <section
                v-if="selected.transactions.length"
                class="space-y-3"
                aria-label="Change financial transactions"
              >
                <h4 class="m-0 text-sm font-semibold text-surface-900">Financial transactions</h4>
                <div
                  v-for="transaction in selected.transactions"
                  :key="transaction.id"
                  class="flex flex-wrap items-center gap-3 border-t border-surface-200 pt-3"
                >
                  <span class="text-sm font-semibold text-surface-900">
                    {{ transaction.transaction_type === "PCH_REV" ? "Reversal" : "Policy change" }}
                    #{{ transaction.id }}
                  </span>
                  <Tag
                    :value="transaction.status === 'confirmed' ? 'Finalized' : 'Pending'"
                    :severity="transaction.status === 'confirmed' ? 'success' : 'warn'"
                  />
                  <span class="text-sm text-surface-700">
                    Premium
                    {{
                      transaction.premium == null ? "Pending" : formatCurrency(transaction.premium)
                    }}
                    · Statement {{ transaction.statement_month || "Pending" }}
                  </span>
                  <span v-if="transaction.status === 'confirmed'" class="text-sm text-surface-700">
                    Gross {{ formatCurrency(transaction.gross_commission) }} · Brokerage
                    {{ formatCurrency(transaction.brokerage_amount) }} · Branch
                    {{ formatCurrency(transaction.branch_amount) }} · Agent
                    {{ formatCurrency(transaction.agent_amount) }}
                  </span>
                  <Button
                    v-else-if="canConfirmFinancials"
                    label="Finalize financials"
                    icon="pi pi-calculator"
                    severity="secondary"
                    size="small"
                    :disabled="disabled"
                    @click="openFinancials(transaction)"
                  />
                </div>
              </section>
            </template>
            <Message v-else severity="error" :closable="false">
              This saved Home change snapshot is invalid. No contract details are shown.
            </Message>
          </template>
          <template v-else-if="isGarageAuto">
            <template v-if="garageAutoSelectedContract">
              <RewritePolicyInformationSnapshot :snapshot="selected.contract_snapshot" />
              <RewriteGarageAutoContractSnapshot :contract="garageAutoSelectedContract" />
              <section class="space-y-3" aria-label="Garage Auto policy change comparison">
                <h4 class="m-0 text-sm font-semibold text-surface-900">Change comparison</h4>
                <RewriteChangeComparison
                  :differences="differences"
                  :before="baseSnapshot"
                  :after="selected.contract_snapshot"
                />
              </section>
              <section
                v-if="selected.transactions.length"
                class="space-y-3"
                aria-label="Change financial transactions"
              >
                <h4 class="m-0 text-sm font-semibold text-surface-900">Financial transactions</h4>
                <div
                  v-for="transaction in selected.transactions"
                  :key="transaction.id"
                  class="flex flex-wrap items-center gap-3 border-t border-surface-200 pt-3"
                >
                  <span class="text-sm font-semibold text-surface-900">
                    {{ transaction.transaction_type === "PCH_REV" ? "Reversal" : "Policy change" }}
                    #{{ transaction.id }}
                  </span>
                  <Tag
                    :value="transaction.status === 'confirmed' ? 'Finalized' : 'Pending'"
                    :severity="transaction.status === 'confirmed' ? 'success' : 'warn'"
                  />
                  <span class="text-sm text-surface-700">
                    Premium
                    {{
                      transaction.premium == null ? "Pending" : formatCurrency(transaction.premium)
                    }}
                    · Statement {{ transaction.statement_month || "Pending" }}
                  </span>
                  <span v-if="transaction.status === 'confirmed'" class="text-sm text-surface-700">
                    Gross {{ formatCurrency(transaction.gross_commission) }} · Brokerage
                    {{ formatCurrency(transaction.brokerage_amount) }} · Branch
                    {{ formatCurrency(transaction.branch_amount) }} · Agent
                    {{ formatCurrency(transaction.agent_amount) }}
                  </span>
                  <Button
                    v-else-if="canConfirmFinancials"
                    label="Finalize financials"
                    icon="pi pi-calculator"
                    severity="secondary"
                    size="small"
                    :disabled="disabled"
                    @click="openFinancials(transaction)"
                  />
                </div>
              </section>
            </template>
            <Message v-else severity="error" :closable="false">
              This saved Garage Auto change snapshot is invalid. No contract details are shown.
            </Message>
          </template>
          <RewriteContractDetails
            v-else-if="autoSelectedSnapshot"
            :snapshot="autoSelectedSnapshot"
            :initial-tab="detailTab"
          >
            <template #changes
              ><RewriteChangeComparison
                :differences="differences"
                :before="baseSnapshot"
                :after="selected.contract_snapshot"
            /></template>
            <template v-if="selected.transactions.length" #financials>
              <section
                v-if="selected.transactions.length"
                class="space-y-3"
                aria-label="Change financial transactions"
              >
                <h4 class="m-0 text-sm font-semibold text-surface-900">Financial transactions</h4>
                <div
                  v-for="transaction in selected.transactions"
                  :key="transaction.id"
                  class="flex flex-wrap items-center gap-3 border-t border-surface-200 pt-3"
                >
                  <span class="text-sm font-semibold text-surface-900"
                    >{{
                      transaction.transaction_type === "PCH_REV" ? "Reversal" : "Policy change"
                    }}
                    #{{ transaction.id }}</span
                  >
                  <Tag
                    :value="transaction.status === 'confirmed' ? 'Finalized' : 'Pending'"
                    :severity="transaction.status === 'confirmed' ? 'success' : 'warn'"
                  />
                  <span class="text-sm text-surface-700"
                    >Premium
                    {{
                      transaction.premium == null ? "Pending" : formatCurrency(transaction.premium)
                    }}
                    · Statement {{ transaction.statement_month || "Pending" }}</span
                  >
                  <span v-if="transaction.status === 'confirmed'" class="text-sm text-surface-700"
                    >Gross {{ formatCurrency(transaction.gross_commission) }} · Brokerage
                    {{ formatCurrency(transaction.brokerage_amount) }} · Branch
                    {{ formatCurrency(transaction.branch_amount) }} · Agent
                    {{ formatCurrency(transaction.agent_amount) }}</span
                  >
                  <Button
                    v-else-if="canConfirmFinancials"
                    label="Finalize financials"
                    icon="pi pi-calculator"
                    severity="secondary"
                    size="small"
                    :disabled="disabled"
                    @click="openFinancials(transaction)"
                  />
                </div>
              </section>
            </template>
          </RewriteContractDetails>
          <Message v-else severity="error" :closable="false">
            This saved contract snapshot is invalid. No contract details are shown.
          </Message>
        </template>
      </section>
    </template>
    <Dialog
      :visible="!!confirmation"
      :header="confirmation === 'reverse' ? 'Reverse this policy change?' : 'Issue policy change?'"
      modal
      :closable="!busy"
      :close-on-escape="!busy"
      :style="{ width: '38rem', maxWidth: 'calc(100vw - 2rem)' }"
      @update:visible="!busy && (confirmation = null)"
    >
      <div class="space-y-4">
        <Message v-if="dialogError" severity="error" :closable="false">{{ dialogError }}</Message>
        <p class="text-sm text-surface-700">
          {{
            confirmation === "reverse"
              ? "Restore the prior contract as if this change had not applied. The original issue and its linked financial reversal remain in history. This does not cancel the policy."
              : "Issue only the saved reviewed contract shown in the before/after comparison. Draft edits are not issued."
          }}
        </p>
        <label class="flex items-center gap-2 text-sm text-surface-700" :for="pendingRadioId"
          ><RadioButton
            v-model="financialChoice"
            :input-id="pendingRadioId"
            :name="financialRadioName"
            value="pending"
          /><span>Leave financials pending</span></label
        >
        <label class="flex items-center gap-2 text-sm text-surface-700" :for="finalizeRadioId"
          ><RadioButton
            v-model="financialChoice"
            :input-id="finalizeRadioId"
            :name="financialRadioName"
            value="finalize"
            :disabled="!canFinalizeAtConfirmation"
          /><span>Finalize financials now</span></label
        >
        <p v-if="!canFinalizeAtConfirmation" class="text-sm text-surface-500">
          {{
            !canConfirmFinancials
              ? "You do not have permission to confirm financials for this policy. Leave financials pending instead."
              : confirmation === "issue"
                ? "A known signed premium is required to finalize; coverage can still be issued with financials pending."
                : "Finalize the original transaction first, or reverse coverage now with financials pending."
          }}
        </p>
        <label
          v-if="financialChoice === 'finalize'"
          class="flex flex-col gap-1 text-sm text-surface-700"
          >Statement month<InputText v-model="month" type="month"
        /></label>
        <label v-if="confirmation === 'issue'" class="flex flex-col gap-1 text-sm text-surface-700"
          >Actual binding time (Toronto, optional)<InputText
            v-model="boundAt"
            type="datetime-local"
          /><span class="text-sm text-surface-500"
            >Leave blank to record binding now. Entry time is recorded separately.</span
          ></label
        >
        <div
          v-if="confirmation === 'issue' && canStrict('documents.generate')"
          class="flex flex-col gap-1"
        >
          <label class="flex items-center gap-2 text-sm text-surface-700" :for="generateLetterId"
            ><Checkbox v-model="generateLetter" binary :input-id="generateLetterId" /><span
              >Generate change letter</span
            ></label
          >
          <p class="m-0 text-sm text-surface-500">
            A letter is created only when a change letter template applies to this policy.
          </p>
        </div>
      </div>
      <template #footer
        ><Button
          label="Cancel"
          severity="secondary"
          :disabled="busy"
          @click="confirmation = null" /><Button
          :label="confirmation === 'reverse' ? 'Confirm reversal' : 'Issue policy change'"
          :severity="confirmation === 'reverse' ? 'danger' : 'primary'"
          :loading="busy"
          :disabled="
            !financialChoice ||
            (financialChoice === 'finalize' &&
              (!canFinalizeAtConfirmation || !/^\d{4}-(0[1-9]|1[0-2])$/.test(month)))
          "
          @click="submitConfirmation"
      /></template>
    </Dialog>
    <Dialog
      :visible="!!financialTarget"
      header="Finalize change financials"
      modal
      :closable="!busy"
      :close-on-escape="!busy"
      :style="{ width: '34rem', maxWidth: 'calc(100vw - 2rem)' }"
      @update:visible="!busy && (financialTarget = null)"
    >
      <div class="space-y-4">
        <Message v-if="dialogError" severity="error" :closable="false">{{ dialogError }}</Message>
        <Message
          v-if="
            financialTarget?.transaction_type === 'PCH_REV' &&
            reversalOriginal?.status !== 'confirmed'
          "
          severity="warn"
          :closable="false"
          >Finalize the original change first. The reversal must exactly negate its finalized
          premium and commission amounts.</Message
        >
        <label class="flex flex-col gap-1 text-sm text-surface-700"
          >Signed insurer premium<InputNumber
            v-model="finalPremium"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            :disabled="busy || financialTarget?.transaction_type === 'PCH_REV'"
        /></label>
        <label class="flex flex-col gap-1 text-sm text-surface-700"
          >Statement month<InputText v-model="finalMonth" type="month" :disabled="busy"
        /></label>
        <p class="text-sm text-surface-500">
          The term's original commission basis applies. Finalization does not modify coverage or
          saved revisions. Use Edit transactions for audited financial corrections.
        </p>
      </div>
      <template #footer
        ><Button
          label="Cancel"
          severity="secondary"
          :disabled="busy"
          @click="financialTarget = null" /><Button
          label="Confirm financials"
          :loading="busy"
          :disabled="
            finalPremium == null ||
            !/^\d{4}-(0[1-9]|1[0-2])$/.test(finalMonth) ||
            (financialTarget?.transaction_type === 'PCH_REV' &&
              reversalOriginal?.status !== 'confirmed')
          "
          @click="finalize"
      /></template>
    </Dialog>
    <RewritePolicyChangeLetterDialog
      v-if="selected && quote"
      v-model:visible="showChangeLetterDialog"
      :customer-code="customerCode"
      :quote-id="quote.id"
      :change-id="selected.id"
      :change-status="selected.status"
      :effective-at="selected.effective_at"
      :initial-note="selected.notes"
      :has-removed-driver="selectedHasRemovedDriver"
      @generated="onChangeLetterGenerated"
    />
  </div>
</template>
