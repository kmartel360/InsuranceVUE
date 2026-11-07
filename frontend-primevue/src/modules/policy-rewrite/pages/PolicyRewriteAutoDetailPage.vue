<script setup lang="ts">
import { computed, nextTick, onMounted, onActivated, ref, watch } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Message from "primevue/message";
import InputText from "primevue/inputtext";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Dialog from "primevue/dialog";
import {
  policyRewriteApi,
  type PolicyRewriteRevisionDetail,
  type RewriteAutoDriver,
  type PolicyRewriteRevision,
  type PolicyRewriteChange,
} from "@/services/policyRewriteApi";
import { useTabStore } from "@/stores/tabs";
import { formatCurrency, formatDate } from "@/utils/formatters";
import RewriteSnapshotFields from "../components/RewriteSnapshotFields.vue";
import RewriteAutoVehicleDetails from "../components/RewriteAutoVehicleDetails.vue";
import { historyAmount, historyEffectiveDate } from "../services/transactionHistory";

const props = defineProps<{
  customerCode: string;
  quoteId: string;
  revisionId?: string | (string | null)[] | undefined;
}>();
const router = useRouter();
const tabs = useTabStore();
const detail = ref<PolicyRewriteRevisionDetail | null>(null);
const historyChanges = ref<PolicyRewriteChange[]>([]);
const historyError = ref("");
const historyVersion = ref<number | null>(null);
const withdrawTarget = ref<PolicyRewriteChange | null>(null);
const withdrawing = ref(false);
const draftError = ref("");
const draftConflict = ref(false);
const drafts = computed(() => historyChanges.value.filter((row) => row.status === "draft"));
const selectedId = ref<number | null>(null);
const loading = ref(true);
const error = ref("");
const revisionError = ref("");
const statementMonth = ref("");
const finalizing = ref(false);
const financialError = ref("");
const financialSuccess = ref("");
const financialConflict = ref(false);
const financialSection = ref<HTMLElement | null>(null);
const activeTab = ref("policy-information");
const expandedDrivers = ref<Record<string, boolean>>({});
const expandedVehicles = ref<Record<string, boolean>>({});
watch(selectedId, () => {
  expandedDrivers.value = {};
  expandedVehicles.value = {};
});
const revision = computed(() => detail.value?.revisions.find((row) => row.id === selectedId.value));
const snapshot = computed(() => revision.value?.contract_snapshot);
const transactionRevisions = computed(
  () =>
    detail.value?.revisions.filter(
      (row) => row.revision_type === "issue" || row.revision_type === "change_issue",
    ) ?? [],
);
const issuedRevisionMissing = computed(
  () =>
    detail.value?.status === "issued" &&
    !detail.value.revisions.some((row) => row.revision_type === "issue"),
);
function revisionLabel(row: PolicyRewriteRevisionDetail["revisions"][number]) {
  const label = {
    issue: "Issued",
    review: "Reviewed",
    change_issue: `Issued change #${row.change_id}`,
    change_review: `Reviewed change #${row.change_id}`,
  }[row.revision_type];
  return `${label} · version ${row.quote_version}${row.change_status === "reversed" ? " · Reversed" : ""}`;
}
function historyType(row: PolicyRewriteRevision) {
  if (row.revision_type.startsWith("change_")) return "Policy Change";
  const type =
    historyTransaction(row)?.transaction_type ??
    row.contract_snapshot.commission_basis.transaction_type;
  return type === "RWL" ? "Renewal" : "New Business";
}
function historyTransaction(row: PolicyRewriteRevision) {
  if (row.revision_type === "issue") return detail.value?.transaction;
  if (row.revision_type === "change_issue") {
    const changeId = row.change_id ?? row.contract_snapshot._change?.id;
    return historyChanges.value
      .find((change) => change.id === changeId)
      ?.transactions.find((transaction) => transaction.transaction_type === "PCH");
  }
  return null;
}
function historyPremium(row: PolicyRewriteRevision) {
  const transaction = historyTransaction(row);
  if (transaction) return transaction.premium;
  return row.contract_snapshot._change
    ? row.contract_snapshot._change.premium
    : row.contract_snapshot.premium;
}
function selectRevision() {
  if (!detail.value) return;
  revisionError.value = "";
  selectedId.value = null;
  if (props.revisionId !== undefined) {
    const requested = props.revisionId;
    const id =
      typeof requested === "string" && /^[1-9]\d*$/.test(requested) ? Number(requested) : NaN;
    if (!Number.isSafeInteger(id) || !detail.value.revisions.some((row) => row.id === id)) {
      revisionError.value = "This saved revision is invalid or unavailable for this policy.";
      return;
    }
    selectedId.value = id;
  } else {
    selectedId.value =
      (
        detail.value.revisions.find(
          (row) => row.revision_type === "change_issue" && row.change_status === "issued",
        ) ??
        detail.value.revisions.find((row) => row.revision_type === "issue") ??
        detail.value.revisions[0]
      )?.id ?? null;
  }
  activeTab.value = "policy-information";
}
function openRevision(id: number) {
  return router.push({
    name: "policy-rewrite-auto-detail",
    params: { customerCode: props.customerCode, quoteId: props.quoteId },
    query: { revision: String(id) },
  });
}
function openDraft(draft: PolicyRewriteChange) {
  if (withdrawing.value) return;
  return router.push({
    name: "policy-rewrite-auto-changes",
    params: { customerCode: props.customerCode, quoteId: props.quoteId },
    query: { change: String(draft.id), action: "edit" },
  });
}
async function withdrawDraft() {
  if (
    !withdrawTarget.value ||
    historyVersion.value == null ||
    withdrawing.value ||
    draftConflict.value
  )
    return;
  withdrawing.value = true;
  draftError.value = "";
  try {
    const result = await policyRewriteApi.commandAutoChange(
      props.customerCode,
      Number(props.quoteId),
      withdrawTarget.value.id,
      "withdraw",
      { version: historyVersion.value },
    );
    historyChanges.value = historyChanges.value.map((row) =>
      row.id === result.change.id ? result.change : { ...row, reviewed: false },
    );
    historyVersion.value = result.version;
    if (detail.value) detail.value.version = result.version;
    withdrawTarget.value = null;
  } catch (cause: unknown) {
    const response = cause as { response?: { status?: number; data?: { message?: string } } };
    draftConflict.value = response.response?.status === 409;
    draftError.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not withdraw this draft.");
  } finally {
    withdrawing.value = false;
  }
}
watch(() => props.revisionId, selectRevision);
const addresses = computed(() => Object.entries(snapshot.value?.resolved_addresses ?? {}));
const staleReview = computed(
  () => detail.value?.status === "quote" && revision.value?.quote_version !== detail.value.version,
);
function timestamp(value: string) {
  // Rewrite timestamps are stored as naive UTC, not browser-local wall time.
  return new Date(/(?:Z|[+-]\d\d:\d\d)$/.test(value) ? value : `${value}Z`).toLocaleString("en-CA");
}
function name(value: {
  company_name?: string | null;
  first_name?: string | null;
  last_name?: string | null;
}) {
  return (
    value.company_name ||
    [value.first_name, value.last_name].filter(Boolean).join(" ") ||
    "Name not recorded"
  );
}
function driverIdentity(driver: RewriteAutoDriver) {
  return {
    first_name: driver.first_name?.trim() || driver.member_snapshot?.first_name || null,
    last_name: driver.last_name?.trim() || driver.member_snapshot?.last_name || null,
    date_of_birth: driver.date_of_birth || driver.member_snapshot?.date_of_birth || null,
  };
}
function driverName(driver: RewriteAutoDriver) {
  const identity = driverIdentity(driver);
  return [identity.first_name, identity.last_name].filter(Boolean).join(" ") || "-";
}
function driverYearsLicensed(driver: RewriteAutoDriver) {
  if (driver.years_licensed != null) return driver.years_licensed;
  const start = driver.g2_date;
  const effective = snapshot.value?.start_date;
  if (!start || !effective) return null;
  const validDate = (value: string) => {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
    const date = new Date(`${value}T00:00:00Z`);
    return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value;
  };
  if (!validDate(start) || !validDate(effective) || effective < start) return null;
  return (
    Number(effective.slice(0, 4)) -
    Number(start.slice(0, 4)) -
    (effective.slice(5) < start.slice(5) ? 1 : 0)
  );
}
function driverAssignments(driver: RewriteAutoDriver) {
  const vehicleName = (key: string) => {
    const vehicle = snapshot.value?.auto_contract.vehicles.find((item) => item.vehicle_key === key);
    return vehicle ? `${vehicle.year} ${vehicle.make} ${vehicle.model} (${key})` : key;
  };
  return (
    driver.vehicle_assignments?.map((row) => ({
      vehicle: vehicleName(row.vehicle_key),
      role: row.role,
    })) ??
    (driver.principal_vehicle_key
      ? [
          {
            vehicle: vehicleName(driver.principal_vehicle_key),
            role: driver.role,
          },
        ]
      : [])
  );
}
function driverDetails(driver: RewriteAutoDriver) {
  return [
    {
      title: "Identity",
      value: {
        first_name: driverIdentity(driver).first_name,
        last_name: driverIdentity(driver).last_name,
        gender: driver.gender,
        date_of_birth: driverIdentity(driver).date_of_birth,
        marital_status: driver.marital_status,
        relationship: driver.relationship,
        retired: driver.retired,
        occupation: driver.occupation,
      },
    },
    {
      title: "Licence Information",
      value: {
        licence_number: driver.licence_number,
        licence_province: driver.licence_province,
        licence_class: driver.licence_class,
        years_licensed: driverYearsLicensed(driver),
        g1_date: driver.g1_date,
        g2_date: driver.g2_date,
        g_date: driver.g_date,
        drivers_training: driver.drivers_training,
      },
    },
    {
      title: "Insurance Information",
      value: {
        continuously_insured_since: driver.continuously_insured_since,
        current_carrier: driver.current_carrier,
        current_company_since: driver.current_company_since,
      },
    },
  ];
}
async function viewFinancials() {
  activeTab.value = "financials";
  await nextTick();
  financialSection.value?.focus();
}
async function load() {
  loading.value = true;
  error.value = "";
  detail.value = null;
  historyChanges.value = [];
  historyError.value = "";
  historyVersion.value = null;
  withdrawTarget.value = null;
  draftError.value = "";
  draftConflict.value = false;
  selectedId.value = null;
  statementMonth.value = "";
  financialError.value = "";
  financialSuccess.value = "";
  financialConflict.value = false;
  try {
    const id = Number(props.quoteId);
    if (!Number.isSafeInteger(id) || id < 1) throw new Error("This policy link is invalid.");
    const loaded = await policyRewriteApi.getAutoRevisions(props.customerCode, id);
    detail.value = loaded;
    selectRevision();
    if (loaded.status === "issued") {
      try {
        const changes = await policyRewriteApi.listAutoChanges(props.customerCode, id);
        historyChanges.value = changes.changes;
        historyVersion.value = changes.version;
        detail.value.version = changes.version;
      } catch {
        historyError.value = "Change financial history could not be loaded.";
      }
    }
    const number = loaded.revisions.find((row) => row.id === selectedId.value)?.contract_snapshot
      .policy_number;
    tabs.setTitle(router.currentRoute.value.fullPath, `${number || `Auto quote ${id}`} · Contract`);
  } catch (cause: unknown) {
    const response = cause as { response?: { data?: { message?: string } } };
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not load the saved Auto contract.");
  } finally {
    loading.value = false;
  }
}
async function finalizeFinancials() {
  if (!detail.value || finalizing.value || financialConflict.value) return;
  financialError.value = "";
  financialSuccess.value = "";
  if (!/^[0-9]{4}-(0[1-9]|1[0-2])$/.test(statementMonth.value)) {
    financialError.value = "Enter a statement month in YYYY-MM format.";
    return;
  }
  finalizing.value = true;
  try {
    const result = await policyRewriteApi.finalizeAutoFinancials(
      props.customerCode,
      detail.value.quote_id,
      { version: detail.value.version, statement_month: statementMonth.value },
    );
    detail.value = { ...detail.value, version: result.version, transaction: result.transaction };
    financialSuccess.value = "Financials finalized. The issued contract is unchanged.";
  } catch (cause: unknown) {
    const response = cause as { response?: { status?: number; data?: { message?: string } } };
    financialConflict.value = response.response?.status === 409;
    financialError.value =
      response.response?.data?.message ??
      "Could not finalize financials. Your entered month is retained.";
  } finally {
    finalizing.value = false;
  }
}
function back() {
  return router.push(
    `/accounts/${encodeURIComponent(props.customerCode)}?tab=${detail.value?.status === "issued" ? "policies" : "quotes"}`,
  );
}
onMounted(load);
let firstActivation = true;
onActivated(() => {
  if (firstActivation) {
    firstActivation = false;
  } else if (!finalizing.value && !statementMonth.value) {
    void load();
  }
});
</script>

