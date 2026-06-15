<template>
  <div class="flex flex-col gap-4">
    <!-- Header row -->
    <div class="flex justify-between items-center">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Short Rate Tables</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Manage cancellation tables for this insurer
        </p>
      </div>
      <div class="flex items-center gap-2">
        <label class="flex items-center gap-2 text-sm text-surface-700 cursor-pointer">
          <ToggleSwitch v-model="showInactive" />
          Show inactive
        </label>
        <Button label="Add Table" icon="pi pi-plus" size="small" @click="openCreate" />
      </div>
    </div>

    <!-- Table list -->
    <DataTable
      :value="filteredTables"
      size="small"
      :loading="loading"
      dataKey="id"
      sortField="name"
      :sortOrder="1"
    >
      <template #empty>
        <div class="text-center text-surface-400 py-8">
          No short rate tables found. Add one to get started.
        </div>
      </template>

      <Column field="name" header="Name" sortable>
        <template #body="{ data }">
          <span class="text-sm font-semibold text-surface-900">{{ data.name }}</span>
        </template>
      </Column>

      <Column field="table_type" header="Type" style="width: 140px">
        <template #body="{ data }">
          <Tag
            :value="data.table_type === 'lookup' ? 'Lookup' : 'Formula'"
            :severity="data.table_type === 'lookup' ? 'info' : 'secondary'"
          />
        </template>
      </Column>

      <Column field="line_of_business_name" header="Line of Business" style="width: 180px">
        <template #body="{ data }">
          <span v-if="data.line_of_business_name" class="text-sm text-surface-700">{{
            data.line_of_business_name
          }}</span>
          <span v-else class="text-surface-300">All LOBs</span>
        </template>
      </Column>

      <Column header="Tiers" style="width: 80px">
        <template #body="{ data }">
          <span class="text-sm text-surface-700">{{ data.tiers?.length ?? 0 }}</span>
        </template>
      </Column>

      <Column field="notes" header="Notes">
        <template #body="{ data }">
          <span class="text-sm text-surface-500">{{ data.notes ?? "" }}</span>
        </template>
      </Column>

      <Column field="is_active" header="Status" style="width: 90px">
        <template #body="{ data }">
          <Tag
            :severity="data.is_active ? 'success' : 'secondary'"
            :value="data.is_active ? 'Active' : 'Inactive'"
          />
        </template>
      </Column>

      <Column header="" style="width: 100px">
        <template #body="{ data }">
          <div class="flex items-center gap-0.5">
            <Button
              icon="pi pi-pencil"
              text
              rounded
              size="small"
              v-tooltip.top="'Edit'"
              @click="openEdit(data)"
            />
            <Button
              v-if="data.is_active"
              icon="pi pi-ban"
              text
              rounded
              size="small"
              severity="danger"
              v-tooltip.top="'Deactivate'"
              @click="confirmDeactivate(data)"
            />
          </div>
        </template>
      </Column>
    </DataTable>

    <!-- Dialog -->
    <ShortRateTableDialog
      v-model="showDialog"
      :insuranceCompanyId="insuranceCompanyId"
      :lobOptions="lobOptions"
      :editTable="editingTable"
      @saved="onSaved"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useToast } from "primevue/usetoast";
import { useConfirm } from "primevue/useconfirm";
import Button from "primevue/button";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Tag from "primevue/tag";
import ToggleSwitch from "primevue/toggleswitch";
import {
  getShortRateTables,
  deactivateShortRateTable,
  type ShortRateTable,
} from "@/services/shortRateApi";
import ShortRateTableDialog from "./ShortRateTableDialog.vue";

// ── Props ──────────────────────────────────────────────────────────────────
interface Props {
  insuranceCompanyId: number;
  lobOptions?: { label: string; value: number }[];
}
const props = withDefaults(defineProps<Props>(), { lobOptions: () => [] });

// ── State ──────────────────────────────────────────────────────────────────
const toast = useToast();
const confirm = useConfirm();
const loading = ref(false);
const tables = ref<ShortRateTable[]>([]);
const showInactive = ref(false);
const showDialog = ref(false);
const editingTable = ref<ShortRateTable | null>(null);

const filteredTables = computed(() =>
  showInactive.value ? tables.value : tables.value.filter((t) => t.is_active),
);

// ── Load ───────────────────────────────────────────────────────────────────
async function load() {
  loading.value = true;
  try {
    tables.value = await getShortRateTables({
      insurance_company_id: props.insuranceCompanyId,
      include_inactive: true,
    });
  } catch {
    toast.add({ severity: "error", summary: "Failed to load short rate tables", life: 3000 });
  } finally {
    loading.value = false;
  }
}

onMounted(load);

// ── Actions ────────────────────────────────────────────────────────────────
function openCreate() {
  editingTable.value = null;
  showDialog.value = true;
}

function openEdit(table: ShortRateTable) {
  editingTable.value = table;
  showDialog.value = true;
}

function onSaved(saved: ShortRateTable) {
  const idx = tables.value.findIndex((t) => t.id === saved.id);
  if (idx >= 0) {
    tables.value[idx] = saved;
  } else {
    tables.value.push(saved);
  }
}

function confirmDeactivate(table: ShortRateTable) {
  confirm.require({
    message: `Deactivate "${table.name}"? It will no longer appear in the calculator.`,
    header: "Deactivate Table",
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Deactivate",
    rejectLabel: "Cancel",
    acceptClass: "p-button-danger",
    accept: async () => {
      try {
        await deactivateShortRateTable(table.id);
        const t = tables.value.find((x) => x.id === table.id);
        if (t) t.is_active = false;
        toast.add({ severity: "success", summary: "Table deactivated", life: 3000 });
      } catch {
        toast.add({ severity: "error", summary: "Failed to deactivate", life: 3000 });
      }
    },
  });
}
</script>
