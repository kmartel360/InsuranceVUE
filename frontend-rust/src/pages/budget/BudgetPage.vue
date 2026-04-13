<template>
  <div class="p-6 space-y-5">

    <!-- Header -->
    <div class="flex items-center justify-between flex-wrap gap-3">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Budget &amp; Tax</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Manage annual budget categories and tax documents</p>
      </div>
    </div>

    <!-- Tabs -->
    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab value="budget">Budget Planning</Tab>
        <Tab value="tax-docs">Tax Documents</Tab>
      </TabList>
      <TabPanels>
      <!-- ═══════════════════════ BUDGET PLANNING ═══════════════════════ -->
      <TabPanel value="budget">
        <div class="space-y-5 pt-2">

          <!-- KPI Cards + Year selector -->
          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card>
              <template #content>
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Total Annual Budget</p>
                <p class="text-2xl font-bold text-primary m-0">{{ fmt(totalBudget) }}</p>
                <p class="text-xs text-surface-400 m-0 mt-1">{{ selectedYear }}</p>
              </template>
            </Card>
            <Card>
              <template #content>
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">{{ currentMonthName }} Budget</p>
                <p class="text-2xl font-bold text-primary m-0">{{ fmt(currentMonthBudget) }}</p>
                <p class="text-xs text-surface-400 m-0 mt-1">Current month</p>
              </template>
            </Card>
            <Card>
              <template #content>
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Budget Categories</p>
                <p class="text-2xl font-bold text-surface-700 m-0">{{ filteredBudgets.length }}</p>
                <p class="text-xs text-surface-400 m-0 mt-1">Active items</p>
              </template>
            </Card>
            <!-- Year picker card -->
            <Card>
              <template #content>
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-2">Year</p>
                <Select
                  v-model="selectedYear"
                  :options="yearOptions"
                  style="width: 100%"
                />
              </template>
            </Card>
          </div>

          <!-- Toolbar -->
          <div class="flex items-center justify-between gap-3 flex-wrap">
            <span class="text-sm text-surface-500">
              Showing <span class="font-semibold text-surface-900">{{ filteredBudgets.length }}</span> categories
            </span>
            <div class="flex gap-2">
              <Button
                label="Copy Year"
                icon="pi pi-copy"
                severity="secondary"
                outlined
                @click="openCopyYearDialog"
              />
              <Button
                label="New Budget Item"
                icon="pi pi-plus"
                @click="openCreateDialog"
              />
            </div>
          </div>

          <!-- Budget DataTable -->
          <div v-if="loadingBudgets" class="flex items-center justify-center py-16">
            <i class="pi pi-spin pi-spinner text-3xl text-surface-400" />
          </div>

          <DataTable
            v-else
            :value="filteredBudgets"
            v-model:expandedRows="expandedRows"
            size="small"
            row-hover
            striped-rows
            data-key="id"
          >
            <Column expander style="width: 3rem" />

            <Column header="Category" sortable sort-field="category">
              <template #body="{ data }: { data: Budget }">
                <span class="text-sm font-semibold text-surface-900">{{ data.category }}</span>
              </template>
            </Column>

            <Column header="Description">
              <template #body="{ data }: { data: Budget }">
                <span class="text-sm text-surface-500">{{ data.description || '—' }}</span>
              </template>
            </Column>

            <Column header="Annual Total" sortable sort-field="annual_total">
              <template #body="{ data }: { data: Budget }">
                <span class="text-sm font-semibold text-primary">{{ fmt(annualTotal(data)) }}</span>
              </template>
            </Column>

            <Column header="Tax Deductible" sort-field="is_deductible">
              <template #body="{ data }: { data: Budget }">
                <Tag
                  :value="data.is_deductible ? 'Yes' : 'No'"
                  :severity="data.is_deductible ? 'success' : 'secondary'"
                />
              </template>
            </Column>

            <Column header="Actions" style="width: 8rem">
              <template #body="{ data }: { data: Budget }">
                <div class="flex gap-1">
                  <Button
                    icon="pi pi-pencil"
                    size="small"
                    text
                    rounded
                    severity="secondary"
                    v-tooltip.top="'Edit'"
                    @click="() => openEditDialog(data)"
                  />
                  <Button
                    icon="pi pi-trash"
                    size="small"
                    text
                    rounded
                    severity="danger"
                    v-tooltip.top="'Delete'"
                    @click="() => openDeleteDialog(data)"
                  />
                </div>
              </template>
            </Column>

            <!-- Expanded monthly breakdown -->
            <template #expansion="{ data }: { data: Budget }">
              <div class="p-4 bg-surface-50">
                <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-3 m-0">
                  Monthly Breakdown — {{ data.category }}
                </p>
                <div class="grid grid-cols-3 sm:grid-cols-4 md:grid-cols-6 lg:grid-cols-12 gap-2">
                  <button
                    v-for="m in 12"
                    :key="m"
                    class="rounded-lg border border-surface-200 text-center p-2 hover:border-primary hover:bg-primary/5 transition-colors cursor-pointer bg-white"
                    @click="openMonthDialog(data, m)"
                  >
                    <p class="text-xs text-surface-500 m-0 mb-0.5">{{ MONTH_NAMES[m - 1] }}</p>
                    <p class="text-sm font-semibold text-surface-900 m-0">{{ fmtCompact(monthAmount(data, m)) }}</p>
                  </button>
                </div>
                <p class="text-xs text-surface-400 mt-2 m-0">Click any month to edit. Enable rollover to apply to remaining months.</p>
              </div>
            </template>

            <template #empty>
              <div class="text-center py-10 text-sm text-surface-400">
                No budget items for {{ selectedYear }}
              </div>
            </template>
          </DataTable>
        </div>
      </TabPanel>

      <!-- ═══════════════════════ TAX DOCUMENTS ═══════════════════════ -->
      <TabPanel value="tax-docs">
        <div class="space-y-5 pt-2">

          <!-- Tax docs header toolbar -->
          <div class="flex items-center justify-between flex-wrap gap-3">
            <div class="flex items-center gap-3">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Year</label>
              <Select
                v-model="taxYear"
                :options="yearOptions"
                style="width: 120px"
                @change="loadTaxDocuments"
              />
            </div>
            <div class="flex gap-2">
              <Button
                label="Export CSV"
                icon="pi pi-file-export"
                severity="secondary"
                outlined
                @click="exportTaxCSV"
              />
              <Button
                label="Upload Receipt"
                icon="pi pi-upload"
                @click="showUploadDialog = true"
              />
            </div>
          </div>

          <!-- Tax summary cards -->
          <div v-if="taxSummary" class="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Card>
              <template #content>
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Total Expenses</p>
                <p class="text-2xl font-bold text-primary m-0">{{ fmt(taxSummary.grand_total) }}</p>
                <p class="text-xs text-surface-400 m-0 mt-1">{{ taxYear }}</p>
              </template>
            </Card>
            <Card>
              <template #content>
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Total Receipts</p>
                <p class="text-2xl font-bold text-surface-700 m-0">{{ taxSummary.total_receipts }}</p>
                <p class="text-xs text-surface-400 m-0 mt-1">uploaded documents</p>
              </template>
            </Card>
            <Card>
              <template #content>
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Categories Used</p>
                <p class="text-2xl font-bold text-surface-700 m-0">{{ taxSummary.categories?.length ?? 0 }}</p>
                <p class="text-xs text-surface-400 m-0 mt-1">tax categories</p>
              </template>
            </Card>
          </div>

          <!-- Documents table -->
          <Card>
            <template #title>
              <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Receipts &amp; Documents</span>
            </template>
            <template #content>
              <div v-if="loadingDocs" class="flex items-center justify-center py-10">
                <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
              </div>
              <DataTable
                v-else
                :value="taxDocuments"
                size="small"
                row-hover
                striped-rows
              >
                <Column header="Filename">
                  <template #body="{ data }: { data: TaxDocument }">
                    <span class="text-sm font-semibold text-surface-900">{{ data.filename }}</span>
                  </template>
                </Column>
                <Column header="Tax Category">
                  <template #body="{ data }: { data: TaxDocument }">
                    <span class="text-sm text-surface-700">{{ data.tax_category_label || '—' }}</span>
                  </template>
                </Column>
                <Column header="Expense Date">
                  <template #body="{ data }: { data: TaxDocument }">
                    <span class="text-sm text-surface-700">{{ formatDate(data.expense_date) }}</span>
                  </template>
                </Column>
                <Column header="Amount">
                  <template #body="{ data }: { data: TaxDocument }">
                    <span v-if="data.expense_amount" class="text-sm font-semibold text-primary">
                      {{ fmt(data.expense_amount) }}
                    </span>
                    <span v-else class="text-surface-300">—</span>
                  </template>
                </Column>
                <Column header="Notes">
                  <template #body="{ data }: { data: TaxDocument }">
                    <span class="text-sm text-surface-500">{{ data.notes || '—' }}</span>
                  </template>
                </Column>
                <Column header="Actions" style="width: 8rem">
                  <template #body="{ data }: { data: TaxDocument }">
                    <div class="flex gap-1">
                      <Button
                        icon="pi pi-download"
                        size="small"
                        text
                        rounded
                        severity="secondary"
                        v-tooltip.top="'Download'"
                        @click="() => downloadDoc(data)"
                      />
                      <Button
                        icon="pi pi-trash"
                        size="small"
                        text
                        rounded
                        severity="danger"
                        v-tooltip.top="'Delete'"
                        @click="() => confirmDeleteDoc(data)"
                      />
                    </div>
                  </template>
                </Column>
                <template #empty>
                  <div class="text-center py-10 text-sm text-surface-400">
                    No receipts uploaded for {{ taxYear }}
                  </div>
                </template>
              </DataTable>
            </template>
          </Card>
        </div>
      </TabPanel>
      </TabPanels>
    </Tabs>

    <!-- ════════════════════════ DIALOGS ════════════════════════════ -->

    <!-- Budget Create/Edit Dialog -->
    <Dialog
      v-model:visible="showBudgetDialog"
      :header="editingBudget.id ? 'Edit Budget Item' : 'New Budget Item'"
      :style="{ width: '560px' }"
      modal
    >
      <div class="space-y-4 pt-2">
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Category *</label>
            <InputText v-model="editingBudget.category" class="w-full" placeholder="e.g. Advertising" />
          </div>
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
              {{ editingBudget.id ? 'Year' : 'Monthly Amount ($)' }}
            </label>
            <InputNumber
              v-if="!editingBudget.id"
              v-model="editingBudget.initial_amount"
              class="w-full"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              prefix="$"
              placeholder="0.00"
            />
            <Select
              v-else
              v-model="editingBudget.year"
              :options="yearOptions"
              class="w-full"
            />
          </div>
        </div>
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Description</label>
            <InputText v-model="editingBudget.description" class="w-full" placeholder="Optional" />
          </div>
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Year</label>
            <Select
              v-if="!editingBudget.id"
              v-model="editingBudget.year"
              :options="yearOptions"
              class="w-full"
            />
            <InputText v-else :model-value="String(editingBudget.year)" class="w-full" disabled />
          </div>
        </div>
        <div class="grid grid-cols-2 gap-4">
          <div class="flex items-center gap-3 pt-1">
            <ToggleSwitch v-model="editingBudget.is_deductible" input-id="is-deductible" />
            <label for="is-deductible" class="text-sm text-surface-700 cursor-pointer">Tax Deductible</label>
          </div>
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Tax Category</label>
            <Select
              v-model="editingBudget.tax_category_id"
              :options="taxCategoryOptions"
              option-label="title"
              option-value="value"
              :disabled="!editingBudget.is_deductible"
              show-clear
              class="w-full"
              placeholder="Select category"
            />
          </div>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showBudgetDialog = false" />
        <Button label="Save" :loading="savingBudget" @click="saveBudget" />
      </template>
    </Dialog>

    <!-- Month Edit Dialog -->
    <Dialog
      v-model:visible="showMonthDialog"
      :header="`${MONTH_NAMES[(editingMonth.month ?? 1) - 1]} — ${editingMonth.budget_category}`"
      :style="{ width: '440px' }"
      modal
    >
      <div class="space-y-4 pt-2">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Amount ($)</label>
          <InputNumber
            v-model="editingMonth.amount"
            class="w-full"
            :min-fraction-digits="2"
            :max-fraction-digits="2"
            prefix="$"
            autofocus
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Notes</label>
          <Textarea v-model="editingMonth.notes" class="w-full" rows="2" placeholder="Optional" />
        </div>
        <div class="flex items-start gap-3 p-3 bg-surface-50 rounded-lg">
          <Checkbox v-model="editingMonth.rollover" input-id="rollover" binary />
          <div>
            <label for="rollover" class="text-sm font-semibold text-surface-700 cursor-pointer">Apply to remaining months</label>
            <p class="text-xs text-surface-500 m-0 mt-0.5">
              Sets {{ MONTH_NAMES[(editingMonth.month ?? 1) - 1] }}–Dec to ${{ (editingMonth.amount ?? 0).toFixed(2) }}
            </p>
          </div>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showMonthDialog = false" :disabled="savingMonth" />
        <Button label="Save" :loading="savingMonth" @click="saveMonth" />
      </template>
    </Dialog>

    <!-- Delete Budget Confirmation -->
    <Dialog v-model:visible="showDeleteDialog" header="Delete Budget Item" :style="{ width: '400px' }" modal>
      <p class="text-sm text-surface-700 m-0">
        Are you sure you want to delete <strong>{{ budgetToDelete?.category }}</strong>? This will remove all monthly records.
      </p>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showDeleteDialog = false" />
        <Button label="Delete" severity="danger" :loading="deletingBudget" @click="confirmDeleteBudget" />
      </template>
    </Dialog>

    <!-- Copy Year Dialog -->
    <Dialog v-model:visible="showCopyYearDialog" header="Copy Budget Year" :style="{ width: '420px' }" modal>
      <div class="space-y-4 pt-2">
        <p class="text-sm text-surface-700 m-0">Copy all budget categories and monthly amounts from one year to another.</p>
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">From Year</label>
            <Select v-model="copyFrom" :options="yearOptions" class="w-full" />
          </div>
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">To Year</label>
            <Select v-model="copyTo" :options="yearOptions" class="w-full" />
          </div>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showCopyYearDialog = false" />
        <Button label="Copy" :loading="copyingYear" @click="executeCopyYear" />
      </template>
    </Dialog>

    <!-- Upload Receipt Dialog -->
    <Dialog v-model:visible="showUploadDialog" header="Upload Business Receipt" :style="{ width: '540px' }" modal>
      <div class="space-y-4 pt-2">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">File *</label>
          <input
            ref="fileInputRef"
            type="file"
            accept=".pdf,.jpg,.jpeg,.png,.gif"
            class="block w-full text-sm text-surface-700 file:mr-3 file:py-1.5 file:px-3 file:rounded file:border-0 file:text-xs file:font-semibold file:bg-primary/10 file:text-primary hover:file:bg-primary/20 cursor-pointer"
            @change="onFileSelected"
          />
          <p v-if="uploadErrors.file" class="text-xs text-red-500 mt-1 m-0">{{ uploadErrors.file }}</p>
        </div>
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Document Type *</label>
            <Select
              v-model="uploadForm.document_category_id"
              :options="docCategories"
              option-label="name"
              option-value="id"
              class="w-full"
              placeholder="Select type"
            />
            <p v-if="uploadErrors.document_category_id" class="text-xs text-red-500 mt-1 m-0">{{ uploadErrors.document_category_id }}</p>
          </div>
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Tax Category *</label>
            <Select
              v-model="uploadForm.tax_category_id"
              :options="taxCategoryOptions"
              option-label="title"
              option-value="value"
              class="w-full"
              placeholder="Select category"
            />
            <p v-if="uploadErrors.tax_category_id" class="text-xs text-red-500 mt-1 m-0">{{ uploadErrors.tax_category_id }}</p>
          </div>
        </div>
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Expense Date *</label>
            <InputText v-model="uploadForm.expense_date" type="date" class="w-full" />
            <p v-if="uploadErrors.expense_date" class="text-xs text-red-500 mt-1 m-0">{{ uploadErrors.expense_date }}</p>
          </div>
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Amount ($) *</label>
            <InputNumber
              v-model="uploadForm.expense_amount"
              class="w-full"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              prefix="$"
            />
            <p v-if="uploadErrors.expense_amount" class="text-xs text-red-500 mt-1 m-0">{{ uploadErrors.expense_amount }}</p>
          </div>
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">Notes</label>
          <Textarea v-model="uploadForm.notes" class="w-full" rows="2" placeholder="Optional" />
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showUploadDialog = false" />
        <Button label="Upload" icon="pi pi-upload" :loading="uploadingDoc" @click="uploadReceipt" />
      </template>
    </Dialog>

  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useToast } from 'primevue/usetoast'
