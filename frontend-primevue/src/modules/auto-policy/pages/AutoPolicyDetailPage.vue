<template>
  <div v-if="loading" class="flex justify-center py-20">
    <ProgressSpinner />
  </div>

  <div v-else-if="!policy" class="text-center py-20 text-surface-400">
    <i class="pi pi-exclamation-circle text-4xl mb-3 block" />
    <p class="text-sm m-0">Policy not found.</p>
    <Button label="Back" size="small" severity="secondary" class="mt-4" @click="router.back()" />
  </div>

  <div v-else>
    <!-- Header -->
    <div class="flex items-start justify-between mb-6">
      <div class="flex items-center gap-3">
        <Button icon="pi pi-arrow-left" text rounded severity="secondary" size="small" @click="router.back()" />
        <div>
          <h2 class="text-2xl font-bold text-surface-900 m-0">{{ policy.policy_number }}</h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">
            {{ policy.insured_name }}
            <span v-if="mainPolicy?.insurance_company"> · {{ mainPolicy.insurance_company }}</span>
          </p>
        </div>
        <Tag :severity="statusSeverity(policy.policy_status)" :value="policy.policy_status" class="ml-2" />
      </div>
      <Button
        icon="pi pi-pencil"
        label="Make a Change"
        size="small"
        @click="router.push(`/auto-policies/${policy.id}/change`)"
      />
    </div>

    <!-- KPI strip: prefer main Policy data when available -->
    <div class="grid grid-cols-2 gap-4 mb-6 md:grid-cols-4">
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Insurer</p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-1">{{ mainPolicy?.insurance_company ?? policy.insurer_name ?? '—' }}</p>
        </template>
      </Card>
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Effective</p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-1">{{ mainPolicy?.start_date ?? policy.start_date }}</p>
        </template>
      </Card>
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Expiry</p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-1">{{ mainPolicy?.expiry_date ?? policy.expiry_date ?? '—' }}</p>
        </template>
      </Card>
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Annual Premium</p>
          <p class="text-2xl font-bold text-primary m-0 mt-1">
            {{ premiumDisplay }}
          </p>
        </template>
      </Card>
    </div>

    <!-- Named Insureds -->
    <Card class="mb-4">
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Named Insureds</span>
      </template>
      <template #content>
        <div v-if="!mainPolicy || mainPolicy.policy_insureds?.length === 0" class="text-sm text-surface-400 py-2">None recorded.</div>
        <div v-else class="flex flex-wrap gap-3">
          <div
            v-for="pi in mainPolicy.policy_insureds"
            :key="pi.id"
            class="flex items-center gap-2"
          >
            <span class="text-sm font-semibold text-surface-900">{{ pi.member ? `${pi.member.first_name ?? ''} ${pi.member.last_name ?? ''}`.trim() || pi.member.company_name : '—' }}</span>
            <Tag :value="pi.role.replace(/_/g, ' ')" severity="secondary" class="text-xs" />
          </div>
        </div>
      </template>
    </Card>

    <!-- Vehicles -->
    <Card class="mb-4">
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
          Vehicles
          <span class="text-xs text-surface-400 font-normal ml-2">{{ policy.vehicles?.length ?? 0 }}</span>
        </span>
      </template>
      <template #content>
        <DataTable
          :value="policy.vehicles ?? []"
          size="small"
          class="text-xs"
          expandable-row-groups
          v-model:expanded-rows="expandedVehicles"
          data-key="vehicle_uuid"
        >
          <template #empty><span class="text-surface-400">No vehicles on record. Use Make a Change to add vehicles.</span></template>
          <Column expander style="width: 40px" />
          <Column header="Vehicle">
            <template #body="{ data }">
              <span class="font-semibold text-surface-900">{{ data.year }} {{ data.make }} {{ data.model }}</span>
              <span v-if="data.trim" class="text-surface-500 ml-1">{{ data.trim }}</span>
            </template>
          </Column>
          <Column field="vin" header="VIN">
            <template #body="{ data }"><span class="text-surface-700">{{ data.vin ?? '—' }}</span></template>
          </Column>
          <Column field="plate" header="Plate">
            <template #body="{ data }"><span class="text-surface-700">{{ data.plate ?? '—' }}</span></template>
          </Column>
          <Column field="use_code" header="Use">
            <template #body="{ data }"><span class="text-surface-500 capitalize">{{ data.use_code ?? '—' }}</span></template>
          </Column>
          <Column header="Active Coverages">
            <template #body="{ data }">
              <div class="flex flex-wrap gap-1">
                <Tag
                  v-for="c in activeCoverages(data)"
                  :key="c.coverage_code"
                  :value="coverageShortLabel(c.coverage_code)"
                  severity="secondary"
                  class="text-xs"
                />
              </div>
            </template>
          </Column>
          <template #expansion="{ data }">
            <div class="px-4 py-3 bg-surface-50">
              <DataTable :value="data.coverages ?? []" size="small" class="text-xs">
                <Column header="Coverage">
                  <template #body="{ data: c }">
                    <span :class="c.is_waived ? 'text-surface-400 line-through' : 'font-semibold text-surface-900'">
                      {{ COVERAGE_LABELS[c.coverage_code] ?? c.coverage_code }}
                    </span>
                    <Tag v-if="c.is_waived" value="Waived" severity="secondary" class="ml-2 text-xs" />
                  </template>
                </Column>
                <Column header="Limit">
                  <template #body="{ data: c }">
                    <span class="text-surface-700">{{ c.limit_amount != null ? fmtCurrency(c.limit_amount) : '—' }}</span>
                  </template>
                </Column>
                <Column header="Deductible">
                  <template #body="{ data: c }">
                    <span class="text-surface-700">{{ c.deductible != null ? fmtCurrency(c.deductible) : '—' }}</span>
                  </template>
                </Column>
              </DataTable>
            </div>
          </template>
        </DataTable>
      </template>
    </Card>

    <!-- Drivers -->
    <Card class="mb-4">
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
          Drivers
          <span class="text-xs text-surface-400 font-normal ml-2">{{ policy.drivers?.length ?? 0 }}</span>
        </span>
      </template>
      <template #content>
        <DataTable :value="policy.drivers ?? []" size="small" class="text-xs">
          <template #empty><span class="text-surface-400">No drivers on record. Use Make a Change to add drivers.</span></template>
          <Column header="Name">
            <template #body="{ data }">
              <span class="font-semibold text-surface-900">{{ data.first_name }} {{ data.last_name }}</span>
            </template>
          </Column>
          <Column field="date_of_birth" header="DOB">
            <template #body="{ data }"><span class="text-surface-700">{{ data.date_of_birth ?? '—' }}</span></template>
          </Column>
          <Column field="licence_class" header="Class">
            <template #body="{ data }"><span class="text-surface-700">{{ data.licence_class ?? '—' }}</span></template>
          </Column>
          <Column field="licence_number" header="Licence #">
            <template #body="{ data }"><span class="text-surface-700">{{ data.licence_number ?? '—' }}</span></template>
          </Column>
          <Column field="role" header="Role">
            <template #body="{ data }">
              <Tag
                :severity="data.role === 'principal' ? 'info' : data.role === 'excluded' ? 'danger' : 'secondary'"
                :value="data.role ?? '—'"
              />
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>

    <!-- Transaction History (from main policy) -->
    <Card>
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Transaction History</span>
      </template>
      <template #content>
        <div v-if="eventsLoading" class="py-6 text-center text-surface-400 text-sm">Loading…</div>
        <div v-else-if="events.length === 0" class="py-6 text-center text-surface-400 text-sm">No transactions yet.</div>
        <DataTable v-else :value="events" size="small">
          <Column field="statement_month" header="Month" style="width: 110px">
            <template #body="{ data }"><span class="text-sm text-surface-700">{{ data.statement_month ?? '—' }}</span></template>
          </Column>
          <Column field="transaction_type" header="Type" style="width: 90px">
            <template #body="{ data }"><span class="text-sm text-surface-700">{{ data.transaction_type }}</span></template>
          </Column>
          <Column field="premium" header="Premium" style="width: 130px">
            <template #body="{ data }">
              <span v-if="data.premium != null" class="text-sm font-semibold text-surface-900">{{ fmtCurrency(data.premium) }}</span>
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>
          <Column field="actual_commission" header="Commission" style="width: 130px">
            <template #body="{ data }">
              <span v-if="data.actual_commission != null" class="text-sm font-semibold text-primary">{{ fmtCurrency(data.actual_commission) }}</span>
              <span v-else class="text-surface-300">—</span>
            </template>
          </Column>
          <Column field="transaction_date" header="Date" style="width: 110px">
            <template #body="{ data }"><span class="text-sm text-surface-500">{{ data.transaction_date ?? '—' }}</span></template>
          </Column>
        </DataTable>
      </template>
    </Card>

    <!-- Pending Drafts -->
    <Card v-if="pendingChanges.length" class="mt-4">
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider flex items-center gap-2">
          <i class="pi pi-clock text-orange-500" />
          Pending Changes
          <span class="text-xs text-surface-400 font-normal ml-1">{{ pendingChanges.length }} unbound</span>
        </span>
      </template>
      <template #content>
        <DataTable :value="pendingChanges" size="small">
          <Column field="effective_date" header="Effective" style="width: 120px">
            <template #body="{ data }"><span class="text-sm text-surface-700">{{ data.effective_date }}</span></template>
          </Column>
          <Column header="Changes">
            <template #body="{ data }">
              <div class="flex flex-wrap gap-1">
                <Tag
                  v-for="t in (data.change_types ?? [])"
                  :key="t"
                  :value="t.replace(/_/g, ' ')"
                  severity="warn"
                  class="text-xs"
                />
                <span v-if="!(data.change_types?.length)" class="text-sm text-surface-400">—</span>
              </div>
            </template>
          </Column>
          <Column header="Notes" class="min-w-40">
            <template #body="{ data }"><span class="text-sm text-surface-500">{{ data.notes ?? '—' }}</span></template>
          </Column>
          <Column field="created_at" header="Saved" style="width: 160px">
            <template #body="{ data }"><span class="text-sm text-surface-500">{{ fmtDateTime(data.created_at) }}</span></template>
          </Column>
          <Column style="width: 240px">
            <template #body="{ data }">
              <div class="flex gap-2 justify-end">
                <Button
                  label="Continue Editing"
                  icon="pi pi-pencil"
                  severity="secondary"
                  size="small"
                  outlined
                  @click="router.push(`/auto-policies/${policy!.id}/change`)"
                />
                <Button
                  label="Bind"
                  icon="pi pi-check"
                  size="small"
                  @click="openBindDraft(data)"
                />
                <Button
                  icon="pi pi-trash"
                  severity="danger"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Discard draft'"
                  :loading="deletingDraft === data.id"
                  @click="discardDraft(data)"
                />
              </div>
            </template>
          </Column>
        </DataTable>
      </template>
    </Card>
  </div>

  <!-- Bind draft dialog -->
  <Dialog
    v-model:visible="showBindDialog"
    header="Bind Change"
    :style="{ width: '480px' }"
    modal
    @hide="resetBindDraft"
  >
    <div class="space-y-4 pt-1">
      <div class="flex gap-4">
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Effective Date *</label>
          <DatePicker v-model="draftBindEffective" date-format="yy-mm-dd" placeholder="YYYY-MM-DD" class="w-full" />
        </div>
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Transaction Type</label>
          <Select v-model="draftBindTxnType" :options="TXN_TYPES" option-label="label" option-value="value" class="w-full" />
        </div>
      </div>

      <div class="flex items-center gap-2 py-3 border-y border-surface-200">
        <Checkbox v-model="draftBindDefer" binary input-id="draft-defer" />
        <label for="draft-defer" class="text-sm text-surface-700 cursor-pointer select-none">
          Premium pending — bind now, confirm amount later
        </label>
      </div>

      <template v-if="!draftBindDefer">
        <div class="flex gap-4">
          <div class="flex flex-col gap-1 flex-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">New Total Premium *</label>
            <InputNumber v-model="draftBindPremium" mode="currency" currency="CAD" locale="en-CA" :min-fraction-digits="2" class="w-full" />
          </div>
          <div class="flex flex-col gap-1 flex-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Statement Month</label>
            <DatePicker v-model="draftBindMonth" view="month" date-format="yy-mm" placeholder="YYYY-MM" class="w-full" />
          </div>
        </div>
      </template>

      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
        <InputText v-model="draftBindNotes" placeholder="e.g. added vehicle, conf. #8821" class="w-full" />
      </div>
    </div>
    <template #footer>
      <Button label="Cancel" severity="secondary" outlined @click="showBindDialog = false" />
      <Button
        :label="draftBindDefer ? 'Bind — Premium Pending' : 'Bind'"
        icon="pi pi-check"
        :loading="binding"
        :disabled="!draftBindEffective || (!draftBindDefer && draftBindPremium == null)"
        @click="bindDraft"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Button from "primevue/button";
