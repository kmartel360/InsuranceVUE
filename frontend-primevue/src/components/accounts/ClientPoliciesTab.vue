<script setup lang="ts">
import { ref, computed } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Menu from "primevue/menu";
import type { MenuItem } from "primevue/menuitem";
import { api } from "@/services/api";
import type { Client, Policy, PolicyEvent, AccountMember } from "@/services/clientsApi";
import { useTabStore } from "@/stores/tabs";
import NewPolicyDialog from "@/components/policies/NewPolicyDialog.vue";
import PolicyActionDialog from "@/components/policies/PolicyActionDialog.vue";
import EditEventDialog from "@/components/policies/EditEventDialog.vue";
import ShortRateCalculatorDialog from "@/components/insurance/ShortRateCalculatorDialog.vue";
import GenerateDocumentDialog from "@/components/documents/GenerateDocumentDialog.vue";
import { formatDate, formatCurrency } from "@/utils/formatters";
import { policiesApi } from "@/services/policiesApi";
import { autoApi } from "@/services/autoPolicyApi";
import { homeApi } from "@/services/homePolicyApi";

const props = defineProps<{
  policies: Policy[];
  customerCode: string;
  accountMembers: AccountMember[];
  client: Client;
}>();

const emit = defineEmits<{ reload: [] }>();

const router = useRouter();
const tabStore = useTabStore();
const toast = useToast();
const confirm = useConfirm();

const expandedPolicies = ref<Record<string, boolean>>({});

// Historical policy toggle
const ACTIVE_STATUSES = new Set(["active"]);
const activePolicies = computed(() =>
  props.policies.filter((p) => ACTIVE_STATUSES.has(p.policy_status)),
);
const historicalPolicies = computed(() =>
  props.policies.filter((p) => !ACTIVE_STATUSES.has(p.policy_status)),
);
// Default open when the client has no active policies (e.g. all cancelled)
const showHistorical = ref(false);
const displayedPolicies = computed(() =>
  showHistorical.value || activePolicies.value.length === 0 ? props.policies : activePolicies.value,
);

// Policy dialogs
const showNewPolicyDialog = ref(false);
const showActionDialog = ref(false);
const actionPolicy = ref<Policy | null>(null);
type PolicyAction = "renewal" | "policy_change" | "cancel" | "reinstate" | "non_renew" | "lapse";
const actionType = ref<PolicyAction>("renewal");
const showShortRateCalcDialog = ref(false);
const shortRateCalcPolicy = ref<Policy | null>(null);
const showEditEventDialog = ref(false);
const editingEvent = ref<PolicyEvent | null>(null);

// Generate document
const showGenerateDialog = ref(false);
const generateDocPolicyId = ref<number | null>(null);

function onGenerateDoc(p: Policy) {
  generateDocPolicyId.value = p.id;
  showGenerateDialog.value = true;
}

const policyActionsMenuRef = ref<InstanceType<typeof Menu> | null>(null);
const policyActionsMenuItems = ref<MenuItem[]>([]);

const TX_LABELS: Record<string, string> = {
  NBS: "New Business",
  RWL: "Renewal",
  PCH: "Policy Change",
  XLC: "Cancellation",
  CAN: "Cancellation",
  RII: "Reinstatement",
  END: "Endorsement",
  MTC: "Mid-term Change",
  NSF: "NSF",
};

function txLabel(type: string | null | undefined): string {
  if (!type) return "—";
  return TX_LABELS[type] ?? type;
}

function statusSeverity(status: string): "success" | "danger" | "warn" | "secondary" {
  switch (status) {
    case "active":
      return "success";
    case "cancelled":
      return "danger";
    case "lapsed":
      return "warn";
    default:
      return "secondary";
  }
}

function policyLabel(p: Policy): string {
  return p.is_renewal ? "Renewal" : "New Business";
}

function sortEvents(events: PolicyEvent[]) {
  return [...events].sort((a, b) =>
    (b.transaction_date ?? b.start_date ?? "").localeCompare(
      a.transaction_date ?? a.start_date ?? "",
    ),
  );
}

