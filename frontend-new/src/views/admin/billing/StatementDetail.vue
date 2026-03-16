<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import statementsApi, {
  type InsurerStatement,
  type StatementItem,
  type StatementSummary,
  type MatchStatus,
} from '@/services/statementsApi'
import axios from 'axios'
import { API_BASE_URL } from '@/config/api'

const route = useRoute()
const router = useRouter()

const statementId = computed(() => Number(route.params.id))

// ── State ──────────────────────────────────────────────────────────────────
const statement = ref<InsurerStatement | null>(null)
const items = ref<StatementItem[]>([])
const summary = ref<StatementSummary | null>(null)
const loading = ref(false)
const autoMatchLoading = ref(false)
const reconcileLoading = ref(false)

// Add items dialog
const addItemsDialog = ref(false)
const addItemsText = ref('')   // CSV/paste area
const addItemsError = ref('')
const addingItems = ref(false)

// Manual match dialog
const matchDialog = ref(false)
const matchingItem = ref<StatementItem | null>(null)
const matchSearchQuery = ref('')
const matchSearchResults = ref<any[]>([])
const matchSearchLoading = ref(false)
const matchNotes = ref('')
const matchingLoading = ref(false)

// Reconcile confirm dialog
const reconcileDialog = ref(false)
const reconcileAllowUnmatched = ref(false)

// Snackbar
const snackbar = ref(false)
const snackbarMessage = ref('')
const snackbarColor = ref<'success' | 'error' | 'info'>('success')

// ── Headers ────────────────────────────────────────────────────────────────
const itemHeaders = [
  { title: 'Policy #', key: 'raw_policy_number', sortable: true },
  { title: 'Insured', key: 'raw_insured_name', sortable: false },
  { title: 'Tx Type', key: 'raw_transaction_type', sortable: true },
  { title: 'Premium', key: 'raw_premium', sortable: false, align: 'end' as const },
  { title: 'Comm Rate', key: 'raw_commission_rate', sortable: false, align: 'end' as const },
  { title: 'Commission', key: 'raw_commission', sortable: false, align: 'end' as const },
  { title: 'Match', key: 'match_status', sortable: true },
  { title: 'Discrepancy', key: 'discrepancy_amount', sortable: false, align: 'end' as const },
  { title: 'Actions', key: 'actions', sortable: false, align: 'center' as const },
]

// ── Computed ───────────────────────────────────────────────────────────────
const canAutoMatch = computed(() =>
  statement.value?.status !== 'reconciled',
)

const canReconcile = computed(() =>
  statement.value?.status !== 'reconciled' &&
  items.value.length > 0,
)

const statusColor = (status: string) => {
  switch (status) {
    case 'uploaded': return 'info'
    case 'in_review': return 'warning'
    case 'reconciled': return 'success'
    case 'discrepancy': return 'error'
    default: return 'default'
  }
}

const matchColor = (ms: MatchStatus) => {
  switch (ms) {
    case 'auto': return 'success'
    case 'manual': return 'info'
    case 'unmatched': return 'warning'
    default: return 'default'
  }
}

const matchLabel = (ms: MatchStatus) => {
  switch (ms) {
    case 'auto': return 'Auto'
    case 'manual': return 'Manual'
    case 'unmatched': return 'Unmatched'
    default: return ms
  }
}

const isReconciled = computed(() => statement.value?.status === 'reconciled')

// ── Data loading ───────────────────────────────────────────────────────────
const fetchStatement = async () => {
  loading.value = true
  try {
    const resp = await statementsApi.get(statementId.value)
    statement.value = resp.data.statement
    items.value = resp.data.statement.items ?? []
    await fetchSummary()
  } catch (err) {
    console.error('Failed to load statement', err)
    showSnackbar('Failed to load statement', 'error')
  } finally {
    loading.value = false
  }
}

const fetchSummary = async () => {
  try {
    const resp = await statementsApi.getSummary(statementId.value)
    summary.value = resp.data.summary
  } catch (err) {
    console.error('Failed to load summary', err)
  }
}