import Card from 'primevue/card'
import Button from 'primevue/button'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import InputNumber from 'primevue/inputnumber'
import Textarea from 'primevue/textarea'
import Select from 'primevue/select'
import Tag from 'primevue/tag'
import Tabs from 'primevue/tabs'
import TabList from 'primevue/tablist'
import Tab from 'primevue/tab'
import TabPanels from 'primevue/tabpanels'
import TabPanel from 'primevue/tabpanel'
import ToggleSwitch from 'primevue/toggleswitch'
import Checkbox from 'primevue/checkbox'
import {
  budgetApi,
  type Budget,
  type TaxDocument,
  type TaxSummary,
  type TaxCategoryOption,
  type DocCategory,
} from '@/services/budgetApi'

// ─── Constants ───────────────────────────────────────────────────────────────

const MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const CURRENT_YEAR = new Date().getFullYear()
const yearOptions = Array.from({ length: 6 }, (_, i) => CURRENT_YEAR - 2 + i)

// ─── State ────────────────────────────────────────────────────────────────────
const toast = useToast()
const activeTab = ref('budget')

// Budget tab
const budgets = ref<Budget[]>([])
const loadingBudgets = ref(false)
const selectedYear = ref(CURRENT_YEAR)
const expandedRows = ref<Record<string, boolean>>({})
const taxCategoryOptions = ref<TaxCategoryOption[]>([])