import Card from "primevue/card";
import Tag from "primevue/tag";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import ProgressSpinner from "primevue/progressspinner";
import Dialog from "primevue/dialog";
import DatePicker from "primevue/datepicker";
import Select from "primevue/select";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Checkbox from "primevue/checkbox";
import { autoApi, type AutoPolicy, type AutoVehicleCoverage, type AutoChangeLog } from "@/services/autoApi";
import { policiesApi, type PolicyEvent, type Policy } from "@/services/policiesApi";

const route = useRoute();
const router = useRouter();
const toast = useToast();
const confirm = useConfirm();

const policyId = Number(route.params.id);

const policy = ref<AutoPolicy | null>(null);
const mainPolicy = ref<Policy | null>(null);
const loading = ref(true);
const eventsLoading = ref(true);
const events = ref<PolicyEvent[]>([]);
const changeLogs = ref<AutoChangeLog[]>([]);
const expandedVehicles = ref<Record<string, boolean>>({});

// ── Bind-draft dialog state ────────────────────────────────────────────────
const showBindDialog = ref(false);
const binding = ref(false);
const bindingLog = ref<AutoChangeLog | null>(null);
const draftBindEffective = ref<Date | null>(null);
const draftBindTxnType = ref("PCH");
const draftBindDefer = ref(false);
const draftBindPremium = ref<number | null>(null);
const draftBindMonth = ref<Date | null>(null);
const draftBindNotes = ref("");
const deletingDraft = ref<number | null>(null);