<template>
  <div class="space-y-5">
    <header class="flex flex-wrap items-start justify-between gap-3">
      <div class="flex min-w-0 items-start gap-3">
        <Button
          icon="pi pi-arrow-left"
          :aria-label="
            detail?.status === 'issued' ? 'Back to account policies' : 'Back to account quotes'
          "
          text
          rounded
          severity="secondary"
          @click="back"
        />
        <div class="min-w-0">
          <h2 class="text-2xl font-bold text-surface-900 m-0 break-words">
            {{ snapshot?.policy_number || "Auto contract" }}
          </h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            Policy rewrite · Saved contract snapshots · Account {{ customerCode }}
          </p>
        </div>
      </div>
      <div v-if="detail" class="flex flex-wrap items-center gap-2">
        <Tag
          :value="detail.status === 'issued' ? 'Issued' : 'Quote'"
          :severity="detail.status === 'issued' ? 'success' : 'info'"
        />
        <Tag
          v-if="detail.status === 'issued' && detail.transaction?.status === 'pending'"
          value="Finance pending"
          severity="warn"
        />
        <Button
          v-if="detail.status === 'issued'"
          label="Policy Change"
          icon="pi pi-file-edit"
          severity="secondary"
          outlined
          @click="
            router.push({
              name: 'policy-rewrite-auto-changes',
              params: { customerCode, quoteId },
              query: { action: 'new' },
            })
          "
        />
        <Button
          v-if="detail.status === 'issued' && snapshot"
          label="View financials"
          icon="pi pi-calculator"
          severity="secondary"
          outlined
          @click="viewFinancials"
        />
      </div>
    </header>
    <div v-if="loading" class="space-y-4" role="status" aria-label="Loading saved contract">
      <Skeleton height="4rem" /><Skeleton height="22rem" />
    </div>
    <div v-else-if="error" class="space-y-3">
      <Message severity="error" :closable="false">{{ error }}</Message>
      <Button label="Retry" icon="pi pi-refresh" severity="secondary" @click="load" />
    </div>
    <template v-else-if="detail">
      <Message v-if="revisionError" severity="error" :closable="false">{{ revisionError }}</Message>
      <Message v-if="issuedRevisionMissing" severity="error" :closable="false">
        The issued snapshot is missing. This policy cannot be reconstructed from current quote or
        Member data.
      </Message>
      <Message
        v-if="!detail.revisions.length && !issuedRevisionMissing"
        severity="info"
        :closable="false"
      >
        No saved review yet. Return to account quotes and review the current quote to create a
        snapshot.
      </Message>
      <template v-if="snapshot && revision">
        <section class="space-y-3 rounded-xl border border-surface-200 bg-white p-4 md:p-6">
          <div class="flex flex-wrap items-end justify-between gap-3">
            <span aria-current="page" class="text-sm font-semibold text-surface-900">{{
              revisionLabel(revision)
            }}</span>
            <span class="text-sm text-surface-700"
              >Saved {{ timestamp(revision.created_at) }} · Operator
              {{ revision.created_by_user_id ?? "not recorded" }}</span
            >
          </div>
          <Message v-if="staleReview" severity="warn" :closable="false"
            >Historical review: the quote has changed since this revision. Review the current
            version before issue.</Message
          >
          <Message
            v-else-if="detail.status === 'issued' && revision.revision_type === 'review'"
            severity="info"
            :closable="false"
            >You are viewing a review, not the issued revision. Open the issued revision below to
            view the bound contract.</Message
          >
        </section>

        <Tabs v-model:value="activeTab">
          <TabList class="overflow-x-auto">
            <Tab value="policy-information">Policy Information</Tab>
            <Tab value="drivers">Drivers ({{ snapshot.auto_contract.drivers.length }})</Tab>
            <Tab value="vehicles"
              >Vehicles &amp; Coverages ({{ snapshot.auto_contract.vehicles.length }})</Tab
            >
            <Tab v-if="detail.status === 'issued'" value="financials">Financials</Tab>
          </TabList>
          <TabPanels>
            <TabPanel value="policy-information" class="pt-4">
              <section class="snapshot-policy-information bg-surface-50">
                <h3 class="m-0 mb-4 text-base font-semibold text-surface-900">
                  Policy information
                </h3>
                <div class="snapshot-policy-columns">
                  <section class="snapshot-policy-details min-w-0">
                    <h4 class="m-0 mb-3 text-xs font-semibold uppercase text-surface-500">
                      Policy Details
                    </h4>
                    <dl class="snapshot-policy-fields snapshot-white-panel m-0">
                      <div>
                        <dt class="text-sm text-surface-500">Policy number</dt>
                        <dd class="m-0 text-sm text-surface-700">
                          {{ snapshot.policy_number || "Not recorded" }}
                        </dd>
                      </div>
                      <div>
                        <dt class="text-sm text-surface-500">Insurer</dt>
                        <dd class="m-0 text-sm text-surface-700">
                          {{ snapshot.commission_basis.company.name }}
                        </dd>
                      </div>
                      <div>
                        <dt class="text-sm text-surface-500">Line of business</dt>
                        <dd class="m-0 text-sm text-surface-700">
                          {{ snapshot.commission_basis.line_of_business.name }}
                        </dd>
                      </div>
                      <div>
                        <dt class="text-sm text-surface-500">Term</dt>
                        <dd class="m-0 text-sm text-surface-700">
                          {{ formatDate(snapshot.start_date) }} –
                          {{ formatDate(snapshot.expiry_date) }}
                        </dd>
                      </div>
                      <div>
                        <dt class="text-sm text-surface-500">Opening premium</dt>
                        <dd class="m-0 text-sm font-semibold text-surface-900">
                          {{
                            snapshot.premium === null ? "Unknown" : formatCurrency(snapshot.premium)
                          }}
                        </dd>
                      </div>
                      <div>
                        <dt class="text-sm text-surface-500">Statement month at review</dt>
                        <dd class="m-0 text-sm text-surface-700">
                          {{ snapshot.statement_month ?? "Not recorded" }}
                        </dd>
                      </div>
                    </dl>
                  </section>
                  <section class="snapshot-policy-people min-w-0">
                    <h4 class="m-0 mb-3 text-xs font-semibold uppercase text-surface-500">
                      Named insureds
                    </h4>
                    <ul
                      class="snapshot-white-panel m-0 space-y-2 py-3 pl-8 pr-3 text-sm text-surface-700"
                    >
                      <li v-for="insured in snapshot.named_insureds" :key="insured.member_id">
                        {{ name(insured)
                        }}<span v-if="insured.date_of_birth">
                          · DOB {{ formatDate(insured.date_of_birth) }}</span
                        >
                      </li>
                    </ul>
                    <p v-if="!snapshot.named_insureds.length" class="text-sm text-surface-700">
                      No named insureds recorded.
                    </p>
                  </section>
                  <section class="snapshot-policy-addresses min-w-0">
                    <h4 class="m-0 mb-3 text-xs font-semibold uppercase text-surface-500">
                      Addresses
                    </h4>
                    <div v-if="addresses.length" class="snapshot-white-panel space-y-4 p-3">
                      <div v-for="[kind, address] in addresses" :key="kind">
                        <h4 class="m-0 mb-1 text-sm font-semibold text-surface-900">
                          {{ kind === "mailing" ? "Mailing address" : "Risk address" }}
                        </h4>
                        <p class="m-0 whitespace-pre-line break-words text-sm text-surface-700">
                          {{ Object.values(address).filter(Boolean).join("\n") || "Not recorded" }}
                        </p>
                      </div>
                    </div>
                    <Message v-else severity="warn" :closable="false" class="mt-4"
                      >Resolved addresses were not captured in this revision. Current Account
                      addresses are not substituted.</Message
                    >
                  </section>
                </div>
              </section>
            </TabPanel>

            <TabPanel value="vehicles" class="pt-4">
              <section>
                <DataTable
                  :value="snapshot.auto_contract.vehicles"
                  v-model:expanded-rows="expandedVehicles"
                  data-key="vehicle_key"
                  size="small"
                  class="text-xs"
                >
                  <template #empty
                    ><span class="text-surface-500">No vehicles recorded.</span></template
                  >
                  <Column expander style="width: 40px" />
                  <Column header="Vehicle">
                    <template #body="{ data }"
                      ><span class="font-semibold text-surface-900"
                        >{{ data.year }} {{ data.make }} {{ data.model }}</span
                      ></template
                    >
                  </Column>
                  <Column header="VIN">
                    <template #body="{ data }"
                      ><span class="text-surface-700">{{ data.vin || "—" }}</span></template
                    >
                  </Column>
                  <Column header="Use">
                    <template #body="{ data }"
                      ><span class="text-surface-500 capitalize">{{
                        data.use_code || "—"
                      }}</span></template
                    >
                  </Column>
                  <Column header="Ownership">
                    <template #body="{ data }"
                      ><span class="text-surface-500 capitalize">{{
                        data.ownership || "—"
                      }}</span></template
                    >
                  </Column>
                  <template #expansion="{ data: vehicle }">
                    <RewriteAutoVehicleDetails :vehicle="vehicle" />
                  </template>
                </DataTable>
              </section>
            </TabPanel>

            <TabPanel value="drivers" class="pt-4">
              <section>
                <h3 class="m-0 mb-4 text-base font-semibold text-surface-900">
                  Drivers &amp; assignments
                </h3>
                <DataTable
                  :value="snapshot.auto_contract.drivers"
                  v-model:expanded-rows="expandedDrivers"
                  data-key="member_id"
                  size="small"
                >
                  <template #empty
                    ><span class="text-sm text-surface-700">No drivers recorded.</span></template
                  >
                  <Column expander style="width: 40px" />
                  <Column header="Name">
                    <template #body="{ data }"
                      ><span class="text-sm font-semibold text-surface-900">{{
                        driverName(data)
                      }}</span></template
                    >
                  </Column>
                  <Column header="DOB">
                    <template #body="{ data }"
                      ><span class="text-sm text-surface-700">{{
                        driverIdentity(data).date_of_birth
                          ? formatDate(driverIdentity(data).date_of_birth)
                          : "-"
                      }}</span></template
                    >
                  </Column>
                  <Column header="Licence">
                    <template #body="{ data }"
                      ><span class="text-sm text-surface-700">{{
                        [data.licence_class, data.licence_province].filter(Boolean).join(" · ") ||
                        "-"
                      }}</span></template
                    >
                  </Column>
                  <Column header="Licence #">
                    <template #body="{ data }"
                      ><span class="text-sm text-surface-700">{{
                        data.licence_number || "-"
                      }}</span></template
                    >
                  </Column>
                  <Column header="Role">
                    <template #body="{ data }"
                      ><span class="text-sm text-surface-700">{{
                        data.role || "-"
                      }}</span></template
                    >
                  </Column>
                  <template #expansion="{ data: driver, index }">
                    <article class="snapshot-read-columns bg-surface-50">
                      <section class="min-w-0">
                        <h4 class="m-0 mb-4 text-base font-semibold text-surface-900">
                          {{ driverName(driver) }} · Driver {{ index + 1 }}
                        </h4>
                        <section
                          v-for="group in driverDetails(driver)"
                          :key="group.title"
                          class="mb-4"
                          :aria-label="group.title"
                        >
                          <h5 class="m-0 mb-2 text-sm font-semibold text-surface-700">
                            {{ group.title }}
                          </h5>
                          <div class="snapshot-white-panel">
                            <RewriteSnapshotFields :value="group.value" compact missing-value="-" />
                          </div>
                        </section>
                        <section aria-label="Vehicle assignments">
                          <h5 class="m-0 mb-2 text-sm font-semibold text-surface-700">
                            Vehicle assignments
                          </h5>
                          <div class="snapshot-white-panel">
                            <RewriteSnapshotFields
                              v-for="(assignment, position) in driverAssignments(driver)"
                              :key="position"
                              :value="assignment"
                              compact
                              missing-value="-"
                            />
                            <p
                              v-if="!driverAssignments(driver).length"
                              class="m-0 px-3 py-2 text-sm text-surface-700"
                            >
                              {{ driver.vehicle_assignments ? "None" : "-" }}
                            </p>
                          </div>
                        </section>
                      </section>
                      <section class="min-w-0 space-y-4" aria-label="Saved driving history">
                        <div
                          v-for="field in [
                            'convictions',
                            'claims',
                            'suspensions',
                            'lapses',
                          ] as const"
                          :key="field"
                          class="snapshot-white-panel p-3"
                        >
                          <RewriteSnapshotFields
                            :value="{ [field]: driver[field] }"
                            compact
                            missing-value="-"
                          />
                        </div>
                      </section>
                    </article>
                  </template>
                </DataTable>
              </section>
            </TabPanel>

            <TabPanel v-if="detail.status === 'issued'" value="financials" class="pt-4">
              <section
                v-if="detail.status === 'issued'"
                ref="financialSection"
                tabindex="-1"
                aria-label="Issued new-business financials"
                class="rounded-xl border border-surface-200 bg-white p-4 md:p-6"
              >
                <h3 class="m-0 mb-2 text-base font-semibold text-surface-900">
                  Issued new-business transaction
                </h3>
                <p class="text-sm text-surface-700">
                  Issued {{ detail.issued_at ? timestamp(detail.issued_at) : "date not recorded" }}.
                  Financial status is separate from coverage dates.
                </p>
                <template v-if="detail.transaction">
                  <Message
                    v-if="detail.transaction.status === 'pending'"
                    severity="warn"
                    :closable="false"
                    class="mb-4"
                    >Finance pending: no statement month is recorded. Commission amounts are
                    unknown, not zero.</Message
                  >
                  <RewriteSnapshotFields :value="{ ...detail.transaction }" />
                  <Message
                    v-if="financialSuccess"
                    severity="success"
                    :closable="false"
                    class="mt-4"
                    role="status"
                    >{{ financialSuccess }}</Message
                  >
                  <Message
                    v-if="financialError"
                    severity="error"
                    :closable="false"
                    class="mt-4"
                    role="alert"
                    >{{ financialError }}</Message
                  >
                  <form
                    v-if="detail.transaction.status === 'pending' && !issuedRevisionMissing"
                    class="mt-5 space-y-3 border-t border-surface-200 pt-4"
                    @submit.prevent="finalizeFinancials"
                  >
                    <h4 class="m-0 text-base font-semibold text-surface-900">
                      Finalize financials
                    </h4>
                    <p
                      id="financial-finalization-help"
                      class="m-0 max-w-prose text-sm text-surface-700"
                    >
                      Use the insurer's statement month for this issued
                      {{ detail.transaction.transaction_type }} transaction. Commissions use its
                      issued premium and saved agreements, not today's rates. The contract stays
                      unchanged, and finalized financials are read-only.
                    </p>
                    <div class="flex flex-wrap items-end gap-3">
                      <div>
                        <label
                          for="rewrite-statement-month"
                          class="mb-1 block text-xs font-semibold uppercase tracking-wider text-surface-500"
                          >Statement month</label
                        >
                        <InputText
                          id="rewrite-statement-month"
                          v-model="statementMonth"
                          type="month"
                          required
                          aria-describedby="financial-finalization-help"
                          :disabled="finalizing || financialConflict"
                        />
                      </div>
                      <Button
                        type="submit"
                        label="Finalize financials"
                        icon="pi pi-check"
                        :loading="finalizing"
                        :disabled="!statementMonth || finalizing || financialConflict"
                      />
                    </div>
                    <template v-if="financialConflict">
                      <p class="m-0 text-sm text-surface-700">
                        Reload and review the current record before another attempt. Reloading
                        discards the entered month; nothing will be retried automatically.
                      </p>
                      <Button
                        label="Reload and review"
                        severity="secondary"
                        icon="pi pi-refresh"
                        @click="load"
                      />
                    </template>
                  </form>
                  <p
                    v-else-if="detail.transaction.status === 'confirmed'"
                    class="mb-0 mt-4 text-sm text-surface-700"
                  >
                    Financials finalized. Statement month and commission amounts are read-only.
                  </p>
                </template>
                <Message v-else severity="error" :closable="false"
                  >The issued financial transaction is missing.</Message
                >
              </section>
            </TabPanel>
          </TabPanels>
        </Tabs>
      </template>
      <section
        v-if="activeTab === 'policy-information' && detail.status === 'issued'"
        aria-label="Change Drafts"
        class="space-y-3"
      >
        <h3 class="m-0 text-base font-semibold text-surface-900">Change Drafts</h3>
        <Message v-if="historyError" severity="warn" :closable="false">{{ historyError }}</Message>
        <DataTable
          :value="drafts"
          data-key="id"
          size="small"
          class="border border-surface-200 rounded-md overflow-hidden"
          :table-style="{ minWidth: '40rem' }"
        >
          <template #empty
            ><span class="text-sm text-surface-500">{{
              historyError ? "Drafts could not be loaded." : "No saved change drafts."
            }}</span></template
          >
          <Column header="Effective Date"
            ><template #body="{ data }"
              ><span class="text-sm text-surface-700">{{
                historyEffectiveDate(data.effective_at)
              }}</span></template
            ></Column
          >
          <Column header="Type"
            ><template #body="{ data }"
              ><button
                class="text-sm font-semibold text-primary hover:underline"
                :disabled="withdrawing"
                :aria-label="`Open change draft ${data.id}`"
                @click="openDraft(data)"
              >
                Policy Change</button
              ><Tag value="Draft" severity="info" class="ml-2" /></template
          ></Column>
          <Column header="Premium"
            ><template #body="{ data }"
              ><span class="text-sm font-semibold text-surface-900">{{
                historyAmount(data.premium)
              }}</span></template
            ></Column
          >
          <Column header="Commission"
            ><template #body><span class="text-surface-300">-</span></template></Column
          >
          <Column header="Statement Month"
            ><template #body><span class="text-surface-300">-</span></template></Column
          >
          <Column header="Actions"
            ><template #body="{ data }"
              ><div class="flex gap-1">
                <Button
                  icon="pi pi-pencil"
                  text
                  size="small"
                  :aria-label="`Open change draft ${data.id}`"
                  :disabled="withdrawing"
                  @click="openDraft(data)"
                /><Button
                  icon="pi pi-times"
                  text
                  severity="danger"
                  size="small"
                  :aria-label="`Withdraw change draft ${data.id}`"
                  :disabled="withdrawing || draftConflict || historyVersion == null"
                  @click="
                    withdrawTarget = data;
                    draftError = '';
                  "
                /></div></template
          ></Column>
          <Column header="Version"
            ><template #body
              ><span class="text-sm text-surface-700">{{ historyVersion ?? "-" }}</span></template
            ></Column
          >
        </DataTable>
      </section>
      <section
        v-if="activeTab === 'policy-information' && transactionRevisions.length"
        aria-label="Transaction History"
        class="space-y-3"
      >
        <h3 class="m-0 text-base font-semibold text-surface-900">Transaction History</h3>
        <Message v-if="historyError" severity="warn" :closable="false">{{ historyError }}</Message>
        <DataTable
          :value="transactionRevisions"
          data-key="id"
          size="small"
          class="border border-surface-200 rounded-md overflow-hidden"
          :table-style="{ minWidth: '36rem' }"
        >
          <Column header="Effective Date">
            <template #body="{ data }">
              <span class="text-sm text-surface-700">{{
                historyEffectiveDate(
                  data.contract_snapshot._change?.effective_at ?? data.contract_snapshot.start_date,
                )
              }}</span>
            </template>
          </Column>
          <Column header="Type">
            <template #body="{ data }">
              <button
                class="text-sm font-semibold text-primary hover:underline"
                :aria-current="data.id === selectedId ? 'page' : undefined"
                :aria-label="`View ${historyType(data)} version ${data.quote_version}`"
                @click="openRevision(data.id)"
              >
                {{ historyType(data) }}
              </button>
              <Tag
                v-if="data.change_status === 'reversed'"
                value="Reversed"
                severity="secondary"
                class="ml-2"
              />
            </template>
          </Column>
          <Column header="Premium">
            <template #body="{ data }">
              <span class="text-sm font-semibold text-surface-900">{{
                historyAmount(historyPremium(data))
              }}</span>
            </template>
          </Column>
          <Column header="Commission">
            <template #body="{ data }">
              <span class="text-sm font-semibold text-primary">{{
                historyAmount(historyTransaction(data)?.gross_commission)
              }}</span>
            </template>
          </Column>
          <Column header="Statement Month">
            <template #body="{ data }">
              <span class="text-sm text-surface-700">{{
                historyTransaction(data)?.statement_month ?? "-"
              }}</span>
            </template>
          </Column>
          <Column header="Version"
            ><template #body="{ data }"
              ><span class="text-sm text-surface-700">{{ data.quote_version }}</span></template
            ></Column
          >
        </DataTable>
      </section>
    </template>
    <Dialog
      :visible="!!withdrawTarget"
      header="Withdraw change draft?"
      modal
      :style="{ width: 'min(94vw, 480px)' }"
      :closable="!withdrawing"
      @update:visible="!withdrawing && (withdrawTarget = null)"
    >
      <p class="m-0 text-sm text-surface-700">
        Withdraw draft #{{ withdrawTarget?.id }}? Coverage and financial transactions will not
        change. The draft and its saved reviews remain in history.
      </p>
      <Message v-if="draftError" severity="error" :closable="false" class="mt-3">{{
        draftError
      }}</Message>
      <Button
        v-if="draftConflict"
        label="Reload and review"
        icon="pi pi-refresh"
        severity="secondary"
        class="mt-3"
        @click="load"
      />
      <template #footer
        ><Button
          label="Cancel"
          severity="secondary"
          :disabled="withdrawing"
          @click="withdrawTarget = null" /><Button
          label="Withdraw Draft"
          icon="pi pi-times"
          severity="danger"
          :loading="withdrawing"
          :disabled="draftConflict || withdrawing || historyVersion == null"
          @click="withdrawDraft"
      /></template>
    </Dialog>
  </div>