// Tax docs tab
const taxDocuments = ref<TaxDocument[]>([])
const taxSummary = ref<TaxSummary | null>(null)
const loadingDocs = ref(false)
const taxYear = ref(CURRENT_YEAR)
const docCategories = ref<DocCategory[]>([])

// Budget dialog
const showBudgetDialog = ref(false)
const savingBudget = ref(false)
const editingBudget = ref({
  id: null as number | null,
  category: '',
  description: '',
  initial_amount: 0,
  is_deductible: false,
  tax_category_id: null as number | null,
  year: CURRENT_YEAR,
})

// Month dialog
const showMonthDialog = ref(false)
const savingMonth = ref(false)
const editingMonth = ref({
  budget_id: null as number | null,
  budget_category: '',
  month: 1,
  amount: 0,
  notes: '',
  rollover: false,
})

// Delete dialog
const showDeleteDialog = ref(false)
const deletingBudget = ref(false)
const budgetToDelete = ref<Budget | null>(null)

// Copy year dialog
const showCopyYearDialog = ref(false)
const copyingYear = ref(false)
const copyFrom = ref(CURRENT_YEAR - 1)
const copyTo = ref(CURRENT_YEAR)

// Upload dialog
const showUploadDialog = ref(false)
const uploadingDoc = ref(false)
const fileInputRef = ref<HTMLInputElement | null>(null)
const uploadForm = ref({
  file: null as File | null,
  document_category_id: null as number | null,
  tax_category_id: null as number | null,
  expense_date: new Date().toISOString().split('T')[0] ?? '',
  expense_amount: null as number | null,
  notes: '',
})
const uploadErrors = ref<Record<string, string>>({})

