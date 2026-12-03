<script setup lang="ts">
import { computed, nextTick, onMounted, onActivated, ref, watch } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import Menu from "primevue/menu";
import type { MenuItem } from "primevue/menuitem";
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
  type PolicyRewriteChange,
  type RewriteCancellationHistory,
} from "@/services/policyRewriteApi";
import { useTabStore } from "@/stores/tabs";
import { useAuthStore } from "@/stores/auth";
import { formatCurrency, formatDate } from "@/utils/formatters";
import RewriteSnapshotFields from "../components/RewriteSnapshotFields.vue";
import RewriteAutoVehicleDetails from "../components/RewriteAutoVehicleDetails.vue";
import ApplicationRemarks from "../components/RewriteAutoApplicationRemarks.vue";
import CommercialSupplement from "../components/RewriteAutoCommercialSupplement.vue";
import FleetSchedule from "../components/RewriteAutoFleetSchedule.vue";
import { exportFleetVehiclesCsv } from "../services/fleetCsv";
import RewritePolicyInformationSnapshot from "../components/RewritePolicyInformationSnapshot.vue";
import RewritePolicyDocumentsPanel from "../components/RewritePolicyDocumentsPanel.vue";
import RewriteDocumentActions from "../components/RewriteDocumentActions.vue";
import RewritePolicyChangeLetterDialog from "../components/RewritePolicyChangeLetterDialog.vue";
import RewritePolicyServicing from "../components/RewritePolicyServicing.vue";
import RewritePolicyRenewButton from "../components/RewritePolicyRenewButton.vue";
import EmailComposerDialog from "@/components/email/EmailComposerDialog.vue";
import { accountsApi } from "@/services/accountsApi";
import type { RewriteDocumentContext } from "../services/documentGeneration";
import { historyAmount, historyEffectiveDate } from "../services/transactionHistory";
import {
  buildTransactionRows,
  currentIssuedRevision,
  transactionLabels,
  type TransactionRow,
} from "../services/policyPresentation";
import {
  driverIdentity,
  driverName,
  driverDetails as savedDriverDetails,
  driverAssignments as savedDriverAssignments,
} from "../services/driverPresentation";

const props = defineProps<{
  customerCode: string;
  quoteId: string;
  revisionId?: string | (string | null)[] | undefined;
}>();
const router = useRouter();
const tabs = useTabStore();
const auth = useAuthStore();
const detail = ref<PolicyRewriteRevisionDetail | null>(null);
const historyChanges = ref<PolicyRewriteChange[]>([]);
const lifecycleHistory = ref<RewriteCancellationHistory | null>(null);
const historyLoaded = ref(false);
const historyError = ref("");
const historyVersion = ref<number | null>(null);
const withdrawTarget = ref<PolicyRewriteChange | null>(null);
const changeLetterTarget = ref<{
  id: number;
  status: string;
  effectiveAt: string;
  notes?: string | null;
} | null>(null);
const withdrawing = ref(false);
const draftError = ref("");
const draftConflict = ref(false);
const drafts = computed(() => historyChanges.value.filter((row) => row.status === "draft"));
const isCancelled = computed(() =>
  Boolean(lifecycleHistory.value?.cancellations.some((row) => !row.restored_at)),
);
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
const renewRef = ref<InstanceType<typeof RewritePolicyRenewButton>>();
const servicingRef = ref<InstanceType<typeof RewritePolicyServicing>>();
const moreMenuRef = ref();
const showPolicyEmailDialog = ref(false);
const policyEmailTo = ref("");
const policyEmailClientName = ref("");

async function openPolicyEmail() {
  policyEmailTo.value = "";
  policyEmailClientName.value = `Account ${props.customerCode}`;
  try {
    const account = await accountsApi.get(props.customerCode);
    policyEmailTo.value = account.primary_email ?? account.emails?.[0]?.email ?? "";
    policyEmailClientName.value = account.name || `Account ${props.customerCode}`;
  } catch {
    // Non-fatal
  }
  showPolicyEmailDialog.value = true;
}
const activeTab = ref("policy-information");
const documentsRefresh = ref(0);
const expandedDrivers = ref<Record<string, boolean>>({});
const expandedVehicles = ref<Record<string, boolean>>({});
watch(selectedId, () => {
  expandedDrivers.value = {};
  expandedVehicles.value = {};
});
const revision = computed(() => detail.value?.revisions.find((row) => row.id === selectedId.value));
const snapshot = computed(() => revision.value?.contract_snapshot);

function canStrict(permissionKey: string): boolean {
  return typeof auth.hasPermission === "function" ? auth.hasPermission(permissionKey) : true;
}

function canPolicy(permissionKey: string): boolean {
  const ownerId = snapshot.value?.commission_basis?.agent?.id ?? null;
  if (typeof auth.canManageOwned === "function") {
    return auth.canManageOwned(permissionKey, ownerId);
  }
  return canStrict(permissionKey);
}

