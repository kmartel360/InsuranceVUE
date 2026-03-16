<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import organizationsApi from '@/services/organizationsApi'

const router = useRouter()
const route = useRoute()
const branchId = computed(() => parseInt(route.params.id as string, 10))

// ─────────────────────────── Types ────────────────────────────────────────
interface BranchUser {
  id: number; username: string; email: string
  first_name: string; last_name: string; role: string; is_active: boolean
}

interface BrokerageAgreement {
  id: number; transaction_type: 'NBS' | 'RWL'; brokerage_percentage: number
  branch_percentage: number; effective_date: string; end_date: string | null
  is_active: boolean; notes: string
}

interface UserAgreement {
  id: number; user_id: number; transaction_type: 'NBS' | 'RWL'
  user_percentage: number; effective_date: string; end_date: string | null
  is_active: boolean; notes: string
  user: { id: number; username: string; first_name: string; last_name: string; email: string }
}

interface UnassignedUser {
  id: number; username: string; full_name: string; email: string
}

// ─────────────────────────── State ────────────────────────────────────────
const loading = ref(false)
const branch = ref<any>(null)
const brokerage = ref<any>(null)
const users = ref<BranchUser[]>([])
const stats = ref<any>(null)
const brokerageAgreements = ref<BrokerageAgreement[]>([])
const userAgreements = ref<UserAgreement[]>([])

// Snackbar
const snackbar = ref({ show: false, message: '', color: 'success' })

function showSnack(message: string, color = 'success') {
  snackbar.value = { show: true, message, color }
}

// ─────────────────────────── Edit Branch ──────────────────────────────────
const editDialog = ref(false)
const saving = ref(false)
const editForm = ref({
  name: '', address1: '', address2: '', city: '', province: '',
  postal_code: '', phone: '', email: '', is_active: true,
})

function openEditDialog() {
  if (!branch.value) return
  Object.assign(editForm.value, {
    name: branch.value.name || '',
    address1: branch.value.address1 || '',
    address2: branch.value.address2 || '',
    city: branch.value.city || '',
    province: branch.value.province || '',
    postal_code: branch.value.postal_code || '',
    phone: branch.value.phone || '',
    email: branch.value.email || '',
    is_active: branch.value.is_active !== false,
  })
  editDialog.value = true
}

async function saveBranch() {
  saving.value = true
  try {
    const res = await organizationsApi.updateBranch(branchId.value, editForm.value)
    if (res.success) {
      branch.value = res.branch
      editDialog.value = false
      showSnack('Branch updated')
    } else {
      showSnack(res.error || 'Update failed', 'error')
    }
  } catch (e: any) {
    showSnack(e.response?.data?.error || 'Update failed', 'error')
  } finally {
    saving.value = false
  }
}

// ─────────────────────────── Delete Branch ───────────────────────────────
const deleteDialog = ref(false)
const deleting = ref(false)

async function deleteBranch() {
  deleting.value = true
  try {
    const res = await organizationsApi.deleteBranch(branchId.value)
    if (res.success) {
      router.push('/admin/organizations/branches')
    } else {
    showSnack(res.error || res.message || 'Delete failed', 'error')
    }
  } catch (e: any) {
    showSnack(e.response?.data?.error || 'Delete failed', 'error')
  } finally {
    deleting.value = false
    deleteDialog.value = false
  }
}

// ─────────────── Brokerage Agreement Dialog ───────────────────────────────
const brokerageDialog = ref(false)
const editingBrokerageAgreement = ref<BrokerageAgreement | null>(null)
const savingBrokerage = ref(false)
const brokerageForm = ref({
  transaction_type: 'NBS' as 'NBS' | 'RWL',
  brokerage_percentage: 0,
  effective_date: new Date().toISOString().slice(0, 10),
  end_date: '',
  notes: '',
})

