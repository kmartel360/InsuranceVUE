<template>
  <Dialog
    v-model:visible="visible"
    :header="editId ? 'Edit Short Rate Table' : 'New Short Rate Table'"
    :style="{ width: '780px', maxWidth: '95vw' }"
    modal
    @hide="onHide"
  >
    <div class="flex flex-col gap-4">
      <!-- Basic fields -->
      <div class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Table Name *</label
          >
          <InputText
            v-model="form.name"
            class="w-full"
            placeholder="e.g. Aviva Standard Short Rate"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Table Type *</label
          >
          <Select
            v-model="form.table_type"
            :options="tableTypeOptions"
            optionLabel="label"
            optionValue="value"
            class="w-full"
            @change="onTypeChange"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Line of Business</label
          >
          <Select
            v-model="form.line_of_business_id"
            :options="lobOptions"
            optionLabel="label"
            optionValue="value"
            placeholder="All LOBs"
            :showClear="true"
            class="w-full"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Notes</label
          >
          <InputText v-model="form.notes" class="w-full" placeholder="Optional notes" />
        </div>
        <div v-if="editId" class="col-span-2 flex items-center gap-2 pt-1">
          <ToggleSwitch v-model="form.is_active" input-id="sr_table_active" />
          <label for="sr_table_active" class="text-sm text-surface-700 cursor-pointer">
            Active (available in short-rate calculator)
          </label>
        </div>
      </div>

      <!-- Tier editor tabs -->
      <Tabs v-model:value="activeTab">
        <TabList>
          <Tab value="paste">Paste Import</Tab>
          <Tab value="rows">Row Editor</Tab>
        </TabList>

        <TabPanels>
          <!-- ── Paste Import tab ── -->
          <TabPanel value="paste">
            <div class="flex flex-col gap-3 pt-3">
              <p class="text-sm text-surface-500 m-0">
                Paste the short rate table from a PDF or spreadsheet. Supports multiple columns
                (e.g. Aviva 6-column format) or a simple 2-column format.
              </p>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Paste text</label
                >
                <Textarea
                  v-model="pasteText"
                  :rows="10"
                  class="w-full tabular-nums text-xs"
                  placeholder="Days&#9;Retained%&#10;1-3&#9;8%&#10;4-7&#9;9%&#10;..."
                />
              </div>
              <div class="flex gap-2">
                <Button label="Parse" icon="pi pi-bolt" size="small" @click="parsePaste" />
                <Button
                  v-if="parsedTiers.length"
                  label="Use these tiers"
                  icon="pi pi-check"
                  severity="success"
                  size="small"
                  @click="applyParsed"
                />
              </div>

              <!-- Parse preview -->
              <div
                v-if="parsedTiers.length"
                class="border border-surface-200 rounded overflow-auto max-h-64"
              >
                <DataTable :value="parsedTiers" size="small" class="text-xs">
                  <Column field="day_from" header="Day From" />
                  <Column field="day_to" header="Day To" />
                  <Column
                    v-if="form.table_type === 'lookup'"
                    field="retained_pct"
                    header="Retained %"
                  />
                  <Column v-if="form.table_type === 'formula'" field="formula" header="Formula" />
                  <Column
                    v-if="form.table_type === 'formula'"
                    field="penalty_pct"
                    header="Penalty %"
                  />
                </DataTable>
              </div>
              <p v-if="parseError" class="text-sm text-red-600 m-0">{{ parseError }}</p>
            </div>
          </TabPanel>

          <!-- ── Row Editor tab ── -->
          <TabPanel value="rows">
            <div class="flex flex-col gap-3 pt-3">
              <div class="flex justify-between items-center">
                <span class="text-sm text-surface-500"
                  >{{ form.tiers.length }} tier{{ form.tiers.length !== 1 ? "s" : "" }}</span
                >
                <Button label="Add Row" icon="pi pi-plus" size="small" text @click="addRow" />
              </div>

              <DataTable
                :value="form.tiers"
                editMode="cell"
                size="small"
                class="text-xs"
                @cell-edit-complete="onCellEditComplete"
              >
                <Column field="day_from" header="Day From" style="width: 100px">
                  <template #editor="{ data, field }">
                    <InputNumber v-model="data[field]" :min="1" :max="3660" class="w-full" size="small" />
                  </template>
                </Column>
                <Column field="day_to" header="Day To" style="width: 100px">
                  <template #editor="{ data, field }">
                    <InputNumber v-model="data[field]" :min="1" :max="3660" class="w-full" size="small" />
                  </template>
                </Column>

                <!-- Lookup columns -->
                <Column
                  v-if="form.table_type === 'lookup'"
                  field="retained_pct"
                  header="Retained %"
                >
                  <template #editor="{ data, field }">
                    <InputNumber
                      v-model="data[field]"
                      :min="0"
                      :max="100"
                      :maxFractionDigits="2"
                      class="w-full"
                      size="small"
                    />
                  </template>
                </Column>

                <!-- Formula columns -->
                <Column v-if="form.table_type === 'formula'" field="formula" header="Formula">
                  <template #editor="{ data, field }">
                    <Select
                      v-model="data[field]"
                      :options="formulaOptions"
                      optionLabel="label"
                      optionValue="value"
                      class="w-full"
                      size="small"
                    />
                  </template>
                  <template #body="{ data }">
                    {{ data.formula === "pro_rata" ? "Pro Rata" : "Pro Rata + Penalty" }}
                  </template>
                </Column>
                <Column v-if="form.table_type === 'formula'" field="penalty_pct" header="Penalty %">
                  <template #editor="{ data, field }">
                    <InputNumber
                      v-model="data[field]"
                      :min="0"
                      :max="100"
                      :maxFractionDigits="2"
                      class="w-full"
                      size="small"
                    />
                  </template>
                </Column>

                <Column header="" style="width: 40px">
                  <template #body="{ index }">
                    <Button
                      icon="pi pi-trash"
                      text
                      severity="danger"
                      size="small"
                      @click="removeRow(index)"
                    />
                  </template>
                </Column>
              </DataTable>
            </div>
          </TabPanel>
        </TabPanels>
      </Tabs>
    </div>

    <template #footer>
      <div class="flex justify-end gap-2">
        <Button label="Cancel" severity="secondary" @click="visible = false" />
        <Button label="Save" icon="pi pi-check" :loading="saving" @click="save" />
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { useToast } from "primevue/usetoast";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import Textarea from "primevue/textarea";
import Button from "primevue/button";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import InputNumber from "primevue/inputnumber";
import ToggleSwitch from "primevue/toggleswitch";
import {
  createShortRateTable,
  updateShortRateTable,
  type ShortRateTable,
  type ShortRateTablePayload,
  type ShortRateTier,
} from "@/services/shortRateApi";

