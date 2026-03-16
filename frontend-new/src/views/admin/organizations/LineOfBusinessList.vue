<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'
import { getApiUrl } from '@/config/api'

// ── State ──────────────────────────────────────────────────────────────────
const items = ref<any[]>([])
const loading = ref(false)
const search = ref('')

// Dialog
const dialog = ref(false)
const deleteDialog = ref(false)
const saving = ref(false)
const editingId = ref<number | null>(null)
const deleteTarget = ref<any>(null)

const form = ref({
  name: '',
  commission_rate: '',
  raw_lobs: '',
  is_active: true,
  business_segment: null,
  coverage_type: null,
})

const segmentOptions = [
  { title: 'Personal Lines', value: 'personal' },
  { title: 'Commercial Lines', value: 'commercial' },
]

const coverageTypeOptions = [
  { title: 'Auto Coverage Form', value: 'auto' },
  { title: 'Commercial Coverage Form', value: 'commercial' },
]

const formErrors = ref<Record<string, string>>({})

// ── Table columns ──────────────────────────────────────────────────────────
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const headers: any[] = [
  { title: 'Name', key: 'name', sortable: true },
  { title: 'Segment', key: 'business_segment', sortable: true, align: 'center' },
  { title: 'Coverage Form', key: 'coverage_type', sortable: true, align: 'center' },
  { title: 'Commission Rate', key: 'commission_rate', sortable: true, align: 'end' },
  { title: 'Raw LOBs', key: 'raw_lobs', sortable: false },
  { title: 'Active', key: 'is_active', sortable: true, align: 'center' },
  { title: 'Actions', key: 'actions', sortable: false, align: 'center' },
]

// ── Computed ───────────────────────────────────────────────────────────────
const filtered = computed(() => {
  if (!search.value) return items.value
  const q = search.value.toLowerCase()
  return items.value.filter(
    i =>
      i.name?.toLowerCase().includes(q) ||
      i.raw_lobs?.toLowerCase().includes(q),
  )
})

const dialogTitle = computed(() => (editingId.value ? 'Edit Line of Business' : 'New Line of Business'))

// ── API helpers ────────────────────────────────────────────────────────────
async function fetchItems() {
  loading.value = true
  try {
    const { data } = await axios.get(getApiUrl('/api/line-of-business'))
    items.value = data
  } catch (e) {
    console.error('Failed to load lines of business', e)
  } finally {
    loading.value = false
  }
}

// ── Dialog open helpers ────────────────────────────────────────────────────
function openNew() {
  editingId.value = null
  form.value = { name: '', commission_rate: '', raw_lobs: '', is_active: true, business_segment: null, coverage_type: null }
  formErrors.value = {}
  dialog.value = true
}

function openEdit(item: any) {
  editingId.value = item.id
  form.value = {
    name: item.name,
    commission_rate: item.commission_rate ?? '',
    raw_lobs: item.raw_lobs ?? '',
    is_active: item.is_active,
    business_segment: item.business_segment ?? null,
    coverage_type: item.coverage_type ?? null,
  }
  formErrors.value = {}
  dialog.value = true
}

function openDelete(item: any) {
  deleteTarget.value = item
  deleteDialog.value = true
}

// ── Save ───────────────────────────────────────────────────────────────────
async function save() {
  formErrors.value = {}
  if (!form.value.name.trim()) {
    formErrors.value.name = 'Name is required.'
    return
  }

  const payload = {
    name: form.value.name.trim(),
    commission_rate: form.value.commission_rate === '' ? null : parseFloat(form.value.commission_rate),
    raw_lobs: form.value.raw_lobs.trim() || null,
    is_active: form.value.is_active,
    business_segment: form.value.business_segment || null,
    coverage_type: form.value.coverage_type || null,
  }

  saving.value = true
  try {
    if (editingId.value) {
      const { data } = await axios.put(getApiUrl(`/api/line-of-business/${editingId.value}`), payload)
      const idx = items.value.findIndex(i => i.id === editingId.value)
      if (idx !== -1) items.value[idx] = data
    } else {
      const { data } = await axios.post(getApiUrl('/api/line-of-business'), payload)
      items.value.push(data)
    }
    dialog.value = false
  } catch (e) {
    const err = e as any
    const msg = err?.response?.data?.error || err?.response?.data?.message || err?.message || err?.error || 'Save failed.'
    formErrors.value.general = msg
  } finally {
    saving.value = false
  }
}

