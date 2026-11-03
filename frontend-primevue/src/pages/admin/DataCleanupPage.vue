<template>
  <div class="space-y-6">
    <!-- Page header -->
    <div class="flex items-start justify-between">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Data Cleanup</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Delete individual transactions or entire policies — irreversible
        </p>
      </div>
      <div class="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-red-50 border border-red-200">
        <i class="pi pi-exclamation-triangle text-red-600 text-xs" />
        <span class="text-xs font-semibold text-red-700 uppercase tracking-wider">Destructive</span>
      </div>
    </div>

    <!-- Search -->
    <Card class="!shadow-sm">
      <template #title>
        <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
          >Find Policy</span
        >
      </template>
      <template #content>
        <div class="flex gap-3">
          <InputText
            v-model="searchQuery"
            placeholder="Policy number (partial match)"
            class="w-full"
            @keyup.enter="search"
          />
          <Button label="Search" icon="pi pi-search" :loading="searching" @click="search" />
        </div>
        <p v-if="searched && results.length === 0" class="text-sm text-surface-500 mt-3">
          No policies found.
        </p>
      </template>
    </Card>

    <!-- Results -->
    <div v-for="policy in results" :key="policy.id" class="space-y-0">
      <Card class="!shadow-sm" :class="expandedId === policy.id ? 'border border-surface-300' : ''">
        <template #content>
          <!-- Policy row -->
          <div class="flex items-center gap-4">
            <button
              class="flex items-center gap-1.5 shrink-0 text-surface-400 hover:text-surface-700 border-none bg-transparent cursor-pointer p-0"
              @click="toggleExpand(policy)"
            >
              <i
                :class="[
                  'pi text-xs',
                  expandedId === policy.id ? 'pi-chevron-down' : 'pi-chevron-right',
                ]"
              />
            </button>
            <div class="flex-1 grid grid-cols-2 md:grid-cols-6 gap-3 min-w-0">
              <div>
                <p class="text-xs text-surface-400 m-0">Policy #</p>
                <p class="text-sm font-semibold text-surface-900 m-0">{{ policy.policy_number }}</p>
              </div>
              <div>
                <p class="text-xs text-surface-400 m-0">Term</p>
                <Tag
                  :severity="policy.term_type === 'RWL' ? 'info' : 'secondary'"
                  :value="policy.term_type ?? '—'"
                  class="mt-0.5"
                />
              </div>
              <div>
                <p class="text-xs text-surface-400 m-0">Client</p>
                <p class="text-sm text-surface-700 m-0">
                  {{ policy.client_name ?? policy.client_customer_code }}
                </p>
              </div>
              <div>
                <p class="text-xs text-surface-400 m-0">Insurer</p>
                <p class="text-sm text-surface-500 m-0">
                  {{ policy.insurance_company_name ?? "—" }}
                </p>
              </div>
              <div>
                <p class="text-xs text-surface-400 m-0">Status</p>
                <Tag
                  :severity="statusSeverity(policy.policy_status)"
                  :value="policy.policy_status ?? '—'"
                  class="mt-0.5"
                />
              </div>
              <div>
                <p class="text-xs text-surface-400 m-0">Events</p>
                <p class="text-sm text-surface-700 m-0">
                  {{ eventsMap[policy.id]?.length ?? "…" }}
                </p>
              </div>
            </div>
            <!-- Delete whole policy -->
            <Button
              icon="pi pi-trash"
              label="Delete Policy"
              severity="danger"
              size="small"
              outlined
              @click="promptDeletePolicy(policy)"
            />
          </div>

          <!-- Expanded events sub-table -->
          <div v-if="expandedId === policy.id" class="mt-4 border-t pt-4">
            <p v-if="loadingEvents === policy.id" class="text-sm text-surface-500">
              Loading transactions…
            </p>
            <DataTable
              v-else-if="eventsMap[policy.id]?.length"
              :value="eventsMap[policy.id]"
              size="small"
              class="text-xs"
            >
              <Column field="transaction_type" header="Type" style="width: 80px">
                <template #body="{ data }">
                  <span class="font-semibold text-surface-900">{{ data.transaction_type }}</span>
                </template>
              </Column>
              <Column field="transaction_date" header="Date" style="width: 110px">
                <template #body="{ data }">
                  <span class="text-surface-700">{{
                    data.transaction_date ?? data.start_date ?? "—"
                  }}</span>
                </template>
              </Column>
              <Column field="premium" header="Premium" style="width: 120px">
                <template #body="{ data }">
                  <span class="font-semibold text-surface-900">{{
                    formatCurrency(data.premium)
                  }}</span>
                </template>
              </Column>
              <Column field="statement_month" header="Stmt Month" style="width: 110px">
                <template #body="{ data }">
                  <span class="text-surface-500">{{ data.statement_month ?? "—" }}</span>
                </template>
              </Column>
              <Column header="" style="width: 130px">
                <template #body="{ data }">
                  <Button
                    icon="pi pi-trash"
                    label="Delete"
                    severity="danger"
                    size="small"
                    text
                    @click="promptDeleteEvent(policy, data)"
                  />
                </template>
              </Column>
            </DataTable>
            <p v-else class="text-sm text-surface-500">No transactions found.</p>
          </div>
        </template>
      </Card>
    </div>

    <!-- Confirm dialog -->
    <Dialog
      v-model:visible="confirmVisible"
      :header="confirmTitle"
      :style="{ width: '480px' }"
      modal
    >
      <div class="space-y-4">
        <p class="text-sm text-surface-700 m-0">{{ confirmMessage }}</p>
        <div class="p-3 bg-red-50 border border-red-200 rounded-lg">
          <p class="text-xs font-semibold text-red-700 mb-1">
            Type <strong>{{ confirmKey }}</strong> to confirm:
          </p>
          <InputText v-model="confirmInput" class="w-full" :placeholder="confirmKey" />
          <p v-if="confirmInput && confirmInput !== confirmKey" class="text-xs text-red-600 mt-1">
            Does not match.
          </p>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" @click="confirmVisible = false" />
        <Button
          label="Permanently Delete"
          icon="pi pi-trash"
          severity="danger"
          :disabled="confirmInput !== confirmKey"
          :loading="deleting"
          @click="runDelete"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from "vue";