const TXN_TYPES = [
  { label: "Policy Change (PCH)", value: "PCH" },
  { label: "Endorsement (END)", value: "END" },
  { label: "Reinstatement (REI)", value: "REI" },
];

const pendingChanges = computed(() =>
  changeLogs.value.filter((l) => l.linked_policy_event_id == null),
);

const COVERAGE_LABELS: Record<string, string> = {
  tpl: "Third Party Liability", accident_benefits: "Accident Benefits",
  dcpd: "Direct Compensation – Property Damage", uninsured: "Uninsured Automobile",
  collision: "Collision", comprehensive: "Comprehensive", all_perils: "All Perils",
  specified_perils: "Specified Perils", loss_of_use: "Loss of Use", opcf27: "OPCF 27",
};

const premiumDisplay = computed(() => {
  const p = mainPolicy.value?.latest_premium ?? mainPolicy.value?.premium ?? policy.value?.premium;
  return p != null ? fmtCurrency(Number(p)) : '—';
});

const SHORT_LABELS: Record<string, string> = {
  tpl: "TPL", accident_benefits: "AB", dcpd: "DCPD", uninsured: "Unins.",
  collision: "Coll.", comprehensive: "Comp.", all_perils: "All Perils",
  specified_perils: "Spec. Perils", loss_of_use: "LOU", opcf27: "OPCF27",
};