// ── Props / emits ──────────────────────────────────────────────────────────
interface Props {
  insuranceCompanyId: number;
  lobOptions?: { label: string; value: number }[];
  editTable?: ShortRateTable | null;
}

const props = withDefaults(defineProps<Props>(), { lobOptions: () => [], editTable: null });
const emit = defineEmits<{ saved: [table: ShortRateTable]; cancel: [] }>();

// ── State ──────────────────────────────────────────────────────────────────
const toast = useToast();
const visible = defineModel<boolean>({ default: false });
const saving = ref(false);
const activeTab = ref<"paste" | "rows">("paste");
const pasteText = ref("");
const parsedTiers = ref<ShortRateTier[]>([]);
const parseError = ref("");

const editId = computed(() => props.editTable?.id ?? null);

const tableTypeOptions = [
  { label: "Lookup (day range → retained %)", value: "lookup" },
  { label: "Formula (pro-rata / pro-rata + penalty)", value: "formula" },
];

const formulaOptions = [
  { label: "Pro Rata", value: "pro_rata" },
  { label: "Pro Rata + Penalty", value: "pro_rata_plus_penalty" },
];

const blankForm = (): ShortRateTablePayload => ({
  insurance_company_id: props.insuranceCompanyId,
  line_of_business_id: null,
  name: "",
  table_type: "lookup",
  tiers: [],
  is_active: true,
  notes: "",
});