// ─── Computed ─────────────────────────────────────────────────────────────────

const filteredBudgets = computed(() =>
  budgets.value.filter((b) => b.year === selectedYear.value),
)

const totalBudget = computed(() =>
  filteredBudgets.value.reduce((sum, b) => sum + annualTotal(b), 0),
)

const currentMonthBudget = computed(() => {
  const m = new Date().getMonth() + 1
  return filteredBudgets.value.reduce((sum, b) => sum + monthAmount(b, m), 0)
})

const currentMonthName = computed(() => MONTH_NAMES[new Date().getMonth()])

// ─── Helpers ──────────────────────────────────────────────────────────────────

function fmt(val: number): string {
  return new Intl.NumberFormat('en-CA', { style: 'currency', currency: 'CAD' }).format(val)
}

function fmtCompact(val: number): string {
  if (val === 0) return '$0'
  if (val >= 1000) return `$${(val / 1000).toFixed(1)}k`
  return `$${val.toFixed(0)}`
}

function formatDate(d?: string): string {
  if (!d) return '—'
  const dt = d.includes('T') ? new Date(d) : new Date(d + 'T00:00:00')
  return dt.toLocaleDateString('en-CA', { year: 'numeric', month: 'short', day: 'numeric' })
}

function annualTotal(budget: Budget): number {
  return (budget.monthly_amounts ?? []).reduce((s, m) => s + Number(m.amount ?? 0), 0)
}

