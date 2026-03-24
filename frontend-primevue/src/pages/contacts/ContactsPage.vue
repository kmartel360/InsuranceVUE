<template>
  <div>
    <!-- Page header -->
    <div class="flex items-center justify-between mb-6">
      <h2 class="text-xl font-semibold text-surface-900 m-0">Contacts</h2>
      <Button
        label="New Contact"
        icon="pi pi-plus"
        size="small"
        @click="openNew"
      />
    </div>

    <Card>
      <template #content>
        <!-- Search -->
        <div class="mb-4">
          <IconField>
            <InputIcon class="pi pi-search" />
            <InputText
              v-model="search"
              placeholder="Search by name, city or province…"
              class="w-full"
            />
          </IconField>
        </div>

        <!-- Table -->
        <DataTable
          :value="filteredContacts"
          :loading="loading"
          paginator
          :rows="15"
          :rows-per-page-options="[15, 30, 50]"
          size="small"
          striped-rows
          sort-field="name"
          :sort-order="1"
        >
          <template #empty>
            <span v-if="search">No contacts match "{{ search }}"</span>
            <span v-else>No contacts found.</span>
          </template>
          <template #loading>Loading contacts…</template>

          <Column field="name" header="Name" sortable style="min-width: 180px">
            <template #body="{ data: row }: { data: Contact }">
              <span class="text-sm font-semibold text-surface-900">{{ row.name }}</span>
            </template>
          </Column>

          <Column header="Address" style="min-width: 200px">
            <template #body="{ data: row }: { data: Contact }">
              <span class="text-sm text-surface-700">{{ formatAddress(row) }}</span>
            </template>
          </Column>

          <Column field="city" header="City" sortable style="min-width: 120px">
            <template #body="{ data: row }: { data: Contact }">
              <span class="text-sm text-surface-700">{{ row.city ?? '—' }}</span>
            </template>
          </Column>

          <Column field="province" header="Prov." sortable style="width: 80px">
            <template #body="{ data: row }: { data: Contact }">
              <span class="text-sm text-surface-500">{{ row.province ?? '—' }}</span>
            </template>
          </Column>

          <Column field="postal_code" header="Postal" style="width: 100px">
            <template #body="{ data: row }: { data: Contact }">
              <span class="text-sm text-surface-700">{{ row.postal_code ?? '—' }}</span>
            </template>
          </Column>

          <Column header="Created" style="width: 110px">
            <template #body="{ data: row }: { data: Contact }">
              <span class="text-sm text-surface-700">{{ row.created_at ? formatDate(row.created_at) : '—' }}</span>
            </template>
          </Column>

          <!-- Actions -->
          <Column header="" style="width: 90px">
            <template #body="{ data: row }: { data: Contact }">
              <div class="flex gap-1">
                <Button
                  icon="pi pi-pencil"
                  size="small"
                  severity="secondary"
                  text
                  rounded
                  v-tooltip.top="'Edit'"
                  @click="openEdit(row)"
                />
                <Button
                  icon="pi pi-trash"
                  size="small"
                  severity="danger"
                  text
                  rounded
                  v-tooltip.top="'Delete'"
                  @click="confirmDelete(row)"
                />
              </div>
            </template>
          </Column>
        </DataTable>

        <p v-if="totalOverflow" class="text-xs text-surface-400 mt-2 m-0">
          Showing first 100 contacts. Use search to narrow results.
        </p>
      </template>
    </Card>

    <!-- Add / Edit dialog -->
    <Dialog
      v-model:visible="dialogVisible"
      :header="editingContact ? 'Edit Contact' : 'New Contact'"
      modal
      :style="{ width: '480px' }"
      @hide="resetForm"
    >
      <form @submit.prevent="submitForm" class="flex flex-col gap-4 pt-2">
        <!-- Name -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Name <span class="text-red-500">*</span>
          </label>
          <InputText
            v-model="form.name"
            placeholder="Full name or company name"
            :invalid="submitted && !form.name.trim()"
            class="w-full"
            maxlength="256"
          />
          <small v-if="submitted && !form.name.trim()" class="text-red-500">
            Name is required.
          </small>
        </div>

        <!-- Address 1 -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Address Line 1</label>
          <AddressAutocomplete
            v-model="form.address1"
            @address-selected="fillAddress"
          />
        </div>

        <!-- Address 2 -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Address Line 2</label>
          <InputText
            v-model="form.address2"
            placeholder="Suite, unit, etc."
            class="w-full"
            maxlength="512"
          />
        </div>

        <!-- City / Province row -->
        <div class="grid grid-cols-2 gap-3">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">City</label>
            <InputText
              v-model="form.city"
              placeholder="City"
              class="w-full"
              maxlength="128"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
              Province
              <span class="text-surface-400 text-xs font-normal normal-case tracking-normal">(2 chars)</span>
            </label>
            <InputText
              v-model="form.province"
              placeholder="ON"
              class="w-full"
              maxlength="2"
              :invalid="submitted && (form.province?.length ?? 0) > 2"
            />
            <small v-if="submitted && (form.province?.length ?? 0) > 2" class="text-red-500">
              Max 2 characters.
            </small>
          </div>
        </div>

        <!-- Postal code -->
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Postal Code</label>
          <InputText
            v-model="form.postal_code"
            placeholder="A1B 2C3"
            class="w-full"
            maxlength="32"
          />
        </div>
      </form>

      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="dialogVisible = false" />
        <Button
          :label="editingContact ? 'Save Changes' : 'Create Contact'"
          icon="pi pi-check"
          :loading="saving"
          @click="submitForm"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useToast } from 'primevue/usetoast'