const form = ref<ShortRateTablePayload>(blankForm());

// Populate form when editing
watch(visible, (v) => {
  if (v) {
    if (props.editTable) {
      form.value = {
        insurance_company_id: props.editTable.insurance_company_id,
        line_of_business_id: props.editTable.line_of_business_id ?? null,
        name: props.editTable.name,
        table_type: props.editTable.table_type,
        tiers: JSON.parse(JSON.stringify(props.editTable.tiers)),
        is_active: props.editTable.is_active,
        notes: props.editTable.notes ?? "",
      };
    } else {
      form.value = blankForm();
    }
    pasteText.value = "";
    parsedTiers.value = [];
    parseError.value = "";
    activeTab.value = props.editTable ? "rows" : "paste";
  }
});

function onHide() {
  emit("cancel");
}

function onTypeChange() {
  form.value.tiers = [];
  parsedTiers.value = [];
}

// ── Row editor ─────────────────────────────────────────────────────────────
function addRow() {
  const maxDayTo = form.value.tiers.reduce((max, t) => Math.max(max, Number(t.day_to) || 0), 0);
  const nextStart = maxDayTo > 0 ? maxDayTo + 1 : 1;
  if (form.value.table_type === "lookup") {
    form.value.tiers.push({ day_from: nextStart, day_to: nextStart, retained_pct: 0 } as any);
  } else {
    form.value.tiers.push({ day_from: nextStart, day_to: nextStart, formula: "pro_rata" } as any);
  }
  activeTab.value = "rows";
}

function removeRow(index: number) {
  form.value.tiers.splice(index, 1);
}

function onCellEditComplete(event: any) {
  const { data, newValue, field } = event;
  data[field] = newValue;
  if (field === "formula") {
    if (newValue === "pro_rata_plus_penalty" && (data.penalty_pct == null || Number.isNaN(data.penalty_pct))) {
      data.penalty_pct = 0;
    } else if (newValue === "pro_rata") {
      delete data.penalty_pct;
    }
  }
}

// ── Paste parser ───────────────────────────────────────────────────────────
/**
 * Smart multi-format parser. Two strategies tried in order:
 *
 * Strategy 1 — Regex pair scan:
 *   Finds all (range or single-day, pct/formula) pairs in each line via regex.
 *   Handles Pembridge-style ("1 – 3 8% 93 – 96 32% ...") and single-day rows ("1 5%", "365 100%").
 *
 * Strategy 2 — Column-zip fallback (Aviva-style PDF column-split):
 *   When Strategy 1 finds nothing, treats each line as a single token.
 *   PDF column blocks arrive as: [ranges_col1][pcts_col1][ranges_col2][pcts_col2]...
 *   Processes alternating equal-length range/number blocks and zips them.
 */