// ── Auto-Match ─────────────────────────────────────────────────────────────
const runAutoMatch = async () => {
  autoMatchLoading.value = true
  try {
    const resp = await statementsApi.autoMatch(statementId.value)
    showSnackbar(
      `Auto-matched ${resp.data.matched} items · ${resp.data.unmatched} unmatched · ${resp.data.discrepancies} discrepancies`,
      'success',
    )
    await fetchStatement()
  } catch (err: any) {
    showSnackbar(err?.response?.data?.error || 'Auto-match failed', 'error')
  } finally {
    autoMatchLoading.value = false
  }
}

// ── Reconcile ──────────────────────────────────────────────────────────────
const openReconcileDialog = () => {
  reconcileAllowUnmatched.value = false
  reconcileDialog.value = true
}

const confirmReconcile = async () => {
  reconcileLoading.value = true
  try {
    const resp = await statementsApi.reconcile(statementId.value, reconcileAllowUnmatched.value)
    reconcileDialog.value = false
    const entriesWritten = resp.data.ledger_entries_written ?? (resp.data as any).entries_created ?? 0
    showSnackbar(
      `Statement ${resp.data.status ?? 'reconciled'} — ${entriesWritten} ledger entries written`,
      'success',
    )
    await fetchStatement()
  } catch (err: any) {
    showSnackbar(err?.response?.data?.error || 'Reconcile failed', 'error')
  } finally {
    reconcileLoading.value = false
  }
}

// ── Manual Match ───────────────────────────────────────────────────────────
const openMatchDialog = (item: StatementItem) => {
  matchingItem.value = item
  matchSearchQuery.value = item.raw_policy_number ?? ''
  matchSearchResults.value = []
  matchNotes.value = ''
  matchDialog.value = true
  if (matchSearchQuery.value) searchPolicyEvents()
}

const searchPolicyEvents = async () => {
  if (!matchSearchQuery.value.trim()) return
  matchSearchLoading.value = true
  try {
    const base = API_BASE_URL ? `${API_BASE_URL}/api` : '/api'
    const token = localStorage.getItem('auth_token')
    const resp = await axios.get(`${base}/policy-events`, {
      headers: { Authorization: `Bearer ${token}` },
      params: {
        search: matchSearchQuery.value,
        statement_month: statement.value?.statement_month,
        per_page: 20,
      },
    })
    matchSearchResults.value = resp.data.policy_events ?? resp.data.events ?? resp.data.data ?? (Array.isArray(resp.data) ? resp.data : [])
  } catch (err) {
    console.error('Search failed', err)
    matchSearchResults.value = []
  } finally {
    matchSearchLoading.value = false
  }
}

const selectMatchEvent = async (event: any) => {
  if (!matchingItem.value) return
  matchingLoading.value = true
  try {
    const resp = await statementsApi.manualMatch(
      statementId.value,
      matchingItem.value.id,
      { policy_event_id: event.id, notes: matchNotes.value },
    )
    matchDialog.value = false
    showSnackbar('Item matched successfully', 'success')
    // Update item in list
    const idx = items.value.findIndex(i => i.id === matchingItem.value!.id)
    if (idx !== -1) items.value[idx] = resp.data.item
    await fetchSummary()
  } catch (err: any) {
    showSnackbar(err?.response?.data?.error || 'Match failed', 'error')
  } finally {
    matchingLoading.value = false
  }
}

const unmatchItem = async (item: StatementItem) => {
  try {
    const resp = await statementsApi.unmatch(statementId.value, item.id)
    const idx = items.value.findIndex(i => i.id === item.id)
    if (idx !== -1) items.value[idx] = resp.data.item
    showSnackbar('Match removed', 'info')
    await fetchSummary()
  } catch (err: any) {
    showSnackbar(err?.response?.data?.error || 'Unmatch failed', 'error')
  }
}