import Card from "primevue/card";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Tag from "primevue/tag";
import Dialog from "primevue/dialog";
import { useToast } from "primevue/usetoast";
import { api } from "@/services/api";

const toast = useToast();

// ── Search ────────────────────────────────────────────────────────────────────
const searchQuery = ref("");
const searching = ref(false);
const searched = ref(false);
const results = ref<any[]>([]);

// ── Expanded events ───────────────────────────────────────────────────────────
const expandedId = ref<number | null>(null);
const loadingEvents = ref<number | null>(null);
const eventsMap = reactive<Record<number, any[]>>({});

// ── Confirm dialog ────────────────────────────────────────────────────────────
const confirmVisible = ref(false);
const confirmTitle = ref("");
const confirmMessage = ref("");
const confirmKey = ref("");
const confirmInput = ref("");
const deleting = ref(false);
let pendingAction: (() => Promise<void>) | null = null;

// ─────────────────────────────────────────────────────────────────────────────

function statusSeverity(status: string | null): string {
  switch (status) {
    case "active":
      return "success";
    case "cancelled":
      return "danger";
    case "lapsed":
      return "warn";
    case "quoted":
      return "info";
    default:
      return "secondary";
  }
}

function formatCurrency(val: number | null | string): string {
  const n = Number(val);
  if (val == null || isNaN(n)) return "—";
  return new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD" }).format(n);
}

async function search() {
  if (!searchQuery.value.trim()) return;
  searching.value = true;
  searched.value = false;
  expandedId.value = null;
  try {
    const res = await api.get("/policies", {
      params: { "filter[policy_number_icontains]": searchQuery.value.trim(), per_page: 20 },
    });
    results.value = res.data.policies ?? res.data.data ?? res.data ?? [];
    searched.value = true;
    // Pre-load events for all returned policies
    results.value.forEach((p) => loadEventsFor(p.id));
  } catch (err: any) {
    toast.add({
      severity: "error",
      summary: "Search failed",
      detail: err?.response?.data?.message ?? String(err),
      life: 5000,
    });
  } finally {
    searching.value = false;
  }
}

