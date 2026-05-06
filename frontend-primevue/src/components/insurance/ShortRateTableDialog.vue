<template>
  <Dialog
    v-model:visible="visible"
    :header="editId ? 'Edit Short Rate Table' : 'New Short Rate Table'"
    :style="{ width: '780px' }"
    modal
    @hide="onHide"
  >
    <div class="flex flex-col gap-4">
      <!-- Basic fields -->
      <div class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Table Name *</label>
          <InputText v-model="form.name" class="w-full" placeholder="e.g. Aviva Standard Short Rate" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Table Type *</label>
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
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Line of Business</label>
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
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
          <InputText v-model="form.notes" class="w-full" placeholder="Optional notes" />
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
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Paste text</label>
                <Textarea v-model="pasteText" :rows="10" class="w-full font-mono text-xs" placeholder="Days&#9;Retained%&#10;1-3&#9;8%&#10;4-7&#9;9%&#10;..." />
              </div>
              <div class="flex gap-2">
                <Button label="Parse" icon="pi pi-bolt" size="small" @click="parsePaste" />
                <Button v-if="parsedTiers.length" label="Use these tiers" icon="pi pi-check" severity="success" size="small" @click="applyParsed" />
              </div>

              <!-- Parse preview -->
              <div v-if="parsedTiers.length" class="border border-surface-200 rounded overflow-auto max-h-64">
                <DataTable :value="parsedTiers" size="small" class="text-xs">
                  <Column field="day_from" header="Day From" />
                  <Column field="day_to" header="Day To" />
                  <Column v-if="form.table_type === 'lookup'" field="retained_pct" header="Retained %" />
                  <Column v-if="form.table_type === 'formula'" field="formula" header="Formula" />
                  <Column v-if="form.table_type === 'formula'" field="penalty_pct" header="Penalty %" />
                </DataTable>
              </div>
              <p v-if="parseError" class="text-sm text-red-600 m-0">{{ parseError }}</p>
            </div>
          </TabPanel>

          <!-- ── Row Editor tab ── -->
          <TabPanel value="rows">
            <div class="flex flex-col gap-3 pt-3">
              <div class="flex justify-between items-center">
                <span class="text-sm text-surface-500">{{ form.tiers.length }} tier{{ form.tiers.length !== 1 ? 's' : '' }}</span>
                <Button label="Add Row" icon="pi pi-plus" size="small" text @click="addRow" />
              </div>

              <DataTable
                :value="form.tiers"
                editMode="cell"
                size="small"
                class="text-xs"
                @cell-edit-complete="onCellEditComplete"
              >
                <Column field="day_from" header="Day From" style="width:100px">
                  <template #editor="{ data, field }">
                    <InputNumber v-model="data[field]" :min="0" class="w-full" size="small" />
                  </template>
                </Column>
                <Column field="day_to" header="Day To" style="width:100px">
                  <template #editor="{ data, field }">
                    <InputNumber v-model="data[field]" :min="0" class="w-full" size="small" />
                  </template>
                </Column>

                <!-- Lookup columns -->
                <Column v-if="form.table_type === 'lookup'" field="retained_pct" header="Retained %">
                  <template #editor="{ data, field }">
                    <InputNumber v-model="data[field]" :min="0" :max="100" :maxFractionDigits="2" class="w-full" size="small" />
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
                    {{ data.formula === 'pro_rata' ? 'Pro Rata' : 'Pro Rata + Penalty' }}
                  </template>
                </Column>
                <Column v-if="form.table_type === 'formula'" field="penalty_pct" header="Penalty %">
                  <template #editor="{ data, field }">
                    <InputNumber v-model="data[field]" :min="0" :max="100" :maxFractionDigits="2" class="w-full" size="small" />
                  </template>
                </Column>

                <Column header="" style="width:40px">
                  <template #body="{ index }">
                    <Button icon="pi pi-trash" text severity="danger" size="small" @click="removeRow(index)" />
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
import { ref, computed, watch } from 'vue'
import { useToast } from 'primevue/usetoast'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import Button from 'primevue/button'
import Tabs from 'primevue/tabs'
import TabList from 'primevue/tablist'
import Tab from 'primevue/tab'
import TabPanels from 'primevue/tabpanels'
import TabPanel from 'primevue/tabpanel'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import InputNumber from 'primevue/inputnumber'
import {
  createShortRateTable,
  updateShortRateTable,
  type ShortRateTable,
  type ShortRateTablePayload,
  type ShortRateTier,
} from '@/services/shortRateApi'