function monthAmount(budget: Budget, month: number): number {
  const m = (budget.monthly_amounts ?? []).find((x) => x.month === month)
  return Number(m?.amount ?? 0)
}

// ─── Budget CRUD ──────────────────────────────────────────────────────────────

async function loadBudgets() {
  loadingBudgets.value = true
  try {
    const res = await budgetApi.getAll({ include_monthly: true })
    const raw: Budget[] = (res.data as any).data ?? res.data ?? []
    budgets.value = raw.map((b: any) => ({
      ...b,
      monthly_amounts: b.monthly_amounts ?? b.monthly ?? [],
    }))
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to load budgets', life: 3000 })
  } finally {
    loadingBudgets.value = false
  }
}

async function loadTaxCategories() {
  try {
    const res = await budgetApi.getTaxCategories()
    taxCategoryOptions.value = res.data ?? []
  } catch {
    // non-blocking
  }
}

function openCreateDialog() {
  editingBudget.value = {
    id: null,
    category: '',
    description: '',
    initial_amount: 0,
    is_deductible: false,
    tax_category_id: null,
    year: selectedYear.value,
  }
  showBudgetDialog.value = true
}

function openEditDialog(b: Budget) {
  editingBudget.value = {
    id: b.id,
    category: b.category,
    description: b.description ?? '',
    initial_amount: 0,
    is_deductible: b.is_deductible,
    tax_category_id: b.tax_category_id ?? null,
    year: b.year,
  }
  showBudgetDialog.value = true
}