async function loadEventsFor(policyId: number) {
  if (eventsMap[policyId]) return;
  loadingEvents.value = policyId;
  try {
    const res = await api.get("/policy-events", { params: { policy_id: policyId, per_page: 200 } });
    eventsMap[policyId] = res.data ?? [];
  } catch {
    eventsMap[policyId] = [];
  } finally {
    if (loadingEvents.value === policyId) loadingEvents.value = null;
  }
}

async function toggleExpand(policy: any) {
  if (expandedId.value === policy.id) {
    expandedId.value = null;
    return;
  }
  expandedId.value = policy.id;
  await loadEventsFor(policy.id);
}

// ── Delete single event ────────────────────────────────────────────────────────
function promptDeleteEvent(policy: any, event: any) {
  confirmTitle.value = "Delete Transaction";
  confirmMessage.value = `This will permanently delete the ${event.transaction_type} event for policy ${policy.policy_number}.`;
  confirmKey.value = event.transaction_type;
  confirmInput.value = "";
  pendingAction = async () => {
    if (event.policy_version == null) {
      throw new Error("Policy version unavailable; reload events before deleting.");
    }
    await api.delete(`/policy-events/${event.id}`, { data: { version: event.policy_version } });
    // Remove from local events list
    eventsMap[policy.id] = (eventsMap[policy.id] ?? []).filter((e: any) => e.id !== event.id);
    toast.add({
      severity: "success",
      summary: "Transaction deleted",
      detail: `${event.transaction_type} removed from ${policy.policy_number}.`,
      life: 5000,
    });
  };
  confirmVisible.value = true;
}

// ── Delete whole policy ────────────────────────────────────────────────────────
function promptDeletePolicy(policy: any) {
  const isRenewal = policy.term_type === "RWL" || policy.is_renewal;
  const renewalNote = isRenewal
    ? ' The prior term (same policy number, status "renewed") will be restored to active.'
    : "";
  confirmTitle.value = "Delete Entire Policy";
  confirmMessage.value = `This will permanently delete policy ${policy.policy_number} (${policy.term_type ?? "term"}) and ALL of its transactions, commission records, and ledger entries.${renewalNote}`;
  confirmKey.value = policy.policy_number;
  confirmInput.value = "";
  pendingAction = async () => {
    const res = await api.post(`/admin/policies/${policy.id}/hard-delete`);
    const d = res.data.deleted;
    const restored = res.data.prior_term_restored;

    results.value = results.value.filter((p) => p.id !== policy.id);
    delete eventsMap[policy.id];

    // If the prior term was restored, update it in the results list if present
    if (restored) {
      const priorInResults = results.value.find((p) => p.id === restored.id);
      if (priorInResults) {
        priorInResults.policy_status = "active";
        priorInResults.is_active = true;
      }
    }

    let detail = `${d.policy_number}: ${d.events} events, ${d.commission_calculations} calculations, ${d.ledger_entries} ledger entries removed.`;
    if (restored) {
      detail += ` Prior term (${restored.term_type ?? "NBS"}, started ${restored.start_date ?? "?"}) restored to active.`;
    }
    toast.add({ severity: "success", summary: "Policy deleted", detail, life: 8000 });
  };
  confirmVisible.value = true;
}

async function runDelete() {
  if (!pendingAction || confirmInput.value !== confirmKey.value) return;
  deleting.value = true;
  try {
    await pendingAction();
    confirmVisible.value = false;
  } catch (err: any) {
    toast.add({
      severity: "error",
      summary: "Delete failed",
      detail: err?.response?.data?.message ?? String(err),
      life: 8000,
    });
  } finally {
    deleting.value = false;
  }
}
</script>
