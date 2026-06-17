<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Menu from "primevue/menu";
import { api } from "@/services/api";
import type { Client, Policy, PolicyEvent, AccountMember } from "@/services/clientsApi";
import type { CoverageSchemaRecord } from "@/services/coverageSchemaApi";
import { useTabStore } from "@/stores/tabs";
import NewPolicyDialog from "@/components/policies/NewPolicyDialog.vue";
import PolicyActionDialog from "@/components/policies/PolicyActionDialog.vue";
import EditEventDialog from "@/components/policies/EditEventDialog.vue";
import ShortRateCalculatorDialog from "@/components/insurance/ShortRateCalculatorDialog.vue";
import { formatDate, formatCurrency } from "@/utils/formatters";

const props = defineProps<{
  policies: Policy[];
  customerCode: string;
  accountMembers: AccountMember[];
  coverageSchemas: CoverageSchemaRecord[];
  client: Client;
}>();

const emit = defineEmits<{ reload: [] }>();

const router = useRouter();
const tabStore = useTabStore();
const toast = useToast();
const confirm = useConfirm();

const expandedPolicies = ref<Record<string, boolean>>({});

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

// Coverage menu
const coverageMenuRef = ref<InstanceType<typeof Menu> | null>(null);
const coverageMenuItems = ref<
  Array<{ label?: string; icon?: string; command?: () => void; separator?: boolean }>
>([]);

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

function openCoverageTab(route: Parameters<typeof router.push>[0]) {
  tabStore.pendingNewTab = true;
  router.push(route);
}