function isRenewable(expiryDate: string | null | undefined): boolean {
  if (!expiryDate) return false;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const expiry = new Date(expiryDate);
  const daysUntilExpiry = (expiry.getTime() - today.getTime()) / (24 * 60 * 60 * 1000);
  return daysUntilExpiry <= 45;
}

function isPolicyExpanded(policyId: number): boolean {
  return !!expandedPolicies.value[String(policyId)];
}

function togglePolicyExpanded(policyId: number) {
  const key = String(policyId);
  expandedPolicies.value = {
    ...expandedPolicies.value,
    [key]: !expandedPolicies.value[key],
  };
}

function policyEvents(p: Policy): PolicyEvent[] {
  return sortEvents(p.events ?? []);
}

function onCoverageV2(p: Policy) {
  tabStore.pendingNewTab = true;
  router.push({
    path: "/commercial-coverage-v2/new",
    query: { policyId: p.id, returnTo: router.currentRoute.value.fullPath },
  });
}

async function onCoverage(p: Policy) {
  // An explicit CoverageTemplate assigned to the LOB (Admin > Lines of Business)
  // always wins — it overrides the auto/home/commercial keyword heuristics below.
  if (p.coverage_template_id) {
    onCoverageV2(p);
    return;
  }
  // lob_coverage_type is authoritative; fall back to name-matching for LOBs without it set (Fleet, Garage, etc.)
  const lobName = (p.line_of_business ?? "").toLowerCase();
  const isAuto =
    p.lob_coverage_type === "auto" ||
    lobName.includes("auto") ||
    lobName.includes("automobile") ||
    lobName.includes("fleet") ||
    lobName.includes("garage");
  if (isAuto) {
    // p.auto_policy_id may be stale — fetch fresh if null
    let autoId: number | null = p.auto_policy_id ?? null;
    if (!autoId) {
      try {
        const fresh = await policiesApi.get(p.id);
        autoId = fresh.auto_policy_id ?? null;
      } catch {
        /* fall through */
      }
    }
    if (autoId) {
      tabStore.pendingNewTab = true;
      router.push({
        path: `/auto-policies/${autoId}`,
        query: { returnTo: router.currentRoute.value.fullPath },
      });
      return;
    }
    // No AutoPolicy linked yet — this is a legacy policy still on the old flat
    // coverage page. Convert it on-demand (imports any existing vehicle data
    // from the legacy AutoCoverage JSON) and land on the new module from now on.
    try {
      const autoPolicy = await autoApi.convertLegacy(p.id);
      tabStore.pendingNewTab = true;
      router.push({
        path: `/auto-policies/${autoPolicy.id}`,
        query: { returnTo: router.currentRoute.value.fullPath },
      });
    } catch (err: any) {
      toast.add({
        severity: "error",
        summary: "Could not open coverage",
        detail:
          err?.response?.data?.message ??
          "Failed to set up the Auto Policy module for this policy.",
        life: 5000,
      });
    }
    return;
  }
  const isHome =
    p.lob_coverage_type === "home" ||
    lobName.includes("home") ||
    lobName.includes("tenant") ||
    lobName.includes("condo") ||
    lobName.includes("dwelling") ||
    lobName.includes("property");
  if (isHome) {
    let homeId: number | null = p.home_policy_id ?? null;
    if (!homeId) {
      try {
        const fresh = await policiesApi.get(p.id);
        homeId = fresh.home_policy_id ?? null;
      } catch {
        /* fall through */
      }
    }
    if (homeId) {
      tabStore.pendingNewTab = true;
      router.push({
        path: `/home-policies/${homeId}`,
        query: { returnTo: router.currentRoute.value.fullPath },
      });
      return;
    }
    try {
      const homePolicy = await homeApi.convertLegacy(p.id);
      tabStore.pendingNewTab = true;
      router.push({
        path: `/home-policies/${homePolicy.id}`,
        query: { returnTo: router.currentRoute.value.fullPath },
      });
    } catch (err: any) {
      toast.add({
        severity: "error",
        summary: "Could not open coverage",
        detail:
          err?.response?.data?.message ??
          "Failed to set up the Home Policy module for this policy.",
        life: 5000,
      });
    }
    return;
  }
  // Everything else (commercial LOBs and any unmatched LOB) goes to the v2
  // schema-driven coverage page — the legacy flat coverage page and intake
  // wizard have been removed.
  onCoverageV2(p);
}