function activeCoverages(vehicle: { coverages: AutoVehicleCoverage[] }) {
  return (vehicle.coverages ?? []).filter((c) => !c.is_waived);
}

function coverageShortLabel(code: string) {
  return SHORT_LABELS[code] ?? code;
}

function statusSeverity(s: string) {
  if (s === "active") return "success";
  if (s === "cancelled") return "danger";
  return "secondary";
}

function fmtCurrency(n: number) {
  return new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD", maximumFractionDigits: 0 }).format(n);
}

function fmtDateTime(iso: string) {
  return new Date(iso).toLocaleString("en-CA", { dateStyle: "medium", timeStyle: "short" });
}

function toIso(d: Date) { return d.toISOString().slice(0, 10); }

function openBindDraft(log: AutoChangeLog) {
  bindingLog.value = log;
  draftBindEffective.value = log.effective_date ? new Date(log.effective_date + "T00:00:00") : null;
  draftBindNotes.value = log.notes ?? "";
  draftBindDefer.value = false;
  draftBindPremium.value = null;
  draftBindMonth.value = null;
  showBindDialog.value = true;
}

function resetBindDraft() {
  bindingLog.value = null;
  draftBindEffective.value = null;
  draftBindPremium.value = null;
  draftBindMonth.value = null;
  draftBindNotes.value = "";
  draftBindDefer.value = false;
}