// ── Props / emits ──────────────────────────────────────────────────────────
interface Props {
  insuranceCompanyId: number
  lobOptions?: { label: string; value: number }[]
  editTable?: ShortRateTable | null
}

const props = withDefaults(defineProps<Props>(), { lobOptions: () => [], editTable: null })
const emit = defineEmits<{ saved: [table: ShortRateTable]; cancel: [] }>()

// ── State ──────────────────────────────────────────────────────────────────
const toast = useToast()
const visible = defineModel<boolean>({ default: false })
const saving = ref(false)
const activeTab = ref<'paste' | 'rows'>('paste')
const pasteText = ref('')
const parsedTiers = ref<ShortRateTier[]>([])
const parseError = ref('')

const editId = computed(() => props.editTable?.id ?? null)

const tableTypeOptions = [
  { label: 'Lookup (day range → retained %)', value: 'lookup' },
  { label: 'Formula (pro-rata / pro-rata + penalty)', value: 'formula' },
]

const formulaOptions = [
  { label: 'Pro Rata', value: 'pro_rata' },
  { label: 'Pro Rata + Penalty', value: 'pro_rata_plus_penalty' },
]

const blankForm = (): ShortRateTablePayload => ({
  insurance_company_id: props.insuranceCompanyId,
  line_of_business_id: null,
  name: '',
  table_type: 'lookup',
  tiers: [],
  is_active: true,
  notes: '',
})

const form = ref<ShortRateTablePayload>(blankForm())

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
        notes: props.editTable.notes ?? '',
      }
    } else {
      form.value = blankForm()
    }
    pasteText.value = ''
    parsedTiers.value = []
    parseError.value = ''
    activeTab.value = 'paste'
  }
})

function onHide() {
  emit('cancel')
}

function onTypeChange() {
  form.value.tiers = []
  parsedTiers.value = []
}

// ── Row editor ─────────────────────────────────────────────────────────────
function addRow() {
  if (form.value.table_type === 'lookup') {
    form.value.tiers.push({ day_from: 0, day_to: 0, retained_pct: 0 } as any)
  } else {
    form.value.tiers.push({ day_from: 0, day_to: 0, formula: 'pro_rata' } as any)
  }
  activeTab.value = 'rows'
}

function removeRow(index: number) {
  form.value.tiers.splice(index, 1)
}

function onCellEditComplete(event: any) {
  const { data, newValue, field } = event
  data[field] = newValue
}

// ── Paste parser ───────────────────────────────────────────────────────────
/**
 * Smart multi-format parser. Handles three layouts:
 *
 * 1. Column-split (PDF copy-paste) — each line is a single token; ranges and
 *    percentages appear in separate vertical blocks in document order:
 *      1-3          ← range block
 *      4-7
 *      ...
 *      8            ← percentage block
 *      9
 *    Ranges and numbers are collected independently then zipped together.
 *
 * 2. Simple two-column: "1-3\t8%" or "1-3  8%"
 *
 * 3. Aviva 6-column interleaved: "1-3\t8%\t4-7\t9%\t8-14\t10%"
 *    (each row has 3 pairs of day_range / retained_pct across 6 cols)
 *
 * Also handles formula tables: "1-180\tpro_rata" or "181-270\tpro_rata+penalty\t7"
 */