async function saveBudget() {
  if (!editingBudget.value.category.trim()) {
    toast.add({ severity: 'warn', summary: 'Validation', detail: 'Category is required', life: 3000 })
    return
  }
  savingBudget.value = true
  try {
    const descVal = editingBudget.value.description?.trim()
    const taxCatVal = editingBudget.value.is_deductible ? (editingBudget.value.tax_category_id ?? null) : null
    if (editingBudget.value.id) {
      await budgetApi.update(editingBudget.value.id, {
        category: editingBudget.value.category,
        ...(descVal ? { description: descVal } : {}),
        is_deductible: editingBudget.value.is_deductible,
        tax_category_id: taxCatVal,
      })
    } else {
      await budgetApi.create({
        category: editingBudget.value.category,
        ...(descVal ? { description: descVal } : {}),
        initial_amount: editingBudget.value.initial_amount ?? 0,
        is_deductible: editingBudget.value.is_deductible,
        tax_category_id: taxCatVal,
        year: editingBudget.value.year,
      })
    }
    toast.add({ severity: 'success', summary: 'Saved', detail: 'Budget item saved', life: 3000 })
    showBudgetDialog.value = false
    await loadBudgets()
  } catch (err: any) {
    toast.add({ severity: 'error', summary: 'Error', detail: err?.response?.data?.error ?? 'Failed to save', life: 4000 })
  } finally {
    savingBudget.value = false
  }
}