function openPolicyActions(p: Policy, event: MouseEvent) {
  const active = p.policy_status === "active";

  const items: MenuItem[] = [
    {
      label: "Short Rate Calculator",
      icon: "pi pi-calculator",
      command: () => onShortRateCalc(p),
    },
  ];

  items.push(
    { separator: true },
    {
      label: "Cancel Policy",
      icon: "pi pi-times-circle",
      disabled: !active,
      command: () => onCancel(p),
    },
    {
      label: "Mark Non-Renewed",
      icon: "pi pi-ban",
      disabled: !active,
      command: () => onNonRenew(p),
    },
    {
      label: "Mark Lapsed",
      icon: "pi pi-clock",
      disabled: !active,
      command: () => onLapsed(p),
    },
  );

  if (p.policy_status !== "active" && p.policy_status !== "renewed") {
    items.push({
      label: "Reinstate Policy",
      icon: "pi pi-undo",
      command: () => onReinstate(p),
    });
  }

  if (p.policy_status !== "pending") {
    items.push(
      { separator: true },
      {
        label: "Revert to Quote",
        icon: "pi pi-replay",
        command: () => onRevertToQuote(p),
      },
    );
  }

  policyActionsMenuItems.value = items;
  policyActionsMenuRef.value?.show(event);
}

function openAction(p: Policy, action: PolicyAction) {
  actionPolicy.value = p;
  actionType.value = action;
  showActionDialog.value = true;
}

function onRenew(p: Policy) {
  openAction(p, "renewal");
}
function onPolicyChange(p: Policy) {
  openAction(p, "policy_change");
}
function onCancel(p: Policy) {
  openAction(p, "cancel");
}
function onNonRenew(p: Policy) {
  openAction(p, "non_renew");
}
function onLapsed(p: Policy) {
  openAction(p, "lapse");
}
function onReinstate(p: Policy) {
  openAction(p, "reinstate");
}
function onRevertToQuote(p: Policy) {
  confirm.require({
    message:
      "This un-issues the policy and clears its commission calculation and billing ledger entries. " +
      "The quote data is kept. This cannot be undone if the transaction has already been reconciled " +
      "against a statement.",
    header: "Revert to Quote?",
    icon: "pi pi-exclamation-triangle",
    acceptProps: { severity: "danger" },
    acceptLabel: "Revert to Quote",
    rejectLabel: "Cancel",
    accept: () => doRevertToQuote(p),
  });
}
async function doRevertToQuote(p: Policy) {
  try {
    await policiesApi.revertToQuote(p.id);
    toast.add({
      severity: "success",
      summary: "Reverted",
      detail: "Policy reverted to quote status.",
      life: 3000,
    });
    emit("reload");
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string } } })?.response?.data;
    toast.add({
      severity: "error",
      summary: "Revert Failed",
      detail: resp?.error ?? "Failed to revert to quote",
      life: 6000,
    });
  }
}
function onShortRateCalc(p: Policy) {
  shortRateCalcPolicy.value = p;
  showShortRateCalcDialog.value = true;
}
function onEditEvent(ev: PolicyEvent) {
  editingEvent.value = ev;
  showEditEventDialog.value = true;
}

function onNewPolicySuccess() {
  showNewPolicyDialog.value = false;
  toast.add({
    severity: "success",
    summary: "Quote Saved",
    detail: "New policy quote created. Issue it when ready.",
    life: 4000,
  });
  emit("reload");
}

function onNewPolicyError(msg: string) {
  toast.add({ severity: "error", summary: "Error", detail: msg, life: 5000 });
}

function onInsuredWarning(msg: string) {
  toast.add({ severity: "warn", summary: "Named Insureds", detail: msg, life: 6000 });
}

function onActionSuccess() {
  showActionDialog.value = false;
  toast.add({
    severity: "success",
    summary: "Done",
    detail: "Policy action completed.",
    life: 3000,
  });
  emit("reload");
}