function onCoverage(p: Policy, event: MouseEvent) {
  const lob = (p.line_of_business ?? "").toLowerCase();
  const isAuto = lob.includes("auto") || lob.includes("automobile") || lob.includes("fleet");
  if (isAuto) {
    openCoverageTab({ name: "auto-coverage", params: { policyId: p.id } });
    return;
  }
  const isHome =
    lob.includes("home") ||
    lob.includes("tenant") ||
    lob.includes("condo") ||
    lob.includes("dwelling") ||
    lob.includes("property");
  if (isHome) {
    openCoverageTab({ name: "home-coverage", params: { policyId: p.id } });
    return;
  }
  const items: typeof coverageMenuItems.value = [
    {
      label: "Commercial Coverage",
      icon: "pi pi-building",
      command: () => openCoverageTab({ name: "commercial-coverage", params: { policyId: p.id } }),
    },
  ];
  if (props.coverageSchemas.length > 0) {
    items.push({ separator: true });
    for (const schema of props.coverageSchemas) {
      const capturedSchema = schema;
      items.push({
        label: capturedSchema.name,
        icon: capturedSchema.icon ? `pi ${capturedSchema.icon}` : "pi pi-th-large",
        command: () =>
          openCoverageTab({
            name: "dynamic-coverage",
            params: { policyId: p.id, slug: capturedSchema.slug },
          }),
      });
    }
  }
  coverageMenuItems.value = items;
  coverageMenuRef.value?.show(event);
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
  <div>
    <DataTable
      :value="policies"
      v-model:expandedRows="expandedPolicies"
      data-key="id"
      size="small"
      striped-rows
    >
      <template #empty>
        <div class="text-center py-8 text-surface-400 text-sm">No policies found.</div>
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
      <Column header="Actions" style="width: 220px">
        <template #body="{ data: p }">
          <div class="flex items-center gap-0.5">
            <Button
              icon="pi pi-shield"
              size="small"
              text
              severity="secondary"
              v-tooltip.top="'Coverage'"
              @click.stop="onCoverage(p, $event)"
            />
            <Button
              icon="pi pi-calendar-plus"
              size="small"
              text
              severity="secondary"
              v-tooltip.top="'Renew Policy'"
              :disabled="p.policy_status !== 'active' || !isRenewable(p.expiry_date)"
              @click.stop="onRenew(p)"
            />
            <Button
              icon="pi pi-pencil"
              size="small"
              text
              severity="secondary"
              v-tooltip.top="'Policy Change'"
              @click.stop="onPolicyChange(p)"
            />
            <Button
              icon="pi pi-calculator"
              size="small"
              text
              severity="secondary"
              v-tooltip.top="'Short Rate Calculator'"
              @click.stop="onShortRateCalc(p)"
            />
            <span class="inline-block w-px h-5 bg-surface-200 mx-1" />
            <Button
              icon="pi pi-times-circle"
              size="small"
              text
              severity="danger"
              v-tooltip.top="'Cancel'"
              :disabled="p.policy_status !== 'active'"
              @click.stop="onCancel(p)"
            />
            <Button
              icon="pi pi-ban"
              size="small"
              text
              severity="danger"
              v-tooltip.top="'Non-Renew'"
              :disabled="p.policy_status !== 'active'"
              @click.stop="onNonRenew(p)"
            />
            <Button
              icon="pi pi-clock"
              size="small"
              text
              severity="warn"
              v-tooltip.top="'Mark Lapsed'"
              :disabled="p.policy_status !== 'active'"
              @click.stop="onLapsed(p)"
            />
            <Button
              v-if="p.policy_status !== 'active' && p.policy_status !== 'renewed'"
              icon="pi pi-undo"
              size="small"
              text
              severity="info"
              v-tooltip.top="'Reinstate'"
              @click.stop="onReinstate(p)"
            />
          </div>
        </template>
      </Column>

      <template #expansion="{ data: p }">
        <div class="px-6 py-4 bg-surface-50">
          <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider mb-3 m-0">
            Transactions
          </p>
          <DataTable :value="sortEvents((p as Policy).events ?? [])" size="small" class="text-xs">
            <template #empty>
              <div class="py-4 text-center text-surface-400 text-xs">No transactions recorded.</div>
            </template>
            <Column header="Type" style="width: 160px">
              <template #body="{ data: ev }">
                <span class="font-semibold text-surface-900">{{
                  txLabel(ev.transaction_type)
                }}</span>
                <span v-if="ev.transaction_type" class="ml-1 text-surface-400"
                  >({{ ev.transaction_type }})</span
                >
              </template>
            </Column>
            <Column header="Tx Date" style="width: 120px">
              <template #body="{ data: ev }"
                ><span class="text-surface-700">{{
                  formatDate(ev.transaction_date ?? ev.start_date)
                }}</span></template
              >
            </Column>
            <Column header="Period" style="min-width: 200px">
              <template #body="{ data: ev }"
                ><span class="text-surface-700"
                  >{{ formatDate(ev.start_date) }} &ndash; {{ formatDate(ev.expiry_date) }}</span
                ></template
              >
            </Column>
            <Column header="Premium" style="width: 120px; text-align: right">
              <template #body="{ data: ev }"
                ><span class="font-semibold text-surface-900">{{
                  formatCurrency(ev.premium)
                }}</span></template
              >
            </Column>
            <Column header="Comm. Rate" style="width: 100px">
              <template #body="{ data: ev }">
                <span class="text-surface-700">{{
                  ev.commission_rate ? (Number(ev.commission_rate) * 100).toFixed(2) + "%" : "—"
                }}</span>
              </template>
            </Column>
            <Column header="Commission" style="width: 120px">
              <template #body="{ data: ev }"
                ><span class="font-semibold text-surface-900">{{
                  formatCurrency(ev.actual_commission)
                }}</span></template
              >
            </Column>
            <Column header="Statement" style="width: 110px">
              <template #body="{ data: ev }"
                ><span class="text-surface-700">{{ ev.statement_month ?? "—" }}</span></template
              >
            </Column>
            <Column field="notes" header="Notes">
              <template #body="{ data: ev }"
                ><span class="text-surface-500">{{ ev.notes ?? "—" }}</span></template
              >
            </Column>
            <Column header="" style="width: 80px">
              <template #body="{ data: ev }">
                <div class="flex items-center gap-0.5">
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

    <Menu ref="coverageMenuRef" :model="coverageMenuItems" popup />

    <NewPolicyDialog
      v-if="client"
      v-model="showNewPolicyDialog"
      :client="client"
      :members="accountMembers"
      @success="onNewPolicySuccess"
      @error="onNewPolicyError"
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
    />
  </div>
</template>