function parsePaste() {
  parseError.value = "";
  parsedTiers.value = [];

  const lines = pasteText.value
    .split("\n")
    .map((l) => l.trim())
    .filter(
      (l) => l.length > 0 && !/^(day|days|range|period|retained|terms|force|premium|%)/i.test(l),
    );

  if (!lines.length) {
    parseError.value = "Nothing to parse. Paste some table text first.";
    return;
  }

  const parseRange = (s: string): [number, number] | null => {
    const cleaned = s.replace(/[–—]/g, "-").trim();
    const m = cleaned.match(/^(\d+)\s*-\s*(\d+)$/);
    if (m) return [parseInt(m[1], 10), parseInt(m[2], 10)];
    const single = cleaned.match(/^(\d+)$/);
    if (single) {
      const d = parseInt(single[1], 10);
      return [d, d];
    }
    return null;
  };

  const isRangeLike = (s: string) => /^\d+\s*[-–—]\s*\d+$/.test(s);
  const isNumberLike = (s: string) => /^\d+(\.\d+)?%?$/.test(s);

  const result: ShortRateTier[] = [];
  let skippedBlocks = 0;

  // ── Strategy 1: regex pair scan ──────────────────────────────────────────
  if (form.value.table_type === "lookup") {
    const pairRe = /(\d+\s*[-–—]\s*\d+|\b\d+\b)\s+(\d+(?:\.\d+)?)\s*%?/g;
    for (const line of lines) {
      pairRe.lastIndex = 0;
      let m: RegExpExecArray | null;
      while ((m = pairRe.exec(line)) !== null) {
        const parsed = parseRange(m[1]);
        if (!parsed) continue;
        const pct = parseFloat(m[2]);
        if (!Number.isNaN(pct))
          result.push({ day_from: parsed[0], day_to: parsed[1], retained_pct: pct } as any);
      }
    }
  } else {
    // Formula: look for range or single day followed by formula keyword
    const formulaRe = /(\d+\s*[-–—]\s*\d+|\b\d+\b)\s+(pro[_ ]?rata(?:[_ ]plus[_ ]penalty)?)/gi;
    for (const line of lines) {
      formulaRe.lastIndex = 0;
      let m: RegExpExecArray | null;
      while ((m = formulaRe.exec(line)) !== null) {
        const parsed = parseRange(m[1]);
        if (!parsed) continue;
        const formulaStr = m[2].toLowerCase().replace(/[\s_]+/g, "_");
        const formula: "pro_rata" | "pro_rata_plus_penalty" = formulaStr.includes("penalty")
          ? "pro_rata_plus_penalty"
          : "pro_rata";
        const tier: any = { day_from: parsed[0], day_to: parsed[1], formula };
        if (formula === "pro_rata_plus_penalty") {
          const rest = line.slice((m.index ?? 0) + m[0].length);
          const penM = rest.match(/^\s*(\d+(?:\.\d+)?)\s*%?/);
          tier.penalty_pct = penM ? parseFloat(penM[1]) : 0;
        }
        result.push(tier);
      }
    }
  }

  // ── Strategy 2: column-zip fallback ─────────────────────────────────────
  if (!result.length) {
    const tokens: Array<{ type: "range" | "number"; value: string }> = [];
    for (const line of lines) {
      if (isRangeLike(line)) tokens.push({ type: "range", value: line });
      else if (isNumberLike(line)) tokens.push({ type: "number", value: line });
    }

    let i = 0;
    while (i < tokens.length) {
      if (tokens[i].type !== "range") {
        i++;
        continue;
      }
      const rangeBlock: string[] = [];
      while (i < tokens.length && tokens[i].type === "range") rangeBlock.push(tokens[i++].value);
      const numBlock: string[] = [];
      while (
        i < tokens.length &&
        tokens[i].type === "number" &&
        numBlock.length < rangeBlock.length
      ) {
        numBlock.push(tokens[i++].value);
      }
      if (numBlock.length !== rangeBlock.length) {
        skippedBlocks += 1;
        continue;
      }
      for (let j = 0; j < rangeBlock.length; j++) {
        const parsed = parseRange(rangeBlock[j]);
        if (!parsed) continue;
        const val = parseFloat(numBlock[j].replace("%", ""));
        if (Number.isNaN(val)) continue;
        if (form.value.table_type === "lookup") {
          result.push({ day_from: parsed[0], day_to: parsed[1], retained_pct: val } as any);
        } else if (val > 0) {
          result.push({
            day_from: parsed[0],
            day_to: parsed[1],
            formula: "pro_rata_plus_penalty",
            penalty_pct: val,
          } as any);
        } else {
          result.push({ day_from: parsed[0], day_to: parsed[1], formula: "pro_rata" } as any);
        }
      }
    }
  }

  if (!result.length) {
    parseError.value =
      "Could not parse any tiers. Check the format matches the table type selected.";
    return;
  }
  if (skippedBlocks > 0) {
    parseError.value = `Warning: skipped ${skippedBlocks} misaligned column block(s). Review the parsed tiers before applying.`;
  }
  parsedTiers.value = result;
}