</template>

<style scoped>
.snapshot-white-panel {
  border: 1px solid var(--p-content-border-color);
  border-radius: 6px;
  background: var(--p-content-background);
}
.snapshot-policy-information,
.snapshot-read-columns {
  padding: 1rem;
}
.snapshot-policy-columns {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  grid-template-areas: "details" "insureds" "addresses";
  gap: 1.5rem;
  align-items: start;
}
.snapshot-policy-details {
  grid-area: details;
}
.snapshot-policy-people {
  grid-area: insureds;
}
.snapshot-policy-addresses {
  grid-area: addresses;
}
.snapshot-policy-fields > div {
  display: grid;
  grid-template-columns: minmax(0, 40%) minmax(0, 1fr);
  gap: 0.75rem;
  padding: 0.4rem 0.65rem;
  border-bottom: 1px solid var(--p-content-border-color);
}
.snapshot-policy-fields > div:last-child {
  border-bottom: 0;
}
.snapshot-policy-fields dt,
.snapshot-policy-fields dd {
  font-size: 0.8rem;
  overflow-wrap: anywhere;
}
.snapshot-read-columns {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 1.5rem;
}
@media (min-width: 1280px) {
  .snapshot-read-columns {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  }
  .snapshot-policy-columns {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    grid-template-areas: "details insureds" "details addresses";
  }
}
</style>