function openDeleteDialog(b: Budget) {
  budgetToDelete.value = b
  showDeleteDialog.value = true
}

async function confirmDeleteBudget() {
  if (!budgetToDelete.value) return
  deletingBudget.value = true
  try {
    await budgetApi.delete(budgetToDelete.value.id)
    toast.add({ severity: 'success', summary: 'Deleted', detail: 'Budget item removed', life: 3000 })
    showDeleteDialog.value = false
    await loadBudgets()
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to delete budget item', life: 3000 })
  } finally {
    deletingBudget.value = false
  }
}

// ─── Month editing ────────────────────────────────────────────────────────────

function openMonthDialog(b: Budget, month: number) {
  editingMonth.value = {
    budget_id: b.id,
    budget_category: b.category,
    month,
    amount: monthAmount(b, month),
    notes: (b.monthly_amounts ?? []).find((m) => m.month === month)?.notes ?? '',
    rollover: false,
  }
  showMonthDialog.value = true
}

async function saveMonth() {
  if (!editingMonth.value.budget_id) return
  savingMonth.value = true
  try {
    await budgetApi.updateMonth(
      editingMonth.value.budget_id,
      editingMonth.value.month,
      { amount: editingMonth.value.amount ?? 0, notes: editingMonth.value.notes },
      editingMonth.value.rollover,
    )
    toast.add({ severity: 'success', summary: 'Saved', detail: 'Month updated', life: 3000 })
    showMonthDialog.value = false
    await loadBudgets()
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to save month', life: 3000 })
  } finally {
    savingMonth.value = false
  }
}

// ─── Copy Year ────────────────────────────────────────────────────────────────

function openCopyYearDialog() {
  copyFrom.value = selectedYear.value - 1
  copyTo.value = selectedYear.value
  showCopyYearDialog.value = true
}

async function executeCopyYear() {
  copyingYear.value = true
  try {
    const res = await budgetApi.copyYear(copyFrom.value, copyTo.value)
    toast.add({ severity: 'success', summary: 'Copied', detail: res.data.message, life: 4000 })
    showCopyYearDialog.value = false
    selectedYear.value = copyTo.value
    await loadBudgets()
  } catch (err: any) {
    const msg = err?.response?.data?.error ?? 'Failed to copy year'
    toast.add({ severity: 'error', summary: 'Error', detail: msg, life: 4000 })
  } finally {
    copyingYear.value = false
  }
}

// ─── Tax Documents ────────────────────────────────────────────────────────────

async function loadTaxDocuments() {
  loadingDocs.value = true
  try {
    const [docsRes, summaryRes] = await Promise.all([
      budgetApi.getDocuments({ tax_year: taxYear.value, per_page: 500 }),
      budgetApi.getTaxSummary(taxYear.value),
    ])
    taxDocuments.value = docsRes.data.data ?? (docsRes.data as any) ?? []
    taxSummary.value = summaryRes.data
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to load tax documents', life: 3000 })
  } finally {
    loadingDocs.value = false
  }
}

