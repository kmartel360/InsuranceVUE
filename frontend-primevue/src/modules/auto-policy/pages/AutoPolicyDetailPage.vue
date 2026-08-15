<template>
  <div v-if="loading" class="flex justify-center py-20">
    <ProgressSpinner />
  </div>

  <div v-else-if="!policy" class="text-center py-20 text-surface-400">
    <i class="pi pi-exclamation-circle text-4xl mb-3 block" />
    <p class="text-sm m-0">Policy not found.</p>
    <Button label="Back to list" size="small" severity="secondary" class="mt-4" @click="router.push('/auto-policies')" />
  </div>

  <div v-else>
    <!-- Header -->
    <div class="flex items-start justify-between mb-6">
      <div class="flex items-center gap-3">
        <Button
          icon="pi pi-arrow-left"
          text
          rounded
          severity="secondary"
          size="small"
          @click="router.push('/auto-policies')"
        />
        <div>
          <h2 class="text-2xl font-bold text-surface-900 m-0">{{ policy.policy_number }}</h2>
          <p class="text-sm text-surface-500 m-0 mt-0.5">{{ policy.insured_name }}</p>
        </div>
        <Tag :severity="statusSeverity(policy.policy_status)" :value="policy.policy_status" class="ml-2" />
      </div>
      <Button
        icon="pi pi-pencil"
        label="Make a Change"
        size="small"
        @click="router.push(`/auto-policies/${policy.id}/change`)"
      />
      <Button
        icon="pi pi-dollar"
        label="Record Transaction"
        size="small"
        severity="secondary"
        outlined
        @click="showTxnDialog = true"
      />
    </div>

    <!-- KPI strip -->
    <div class="grid grid-cols-2 gap-4 mb-6 md:grid-cols-4">
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Insurer</p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-1">{{ policy.insurer_name ?? '—' }}</p>
        </template>
      </Card>
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Effective</p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-1">{{ policy.start_date }}</p>
        </template>
      </Card>
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Expiry</p>
          <p class="text-sm font-semibold text-surface-900 m-0 mt-1">{{ policy.expiry_date ?? '—' }}</p>
        </template>
      </Card>
      <Card>
        <template #content>
          <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Annual Premium</p>
          <p class="text-2xl font-bold text-primary m-0 mt-1">
            {{ policy.premium != null ? fmtCurrency(policy.premium) : '—' }}
          </p>
        </template>
      </Card>
    </div>

    <!-- Vehicles -->
    <Card class="mb-4">
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
          Vehicles
          <span class="text-xs text-surface-400 font-normal ml-2">{{ policy.vehicles?.length ?? 0 }}</span>
        </span>
      </template>
      <template #content>
        <DataTable :value="policy.vehicles ?? []" size="small" class="text-xs">
          <template #empty><span class="text-surface-400">No vehicles.</span></template>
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
          <Column header="Coverages" style="width: 300px">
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
          <template #empty><span class="text-surface-400">No drivers.</span></template>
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

    <!-- Change History -->
    <Card>
      <template #title>
        <div class="flex items-center justify-between">
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Change &amp; Transaction History</span>
        </div>
      </template>
      <template #content>
        <div v-if="changesLoading" class="py-6 text-center text-surface-400 text-sm">Loading…</div>
        <div v-else-if="changes.length === 0" class="py-6 text-center text-surface-400 text-sm">
          No changes recorded yet.
        </div>
        <div v-else class="space-y-3">
          <div
            v-for="log in changes"
            :key="log.id"
            class="flex items-start gap-3 p-3 rounded-lg border border-surface-200 hover:border-surface-300"
          >
            <div class="w-24 shrink-0">
              <p class="text-xs font-semibold text-surface-900 m-0">{{ log.effective_date }}</p>
              <p class="text-xs text-surface-400 m-0">{{ fmtDate(log.created_at) }}</p>
            </div>
            <div class="flex-1">
              <div class="flex flex-wrap gap-1 mb-1">
                <!-- financial-only entry has no change_types -->
                <Tag v-if="log.change_types.length === 0" value="transaction" severity="info" class="text-xs" />
                <Tag
                  v-for="ct in log.change_types"
                  :key="ct"
                  :value="ct.replace(/_/g, ' ')"
                  severity="secondary"
                  class="text-xs"
                />
              </div>
              <p v-if="log.notes" class="text-xs text-surface-500 m-0">{{ log.notes }}</p>
              <p v-if="log.premium_notes" class="text-xs text-surface-400 m-0 mt-0.5 italic">{{ log.premium_notes }}</p>
            </div>
            <div class="flex items-center gap-3 shrink-0">
              <!-- premium amount -->
              <span
                v-if="log.premium_change != null"
                :class="log.premium_change >= 0 ? 'text-sm font-semibold text-emerald-700' : 'text-sm font-semibold text-red-600'"
              >
                {{ log.premium_change >= 0 ? '+' : '' }}{{ fmtCurrency(log.premium_change) }}
              </span>
              <span v-else class="text-xs text-surface-300 italic">no premium</span>
              <span class="text-xs text-surface-400">{{ log.requested_by ?? '' }}</span>
              <a
                v-if="log.change_document_id"
                :href="`/api/documents/${log.change_document_id}/download`"
                target="_blank"
                v-tooltip="'Download change letter'"
              >
                <i class="pi pi-file-pdf text-primary text-sm" />
              </a>
              <i v-else-if="log.change_types.length > 0" class="pi pi-clock text-surface-300 text-xs" v-tooltip="'Letter generating…'" />
            </div>
          </div>
        </div>
      </template>
    </Card>
  </div>

  <!-- Record Transaction dialog -->
  <Dialog v-model:visible="showTxnDialog" header="Record Premium Transaction" :style="{ width: '520px' }" modal @hide="resetTxn">
    <div class="space-y-4 pt-1">
      <div class="flex gap-4">
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Effective Date *</label>
          <DatePicker v-model="txnDate" date-format="yy-mm-dd" placeholder="YYYY-MM-DD" class="w-full" />
        </div>
        <div class="flex flex-col gap-1 flex-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Type</label>
          <Select v-model="txnType" :options="[...PREMIUM_TYPES]" option-label="label" option-value="value" placeholder="Select type…" class="w-full" />
        </div>
      </div>
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Amount (+/-) *</label>
        <InputNumber v-model="txnAmount" mode="currency" currency="CAD" locale="en-CA" :min-fraction-digits="2" class="w-full" />
      </div>
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
        <InputText v-model="txnNotes" placeholder="e.g. multi-vehicle discount applied" class="w-full" />
      </div>
    </div>
    <template #footer>
      <Button label="Cancel" severity="secondary" outlined @click="showTxnDialog = false" />
      <Button label="Save" icon="pi pi-check" :loading="txnSaving" @click="saveTransaction" />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Card from "primevue/card";