function onActionError(msg: string) {
  toast.add({ severity: "error", summary: "Action Failed", detail: msg, life: 5000 });
}

function onEditEventSuccess() {
  showEditEventDialog.value = false;
  toast.add({
    severity: "success",
    summary: "Event Updated",
    detail: "Transaction details saved.",
    life: 3000,
  });
  emit("reload");
}

function onEditEventError(msg: string) {
  toast.add({ severity: "error", summary: "Update Failed", detail: msg, life: 5000 });
}

function onDeleteEvent(ev: PolicyEvent) {
  const label = txLabel(ev.transaction_type);
  const isRoot = ev.transaction_type === "NBS" || ev.transaction_type === "RWL";
  const extra = isRoot
    ? "\n\nIf this is the only event, the entire policy will also be deleted."
    : "";
  confirm.require({
    message: `Delete this ${label} event?${extra}`,
    header: "Delete Event",
    icon: "pi pi-exclamation-triangle",
    acceptProps: { severity: "danger" },
    acceptLabel: "Delete",
    rejectLabel: "Cancel",
    accept: () => doDeleteEvent(ev),
  });
}

async function doDeleteEvent(ev: PolicyEvent) {
  try {
    const { data } = await api.delete(`/policy-events/${ev.id}`);
    if (data?.policy_deleted) {
      toast.add({
        severity: "success",
        summary: "Deleted",
        detail: `${ev.transaction_type} event and policy deleted.`,
        life: 4000,
      });
    } else {
      toast.add({
        severity: "success",
        summary: "Deleted",
        detail: "Event deleted successfully.",
        life: 3000,
      });
    }
    emit("reload");
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response
      ?.data;
    const errorMsg = resp?.error ?? "Failed to delete event";
    const detail = resp?.message ? `${errorMsg}: ${resp.message}` : errorMsg;
    toast.add({ severity: "error", summary: "Delete Failed", detail, life: 6000 });
  }
}

// Exposed so parent actions menu can trigger these
function openNewPolicy() {
  showNewPolicyDialog.value = true;
}
function openShortRate() {
  shortRateCalcPolicy.value = null;
  showShortRateCalcDialog.value = true;
}

defineExpose({ openNewPolicy, openShortRate });
</script>