function openAddBrokerageAgreement() {
  editingBrokerageAgreement.value = null
  Object.assign(brokerageForm.value, {
    transaction_type: 'NBS',
    brokerage_percentage: 0,
    effective_date: new Date().toISOString().slice(0, 10),
    end_date: '',
    notes: '',
  })
  brokerageDialog.value = true
}

function openEditBrokerageAgreement(agr: BrokerageAgreement) {
  editingBrokerageAgreement.value = agr
  Object.assign(brokerageForm.value, {
    transaction_type: agr.transaction_type,
    brokerage_percentage: agr.brokerage_percentage,
    effective_date: agr.effective_date,
    end_date: agr.end_date || '',
    notes: agr.notes || '',
  })
  brokerageDialog.value = true
}

async function saveBrokerageAgreement() {
  savingBrokerage.value = true
  try {
    const payload: any = { ...brokerageForm.value, end_date: brokerageForm.value.end_date || null }
    let res: any
    if (editingBrokerageAgreement.value) {
      res = await organizationsApi.updateBranchBrokerageAgreement(
        branchId.value, editingBrokerageAgreement.value.id, payload
      )
    } else {
      res = await organizationsApi.createBranchBrokerageAgreement(branchId.value, payload)
    }
    if (res.success) {
      brokerageDialog.value = false
      showSnack('Agreement saved')
      await loadData()
    } else {
      showSnack(res.error || 'Save failed', 'error')
    }
  } catch (e: any) {
    showSnack(e.response?.data?.error || 'Save failed', 'error')
  } finally {
    savingBrokerage.value = false
  }
}

async function deactivateBrokerageAgreement(agr: BrokerageAgreement) {
  if (!confirm(`Deactivate ${agr.transaction_type} agreement?`)) return
  try {
    const res = await organizationsApi.deleteBranchBrokerageAgreement(branchId.value, agr.id)
    if (res.success) { showSnack('Agreement deactivated'); await loadData() }
    else showSnack(res.error || 'Failed', 'error')
  } catch (e: any) { showSnack(e.response?.data?.error || 'Failed', 'error') }
}

// ─────────────── Commission Split Computed ────────────────────────────────
const currentNbsBrokeragePct = computed(() => {
  const a = brokerageAgreements.value.find(x => x.transaction_type === 'NBS' && x.is_active)
  return a ? a.brokerage_percentage : 0
})
const currentRwlBrokeragePct = computed(() => {
  const a = brokerageAgreements.value.find(x => x.transaction_type === 'RWL' && x.is_active)
  return a ? a.brokerage_percentage : 0
})

function userTotalForType(type: 'NBS' | 'RWL', excludeAgrId?: number) {
  return userAgreements.value
    .filter(a => a.transaction_type === type && a.is_active && a.id !== excludeAgrId)
    .reduce((s, a) => s + a.user_percentage, 0)
}

const nbsBranchPct = computed(() =>
  Math.max(0, 100 - currentNbsBrokeragePct.value - userTotalForType('NBS'))
)
const rwlBranchPct = computed(() =>
  Math.max(0, 100 - currentRwlBrokeragePct.value - userTotalForType('RWL'))
)


// ─────────────── Assign User Dialog ───────────────────────────────────────
const assignDialog = ref(false)
const unassignedUsers = ref<UnassignedUser[]>([])
const selectedUnassignedUserId = ref<number | null>(null)
const assigning = ref(false)

async function openAssignDialog() {
  try {
    const res = await organizationsApi.getUnassignedUsers()
    unassignedUsers.value = res.users || []
  } catch { unassignedUsers.value = [] }
  selectedUnassignedUserId.value = null
  assignDialog.value = true
}

async function assignUser() {
  if (!selectedUnassignedUserId.value) return
  assigning.value = true
  try {
    const res = await organizationsApi.assignUserToBranch(branchId.value, selectedUnassignedUserId.value)
    if (res.success) {
      assignDialog.value = false; showSnack('User assigned to branch'); await loadData()
    } else {
      showSnack(res.error || 'Failed', 'error')
    }
  } catch (e: any) {
    showSnack(e.response?.data?.error || 'Failed', 'error')
  } finally {
    assigning.value = false
  }
}