// ── Delete ─────────────────────────────────────────────────────────────────
async function confirmDelete() {
  if (!deleteTarget.value) return
  saving.value = true
  try {
    await axios.delete(getApiUrl(`/api/line-of-business/${deleteTarget.value.id}`))
    items.value = items.value.filter(i => i.id !== deleteTarget.value.id)
    deleteDialog.value = false
    deleteTarget.value = null
  } catch (e) {
    console.error('Delete failed', e)
  } finally {
    saving.value = false
  }
}

// ── Format helpers ─────────────────────────────────────────────────────────
function formatRate(value: any) {
  if (value === null || value === undefined || value === '') return '—'
  return `${(parseFloat(value) * 100).toFixed(2)}%`
}

onMounted(fetchItems)
</script>

<template>
  <div>
    <!-- Header -->
    <VRow class="mb-4 align-center">
      <VCol>
        <h4 class="text-headline-medium font-weight-bold">Lines of Business</h4>
        <p class="text-medium-emphasis mb-0">Manage available line of business types and their default commission rates.</p>
      </VCol>
      <VCol cols="auto">
        <VBtn color="primary" prepend-icon="lucide:plus" @click="openNew">New Line of Business</VBtn>
      </VCol>
    </VRow>

    <!-- Search + Table card -->
    <VCard>
      <VCardText class="pb-0">
        <VTextField
          v-model="search"
          placeholder="Search by name or raw LOBs…"
          prepend-inner-icon="lucide:search"
          variant="outlined"
          density="compact"
          clearable
          hide-details
          style="max-width: 360px"
        />
      </VCardText>

      <VDataTable
        :headers="headers"
        :items="filtered"
        :loading="loading"
        item-value="id"
        hover
        class="text-no-wrap"
      >
        <!-- Commission rate -->
        <template #item.commission_rate="{ item }">
          {{ formatRate(item.commission_rate) }}
        </template>

        <!-- Raw LOBs -->
        <template #item.raw_lobs="{ item }">
          <span class="text-medium-emphasis text-body-small">{{ item.raw_lobs || '—' }}</span>
        </template>

        <!-- Segment chip -->
        <template #item.business_segment="{ item }">
          <VChip
            v-if="item.business_segment"
            :color="item.business_segment === 'commercial' ? 'warning' : 'info'"
            size="small"
            variant="tonal"
          >
            {{ item.business_segment === 'commercial' ? 'Commercial' : 'Personal' }}
          </VChip>
          <span v-else class="text-medium-emphasis text-body-small">—</span>
        </template>

        <!-- Coverage type chip -->
        <template #item.coverage_type="{ item }">
          <VChip
            v-if="item.coverage_type === 'auto'"
            color="blue"
            size="small"
            variant="tonal"
          >
            Auto
          </VChip>
          <VChip
            v-else-if="item.coverage_type === 'commercial'"
            color="deep-orange"
            size="small"
            variant="tonal"
          >
            Commercial
          </VChip>
          <span v-else class="text-medium-emphasis text-body-small">—</span>
        </template>

        <!-- Active chip -->
        <template #item.is_active="{ item }">
          <VChip
            :color="item.is_active ? 'success' : 'default'"
            size="small"
            variant="tonal"
          >
            {{ item.is_active ? 'Active' : 'Inactive' }}
          </VChip>
        </template>

        <!-- Actions -->
        <template #item.actions="{ item }">
          <div class="d-flex gap-1 justify-center">
            <VBtn icon variant="text" size="small" color="primary" @click="openEdit(item)">
              <VIcon>lucide:pencil</VIcon>
              <VTooltip activator="parent">Edit</VTooltip>
            </VBtn>
            <VBtn icon variant="text" size="small" color="error" @click="openDelete(item)">
              <VIcon>lucide:trash-2</VIcon>
              <VTooltip activator="parent">Delete</VTooltip>
            </VBtn>
          </div>
        </template>

        <template #no-data>
          <div class="text-center py-6 text-medium-emphasis">No lines of business found.</div>
        </template>
      </VDataTable>
    </VCard>

    <!-- Create / Edit Dialog -->
    <VDialog v-model="dialog" max-width="560" persistent>
      <VCard>
        <VCardTitle class="text-headline-small pa-4 pb-2">{{ dialogTitle }}</VCardTitle>
        <VDivider />
        <VCardText class="pa-4">
          <VAlert
            v-if="formErrors.general"
            type="error"
            density="compact"
            variant="tonal"
            class="mb-4"
          >
            {{ formErrors.general }}
          </VAlert>

          <VRow>
            <VCol cols="12">
              <VTextField
                v-model="form.name"
                label="Name *"
                variant="outlined"
                density="compact"
                :error-messages="formErrors.name"
                placeholder="e.g. Commercial General Liability"
              />
            </VCol>
            <VCol cols="12" sm="6">
              <VTextField
                v-model="form.commission_rate"
                label="Commission Rate"
                variant="outlined"
                density="compact"
                type="number"
                step="0.0001"
                min="0"
                max="1"
                placeholder="e.g. 0.1500  (= 15%)"
                hint="Enter as a decimal (0.15 = 15%)"
                persistent-hint
              />
            </VCol>
            <VCol cols="12" sm="6">
              <VSelect
                v-model="form.business_segment"
                label="Business Segment"
                :items="segmentOptions"
                variant="outlined"
                density="compact"
                clearable
                hint="Personal lines or commercial lines"
                persistent-hint
              />
            </VCol>
            <VCol cols="12" sm="6">
              <VSelect
                v-model="form.coverage_type"
                label="Coverage Form"
                :items="coverageTypeOptions"
                variant="outlined"
                density="compact"
                clearable
                hint="Which coverage form this LOB uses"
                persistent-hint
              />
            </VCol>
            <VCol cols="12" sm="6" class="d-flex align-center">
              <VSwitch
                v-model="form.is_active"
                label="Active"
                color="primary"
                hide-details
                inset
              />
            </VCol>
            <VCol cols="12">
              <VTextField
                v-model="form.raw_lobs"
                label="Raw LOBs"
                variant="outlined"
                density="compact"
                placeholder="Comma-separated raw values mapped to this LOB"
                hint="Used to match insurer statement import data"
                persistent-hint
              />
            </VCol>
          </VRow>
        </VCardText>

        <VDivider />
        <VCardActions class="pa-4">
          <VSpacer />
          <VBtn variant="text" @click="dialog = false" :disabled="saving">Cancel</VBtn>
          <VBtn color="primary" variant="elevated" @click="save" :loading="saving">Save</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>

    <!-- Delete Confirmation Dialog -->
    <VDialog v-model="deleteDialog" max-width="420">
      <VCard>
        <VCardTitle class="text-headline-small pa-4 pb-2">Delete Line of Business</VCardTitle>
        <VDivider />
        <VCardText class="pa-4">
          Are you sure you want to delete <strong>{{ deleteTarget?.name }}</strong>? This cannot be undone.
        </VCardText>
        <VDivider />
        <VCardActions class="pa-4">
          <VSpacer />
          <VBtn variant="text" @click="deleteDialog = false" :disabled="saving">Cancel</VBtn>
          <VBtn color="error" variant="elevated" @click="confirmDelete" :loading="saving">Delete</VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>