// ── Add Items ──────────────────────────────────────────────────────────────
const openAddItemsDialog = () => {
  addItemsText.value = ''
  addItemsError.value = ''
  addItemsDialog.value = true
}

const parseAndAddItems = async () => {
  addItemsError.value = ''
  // Parse CSV lines: policy_number, tx_type, insured_name, premium, comm_rate, commission
  const lines = addItemsText.value.trim().split('\n').filter(l => l.trim())
  if (!lines.length) {
    addItemsError.value = 'No data entered'
    return
  }

  const parsed: any[] = []
  for (const line of lines) {
    const cols = line.split(',').map(c => c.trim())
    if (cols.length < 1) continue
    parsed.push({
      raw_policy_number: cols[0] || '',
      raw_transaction_type: cols[1] || '',
      raw_insured_name: cols[2] || '',
      raw_premium: parseFloat(cols[3] ?? '') || undefined,
      raw_commission_rate: parseFloat(cols[4] ?? '') || undefined,
      raw_commission: parseFloat(cols[5] ?? '') || undefined,
    })
  }

  if (!parsed.length) {
    addItemsError.value = 'Could not parse any rows'
    return
  }

  addingItems.value = true
  try {
    const resp = await statementsApi.addItems(statementId.value, parsed)
    addItemsDialog.value = false
    showSnackbar(`Added ${resp.data.count} items`, 'success')
    await fetchStatement()
  } catch (err: any) {
    addItemsError.value = err?.response?.data?.error || 'Failed to add items'
  } finally {
    addingItems.value = false
  }
}

// ── Helpers ────────────────────────────────────────────────────────────────
const showSnackbar = (msg: string, color: 'success' | 'error' | 'info') => {
  snackbarMessage.value = msg
  snackbarColor.value = color
  snackbar.value = true
}

const formatCurrency = (v?: number | null) => {
  if (v == null) return '—'
  return new Intl.NumberFormat('en-CA', { style: 'currency', currency: 'CAD' }).format(v)
}

const formatPct = (v?: number | null) => {
  if (v == null) return '—'
  return `${(v * 100).toFixed(2)}%`
}

const formatMonth = (ym: string) => {
  if (!ym) return ''
  const [year, month] = ym.split('-')
  return new Date(parseInt(year ?? '0'), parseInt(month ?? '0') - 1, 1).toLocaleString(
    'default', { month: 'long', year: 'numeric' },
  )
}

// ── Lifecycle ──────────────────────────────────────────────────────────────
onMounted(fetchStatement)
</script>