async function removeUser(user: BranchUser) {
  if (!confirm(`Remove ${user.username} from this branch?`)) return
  try {
    const res = await organizationsApi.removeUserFromBranch(branchId.value, user.id)
    if (res.success) { showSnack('User removed from branch'); await loadData() }
    else showSnack(res.error || 'Failed', 'error')
  } catch (e: any) { showSnack(e.response?.data?.error || 'Failed', 'error') }
}

// ─────────────── Helpers ──────────────────────────────────────────────────
function userName(u: { full_name?: string; first_name?: string; last_name?: string; username: string }) {
  if (u.full_name) return u.full_name
  return `${u.first_name || ''} ${u.last_name || ''}`.trim() || u.username
}
function formatPct(v: number) { return `${Number(v).toFixed(2)}%` }
const roleColors: Record<string, string> = {
  Admin: 'error', Manager: 'warning', Agent: 'primary', Staff: 'info',
}

// ─────────────── Data loading ─────────────────────────────────────────────
async function loadData() {
  loading.value = true
  try {
    const res = await organizationsApi.getBranch(branchId.value)
    if (res.success) {
      branch.value = res.branch
      brokerage.value = res.brokerage
      users.value = res.users || []
      stats.value = res.stats || {}
      brokerageAgreements.value = res.brokerage_agreements || []
      userAgreements.value = res.user_agreements || []
    }
  } catch (e: any) {
    showSnack(e.response?.data?.error || 'Failed to load branch', 'error')
  } finally {
    loading.value = false
  }
}

onMounted(loadData)
</script>