function applyParsed() {
  form.value.tiers = [...parsedTiers.value];
  parsedTiers.value = [];
  pasteText.value = "";
  activeTab.value = "rows";
}

function validateTiersClientSide(): string | null {
  const tiers = form.value.tiers;
  if (!tiers.length) return "Add at least one tier.";
  const normalized: Array<{ idx: number; from: number; to: number }> = [];
  for (let i = 0; i < tiers.length; i++) {
    const t = tiers[i] as any;
    const dayFrom = Number(t.day_from);
    const dayTo = Number(t.day_to);
    if (!Number.isInteger(dayFrom) || !Number.isInteger(dayTo)) {
      return `Row ${i + 1}: Day From and Day To must be whole numbers.`;
    }
    if (dayFrom < 1) {
      return `Row ${i + 1}: Day From must be at least 1.`;
    }
    if (dayFrom > dayTo) {
      return `Row ${i + 1}: Day From (${dayFrom}) cannot exceed Day To (${dayTo}).`;
    }
    if (dayTo > 3660) {
      return `Row ${i + 1}: Day To cannot exceed 3660.`;
    }
    if (form.value.table_type === "lookup") {
      const pct = Number(t.retained_pct);
      if (!Number.isFinite(pct) || pct < 0 || pct > 100) {
        return `Row ${i + 1}: Retained % must be between 0 and 100.`;
      }
    } else if (t.formula === "pro_rata_plus_penalty") {
      const pen = Number(t.penalty_pct);
      if (t.penalty_pct == null || !Number.isFinite(pen) || pen < 0 || pen > 100) {
        return `Row ${i + 1}: Penalty % must be between 0 and 100 for Pro-Rata + Penalty.`;
      }
    }
    normalized.push({ idx: i + 1, from: dayFrom, to: dayTo });
  }
  normalized.sort((a, b) => a.from - b.from || a.to - b.to);
  for (let i = 1; i < normalized.length; i++) {
    if (normalized[i].from <= normalized[i - 1].to) {
      return `Overlapping tiers: days ${normalized[i - 1].from}–${normalized[i - 1].to} overlaps with ${normalized[i].from}–${normalized[i].to}.`;
    }
  }
  return null;
}

// ── Save ───────────────────────────────────────────────────────────────────
async function save() {
  if (!form.value.name.trim()) {
    toast.add({ severity: "warn", summary: "Table name is required", life: 3000 });
    return;
  }
  const tierErr = validateTiersClientSide();
  if (tierErr) {
    activeTab.value = "rows";
    toast.add({ severity: "warn", summary: "Invalid tiers", detail: tierErr, life: 5000 });
    return;
  }

  saving.value = true;
  try {
    const payload = {
      ...form.value,
      line_of_business_id: form.value.line_of_business_id ?? null,
    };
    const saved = editId.value
      ? await updateShortRateTable(editId.value, payload)
      : await createShortRateTable(payload);

    toast.add({
      severity: "success",
      summary: `Table ${editId.value ? "updated" : "created"}`,
      life: 3000,
    });
    visible.value = false;
    emit("saved", saved);
  } catch (err: any) {
    const msg =
      err?.response?.data?.message ??
      err?.response?.data?.error ??
      err?.response?.data?.details ??
      "Save failed";
    toast.add({ severity: "error", summary: String(msg), life: 5000 });
  } finally {
    saving.value = false;
  }
}
</script>
