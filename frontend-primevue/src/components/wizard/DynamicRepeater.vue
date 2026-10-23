<template>
  <div class="flex flex-col gap-3">
    <DataTable :value="rows" size="small" class="text-sm" :showGridlines="true">
      <Column
        v-for="col in columns"
        :key="colKey(col)"
        :header="col.label"
        :field="colKey(col)"
        :style="{ minWidth: colMinWidth(col) }"
      >
        <template #body="{ data, index }">
          <!-- Checkbox column -->
          <template v-if="col.type === 'checkbox'">
            <Checkbox
              :modelValue="data[colKey(col)]"
              binary
              @update:modelValue="updateCell(index, colKey(col), $event)"
            />
          </template>
          <!-- Select column -->
          <template v-else-if="col.type === 'select'">
            <Select
              :modelValue="data[colKey(col)]"
              :options="normalizeOptions(col.options ?? [])"
              optionLabel="label"
              optionValue="value"
              :placeholder="col.placeholder ?? 'Select…'"
              class="w-full"
              size="small"
              @update:modelValue="updateCell(index, colKey(col), $event)"
            />
          </template>
          <!-- Number / Currency column -->
          <template v-else-if="col.type === 'number' || col.type === 'currency'">
            <InputNumber
              :modelValue="data[colKey(col)]"
              :prefix="col.type === 'currency' ? (col.prefix ?? '$') : col.prefix"
              :suffix="col.suffix"
              :useGrouping="col.type === 'currency'"
              :minFractionDigits="col.type === 'currency' ? 2 : 0"
              :maxFractionDigits="col.type === 'currency' ? 2 : 0"
              class="w-full"
              inputClass="w-full"
              size="small"
              @update:modelValue="updateCell(index, colKey(col), $event)"
            />
          </template>
          <!-- Default: text input -->
          <template v-else>
            <InputText
              :modelValue="data[colKey(col)]"
              :type="col.type === 'email' ? 'email' : col.type === 'tel' ? 'tel' : 'text'"
              :placeholder="col.placeholder ?? ''"
              class="w-full"
              size="small"
              @update:modelValue="updateCell(index, colKey(col), $event)"
            />
          </template>
        </template>
      </Column>

      <!-- Remove row column -->
      <Column header="" style="width: 3rem">
        <template #body="{ index }">
          <Button
            icon="pi pi-times"
            severity="danger"
            text
            rounded
            size="small"
            :disabled="rows.length <= minRows"
            @click="removeRow(index)"
          />
        </template>
      </Column>

      <template #empty>
        <div class="text-center text-sm text-surface-400 py-4">No rows yet.</div>
      </template>
    </DataTable>

    <div class="flex justify-start">
      <Button
        :label="addButtonText"
        icon="pi pi-plus"
        severity="secondary"
        outlined
        size="small"
        :disabled="rows.length >= maxRows"
        @click="addRow"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Checkbox from "primevue/checkbox";
import Select from "primevue/select";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Button from "primevue/button";
import type { FormField, FormComponent } from "@/services/commercialWizardApi";

// ─── Helpers ────────────────────────────────────────────────────────────────

/** Resolve the model key for a column — DB stores 'name', TypeScript type prefers 'key'. */
function colKey(col: FormField): string {
  return col.key || (col as any).name || "";
}

/** Keeps inputs usable once the table's default horizontal scroll kicks in on
 * narrow screens, instead of every column being crushed to fit the viewport. */
function colMinWidth(col: FormField): string {
  if (col.type === "checkbox") return "4.5rem";
  if (col.type === "number" || col.type === "currency") return "8rem";
  if (col.type === "select") return "10rem";
  return "9rem";
}

/** Normalize options to always be {label, value} objects. */
function normalizeOptions(opts: any[]): { label: string; value: string }[] {
  return opts.map((opt) => {
    if (typeof opt === "string") return { label: opt, value: opt };
    if (opt.label !== undefined) return opt;
    if (opt.title !== undefined) return { label: opt.title, value: opt.value ?? opt.title };
    return { label: String(opt), value: String(opt) };
  });
}

// ─── Props / emits ──────────────────────────────────────────────────────────

const props = defineProps<{
  schema: FormComponent["field_schema"];
  modelValue: Record<string, any>[];
}>();

const emit = defineEmits<{
  "update:modelValue": [value: Record<string, any>[]];
}>();

// ─── Derived config ─────────────────────────────────────────────────────────

const columns = computed<FormField[]>(() => props.schema.columns ?? props.schema.fields ?? []);
const minRows = computed(() => props.schema.min_rows ?? 0);
const maxRows = computed(() => props.schema.max_rows ?? 100);
const addButtonText = computed(() => props.schema.add_button_text ?? "Add Row");

// ─── Local reactive rows ────────────────────────────────────────────────────

function makeEmptyRow(): Record<string, any> {
  const row: Record<string, any> = {};
  for (const col of columns.value) {
    row[colKey(col)] = col.type === "checkbox" ? false : "";
  }
  return row;
}

function initRows(): Record<string, any>[] {
  if (props.modelValue?.length) {
    return props.modelValue.map((r) => ({ ...r }));
  }
  const defaultCount = Math.max(minRows.value, 1);
  return Array.from({ length: defaultCount }, makeEmptyRow);
}

const rows = ref<Record<string, any>[]>(initRows());

let syncing = false;

watch(
  () => props.modelValue,
  (newVal) => {
    if (syncing) return;
    rows.value = newVal?.length ? newVal.map((r) => ({ ...r })) : [makeEmptyRow()];
  },
  { deep: true },
);

watch(
  rows,
  (newVal) => {
    syncing = true;
    emit(
      "update:modelValue",
      newVal.map((r) => ({ ...r })),
    );
    setTimeout(() => {
      syncing = false;
    }, 0);
  },
  { deep: true },
);

// ─── Row operations ─────────────────────────────────────────────────────────

function addRow(): void {
  if (rows.value.length < maxRows.value) {
    rows.value = [...rows.value, makeEmptyRow()];
  }
}

function removeRow(index: number): void {
  if (rows.value.length > minRows.value) {
    const updated = [...rows.value];
    updated.splice(index, 1);
    rows.value = updated;
  }
}

function updateCell(rowIndex: number, key: string, value: any): void {
  const updated = rows.value.map((row, i) => (i === rowIndex ? { ...row, [key]: value } : row));
  rows.value = updated;
}
</script>