<template>
  <div class="space-y-4">
    <template v-if="policies.length === 0">
      <div class="flex flex-col items-center gap-3 py-10 text-center">
        <i class="pi pi-file-edit text-3xl text-surface-300" />
        <div class="space-y-1">
          <p class="text-sm font-semibold text-surface-900 m-0">No issued policies yet</p>
          <p class="text-sm text-surface-500 m-0">
            Create a policy quote to start tracking terms, transactions, and coverage.
          </p>
        </div>
        <Button label="New Policy Quote" icon="pi pi-plus" size="small" @click="openNewPolicy" />
      </div>
    </template>

    <div v-else class="space-y-4">
      <div class="space-y-3 md:hidden">
        <div
          v-for="p in displayedPolicies"
          :key="p.id"
          class="rounded-xl border border-surface-200 bg-surface-0 p-4"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0 space-y-1">
              <p class="text-sm font-semibold text-surface-900 m-0 break-words">
                {{ p.policy_number || "Unassigned Policy" }}
              </p>
              <div class="flex flex-wrap items-center gap-2">
                <Tag
                  :value="p.policy_status"
                  :severity="statusSeverity(p.policy_status)"
                  class="capitalize text-xs"
                />
                <span class="text-sm text-surface-500">{{ policyLabel(p) }}</span>
              </div>
            </div>
            <p class="text-sm font-semibold text-surface-900 m-0 shrink-0">
              {{ formatCurrency(p.latest_premium ?? p.premium) }}
            </p>
          </div>

          <div class="mt-4 grid grid-cols-2 gap-x-4 gap-y-3">
            <div>
              <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                LOB
              </p>
              <p class="mt-1 text-sm text-surface-700 m-0">{{ p.line_of_business ?? "—" }}</p>
            </div>
            <div>
              <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                Insurer
              </p>
              <p class="mt-1 text-sm text-surface-700 m-0">{{ p.insurance_company ?? "—" }}</p>
            </div>
            <div class="col-span-2">
              <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                Term
              </p>
              <p class="mt-1 text-sm text-surface-700 m-0">
                {{ formatDate(p.start_date) }} &ndash; {{ formatDate(p.expiry_date) }}
              </p>
            </div>
          </div>

          <!-- Primary action full-width + secondary icon actions in a grid so the
               row can't overflow on narrow (320-375px) phones -->
          <div class="mt-4 flex flex-col gap-2">
            <Button
              label="Coverage"
              icon="pi pi-shield"
              severity="secondary"
              outlined
              class="h-11 w-full"
              @click="onCoverage(p)"
            />
            <div class="grid grid-cols-4 gap-2">
              <Button
                icon="pi pi-pencil"
                severity="secondary"
                outlined
                class="h-11 w-full"
                :disabled="p.policy_status !== 'active'"
                aria-label="Policy Change"
                v-tooltip.top="'Policy Change'"
                @click="onPolicyChange(p)"
              />
              <Button
                icon="pi pi-calendar-plus"
                :severity="
                  isRenewable(p.expiry_date) && p.policy_status === 'active' ? 'warn' : 'secondary'
                "
                outlined
                class="h-11 w-full"
                :disabled="p.policy_status !== 'active'"
                aria-label="Renew Policy"
                v-tooltip.top="isRenewable(p.expiry_date) ? 'Renew Policy (due)' : 'Renew Policy'"
                @click="onRenew(p)"
              />
              <Button
                icon="pi pi-file-export"
                severity="secondary"
                outlined
                class="h-11 w-full"
                aria-label="Generate Document"
                v-tooltip.top="'Generate Document'"
                @click="onGenerateDoc(p)"
              />
              <Button
                icon="pi pi-ellipsis-v"
                severity="secondary"
                outlined
                class="h-11 w-full"
                aria-label="More actions"
                @click="openPolicyActions(p, $event)"
              />
            </div>
          </div>

          <div class="mt-4 border-t border-surface-100 pt-4">
            <Button
              :label="
                isPolicyExpanded(p.id)
                  ? 'Hide Transactions'
                  : `Show Transactions (${policyEvents(p).length})`
              "
              :icon="isPolicyExpanded(p.id) ? 'pi pi-chevron-up' : 'pi pi-chevron-down'"
              severity="secondary"
              text
              class="-ml-3 h-10 px-3"
              @click="togglePolicyExpanded(p.id)"
            />

            <div v-if="isPolicyExpanded(p.id)" class="mt-3 space-y-3">
              <template v-if="policyEvents(p).length">
                <div
                  v-for="ev in policyEvents(p)"
                  :key="ev.id"
                  class="rounded-lg border border-surface-200 bg-surface-50 p-3"
                >
                  <div class="flex items-start justify-between gap-3">
                    <div class="min-w-0">
                      <p class="text-sm font-semibold text-surface-900 m-0">
                        {{ txLabel(ev.transaction_type) }}
                        <span v-if="ev.transaction_type" class="text-surface-500">
                          ({{ ev.transaction_type }})
                        </span>
                      </p>
                      <p class="text-sm text-surface-500 m-0 mt-1">
                        {{
                          formatDate(
                            ev.transaction_date ??
                              (ev.transaction_type !== "PCH" ? ev.start_date : null),
                          )
                        }}
                      </p>
                    </div>
                    <p class="text-sm font-semibold text-primary m-0 shrink-0">
                      {{ formatCurrency(ev.actual_commission) }}
                    </p>
                  </div>

                  <div class="mt-3 grid grid-cols-2 gap-x-4 gap-y-3">
                    <div>
                      <p
                        class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0"
                      >
                        Period
                      </p>
                      <p class="mt-1 text-sm text-surface-700 m-0">
                        {{ formatDate(ev.start_date) }} &ndash; {{ formatDate(ev.expiry_date) }}
                      </p>
                    </div>
                    <div>
                      <p
                        class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0"
                      >
                        Premium
                      </p>
                      <p class="mt-1 text-sm font-semibold text-surface-900 m-0">
                        {{ formatCurrency(ev.premium) }}
                      </p>
                    </div>
                    <div>
                      <p
                        class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0"
                      >
                        Comm. Rate
                      </p>
                      <p class="mt-1 text-sm text-surface-700 m-0">
                        {{
                          ev.commission_rate
                            ? (Number(ev.commission_rate) * 100).toFixed(2) + "%"
                            : "—"
                        }}
                      </p>
                    </div>
                    <div>
                      <p
                        class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0"
                      >
                        Statement
                      </p>
                      <p class="mt-1 text-sm text-surface-700 m-0">
                        {{ ev.statement_month ?? "—" }}
                      </p>
                    </div>
                    <div class="col-span-2">
                      <p
                        class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0"
                      >
                        Notes
                      </p>
                      <p class="mt-1 text-sm text-surface-500 m-0">
                        {{ ev.notes?.trim() ? ev.notes : "—" }}
                      </p>
                    </div>
                  </div>

                  <div class="mt-3 flex gap-2">
                    <Button
                      label="Edit"
                      icon="pi pi-pencil"
                      severity="secondary"
                      outlined
                      class="h-10 flex-1"
                      @click="onEditEvent(ev)"
                    />
                    <Button
                      icon="pi pi-trash"
                      severity="danger"
                      text
                      rounded
                      class="h-10 w-10 shrink-0"
                      aria-label="Delete event"
                      @click="onDeleteEvent(ev)"
                    />
                  </div>
                </div>
              </template>
              <div v-else class="py-1">
                <p class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 m-0">
                  No transactions yet
                </p>
                <p class="text-sm text-surface-500 m-0 mt-1">
                  Policy activity will appear here as renewals, changes, and cancellations are
                  recorded.
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="hidden md:block">
        <DataTable
          :value="displayedPolicies"
          v-model:expandedRows="expandedPolicies"
          data-key="id"
          size="small"
          striped-rows
          row-hover
        >
          <template #empty>
            <div class="flex flex-col items-center gap-3 py-10 text-center">
              <i class="pi pi-file-edit text-3xl text-surface-300" />
              <div class="space-y-1">
                <p class="text-sm font-semibold text-surface-900 m-0">No issued policies yet</p>
                <p class="text-sm text-surface-500 m-0">
                  Create a policy quote to start tracking terms, transactions, and coverage.
                </p>
              </div>
              <Button
                label="New Policy Quote"
                icon="pi pi-plus"
                size="small"
                @click="openNewPolicy"
              />
            </div>
          </template>

          <Column expander style="width: 3rem" />

          <Column field="policy_number" header="Policy #" style="min-width: 130px">
            <template #body="{ data: p }">
              <span class="text-sm font-semibold text-surface-900">{{ p.policy_number }}</span>
            </template>
          </Column>
          <Column header="Type" style="width: 110px">
            <template #body="{ data: p }">
              <span class="text-sm text-surface-500">{{ policyLabel(p) }}</span>
            </template>
          </Column>
          <Column field="line_of_business" header="LOB" style="min-width: 120px">
            <template #body="{ data: p }">
              <span class="text-sm text-surface-700">{{ p.line_of_business ?? "—" }}</span>
            </template>
          </Column>
          <Column field="insurance_company" header="Insurer" style="min-width: 140px">
            <template #body="{ data: p }">
              <span class="text-sm text-surface-700">{{ p.insurance_company ?? "—" }}</span>
            </template>
          </Column>
          <Column header="Status" style="width: 110px">
            <template #body="{ data: p }">
              <Tag
                :value="p.policy_status"
                :severity="statusSeverity(p.policy_status)"
                class="capitalize text-xs"
              />
            </template>
          </Column>
          <Column header="Term" style="min-width: 210px">
            <template #body="{ data: p }">
              <span class="text-sm text-surface-700"
                >{{ formatDate(p.start_date) }} &ndash; {{ formatDate(p.expiry_date) }}</span
              >
            </template>
          </Column>
          <Column header="Premium" style="width: 120px; text-align: right">
            <template #body="{ data: p }">
              <span class="text-sm font-semibold text-surface-900">{{
                formatCurrency(p.latest_premium ?? p.premium)
              }}</span>
            </template>
          </Column>
          <Column header="Actions" style="width: 210px">
            <template #body="{ data: p }">
              <div class="flex items-center justify-end gap-0.5">
                <Button
                  icon="pi pi-shield"
                  text
                  severity="secondary"
                  rounded
                  size="small"
                  aria-label="Coverage"
                  v-tooltip.top="'Coverage'"
                  @click.stop="onCoverage(p)"
                />
                <Button
                  icon="pi pi-pencil"
                  text
                  rounded
                  size="small"
                  :severity="p.policy_status === 'active' ? 'secondary' : 'secondary'"
                  :disabled="p.policy_status !== 'active'"
                  aria-label="Policy Change"
                  v-tooltip.top="'Policy Change'"
                  @click.stop="onPolicyChange(p)"
                />
                <Button
                  icon="pi pi-calendar-plus"
                  text
                  rounded
                  size="small"
                  :severity="
                    isRenewable(p.expiry_date) && p.policy_status === 'active'
                      ? 'warn'
                      : 'secondary'
                  "
                  :disabled="p.policy_status !== 'active'"
                  aria-label="Renew Policy"
                  v-tooltip.top="isRenewable(p.expiry_date) ? 'Renew Policy (due)' : 'Renew Policy'"
                  @click.stop="onRenew(p)"
                />
                <Button
                  icon="pi pi-file-export"
                  text
                  severity="secondary"
                  rounded
                  size="small"
                  aria-label="Generate Document"
                  v-tooltip.top="'Generate Document'"
                  @click.stop="onGenerateDoc(p)"
                />
                <Button
                  icon="pi pi-ellipsis-v"
                  text
                  severity="secondary"
                  rounded
                  size="small"
                  aria-label="More actions"
                  v-tooltip.top="'More Actions'"
                  @click.stop="openPolicyActions(p, $event)"
                />
              </div>
            </template>
          </Column>

          <template #expansion="{ data: p }">
            <div class="px-6 py-4 bg-surface-50">
              <p
                class="text-xs font-semibold uppercase tracking-[0.14em] text-surface-500 mb-3 m-0"
              >
                Transactions
              </p>
              <DataTable
                :value="sortEvents((p as Policy).events ?? [])"
                size="small"
                class="text-xs"
              >
                <template #empty>
                  <div class="py-5 text-center">
                    <p
                      class="text-xs font-semibold text-surface-500 uppercase tracking-[0.14em] m-0"
                    >
                      No transactions yet
                    </p>
                    <p class="text-sm text-surface-500 m-0 mt-1">
                      Policy activity will appear here as renewals, changes, and cancellations are
                      recorded.
                    </p>
                  </div>
                </template>
                <Column header="Type" style="width: 160px">
                  <template #body="{ data: ev }">
                    <span class="font-semibold text-surface-900">{{
                      txLabel(ev.transaction_type)
                    }}</span>
                    <span v-if="ev.transaction_type" class="ml-1 text-surface-500"
                      >({{ ev.transaction_type }})</span
                    >
                  </template>
                </Column>
                <Column header="Tx Date" style="width: 110px">
                  <template #body="{ data: ev }"
                    ><span class="text-surface-700">{{
                      formatDate(
                        ev.transaction_date ??
                          (ev.transaction_type !== "PCH" ? ev.start_date : null),
                      )
                    }}</span></template
                  >
                </Column>
                <Column header="Period" style="min-width: 190px">
                  <template #body="{ data: ev }"
                    ><span class="text-surface-700"
                      >{{ formatDate(ev.start_date) }} &ndash;
                      {{ formatDate(ev.expiry_date) }}</span
                    ></template
                  >
                </Column>
                <Column style="width: 110px">
                  <template #header>
                    <span class="block w-full text-right">Premium</span>
                  </template>
                  <template #body="{ data: ev }"
                    ><span class="font-semibold text-surface-900 block text-right">{{
                      formatCurrency(ev.premium)
                    }}</span></template
                  >
                </Column>
                <Column style="width: 95px">
                  <template #header>
                    <span class="block w-full text-right">Rate</span>
                  </template>
                  <template #body="{ data: ev }">
                    <span class="text-surface-700 block text-right">{{
                      ev.commission_rate ? (Number(ev.commission_rate) * 100).toFixed(2) + "%" : "—"
                    }}</span>
                  </template>
                </Column>
                <Column style="width: 115px">
                  <template #header>
                    <span class="block w-full text-right">Commission</span>
                  </template>
                  <template #body="{ data: ev }"
                    ><span class="font-semibold text-primary block text-right">{{
                      formatCurrency(ev.actual_commission)
                    }}</span></template
                  >
                </Column>
                <Column header="Statement" style="width: 100px">
                  <template #body="{ data: ev }"
                    ><span class="text-surface-700">{{ ev.statement_month ?? "—" }}</span></template
                  >
                </Column>
                <Column field="notes" header="Notes">
                  <template #body="{ data: ev }"
                    ><span class="text-surface-500">{{
                      ev.notes?.trim() ? ev.notes : "—"
                    }}</span></template
                  >
                </Column>
                <Column style="width: 72px">
                  <template #header>
                    <span class="block w-full text-right sr-only">Actions</span>
                  </template>
                  <template #body="{ data: ev }">
                    <div class="flex items-center justify-end gap-0.5">
                      <Button
                        icon="pi pi-pencil"
                        size="small"
                        text
                        severity="secondary"
                        v-tooltip.top="'Edit Event'"
                        @click.stop="onEditEvent(ev as PolicyEvent)"
                      />
                      <Button
                        icon="pi pi-trash"
                        size="small"
                        text
                        severity="danger"
                        v-tooltip.top="'Delete Event'"
                        @click.stop="onDeleteEvent(ev as PolicyEvent)"
                      />
                    </div>
                  </template>
                </Column>
              </DataTable>
            </div>
          </template>
        </DataTable>
      </div>

      <!-- Historical policies toggle -->
      <div
        v-if="historicalPolicies.length > 0 && activePolicies.length > 0"
        class="flex justify-center pt-1"
      >
        <Button
          :label="
            showHistorical
              ? 'Hide historical policies'
              : `Show ${historicalPolicies.length} historical ${
                  historicalPolicies.length === 1 ? 'policy' : 'policies'
                }`
          "
          :icon="showHistorical ? 'pi pi-chevron-up' : 'pi pi-history'"
          text
          severity="secondary"
          size="small"
          @click="showHistorical = !showHistorical"
        />
      </div>
    </div>

    <Menu ref="policyActionsMenuRef" :model="policyActionsMenuItems" popup />

    <NewPolicyDialog
      v-if="client"
      v-model="showNewPolicyDialog"
      :client="client"
      :members="accountMembers"
      @success="onNewPolicySuccess"
      @error="onNewPolicyError"
      @insured-warning="onInsuredWarning"
    />
    <PolicyActionDialog
      v-model="showActionDialog"
      :policy="actionPolicy"
      :action="actionType"
      :client-customer-code="customerCode"
      :members="accountMembers"
      @success="onActionSuccess"
      @error="onActionError"
    />
    <ShortRateCalculatorDialog
      v-model="showShortRateCalcDialog"
      :initialCompanyId="shortRateCalcPolicy?.insurance_company_id ?? null"
      :initialLobId="shortRateCalcPolicy?.line_of_business_id ?? null"
      :policies="shortRateCalcPolicy ? [] : policies"
    />
    <EditEventDialog
      v-model="showEditEventDialog"
      :event="editingEvent"
      :members="accountMembers"
      @success="onEditEventSuccess"
      @error="onEditEventError"
      @insured-warning="onInsuredWarning"
    />
    <GenerateDocumentDialog
      v-model="showGenerateDialog"
      :client-code="props.customerCode"
      :policies="props.policies"
      :preselected-policy-id="generateDocPolicyId"
    />
  </div>
</template>