<template>
  <div>
    <!-- Back button -->
    <VBtn
      variant="text"
      prepend-icon="lucide:arrow-left"
      class="mb-4"
      @click="router.push('/admin/billing/statements')"
    >
      All Statements
    </VBtn>

    <div v-if="loading && !statement" class="d-flex justify-center pa-12">
      <VProgressCircular indeterminate color="primary" />
    </div>

    <template v-else-if="statement">
      <!-- Header card -->
      <VCard class="mb-4">
        <VCardText>
          <VRow class="align-center">
            <VCol cols="12" md="7">
              <div class="d-flex align-center gap-3 flex-wrap">
                <h5 class="text-headline-medium font-weight-bold">
                  {{ statement.insurance_company_name }}
                </h5>
                <VChip
                  :color="statusColor(statement.status)"
                  label
                  size="small"
                >
                  {{ statement.status.replace('_', ' ') }}
                </VChip>
              </div>
              <p class="text-body-large text-medium-emphasis mt-1 mb-0">
                {{ formatMonth(statement.statement_month) }}
                <span class="mx-2">·</span>
                Statement date: {{ statement.statement_date }}
                <span v-if="statement.file_name" class="mx-2">·</span>
                <span v-if="statement.file_name" class="text-body-small">{{ statement.file_name }}</span>
              </p>
            </VCol>
            <VCol cols="12" md="5">
              <VRow density="compact">
                <VCol cols="6">
                  <div class="text-body-small text-medium-emphasis">Reported Premium</div>
                  <div class="text-headline-small font-weight-medium">{{ formatCurrency(statement.reported_premium) }}</div>
                </VCol>
                <VCol cols="6">
                  <div class="text-body-small text-medium-emphasis">Reported Commission</div>
                  <div class="text-headline-small font-weight-medium">{{ formatCurrency(statement.reported_commission) }}</div>
                </VCol>
              </VRow>
            </VCol>
          </VRow>
        </VCardText>
      </VCard>

      <!-- Summary chips -->
      <div v-if="summary" class="d-flex flex-wrap gap-3 mb-4">
        <VCard min-width="140" variant="tonal" color="primary">
          <VCardText class="pa-3 text-center">
            <div class="text-headline-medium font-weight-bold">{{ summary.stats.total_items }}</div>
            <div class="text-body-small">Total Items</div>
          </VCardText>
        </VCard>
        <VCard min-width="140" variant="tonal" color="success">
          <VCardText class="pa-3 text-center">
            <div class="text-headline-medium font-weight-bold">{{ summary.stats.matched_items }}</div>
            <div class="text-body-small">Matched</div>
          </VCardText>
        </VCard>
        <VCard min-width="140" variant="tonal" color="warning">
          <VCardText class="pa-3 text-center">
            <div class="text-headline-medium font-weight-bold">{{ summary.stats.unmatched_items }}</div>
            <div class="text-body-small">Unmatched</div>
          </VCardText>
        </VCard>
        <VCard
          min-width="160"
          variant="tonal"
          :color="summary.stats.discrepancy_total !== 0 ? 'error' : 'success'"
        >
          <VCardText class="pa-3 text-center">
            <div class="text-headline-medium font-weight-bold">{{ formatCurrency(summary.stats.discrepancy_total) }}</div>
            <div class="text-body-small">Total Discrepancy</div>
          </VCardText>
        </VCard>
        <VCard min-width="160" variant="tonal" color="info">
          <VCardText class="pa-3 text-center">
            <div class="text-headline-medium font-weight-bold">{{ formatCurrency(summary.stats.raw_commission_total) }}</div>
            <div class="text-body-small">Matched Commission</div>
          </VCardText>
        </VCard>
      </div>

      <!-- Action bar -->
      <div class="d-flex align-center gap-2 mb-4 flex-wrap">
        <VBtn
          v-if="!isReconciled"
          color="secondary"
          variant="tonal"
          prepend-icon="lucide:plus"
          @click="openAddItemsDialog"
        >
          Add Items
        </VBtn>
        <VBtn
          v-if="!isReconciled"
          color="info"
          variant="tonal"
          prepend-icon="lucide:wand-2"
          :loading="autoMatchLoading"
          :disabled="!canAutoMatch || items.length === 0"
          @click="runAutoMatch"
        >
          Auto-Match
        </VBtn>
        <VSpacer />
        <VBtn
          v-if="!isReconciled"
          color="success"
          prepend-icon="lucide:check-check"
          :disabled="!canReconcile"
          @click="openReconcileDialog"
        >
          Reconcile Statement
        </VBtn>
        <VChip
          v-else
          color="success"
          label
          prepend-icon="lucide:check-check"
        >
          Reconciled {{ statement.reconciled_at?.split('T')[0] ?? '' }}
        </VChip>
      </div>

      <!-- Items table -->
      <VCard>
        <VDataTable
          :headers="itemHeaders"
          :items="items"
          :loading="loading"
          hover
          density="comfortable"
        >
          <!-- Policy number -->
          <template #item.raw_policy_number="{ item }">
            <span class="font-weight-medium font-monospace">{{ item.raw_policy_number }}</span>
            <div v-if="item.policy_number && item.policy_number !== item.raw_policy_number"
                 class="text-body-small text-success">
              → {{ item.policy_number }}
            </div>
          </template>

          <!-- Insured -->
          <template #item.raw_insured_name="{ item }">
            <span>{{ item.raw_insured_name ?? '—' }}</span>
            <div v-if="item.insured_name && item.insured_name !== item.raw_insured_name"
                 class="text-body-small text-success">
              → {{ item.insured_name }}
            </div>
          </template>

          <!-- Premium -->
          <template #item.raw_premium="{ item }">
            {{ formatCurrency(item.raw_premium) }}
          </template>

          <!-- Commission rate -->
          <template #item.raw_commission_rate="{ item }">
            {{ formatPct(item.raw_commission_rate) }}
          </template>

          <!-- Commission -->
          <template #item.raw_commission="{ item }">
            {{ formatCurrency(item.raw_commission) }}
          </template>

          <!-- Match status -->
          <template #item.match_status="{ item }">
            <VChip :color="matchColor(item.match_status)" size="x-small" label>
              {{ matchLabel(item.match_status) }}
            </VChip>
          </template>

          <!-- Discrepancy -->
          <template #item.discrepancy_amount="{ item }">
            <span
              v-if="item.discrepancy_amount != null && item.discrepancy_amount !== 0"
              :class="item.discrepancy_amount > 0 ? 'text-success' : 'text-error'"
              class="font-weight-medium"
            >
              {{ formatCurrency(item.discrepancy_amount) }}
            </span>
            <span v-else class="text-medium-emphasis">—</span>
          </template>

          <!-- Actions -->
          <template #item.actions="{ item }">
            <div class="d-flex gap-1 justify-center">
              <template v-if="!isReconciled">
                <VTooltip
                  v-if="item.match_status === 'unmatched'"
                  text="Match to Policy Event"
                >
                  <template #activator="{ props }">
                    <VBtn
                      v-bind="props"
                      icon
                      size="small"
                      variant="text"
                      color="primary"
                      @click="openMatchDialog(item)"
                    >
                      <VIcon icon="lucide:link" />
                    </VBtn>
                  </template>
                </VTooltip>
                <VTooltip
                  v-else
                  text="Remove Match"
                >
                  <template #activator="{ props }">
                    <VBtn
                      v-bind="props"
                      icon
                      size="small"
                      variant="text"
                      color="warning"
                      @click="unmatchItem(item)"
                    >
                      <VIcon icon="lucide:unlink" />
                    </VBtn>
                  </template>
                </VTooltip>
              </template>
            </div>
          </template>

          <!-- Empty state -->
          <template #no-data>
            <div class="text-center pa-8">
              <VIcon icon="lucide:file-text" size="56" color="primary" class="mb-3 opacity-40" />
              <p class="text-body-large text-medium-emphasis">No line items yet</p>
              <VBtn
                v-if="!isReconciled"
                color="primary"
                variant="tonal"
                class="mt-2"
                @click="openAddItemsDialog"
              >
                Add Items
              </VBtn>
            </div>
          </template>
        </VDataTable>
      </VCard>
    </template>

    <!-- ── Add Items Dialog ──────────────────────────────────────────────── -->
    <VDialog v-model="addItemsDialog" max-width="680" persistent>
      <VCard>
        <VCardTitle class="pt-6 px-6">
          <VIcon icon="lucide:table" class="me-2" />
          Add Statement Items
        </VCardTitle>
        <VDivider />
        <VCardText class="pt-4">
          <p class="text-body-medium text-medium-emphasis mb-3">
            Paste comma-separated rows — one per line:<br>
            <code>policy_number, tx_type, insured_name, premium, comm_rate, commission</code>
          </p>
          <VTextarea
            v-model="addItemsText"
            label="Paste CSV data"
            rows="10"
            font-family="monospace"
            placeholder="ABC-12345, NBS, John Doe, 1200.00, 0.12, 144.00"
            :error-messages="addItemsError"
          />
        </VCardText>
        <VDivider />
        <VCardActions class="pa-4 gap-2 justify-end">
          <VBtn variant="text" @click="addItemsDialog = false">Cancel</VBtn>
          <VBtn color="primary" :loading="addingItems" @click="parseAndAddItems">
            Add Items
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- ── Manual Match Dialog ───────────────────────────────────────────── -->
    <VDialog v-model="matchDialog" max-width="720" persistent>
      <VCard>
        <VCardTitle class="pt-6 px-6">
          <VIcon icon="lucide:link" class="me-2" />
          Match to Policy Event
          <span v-if="matchingItem" class="ms-2 text-body-medium text-medium-emphasis font-weight-regular">
            — {{ matchingItem.raw_policy_number }}
          </span>
        </VCardTitle>
        <VDivider />
        <VCardText class="pt-4">
          <VTextField
            v-model="matchSearchQuery"
            label="Search by policy number or insured name"
            clearable
            prepend-inner-icon="lucide:search"
            @keyup.enter="searchPolicyEvents"
            @click:clear="matchSearchResults = []"
          />
          <VBtn
            color="primary"
            variant="tonal"
            size="small"
            class="mb-3"
            :loading="matchSearchLoading"
            @click="searchPolicyEvents"
          >
            Search
          </VBtn>

          <div v-if="matchSearchLoading" class="text-center py-4">
            <VProgressCircular indeterminate size="28" />
          </div>

          <div v-else-if="matchSearchResults.length === 0 && matchSearchQuery" class="text-center py-4 text-medium-emphasis">
            No results found
          </div>

          <VList v-else-if="matchSearchResults.length" lines="two" density="compact">
            <VListItem
              v-for="event in matchSearchResults"
              :key="event.id"
              :title="event.policy_number"
              :subtitle="`${event.transaction_type ?? ''} · ${event.start_date ?? ''} · ${formatCurrency(event.premium ?? event.actual_commission)}`"
              class="cursor-pointer rounded mb-1"
              :class="{ 'bg-primary-lighten-5': true }"
              @click="selectMatchEvent(event)"
            >
              <template #prepend>
                <VIcon icon="lucide:file-text" color="primary" size="20" class="me-1" />
              </template>
              <template #append>
                <VBtn size="x-small" color="primary" variant="tonal" :loading="matchingLoading">
                  Select
                </VBtn>
              </template>
            </VListItem>
          </VList>

          <VTextField
            v-model="matchNotes"
            label="Notes (optional)"
            class="mt-3"
            density="compact"
          />
        </VCardText>
        <VDivider />
        <VCardActions class="pa-4 gap-2 justify-end">
          <VBtn variant="text" @click="matchDialog = false">Cancel</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- ── Reconcile Confirm Dialog ──────────────────────────────────────── -->
    <VDialog v-model="reconcileDialog" max-width="480" persistent>
      <VCard>
        <VCardTitle class="pt-6 px-6">
          <VIcon icon="lucide:check-check" class="me-2" color="success" />
          Reconcile Statement?
        </VCardTitle>
        <VCardText>
          <p>
            This will finalise the statement for
            <strong>{{ statement?.insurance_company_name }}</strong>
            —
            <strong>{{ formatMonth(statement?.statement_month ?? '') }}</strong>
            and write
            <code>COMMISSION_RECEIVED</code>
            ledger entries for all matched items.
          </p>
          <p v-if="summary && summary.stats.unmatched_items > 0" class="text-warning mb-2">
            ⚠️ There are {{ summary.stats.unmatched_items }} unmatched item(s).
          </p>
          <VCheckbox
            v-model="reconcileAllowUnmatched"
            label="Allow reconciliation with unmatched items"
            hide-details
            color="warning"
          />
        </VCardText>
        <VCardActions class="pa-4 gap-2 justify-end">
          <VBtn variant="text" @click="reconcileDialog = false">Cancel</VBtn>
          <VBtn
            color="success"
            :loading="reconcileLoading"
            @click="confirmReconcile"
          >
            Confirm Reconcile
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- ── Snackbar ──────────────────────────────────────────────────────── -->
    <VSnackbar v-model="snackbar" :color="snackbarColor" :timeout="4000" location="bottom end">
      {{ snackbarMessage }}
    </VSnackbar>
  </div>
</template>