async function bindDraft() {  if (!draftBindEffective.value || !bindingLog.value) return;
  const linkedId = mainPolicy.value?.id ?? policy.value?.linked_policy_id;
  binding.value = true;
  try {
    if (!draftBindDefer.value && linkedId) {
      const statementMonth = draftBindMonth.value
        ? toIso(draftBindMonth.value).slice(0, 7)
        : toIso(draftBindEffective.value).slice(0, 7);
      const result = await policiesApi.action(linkedId, {
        action: draftBindTxnType.value.toLowerCase(),
        effective_date: toIso(draftBindEffective.value),
        premium: draftBindPremium.value,
        statement_month: statementMonth,
        notes: draftBindNotes.value || undefined,
      });
      if (result.event?.id) {
        await autoApi.patchChangeFinancials(policy.value!.id, bindingLog.value.id, {
          linked_policy_event_id: result.event.id,
        });
      }
    }
    showBindDialog.value = false;
    toast.add({ severity: "success", summary: "Change bound", life: 3000 });
    // refresh lists
    changeLogs.value = await autoApi.listChanges(policy.value!.id);
    if (linkedId) events.value = await policiesApi.listEvents({ policy_id: linkedId, per_page: 50 });
  } catch (err: unknown) {
    const msg = (err as { response?: { data?: { error?: string } } })?.response?.data?.error ?? "Failed to bind.";
    toast.add({ severity: "error", summary: msg, life: 5000 });
  } finally {
    binding.value = false;
  }
}

function discardDraft(log: AutoChangeLog) {
  confirm.require({
    message: `Discard the draft change from ${log.effective_date}? This will restore the policy to its previous state.`,
    header: "Discard Draft",
    icon: "pi pi-exclamation-triangle",
    rejectProps: { label: "Cancel", severity: "secondary", outlined: true },
    acceptProps: { label: "Discard", severity: "danger" },
    accept: async () => {
      deletingDraft.value = log.id;
      try {
        await autoApi.deleteChange(policy.value!.id, log.id);
        changeLogs.value = await autoApi.listChanges(policy.value!.id);
        toast.add({ severity: "success", summary: "Draft discarded", life: 3000 });
      } catch (err: unknown) {
        const msg = (err as { response?: { data?: { error?: string } } })?.response?.data?.error ?? "Failed to discard.";
        toast.add({ severity: "error", summary: msg, life: 5000 });
      } finally {
        deletingDraft.value = null;
      }
    },
  });
}

onMounted(async () => {
  try {
    policy.value = await autoApi.getPolicy(policyId);
  } catch {
    toast.add({ severity: "error", summary: "Policy not found", life: 3000 });
    return;
  } finally {
    loading.value = false;
  }

  // Load main Policy for financial data, insureds, transactions
  const linkedId = policy.value?.linked_policy_id;
  if (linkedId) {
    try {
      mainPolicy.value = await policiesApi.get(linkedId);
    } catch { /* non-fatal — show AutoPolicy data instead */ }

    try {
      events.value = await policiesApi.listEvents({ policy_id: linkedId, per_page: 50 });
    } catch { /* non-fatal */ } finally {
      eventsLoading.value = false;
    }
  } else {
    eventsLoading.value = false;
  }

  try {
    changeLogs.value = await autoApi.listChanges(policyId);
  } catch { /* non-fatal */ }
});
</script>