import { useConfirm } from 'primevue/useconfirm'
import Button from 'primevue/button'
import Card from 'primevue/card'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Dialog from 'primevue/dialog'
import { contactsApi, type Contact, type ContactPayload } from '@/services/contactsApi'
import AddressAutocomplete from '@/components/ui/AddressAutocomplete.vue'

// ─── State ───────────────────────────────────────────────────────────────────

const toast = useToast()
const confirm = useConfirm()

const contacts = ref<Contact[]>([])
const loading = ref(false)
const totalOverflow = ref(false)

const search = ref('')

// ─── Derived ─────────────────────────────────────────────────────────────────

const filteredContacts = computed(() => {
  const q = search.value.trim().toLowerCase()
  if (!q) return contacts.value
  return contacts.value.filter(
    (c) =>
      c.name.toLowerCase().includes(q) ||
      c.city?.toLowerCase().includes(q) ||
      c.province?.toLowerCase().includes(q) ||
      c.postal_code?.toLowerCase().includes(q),
  )
})

// ─── Load ─────────────────────────────────────────────────────────────────────

async function loadContacts() {
  loading.value = true
  try {
    const result = await contactsApi.list({ page: 1, per_page: 100 })
    contacts.value = result.data
    totalOverflow.value = result.pagination.total > 100
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to load contacts.', life: 4000 })
  } finally {
    loading.value = false
  }
}

onMounted(loadContacts)

// ─── Dialog / form ───────────────────────────────────────────────────────────

const dialogVisible = ref(false)
const editingContact = ref<Contact | null>(null)
const saving = ref(false)
const submitted = ref(false)

const emptyForm = (): ContactPayload => ({
  name: '',
  address1: null,
  address2: null,
  city: null,
  province: null,
  postal_code: null,
})

const form = ref<ContactPayload>(emptyForm())

function openNew() {
  editingContact.value = null
  form.value = emptyForm()
  submitted.value = false
  dialogVisible.value = true
}

function openEdit(contact: Contact) {
  editingContact.value = contact
  form.value = {
    name: contact.name,
    address1: contact.address1,
    address2: contact.address2,
    city: contact.city,
    province: contact.province,
    postal_code: contact.postal_code,
  }
  submitted.value = false
  dialogVisible.value = true
}

function resetForm() {
  editingContact.value = null
  form.value = emptyForm()
  submitted.value = false
}

function isFormValid() {
  return form.value.name.trim().length > 0 && (form.value.province?.length ?? 0) <= 2
}

function fillAddress(d: { street: string; city: string; province: string; postalCode: string }) {
  form.value.address1    = d.street
  form.value.city        = d.city
  form.value.province    = d.province
  form.value.postal_code = d.postalCode
}

async function submitForm() {
  submitted.value = true
  if (!isFormValid()) return

  // Trim province to uppercase and null-out empty strings
  const payload: ContactPayload = {
    name: form.value.name.trim(),
    address1: form.value.address1?.trim() || null,
    address2: form.value.address2?.trim() || null,
    city: form.value.city?.trim() || null,
    province: form.value.province?.trim().toUpperCase() || null,
    postal_code: form.value.postal_code?.trim() || null,
  }

  saving.value = true
  try {
    if (editingContact.value) {
      const updated = await contactsApi.update(editingContact.value.id, payload)
      const idx = contacts.value.findIndex((c) => c.id === editingContact.value!.id)
      if (idx !== -1) contacts.value[idx] = updated
      toast.add({ severity: 'success', summary: 'Saved', detail: 'Contact updated.', life: 3000 })
    } else {
      const created = await contactsApi.create(payload)
      contacts.value.push(created)
      toast.add({ severity: 'success', summary: 'Created', detail: 'Contact added.', life: 3000 })
    }
    dialogVisible.value = false
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to save contact.', life: 4000 })
  } finally {
    saving.value = false
  }
}

// ─── Delete ───────────────────────────────────────────────────────────────────

function confirmDelete(contact: Contact) {
  confirm.require({
    message: `Delete "${contact.name}"? This cannot be undone.`,
    header: 'Delete Contact',
    icon: 'pi pi-exclamation-triangle',
    acceptProps: { severity: 'danger' },
    acceptLabel: 'Delete',
    rejectLabel: 'Cancel',
    accept: () => deleteContact(contact),
  })
}

async function deleteContact(contact: Contact) {
  try {
    await contactsApi.delete(contact.id)
    contacts.value = contacts.value.filter((c) => c.id !== contact.id)
    toast.add({ severity: 'success', summary: 'Deleted', detail: `"${contact.name}" removed.`, life: 3000 })
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to delete contact.', life: 4000 })
  }
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function formatAddress(c: Contact): string {
  const parts = [c.address1, c.address2].filter(Boolean)
  return parts.join(', ') || '—'
}

function formatDate(dateStr: string): string {
  try {
    const d = dateStr.includes('T') ? new Date(dateStr) : new Date(dateStr + 'T00:00:00')
    return d.toLocaleDateString('en-CA', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    })
  } catch {
    return dateStr
  }
}
</script>