<template>
  <v-container fluid class="pa-6">
    <v-row v-if="loading">
      <v-col class="text-center py-12">
        <v-progress-circular indeterminate color="primary" size="48" />
      </v-col>
    </v-row>

    <template v-else-if="branch">
      <!-- Header -->
      <v-row class="mb-4 align-center">
        <v-col>
          <div class="d-flex align-center ga-3">
            <v-btn icon variant="text" @click="router.back()">
              <v-icon>mdi-arrow-left</v-icon>
            </v-btn>
            <div>
              <h1 class="text-headline-medium font-weight-bold">{{ branch.name }}</h1>
              <div class="text-body-medium text-medium-emphasis">
                {{ brokerage?.name }}
                <v-chip size="x-small" :color="branch.is_active ? 'success' : 'error'" label class="ml-2">
                  {{ branch.is_active ? 'Active' : 'Inactive' }}
                </v-chip>
              </div>
            </div>
          </div>
        </v-col>
        <v-col cols="auto">
          <v-btn color="primary" prepend-icon="mdi-pencil" @click="openEditDialog" class="mr-2">Edit Branch</v-btn>
          <v-btn color="error" variant="outlined" prepend-icon="mdi-delete" @click="deleteDialog = true">Delete Branch</v-btn>
        </v-col>
      </v-row>

      <!-- Stats -->
      <v-row class="mb-4">
        <v-col cols="6" md="3">
          <v-card rounded="lg" variant="tonal" color="primary">
            <v-card-text class="text-center">
              <div class="text-headline-large font-weight-bold">{{ stats?.total_users ?? 0 }}</div>
              <div class="text-body-small">Total Users</div>
            </v-card-text>
          </v-card>
        </v-col>
        <v-col cols="6" md="3">
          <v-card rounded="lg" variant="tonal" color="success">
            <v-card-text class="text-center">
              <div class="text-headline-large font-weight-bold">{{ stats?.active_users ?? 0 }}</div>
              <div class="text-body-small">Active Users</div>
            </v-card-text>
          </v-card>
        </v-col>
        <v-col cols="6" md="3">
          <v-card rounded="lg" variant="tonal" color="info">
            <v-card-text class="text-center">
              <div class="text-headline-large font-weight-bold">{{ stats?.total_policies ?? 0 }}</div>
              <div class="text-body-small">Policies</div>
            </v-card-text>
          </v-card>
        </v-col>
        <v-col cols="6" md="3">
          <v-card rounded="lg" variant="tonal" color="warning">
            <v-card-text class="text-center">
              <div class="text-headline-large font-weight-bold">${{ Number(stats?.monthly_premium ?? 0).toLocaleString() }}</div>
              <div class="text-body-small">Monthly Premium</div>
            </v-card-text>
          </v-card>
        </v-col>
      </v-row>

      <!-- Commission Split Summary -->
      <v-card rounded="lg" class="mb-4">
        <v-card-title class="pa-4 pb-2">
          <v-icon class="mr-2" color="primary">mdi-percent</v-icon>Commission Split Summary
        </v-card-title>
        <v-card-text>
          <v-row>
            <v-col cols="12" md="6">
              <div class="text-label-large mb-2 font-weight-bold">NBS</div>
              <div class="d-flex align-center ga-2 flex-wrap">
                <v-chip color="error" label size="small">Brokerage: {{ formatPct(currentNbsBrokeragePct) }}</v-chip>
                <v-chip color="primary" label size="small">Users: {{ formatPct(userTotalForType('NBS')) }}</v-chip>
                <v-chip color="success" label size="small">Branch Retains: {{ formatPct(nbsBranchPct) }}</v-chip>
              </div>
            </v-col>
            <v-col cols="12" md="6">
              <div class="text-label-large mb-2 font-weight-bold">RWL (renewal)</div>
              <div class="d-flex align-center ga-2 flex-wrap">
                <v-chip color="error" label size="small">Brokerage: {{ formatPct(currentRwlBrokeragePct) }}</v-chip>
                <v-chip color="primary" label size="small">Users: {{ formatPct(userTotalForType('RWL')) }}</v-chip>
                <v-chip color="success" label size="small">Branch Retains: {{ formatPct(rwlBranchPct) }}</v-chip>
              </div>
            </v-col>
          </v-row>
          <v-alert
            v-if="brokerageAgreements.filter(a => a.is_active).length < 2"
            type="warning" variant="tonal" density="compact" class="mt-3"
          >
            Missing active brokerage agreement(s). Set both NBS and RWL rates below.
          </v-alert>
        </v-card-text>
      </v-card>

      <!-- Brokerage-Branch Agreements -->
      <v-card rounded="lg" class="mb-4">
        <v-card-title class="pa-4 pb-2 d-flex align-center">
          <v-icon class="mr-2" color="primary">mdi-handshake</v-icon>Brokerage Agreements
          <v-spacer />
          <v-btn size="small" color="primary" prepend-icon="mdi-plus" @click="openAddBrokerageAgreement">
            Add Agreement
          </v-btn>
        </v-card-title>
        <v-data-table
          :items="brokerageAgreements"
          :headers="[
            { title: 'Type', key: 'transaction_type', width: 90 },
            { title: 'Brokerage %', key: 'brokerage_percentage', align: 'end' },
            { title: 'Branch %', key: 'branch_percentage', align: 'end' },
            { title: 'Effective', key: 'effective_date' },
            { title: 'End Date', key: 'end_date' },
            { title: 'Status', key: 'is_active', align: 'center' },
            { title: 'Notes', key: 'notes' },
            { title: '', key: 'actions', sortable: false, align: 'end', width: 80 },
          ]"
          density="compact"
          hide-default-footer
          :items-per-page="-1"
        >
          <template #item.transaction_type="{ item }">
            <v-chip size="x-small" :color="item.transaction_type === 'NBS' ? 'primary' : 'secondary'" label>
              {{ item.transaction_type }}
            </v-chip>
          </template>
          <template #item.brokerage_percentage="{ item }">{{ formatPct(item.brokerage_percentage) }}</template>
          <template #item.branch_percentage="{ item }">{{ formatPct(item.branch_percentage) }}</template>
          <template #item.end_date="{ item }">{{ item.end_date || '—' }}</template>
          <template #item.is_active="{ item }">
            <v-chip size="x-small" :color="item.is_active ? 'success' : 'default'" label>
              {{ item.is_active ? 'Active' : 'Inactive' }}
            </v-chip>
          </template>
          <template #item.actions="{ item }">
            <v-btn icon size="x-small" variant="text" @click="openEditBrokerageAgreement(item)">
              <v-icon size="small">mdi-pencil</v-icon>
            </v-btn>
            <v-btn icon size="x-small" variant="text" color="error" :disabled="!item.is_active"
              @click="deactivateBrokerageAgreement(item)">
              <v-icon size="small">mdi-cancel</v-icon>
            </v-btn>
          </template>
          <template #no-data>
            <div class="text-center py-4 text-medium-emphasis">No agreements yet — add NBS and RWL rates above</div>
          </template>
        </v-data-table>
      </v-card>

      <!-- Assigned Users -->
      <v-card rounded="lg">
        <v-card-title class="pa-4 pb-2 d-flex align-center">
          <v-icon class="mr-2" color="primary">mdi-account-group</v-icon>Assigned Users
          <v-spacer />
          <v-btn size="small" color="primary" prepend-icon="mdi-account-plus" @click="openAssignDialog">
            Assign User
          </v-btn>
        </v-card-title>
        <v-list v-if="users.length" density="compact">
          <v-list-item
            v-for="u in users" :key="u.id" :subtitle="u.email"
            link
            @click="router.push({ path: '/admin/user-management/' + u.id + '/edit', query: { back: 'branch', branchId: branchId } })"
          >
            <template #title>
              {{ userName(u) }}
              <v-chip size="x-small" :color="roleColors[u.role] || 'default'" label class="ml-2">{{ u.role }}</v-chip>
              <v-chip v-if="!u.is_active" size="x-small" color="error" label class="ml-1">Inactive</v-chip>
            </template>
            <template #append>
              <v-btn icon size="x-small" variant="text" color="error" @click.stop="removeUser(u)">
                <v-icon size="small">mdi-account-remove</v-icon>
              </v-btn>
            </template>
          </v-list-item>
        </v-list>
        <div v-else class="pa-6 text-center text-medium-emphasis">No users assigned to this branch</div>
      </v-card>
    </template>

    <!-- Edit Branch Dialog -->
    <v-dialog v-model="editDialog" max-width="600" persistent>
      <v-card rounded="lg">
        <v-card-title class="pa-4">Edit Branch</v-card-title>
        <v-card-text>
          <v-row density="compact">
            <v-col cols="12">
              <v-text-field v-model="editForm.name" label="Branch Name" density="compact" variant="outlined" />
            </v-col>
            <v-col cols="12">
              <v-text-field v-model="editForm.address1" label="Address Line 1" density="compact" variant="outlined" />
            </v-col>
            <v-col cols="12">
              <v-text-field v-model="editForm.address2" label="Address Line 2" density="compact" variant="outlined" />
            </v-col>
            <v-col cols="12" sm="5">
              <v-text-field v-model="editForm.city" label="City" density="compact" variant="outlined" />
            </v-col>
            <v-col cols="6" sm="3">
              <v-text-field v-model="editForm.province" label="Province" density="compact" variant="outlined" />
            </v-col>
            <v-col cols="6" sm="4">
              <v-text-field v-model="editForm.postal_code" label="Postal Code" density="compact" variant="outlined" />
            </v-col>
            <v-col cols="12" sm="6">
              <v-text-field v-model="editForm.phone" label="Phone" density="compact" variant="outlined" />
            </v-col>
            <v-col cols="12" sm="6">
              <v-text-field v-model="editForm.email" label="Email" density="compact" variant="outlined" />
            </v-col>
            <v-col cols="12">
              <v-switch v-model="editForm.is_active" label="Active" color="success" density="compact" hide-details />
            </v-col>
          </v-row>
        </v-card-text>
        <v-card-actions class="pa-4">
          <v-spacer />
          <v-btn variant="text" @click="editDialog = false">Cancel</v-btn>
          <v-btn color="primary" :loading="saving" @click="saveBranch">Save</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Brokerage Agreement Dialog -->
    <v-dialog v-model="brokerageDialog" max-width="480" persistent>
      <v-card rounded="lg">
        <v-card-title class="pa-4">
          {{ editingBrokerageAgreement ? 'Edit' : 'Add' }} Brokerage Agreement
        </v-card-title>
        <v-card-text>
          <v-row density="compact">
            <v-col cols="12">
              <v-select v-model="brokerageForm.transaction_type" :items="['NBS', 'RWL']"
                label="Transaction Type" density="compact" variant="outlined"
                hint="END/CHG/CAN inherit the NBS rate" persistent-hint />
            </v-col>
            <v-col cols="12">
              <v-text-field v-model.number="brokerageForm.brokerage_percentage"
                label="Brokerage % (0–100)" type="number" min="0" max="100" step="0.01"
                density="compact" variant="outlined"
                :hint="`Branch retains ${(100 - (brokerageForm.brokerage_percentage || 0)).toFixed(2)}% before user agreements`"
                persistent-hint />
            </v-col>
            <v-col cols="12">
              <v-text-field v-model="brokerageForm.effective_date" label="Effective Date"
                type="date" density="compact" variant="outlined" />
            </v-col>
            <v-col cols="12">
              <v-text-field v-model="brokerageForm.end_date" label="End Date (optional)"
                type="date" density="compact" variant="outlined" />
            </v-col>
            <v-col cols="12">
              <v-textarea v-model="brokerageForm.notes" label="Notes" rows="2" density="compact" variant="outlined" />
            </v-col>
          </v-row>
        </v-card-text>
        <v-card-actions class="pa-4">
          <v-spacer />
          <v-btn variant="text" @click="brokerageDialog = false">Cancel</v-btn>
          <v-btn color="primary" :loading="savingBrokerage" @click="saveBrokerageAgreement">Save</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Assign User Dialog -->
    <v-dialog v-model="assignDialog" max-width="440" persistent>
      <v-card rounded="lg">
        <v-card-title class="pa-4">Assign User to Branch</v-card-title>
        <v-card-text>
          <v-select
            v-model="selectedUnassignedUserId"
            :items="unassignedUsers.map(u => ({ title: u.full_name + ' (' + u.email + ')', value: u.id }))"
            label="Select User" density="compact" variant="outlined"
            no-data-text="No unassigned users available"
          />
        </v-card-text>
        <v-card-actions class="pa-4">
          <v-spacer />
          <v-btn variant="text" @click="assignDialog = false">Cancel</v-btn>
          <v-btn color="primary" :loading="assigning" :disabled="!selectedUnassignedUserId" @click="assignUser">
            Assign
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Delete Branch Confirmation Dialog -->
    <v-dialog v-model="deleteDialog" max-width="480">
      <v-card>
        <v-card-title class="pa-4">Delete Branch?</v-card-title>
        <v-card-text>
          <p>Are you sure you want to delete <strong>{{ branch?.name }}</strong>?</p>
          <p class="text-body-medium text-medium-emphasis mt-2">
            This action cannot be undone. The branch must have no users, policies, or child branches to be deleted.
          </p>
        </v-card-text>
        <v-card-actions class="pa-4">
          <v-spacer />
          <v-btn variant="text" @click="deleteDialog = false">Cancel</v-btn>
          <v-btn color="error" :loading="deleting" @click="deleteBranch">Delete</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Snackbar -->
    <v-snackbar v-model="snackbar.show" :color="snackbar.color" location="bottom right" :timeout="3000">
      {{ snackbar.message }}
    </v-snackbar>
  </v-container>
</template>