function parsePaste() {
  parseError.value = ''
  parsedTiers.value = []

  const lines = pasteText.value
    .split('\n')
    .map(l => l.trim())
    .filter(l => l.length > 0 && !/^(day|days|range|period|retained|terms|%)/i.test(l))

  if (!lines.length) {
    parseError.value = 'Nothing to parse. Paste some table text first.'
    return
  }

  const isRangeLike = (s: string) => /^\d+\s*[-–]\s*\d+$/.test(s)
  const isNumberLike = (s: string) => /^\d+(\.\d+)?%?$/.test(s)

  const parseRange = (s: string): [number, number] | null => {
    const m = s.replace(/–/g, '-').match(/(\d+)\s*-\s*(\d+)/)
    return m ? [parseInt(m[1]), parseInt(m[2])] : null
  }

  const result: ShortRateTier[] = []

  // ── Strategy 1: detect column-split (single-token lines only) ────────────
  // PDFs often paste as separate range-column and percentage-column blocks.
  // Collect all range tokens and all number tokens in document order, then zip.
  const rangeTokens: string[] = []
  const numberTokens: string[] = []
  let hasPairedLines = false

  for (const line of lines) {
    const cols = line.split(/\t|  +/).map(c => c.trim()).filter(Boolean)
    if (cols.length > 1) { hasPairedLines = true; break }
    if (cols.length === 1) {
      if (isRangeLike(cols[0])) rangeTokens.push(cols[0])
      else if (isNumberLike(cols[0])) numberTokens.push(cols[0])
    }
  }

  if (!hasPairedLines && rangeTokens.length > 0 && rangeTokens.length === numberTokens.length) {
    for (let i = 0; i < rangeTokens.length; i++) {
      const parsed = parseRange(rangeTokens[i])
      if (!parsed) continue
      const [dayFrom, dayTo] = parsed

      if (form.value.table_type === 'lookup') {
        const pct = parseFloat(numberTokens[i].replace('%', ''))
        if (!isNaN(pct)) result.push({ day_from: dayFrom, day_to: dayTo, retained_pct: pct } as any)
      } else {
        result.push({ day_from: dayFrom, day_to: dayTo, formula: 'pro_rata' } as any)
      }
    }

    if (result.length) {
      parsedTiers.value = result
      return
    }
    parseError.value = 'Detected column-split format but could not pair ranges with values. Check the pasted text.'
    return
  }

  // ── Strategy 2: paired rows (tab / multi-space delimited) ────────────────
  for (const line of lines) {
    const cols = line.split(/\t|  +/).map(c => c.trim()).filter(Boolean)
    if (!cols.length) continue

    // Process columns in pairs (supports multi-column interleaved layout)
    const pairs: [string, string][] = []
    if (cols.length >= 4 && cols.length % 2 === 0) {
      for (let i = 0; i + 1 < cols.length; i += 2) pairs.push([cols[i], cols[i + 1]])
    } else {
      pairs.push([cols[0], cols[1] ?? ''])
    }

    for (const [rangePart, valuePart] of pairs) {
      if (!rangePart || !valuePart) continue

      const parsed = parseRange(rangePart)
      if (!parsed) continue
      const [dayFrom, dayTo] = parsed

      if (form.value.table_type === 'lookup') {
        const pct = parseFloat(valuePart.replace('%', ''))
        if (isNaN(pct)) continue
        result.push({ day_from: dayFrom, day_to: dayTo, retained_pct: pct } as any)
      } else {
        const val = valuePart.toLowerCase().replace(/\s/g, '')
        let formula: 'pro_rata' | 'pro_rata_plus_penalty' = 'pro_rata'
        let penaltyPct: number | undefined
        if (val.includes('penalty') || val.includes('+')) {
          formula = 'pro_rata_plus_penalty'
          const pctPart = cols[2] ?? ''
          penaltyPct = parseFloat(pctPart.replace('%', ''))
        }
        const tier: any = { day_from: dayFrom, day_to: dayTo, formula }
        if (formula === 'pro_rata_plus_penalty' && !isNaN(penaltyPct!)) tier.penalty_pct = penaltyPct
        result.push(tier)
      }
    }
  }

  if (!result.length) {
    parseError.value = 'Could not parse any tiers. Check the format matches the table type selected.'
    return
  }

  parsedTiers.value = result
}

function applyParsed() {
  form.value.tiers = [...parsedTiers.value]
  parsedTiers.value = []
  pasteText.value = ''
  activeTab.value = 'rows'
}

// ── Save ───────────────────────────────────────────────────────────────────
async function save() {
  if (!form.value.name.trim()) {
    toast.add({ severity: 'warn', summary: 'Table name is required', life: 3000 })
    return
  }
  if (!form.value.tiers.length) {
    toast.add({ severity: 'warn', summary: 'Add at least one tier', life: 3000 })
    return
  }

  saving.value = true
  try {
    const payload = {
      ...form.value,
      line_of_business_id: form.value.line_of_business_id ?? null,
    }
    const saved = editId.value
      ? await updateShortRateTable(editId.value, payload)
      : await createShortRateTable(payload)

    toast.add({ severity: 'success', summary: `Table ${editId.value ? 'updated' : 'created'}`, life: 3000 })
    visible.value = false
    emit('saved', saved)
  } catch (err: any) {
    const msg = err?.response?.data?.error ?? err?.response?.data?.details ?? 'Save failed'
    toast.add({ severity: 'error', summary: String(msg), life: 5000 })
  } finally {
    saving.value = false
  }
}
</script>