const isHistoricalStub = computed(() => Boolean(detail.value?.is_historical_stub));
const showCommercialSupplement = computed(() => {
  if (isHistoricalStub.value) return false;
  const lob = (snapshot.value?.commission_basis?.line_of_business?.name ?? "").toLowerCase();
  return (
    Boolean(snapshot.value?.contract_data.commercial_vehicle_supplement) ||
    Boolean(snapshot.value?.contract_data.fleet_schedule) ||
    Boolean(snapshot.value?.contract_data.vehicles.some((v) => v.is_commercial)) ||
    lob.includes("commercial") ||
    lob.includes("fleet")
  );
});
const showFleetSchedule = computed(() => {
  if (isHistoricalStub.value) return false;
  const lob = (snapshot.value?.commission_basis?.line_of_business?.name ?? "").toLowerCase();
  return (
    Boolean(snapshot.value?.contract_data.fleet_schedule) ||
    lob.includes("fleet") ||
    (showCommercialSupplement.value && (snapshot.value?.contract_data.vehicles.length ?? 0) >= 5)
  );
});

function exportSnapshotFleetCsv() {
  const vehicles = snapshot.value?.contract_data.vehicles ?? [];
  if (!vehicles.length) return;
  const csv = exportFleetVehiclesCsv(vehicles);
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `fleet-schedule-${detail.value?.policy_number || detail.value?.quote_id || "policy"}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

const moreMenuItems = computed<MenuItem[]>(() => {
  if (!detail.value || detail.value.status !== "issued") return [];
  const groups: MenuItem[] = [];

  if (isHistoricalStub.value) {
    if (renewRef.value?.issuedRenewal) {
      groups.push({
        label: "Policy Lifecycle",
        items: [
          {
            label: "View Renewal",
            icon: "pi pi-arrow-right",
            command: () => renewRef.value?.openIssuedRenewal(),
          },
        ],
      });
    }
    if (canPolicy("policies.edit_transactions")) {
      if (groups.length > 0) groups.push({ separator: true });
      groups.push({
        label: "Corrections & Servicing",
        items: [
          {
            label: "Edit Transactions",
            icon: "pi pi-file-edit",
            command: () => servicingRef.value?.open("transaction"),
          },
        ],
      });
    }
    return groups;
  }

  const lifecycleItems: MenuItem[] = [];
  if (renewRef.value?.issuedRenewal) {
    lifecycleItems.push({
      label: "View Renewal",
      icon: "pi pi-arrow-right",
      command: () => renewRef.value?.openIssuedRenewal(),
    });
  } else if (renewRef.value?.canWrite === true && renewRef.value?.eligible === true) {
    lifecycleItems.push({
      label: "Renew Policy",
      icon: "pi pi-refresh",
      command: () => void renewRef.value?.openRenew(),
    });
  }
  if (canStrict("policies.write") || canStrict("policies.cancel")) {
    lifecycleItems.push({
      label: "Cancel / Manage Lifecycle",
      icon: "pi pi-sliders-h",
      command: () => {
        void router.push({
          name: "policy-rewrite-auto-changes",
          params: { customerCode: props.customerCode, quoteId: props.quoteId },
        });
      },
    });
  }
  if (lifecycleItems.length > 0) {
    groups.push({ label: "Policy Lifecycle", items: lifecycleItems });
  }

  const servicingItems: MenuItem[] = [];
  if (canPolicy("policies.edit_policy_number")) {
    servicingItems.push({
      label: "Edit Policy Number",
      icon: "pi pi-hashtag",
      command: () => servicingRef.value?.open("number"),
    });
  }
  if (canPolicy("policies.edit_transactions")) {
    servicingItems.push({
      label: "Edit Transactions",
      icon: "pi pi-file-edit",
      command: () => servicingRef.value?.open("transaction"),
    });
  }
  if (servicingItems.length > 0) {
    groups.push({ separator: true }, { label: "Corrections & Servicing", items: servicingItems });
  }

  if (auth.isAdmin && snapshot.value) {
    groups.push(
      { separator: true },
      {
        label: "Admin Maintenance",
        items: [
          {
            label: "Edit Assets",
            icon: "pi pi-pencil",
            command: () => {
              void router.push({
                name: "policy-rewrite-auto-assets",
                params: { customerCode: props.customerCode, quoteId: props.quoteId },
              });
            },
          },
        ],
      },
    );
  }
  return groups;
});

function toggleMoreMenu(event: Event) {
  moreMenuRef.value?.toggle(event);
}
const documentContext = computed<RewriteDocumentContext | null>(() => {
  const saved = snapshot.value ?? detail.value?.revisions[0]?.contract_snapshot;
  return saved ? { contractType: "auto", lineOfBusinessId: saved.line_of_business_id } : null;
});
const documentSourceKey = computed(() =>
  revision.value && ["issue", "change_issue"].includes(revision.value.revision_type)
    ? `revision:${revision.value.id}`
    : "quote",
);
const transactions = computed(() => {
  if (!historyLoaded.value || !detail.value || !lifecycleHistory.value) return [];
  return buildTransactionRows(
    { transaction: detail.value.transaction, issued_at: detail.value.issued_at, notes: null },
    historyChanges.value,
    lifecycleHistory.value,
  ).map((row) => ({ ...row, revision: transactionRevision(row) }));
});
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
    asset_baseline: "Assets corrected",
    asset_edit: "Assets corrected",
  }[row.revision_type];
  return `${label} · version ${row.quote_version}${row.change_status === "reversed" ? " · Reversed" : ""}`;
}
function transactionRevision(row: TransactionRow) {
  if (row.ledger === "opening")
    return detail.value?.revisions.find((revision) => revision.revision_type === "issue");
  if (row.ledger !== "change" || row.transaction.transaction_type !== "PCH") return undefined;
  const change = historyChanges.value.find((change) =>
    change.transactions.some((transaction) => transaction.id === row.transaction.id),
  );
  return change
    ? detail.value?.revisions.find(
        (revision) =>
          revision.revision_type === "change_issue" &&
          (revision.change_id ?? revision.contract_snapshot._change?.id) === change.id,
      )
    : undefined;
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
      (currentIssuedRevision(detail.value.revisions) ?? detail.value.revisions[0])?.id ?? null;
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
function openQuoteEditor() {
  return router.push({
    name: "policy-rewrite-auto-quote-edit",
    params: { customerCode: props.customerCode, quoteId: props.quoteId },
    query: { returnTo: `/accounts/${encodeURIComponent(props.customerCode)}?tab=quotes` },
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
const staleReview = computed(
  () => detail.value?.status === "quote" && revision.value?.quote_version !== detail.value.version,
);
function timestamp(value: string) {
  // Rewrite timestamps are stored as naive UTC, not browser-local wall time.
  return new Date(/(?:Z|[+-]\d\d:\d\d)$/.test(value) ? value : `${value}Z`).toLocaleString("en-CA");
}
function driverAssignments(driver: RewriteAutoDriver) {
  return savedDriverAssignments(driver, snapshot.value?.contract_data.vehicles ?? []);
}
function driverDetails(driver: RewriteAutoDriver) {
  return savedDriverDetails(driver, snapshot.value?.start_date);
}
async function viewFinancials() {
  activeTab.value = "financials";
  await nextTick();
  financialSection.value?.focus();
}
let loadSeq = 0;

async function load() {
  const seq = ++loadSeq;
  loading.value = true;
  error.value = "";
  detail.value = null;
  historyChanges.value = [];
  lifecycleHistory.value = null;
  historyLoaded.value = false;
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
    if (seq !== loadSeq) return;
    detail.value = loaded;
    selectRevision();
    if (loaded.status === "issued") {
      try {
        const [changes, cancellations] = await Promise.all([
          policyRewriteApi.listAutoChanges(props.customerCode, id),
          policyRewriteApi.listAutoCancellations(props.customerCode, id),
        ]);
        if (seq !== loadSeq) return;
        if (changes.version !== loaded.version || cancellations.version !== loaded.version)
          throw new Error(
            "The policy changed while loading transaction history. Reload before continuing.",
          );
        historyChanges.value = changes.changes;
        lifecycleHistory.value = cancellations;
        historyVersion.value = changes.version;
        historyLoaded.value = true;
      } catch {
        if (seq !== loadSeq) return;
        historyError.value =
          "Transaction history could not be loaded consistently. Reload before continuing.";
      }
    }
    const number =
      loaded.policy_number ??
      loaded.revisions.find((row) => row.id === selectedId.value)?.contract_snapshot.policy_number;
    tabs.setTitle(router.currentRoute.value.fullPath, `${number || `Auto quote ${id}`} · Contract`);
  } catch (cause: unknown) {
    if (seq !== loadSeq) return;
    const response = cause as { response?: { data?: { message?: string } } };
    error.value =
      response.response?.data?.message ??
      (cause instanceof Error ? cause.message : "Could not load the saved Auto contract.");
  } finally {
    if (seq === loadSeq) loading.value = false;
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
    historyVersion.value = result.version;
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
watch(
  () => [props.customerCode, props.quoteId],
  () => void load(),
);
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
  <div class="space-y-4">
    <!-- Clean Policy Header Card (3 controls replacing 10 buttons + hairline metadata strip) -->
    <header class="im-panel overflow-hidden">
      <div class="flex flex-wrap items-start justify-between gap-3 px-4 py-3.5">
        <div class="flex min-w-0 items-start gap-2.5">
          <Button
            icon="pi pi-arrow-left"
            :aria-label="
              detail?.status === 'issued' ? 'Back to account policies' : 'Back to account quotes'
            "
            text
            severity="secondary"
            size="small"
            class="mt-0.5 h-8! w-8! shrink-0"
            @click="back"
          />
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-2">
              <h2 class="m-0 break-words text-xl font-semibold tracking-tight text-surface-900">
                {{ detail?.policy_number ?? snapshot?.policy_number ?? "Auto contract" }}
              </h2>
              <Tag
                v-if="detail"
                :value="
                  isHistoricalStub
                    ? 'Historical stub'
                    : detail.status === 'issued'
                      ? 'Issued'
                      : detail.status === 'withdrawn'
                        ? 'Withdrawn'
                        : 'Quote'
                "
                :severity="
                  isHistoricalStub
                    ? 'secondary'
                    : detail.status === 'issued'
                      ? 'success'
                      : detail.status === 'withdrawn'
                        ? 'secondary'
                        : 'info'
                "
              />
              <button
                v-if="
                  !isHistoricalStub &&
                  detail?.status === 'issued' &&
                  detail.transaction?.status === 'pending'
                "
                type="button"
                class="inline-flex cursor-pointer items-center gap-1.5 rounded-[2px] border border-amber-200 bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-800 transition-colors hover:bg-amber-100 dark:border-amber-800/60 dark:bg-amber-950/50 dark:text-amber-300 dark:hover:bg-amber-950/80"
                aria-label="Finance pending — open Financials tab"
                @click="viewFinancials"
              >
                <span class="h-1.5 w-1.5 rounded-none bg-amber-500" />
                Finance pending &rarr;
              </button>
            </div>
            <p class="m-0 mt-1 text-xs text-surface-500">
              {{ snapshot?.commission_basis?.line_of_business?.name ?? "Personal Auto" }}
              <template v-if="snapshot?.commission_basis?.company?.name">
                &middot; {{ snapshot.commission_basis.company.name }}
              </template>
              &middot; Account {{ customerCode }}
            </p>
          </div>
        </div>

        <!-- 3 Focused Header Controls -->
        <div v-if="detail" class="flex flex-wrap items-center gap-2">
          <Button
            v-if="detail.status === 'issued' && !isHistoricalStub && canStrict('policies.write')"
            label="Policy Change"
            icon="pi pi-file-edit"
            size="small"
            @click="
              router.push({
                name: 'policy-rewrite-auto-changes',
                params: { customerCode, quoteId },
                query: { action: 'new' },
              })
            "
          />
          <Button
            v-if="!isHistoricalStub"
            icon="pi pi-envelope"
            label="Email"
            severity="secondary"
            outlined
            size="small"
            aria-label="Email client about this policy"
            @click="openPolicyEmail"
          />
          <RewriteDocumentActions
            v-if="!isHistoricalStub && canStrict('documents.generate')"
            :customer-code="customerCode"
            :quote-id="Number(quoteId)"
            :context="documentContext"
            :initial-source-key="documentSourceKey"
            :quote-version="detail.version"
            menu-mode
            quote-proposal
            auto-binder
            liability-slips
            :commercial-vehicle-supplement="showCommercialSupplement"
            :policy-change-letter="detail.status === 'issued'"
            @generated="documentsRefresh++"
          />
          <Button
            v-if="detail.status === 'issued' && moreMenuItems.length > 0"
            icon="pi pi-ellipsis-h"
            severity="secondary"
            outlined
            size="small"
            aria-label="More policy actions"
            @click="toggleMoreMenu"
          />
          <Menu ref="moreMenuRef" :model="moreMenuItems" popup />

          <!-- Headless dialog hosts triggered via More Actions menu -->
          <RewritePolicyRenewButton
            v-if="detail.status === 'issued'"
            ref="renewRef"
            :customer-code="customerCode"
            :quote-id="detail.quote_id"
            :cancelled="isCancelled"
            hide-trigger
            @saved="load"
          />
          <RewritePolicyServicing
            v-if="detail.status === 'issued'"
            ref="servicingRef"
            :customer-code="customerCode"
            :quote-id="Number(quoteId)"
            :version="detail.version"
            hide-triggers
            @saved="load"
          />
        </div>
      </div>

      <!-- Compact 4-Column Hairline Metadata & Revision Strip -->
      <div
        v-if="snapshot && revision"
        class="grid grid-cols-2 gap-px border-t border-surface-200 bg-surface-200 lg:grid-cols-4"
      >
        <div class="bg-surface-0 px-4 py-2.5">
          <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Policy Term
          </div>
          <div class="mt-0.5 text-xs font-semibold tabular-nums text-surface-900">
            {{ formatDate(snapshot.start_date) }} – {{ formatDate(snapshot.expiry_date) }}
          </div>
          <div class="text-[11px] text-surface-500">
            {{ snapshot.contract_data.vehicles.length }}
            {{ snapshot.contract_data.vehicles.length === 1 ? "vehicle" : "vehicles" }} ·
            {{ snapshot.contract_data.drivers.length }}
            {{ snapshot.contract_data.drivers.length === 1 ? "driver" : "drivers" }}
          </div>
        </div>
        <div class="bg-surface-0 px-4 py-2.5">
          <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Term Premium
          </div>
          <div class="mt-0.5 text-xs font-semibold tabular-nums text-surface-900">
            {{ snapshot.premium !== null ? formatCurrency(snapshot.premium) : "—" }}
          </div>
          <div class="text-[11px] text-surface-500">
            {{ snapshot.commission_basis?.company?.name ?? "Insurer" }}
          </div>
        </div>
        <div class="bg-surface-0 px-4 py-2.5">
          <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Financial Status
          </div>
          <div
            class="mt-0.5 text-xs font-semibold tabular-nums"
            :class="
              detail?.transaction?.status === 'pending'
                ? 'text-amber-700 dark:text-amber-400'
                : detail?.transaction?.status === 'confirmed'
                  ? 'text-emerald-700 dark:text-emerald-400'
                  : 'text-surface-700'
            "
          >
            {{
              detail?.transaction?.status === "pending"
                ? "Pending confirmation"
                : detail?.transaction?.status === "confirmed"
                  ? `Confirmed (${detail.transaction.statement_month ?? "—"})`
                  : detail?.status === "issued"
                    ? "Not recorded"
                    : "Draft quote"
            }}
          </div>
          <div class="text-[11px] text-surface-500">
            {{
              detail?.transaction?.status === "pending"
                ? "Statement month needed"
                : detail?.transaction?.status === "confirmed"
                  ? "Opening transaction finalized"
                  : "Unissued"
            }}
          </div>
        </div>
        <div class="bg-surface-0 px-4 py-2.5">
          <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Snapshot Revision
          </div>
          <div class="mt-0.5 text-xs font-semibold text-surface-900">
            <span aria-current="page">{{ revisionLabel(revision) }}</span>
          </div>
          <div class="truncate text-[11px] tabular-nums text-surface-500">
            Saved {{ timestamp(revision.created_at) }} · Operator
            {{ revision.created_by_user_id ?? "not recorded" }}
          </div>
        </div>
      </div>

      <div
        v-if="
          snapshot &&
          revision &&
          (staleReview || (detail?.status === 'issued' && revision.revision_type === 'review'))
        "
        class="border-t border-surface-200 px-4 py-3"
      >
        <Message v-if="staleReview" severity="warn" :closable="false">
          Historical review: the quote has changed since this revision. Review the current version
          before issue.
        </Message>
        <Message v-else severity="info" :closable="false">
          You are viewing a review, not the issued revision. Open the issued revision below to view
          the bound contract.
        </Message>
      </div>
    </header>
    <div v-if="loading" class="space-y-4" role="status" aria-label="Loading saved contract">
      <Skeleton height="4rem" border-radius="2px" /><Skeleton height="22rem" border-radius="2px" />
    </div>
    <div v-else-if="error" class="space-y-3">
      <Message severity="error" :closable="false">{{ error }}</Message>
      <Button label="Retry" icon="pi pi-refresh" severity="secondary" @click="load" />
    </div>
    <template v-else-if="detail">
      <Message v-if="revisionError" severity="error" :closable="false">{{ revisionError }}</Message>
      <Message v-if="detail.status === 'withdrawn'" severity="warn" :closable="false"
        >This quote was withdrawn. Its saved revisions are retained for reference and it cannot be
        edited or issued.</Message
      >
      <Message v-if="issuedRevisionMissing" severity="error" :closable="false">
        The issued snapshot is missing. This policy cannot be reconstructed from current quote or
        Member data.
      </Message>
      <Message
        v-if="!detail.revisions.length && !issuedRevisionMissing"
        severity="info"
        :closable="false"
      >
        <div class="flex flex-wrap items-center justify-between gap-3">
          <span>No reviewed snapshot yet. Snapshots are created when the quote is reviewed.</span>
          <Button
            v-if="detail.status === 'quote' && canStrict('policies.write')"
            label="Edit quote"
            icon="pi pi-pencil"
            size="small"
            @click="openQuoteEditor"
          />
        </div>
      </Message>
      <Message v-if="isHistoricalStub" severity="info" :closable="false">
        Historical stub created during legacy import to anchor prior-term endorsement transactions.
        Coverage details, policy changes, renewals, cancellations, and document generation do not
        apply.
      </Message>
      <template v-if="snapshot && revision">
        <Tabs v-model:value="activeTab">
          <TabList class="overflow-x-auto">
            <Tab value="policy-information">Policy Information</Tab>
            <Tab v-if="!isHistoricalStub" value="drivers"
              >Drivers ({{ snapshot.contract_data.drivers.length }})</Tab
            >
            <Tab v-if="!isHistoricalStub" value="vehicles"
              >Vehicles &amp; Coverages ({{ snapshot.contract_data.vehicles.length }})</Tab
            >
            <Tab v-if="detail.status === 'issued' && !isHistoricalStub" value="financials">
              <span class="inline-flex items-center gap-1.5">
                Financials
                <span
                  v-if="detail.transaction?.status === 'pending'"
                  class="h-1.5 w-1.5 rounded-none bg-amber-500"
                  aria-label="Pending"
                />
              </span>
            </Tab>
            <Tab v-if="showCommercialSupplement" value="commercial-supplement"
              >Commercial Supplement (CVS)</Tab
            >
            <Tab v-if="showFleetSchedule" value="fleet-schedule">Fleet Schedule</Tab>
            <Tab v-if="!isHistoricalStub" value="application-remarks">Application Remarks</Tab>
            <Tab v-if="detail.status === 'issued' && !isHistoricalStub" value="documents"
              >Documents</Tab
            >
          </TabList>
          <TabPanels>
            <TabPanel value="policy-information" class="pt-4">
              <RewritePolicyInformationSnapshot
                :snapshot="snapshot"
                :current-policy-number="detail.policy_number"
                :show-missing-address-warning="!isHistoricalStub"
              />
            </TabPanel>

            <TabPanel value="vehicles" class="pt-4">
              <div
                v-if="showCommercialSupplement || showFleetSchedule"
                class="mb-3 flex justify-end"
              >
                <Button
                  label="Export Schedule CSV"
                  icon="pi pi-download"
                  size="small"
                  severity="secondary"
                  outlined
                  @click="exportSnapshotFleetCsv"
                />
              </div>
              <section class="im-panel overflow-hidden">
                <DataTable
                  :value="snapshot.contract_data.vehicles"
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
                      ><span class="font-semibold tabular-nums text-surface-900"
                        >{{ data.year }} {{ data.make }} {{ data.model }}</span
                      ></template
                    >
                  </Column>
                  <Column header="VIN">
                    <template #body="{ data }"
                      ><span class="tabular-nums text-surface-700">{{
                        data.vin || "—"
                      }}</span></template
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
              <section class="im-panel overflow-hidden">
                <div class="im-panel-header">
                  <h3 class="m-0 text-sm font-semibold text-surface-900">
                    Drivers &amp; assignments
                  </h3>
                </div>
                <DataTable
                  :value="snapshot.contract_data.drivers"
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
                      ><span class="text-sm tabular-nums text-surface-700">{{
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
                      ><span class="text-sm tabular-nums text-surface-700">{{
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

            <TabPanel v-if="showCommercialSupplement" value="commercial-supplement" class="pt-4">
              <CommercialSupplement
                v-if="activeTab === 'commercial-supplement'"
                :model-value="snapshot.contract_data.commercial_vehicle_supplement ?? {}"
                :vehicles="snapshot.contract_data.vehicles"
                readonly
              />
            </TabPanel>
            <TabPanel v-if="showFleetSchedule" value="fleet-schedule" class="pt-4">
              <FleetSchedule
                v-if="activeTab === 'fleet-schedule'"
                :model-value="snapshot.contract_data.fleet_schedule ?? {}"
                :vehicles="snapshot.contract_data.vehicles"
                readonly
              />
            </TabPanel>
            <TabPanel value="application-remarks" class="pt-4">
              <ApplicationRemarks
                v-if="activeTab === 'application-remarks'"
                :model-value="{
                  account_executive:
                    snapshot.document_details?.broker_information?.broker_name ?? null,
                  ...snapshot.contract_data.application_remarks,
                }"
                :vehicles="snapshot.contract_data.vehicles"
                :drivers="snapshot.contract_data.drivers"
                :customer-code="customerCode"
                :quote-id="detail.quote_id"
                :print-source="revision ? { revision_id: revision.id } : undefined"
                readonly
              />
            </TabPanel>
            <TabPanel v-if="detail.status === 'issued'" value="financials" class="pt-4">
              <section
                v-if="detail.status === 'issued'"
                ref="financialSection"
                tabindex="-1"
                aria-label="Issued new-business financials"
                class="im-panel p-4 md:p-5"
              >
                <div class="mb-2 flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h3 class="m-0 text-base font-semibold text-surface-900">
                      Issued new-business transaction
                    </h3>
                    <p class="m-0 mt-1 text-sm text-surface-700">
                      Issued {{ detail.issued_at ? timestamp(detail.issued_at) : "date not recorded" }}.
                      Financial status is separate from coverage dates.
                    </p>
                  </div>
                  <Button
                    v-if="canPolicy('policies.edit_transactions')"
                    label="Edit transactions"
                    icon="pi pi-file-edit"
                    severity="secondary"
                    outlined
                    size="small"
                    @click="servicingRef?.open('transaction')"
                  />
                </div>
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
                    v-if="
                      detail.transaction.status === 'pending' &&
                      !issuedRevisionMissing &&
                      canPolicy('policies.confirm_financials')
                    "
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
                      unchanged. Use Edit transactions for audited financial corrections.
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
                    Financials finalized. Use Edit transactions to correct the statement month or
                    financial amounts with an audit history.
                  </p>
                </template>
                <Message v-else severity="error" :closable="false"
                  >The issued financial transaction is missing.</Message
                >
              </section>
            </TabPanel>

            <TabPanel v-if="detail.status === 'issued'" value="documents" class="pt-4">
              <RewritePolicyDocumentsPanel
                v-if="activeTab === 'documents'"
                :refresh-key="documentsRefresh"
                :customer-code="customerCode"
                :quote-id="detail.quote_id"
                contract-type="auto"
                :line-of-business-id="snapshot.line_of_business_id"
              />
            </TabPanel>
          </TabPanels>
        </Tabs>
      </template>
      <section
        v-if="activeTab === 'policy-information' && detail.status === 'issued' && !isHistoricalStub"
        aria-label="Change Drafts"
        class="im-panel overflow-hidden"
      >
        <div class="im-panel-header">
          <h3 class="m-0 text-sm font-semibold text-surface-900">Change Drafts</h3>
        </div>
        <div v-if="historyError" class="px-4 pt-3">
          <Message severity="warn" :closable="false">{{ historyError }}</Message>
        </div>
        <DataTable
          :value="drafts"
          data-key="id"
          size="small"
          :table-style="{ minWidth: '40rem' }"
        >
          <template #empty
            ><span class="text-sm text-surface-500">{{
              historyError ? "Drafts could not be loaded." : "No saved change drafts."
            }}</span></template
          >
          <Column header="Effective Date"
            ><template #body="{ data }"
              ><span class="text-sm tabular-nums text-surface-700">{{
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
          <Column header="Premium" header-class="text-right" body-class="text-right"
            ><template #body="{ data }"
              ><span class="text-sm font-semibold tabular-nums text-surface-900">{{
                historyAmount(data.premium)
              }}</span></template
            ></Column
          >
          <Column header="Commission" header-class="text-right" body-class="text-right"
            ><template #body><span class="text-surface-300">-</span></template></Column
          >
          <Column header="Statement Month"
            ><template #body><span class="text-surface-300">-</span></template></Column
          >
          <Column header="Actions"
            ><template #body="{ data }"
              ><div class="flex gap-1">
                <Button
                  v-if="canStrict('policies.write')"
                  icon="pi pi-pencil"
                  text
                  size="small"
                  class="h-7! w-7!"
                  :aria-label="`Open change draft ${data.id}`"
                  :disabled="withdrawing"
                  @click="openDraft(data)"
                /><Button
                  v-if="canStrict('documents.generate')"
                  icon="pi pi-file-pdf"
                  text
                  size="small"
                  severity="secondary"
                  class="h-7! w-7!"
                  v-tooltip.top="'Policy Change Letter'"
                  :aria-label="`Generate change letter for draft ${data.id}`"
                  :disabled="withdrawing"
                  @click="
                    changeLetterTarget = {
                      id: data.id,
                      status: data.status,
                      effectiveAt: data.effective_at,
                      notes: data.notes,
                    }
                  "
                /><Button
                  v-if="canStrict('policies.write')"
                  icon="pi pi-times"
                  text
                  severity="danger"
                  size="small"
                  class="h-7! w-7!"
                  :aria-label="`Withdraw change draft ${data.id}`"
                  :disabled="withdrawing || draftConflict || historyVersion == null"
                  @click="
                    withdrawTarget = data;
                    draftError = '';
                  "
                /></div></template
          ></Column>
          <Column header="Version" header-class="text-right" body-class="text-right"
            ><template #body
              ><span class="text-sm tabular-nums text-surface-700">{{
                historyVersion ?? "-"
              }}</span></template
            ></Column
          >
        </DataTable>
      </section>
      <section
        v-if="activeTab === 'policy-information' && detail.status === 'issued'"
        aria-label="Transaction History"
        class="im-panel overflow-hidden"
      >
        <div class="im-panel-header">
          <h3 class="m-0 text-sm font-semibold text-surface-900">Transaction History</h3>
          <Button
            v-if="historyError"
            label="Reload transaction history"
            icon="pi pi-refresh"
            severity="secondary"
            size="small"
            text
            @click="load"
          />
        </div>
        <div v-if="historyError" class="px-4 pt-3">
          <Message severity="warn" :closable="false">{{ historyError }}</Message>
        </div>
        <DataTable
          :value="transactions"
          data-key="key"
          size="small"
          :table-style="{ minWidth: '36rem' }"
        >
          <template #empty
            ><span class="text-sm text-surface-500">{{
              historyError ? "History unavailable." : "No recorded transactions."
            }}</span></template
          >
          <Column header="Effective Date">
            <template #body="{ data }">
              <span class="text-sm tabular-nums text-surface-700">{{
                historyEffectiveDate(
                  data.revision?.contract_snapshot._change?.effective_at ??
                    data.transaction.effective_date,
                )
              }}</span>
            </template>
          </Column>
          <Column header="Type">
            <template #body="{ data }">
              <button
                v-if="data.revision"
                class="text-sm font-semibold text-primary hover:underline"
                :aria-current="data.revision.id === selectedId ? 'page' : undefined"
                :aria-label="`View ${transactionLabels[data.transaction.transaction_type]} version ${data.revision.quote_version}`"
                @click="openRevision(data.revision.id)"
              >
                {{ transactionLabels[data.transaction.transaction_type] }}
              </button>
              <span v-else class="text-sm font-semibold text-surface-900">{{
                transactionLabels[data.transaction.transaction_type] ??
                data.transaction.transaction_type
              }}</span>
              <Tag
                v-if="data.revision?.change_status === 'reversed'"
                value="Reversed"
                severity="secondary"
                class="ml-2"
              />
              <Tag
                v-if="data.transaction.status === 'pending'"
                value="Financials pending"
                severity="warn"
                class="ml-2"
              />
            </template>
          </Column>
          <Column header="Premium" header-class="text-right" body-class="text-right">
            <template #body="{ data }">
              <span class="text-sm font-semibold tabular-nums text-surface-900">{{
                historyAmount(data.transaction.premium)
              }}</span>
            </template>
          </Column>
          <Column header="Commission" header-class="text-right" body-class="text-right">
            <template #body="{ data }">
              <span class="text-sm font-semibold tabular-nums text-primary">{{
                historyAmount(data.transaction.gross_commission)
              }}</span>
            </template>
          </Column>
          <Column header="Statement Month">
            <template #body="{ data }">
              <span class="text-sm tabular-nums text-surface-700">{{
                data.transaction.statement_month ?? "-"
              }}</span>
            </template>
          </Column>
          <Column header="Version" header-class="text-right" body-class="text-right"
            ><template #body="{ data }"
              ><div class="flex items-center justify-end gap-1">
                <Button
                  v-if="
                    canStrict('documents.generate') &&
                    data.transaction.transaction_type === 'PCH' &&
                    data.revision?.change_id &&
                    data.revision?.change_status !== 'reversed'
                  "
                  icon="pi pi-file-pdf"
                  text
                  size="small"
                  severity="secondary"
                  class="h-7! w-7!"
                  v-tooltip.left="'Generate Policy Change Letter'"
                  :aria-label="`Generate change letter for change ${data.revision.change_id}`"
                  @click="
                    changeLetterTarget = {
                      id: data.revision.change_id,
                      status: 'issued',
                      effectiveAt:
                        data.revision.contract_snapshot._change?.effective_at ??
                        data.transaction.effective_date,
                      notes: data.revision.contract_snapshot._change?.notes ?? null,
                    }
                  "
                />
                <span class="text-sm tabular-nums text-surface-700">{{
                  data.revision?.quote_version ?? "-"
                }}</span>
              </div></template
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

    <EmailComposerDialog
      v-if="showPolicyEmailDialog && detail"
      v-model:visible="showPolicyEmailDialog"
      :customer-code="customerCode"
      :client-name="policyEmailClientName"
      :initial-to="policyEmailTo"
      :policy-id="detail.quote_id"
      default-category="policy_servicing"
      :header-title="`Email Client — ${detail.policy_number || 'Auto Policy'}`"
    />
    <RewritePolicyChangeLetterDialog
      v-if="changeLetterTarget && detail"
      :visible="!!changeLetterTarget"
      :customer-code="customerCode"
      :quote-id="detail.quote_id"
      :change-id="changeLetterTarget.id"
      :change-status="changeLetterTarget.status"
      :effective-at="changeLetterTarget.effectiveAt"
      :initial-note="changeLetterTarget.notes ?? null"
      @update:visible="!$event && (changeLetterTarget = null)"
      @generated="documentsRefresh++"
    />
  </div>
</template>

<style scoped>
.snapshot-white-panel {
  border: 1px solid var(--p-content-border-color);
  border-radius: 2px;
  background: var(--p-content-background);
}
.snapshot-read-columns {
  padding: 1rem;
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
}
</style>