async function loadDocCategories() {
  try {
    const res = await budgetApi.getDocumentCategories('tax_document')
    docCategories.value = res.data.data ?? []
  } catch {
    // non-blocking
  }
}

function onFileSelected(e: Event) {
  uploadForm.value.file = (e.target as HTMLInputElement).files?.[0] ?? null
}

function validateUploadForm(): boolean {
  const errs: Record<string, string> = {}
  if (!uploadForm.value.file) errs.file = 'Please select a file'
  if (!uploadForm.value.document_category_id) errs.document_category_id = 'Required'
  if (!uploadForm.value.tax_category_id) errs.tax_category_id = 'Required'
  if (!uploadForm.value.expense_date) errs.expense_date = 'Required'
  if (!uploadForm.value.expense_amount || uploadForm.value.expense_amount <= 0)
    errs.expense_amount = 'Enter a valid amount'
  uploadErrors.value = errs
  return Object.keys(errs).length === 0
}

async function uploadReceipt() {
  if (!validateUploadForm()) return
  uploadingDoc.value = true
  try {
    const fd = new FormData()
    fd.append('file', uploadForm.value.file!)
    fd.append('document_category_id', String(uploadForm.value.document_category_id))
    fd.append('tax_category_id', String(uploadForm.value.tax_category_id))
    fd.append('expense_date', uploadForm.value.expense_date)
    fd.append('expense_amount', String(uploadForm.value.expense_amount))
    fd.append('notes', uploadForm.value.notes || '')
    fd.append('uploaded_by', localStorage.getItem('operator') ?? 'system')
    await budgetApi.uploadDocument(fd)
    toast.add({ severity: 'success', summary: 'Uploaded', detail: 'Receipt uploaded', life: 3000 })
    showUploadDialog.value = false
    uploadForm.value = {
      file: null,
      document_category_id: null,
      tax_category_id: null,
      expense_date: new Date().toISOString().split('T')[0] ?? '',
      expense_amount: null,
      notes: '',
    }
    uploadErrors.value = {}
    if (fileInputRef.value) fileInputRef.value.value = ''
    await loadTaxDocuments()
  } catch (err: any) {
    toast.add({ severity: 'error', summary: 'Error', detail: err?.response?.data?.error ?? 'Upload failed', life: 4000 })
  } finally {
    uploadingDoc.value = false
  }
}

async function downloadDoc(doc: TaxDocument) {
  try {
    const res = await budgetApi.downloadDocument(doc.id)
    const url = window.URL.createObjectURL(new Blob([res.data as BlobPart]))
    const a = document.createElement('a')
    a.href = url
    a.download = doc.filename
    document.body.appendChild(a)
    a.click()
    a.remove()
    window.URL.revokeObjectURL(url)
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to download', life: 3000 })
  }
}

async function confirmDeleteDoc(doc: TaxDocument) {
  if (!confirm(`Delete "${doc.filename}"?`)) return
  try {
    await budgetApi.deleteDocument(doc.id)
    toast.add({ severity: 'success', summary: 'Deleted', detail: 'Receipt deleted', life: 3000 })
    await loadTaxDocuments()
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to delete', life: 3000 })
  }
}

async function exportTaxCSV() {
  try {
    const { api } = await import('@/services/api')
    const res = await api.get('/business/tax-export-data', {
      params: { tax_year: taxYear.value },
      responseType: 'blob',
    })
    const url = window.URL.createObjectURL(new Blob([res.data as BlobPart]))
    const a = document.createElement('a')
    a.href = url
    a.download = `Tax_Export_${taxYear.value}.csv`
    document.body.appendChild(a)
    a.click()
    a.remove()
    window.URL.revokeObjectURL(url)
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to export', life: 3000 })
  }
}

// ─── Lifecycle ────────────────────────────────────────────────────────────────

onMounted(() => {
  loadTaxCategories()
  loadDocCategories()
  loadBudgets()
  loadTaxDocuments()
})
</script>