import Tag from "primevue/tag";
import Dialog from "primevue/dialog";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import DatePicker from "primevue/datepicker";
import ProgressSpinner from "primevue/progressspinner";
import { autoApi, PREMIUM_TYPES, type AutoPolicy, type AutoChangeLog, type AutoVehicleCoverage } from "@/services/autoApi";

const route = useRoute();
const router = useRouter();
const toast = useToast();

const policyId = Number(route.params.id);

const policy = ref<AutoPolicy | null>(null);
const loading = ref(true);
const changes = ref<AutoChangeLog[]>([]);
const changesLoading = ref(false);

const showTxnDialog = ref(false);
const txnDate = ref<Date | null>(null);
const txnType = ref<string | null>(null);
const txnAmount = ref<number | null>(null);
const txnNotes = ref("");
const txnSaving = ref(false);

function resetTxn() {
  txnDate.value = null;
  txnType.value = null;
  txnAmount.value = null;
  txnNotes.value = "";
}

async function saveTransaction() {
  if (!txnDate.value || txnAmount.value == null) {
    toast.add({ severity: "warn", summary: "Date and amount are required", life: 3000 });
    return;
  }
  txnSaving.value = true;
  try {
    const entry = await autoApi.recordTransaction(policyId, {
      effective_date: txnDate.value.toISOString().slice(0, 10),
      premium_change: txnAmount.value,
      ...(txnType.value ? { premium_type: txnType.value } : {}),
      ...(txnNotes.value ? { notes: txnNotes.value } : {}),
    });
    changes.value.unshift(entry);
    showTxnDialog.value = false;
    toast.add({ severity: "success", summary: "Transaction recorded", life: 3000 });
  } catch {
    toast.add({ severity: "error", summary: "Failed to save transaction", life: 4000 });
  } finally {
    txnSaving.value = false;
  }
}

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

function fmtDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-CA");
}

onMounted(async () => {
  try {
    policy.value = await autoApi.getPolicy(policyId);
  } catch {
    toast.add({ severity: "error", summary: "Policy not found", life: 3000 });
  } finally {
    loading.value = false;
  }

  changesLoading.value = true;
  try {
    changes.value = await autoApi.listChanges(policyId);
  } catch {
    // non-fatal
  } finally {
    changesLoading.value = false;
  }
});
</script>
