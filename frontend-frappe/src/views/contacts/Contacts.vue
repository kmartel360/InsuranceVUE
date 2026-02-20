<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { DialogDescription } from 'reka-ui'
import axios from '@/config/api'

interface Contact {
  id?: number
  name: string
  address1?: string
  address2?: string
  city?: string
  province?: string
  postal_code?: string
  created_at?: string
}

const loading = ref(false)
const contacts = ref<Contact[]>([])
const search = ref('')
const successMsg = ref('')
const errorMsg = ref('')

// Dialogs
const showEditDialog = ref(false)
const showDeleteDialog = ref(false)
const saving = ref(false)
const deleting = ref(false)

const blank = (): Contact => ({ name: '', address1: '', address2: '', city: '', province: '', postal_code: '' })
const edited = ref<Contact>(blank())
const toDelete = ref<Contact | null>(null)

const filtered = computed(() => {
  if (!search.value) return contacts.value
  const q = search.value.toLowerCase()
  return contacts.value.filter(c =>
    c.name?.toLowerCase().includes(q) ||
    c.city?.toLowerCase().includes(q) ||
    c.province?.toLowerCase().includes(q)
  )
})

async function loadContacts() {
  loading.value = true
  try {
    const res = await axios.get('/api/contacts')
    const raw = Array.isArray(res.data) ? res.data : (res.data.data ?? [])
    contacts.value = [...raw].sort((a: Contact, b: Contact) =>
      (a.name ?? '').toLowerCase().localeCompare((b.name ?? '').toLowerCase())
    )
  } catch (e) {
    console.error('Error loading contacts:', e)
  } finally {
    loading.value = false
  }
}

function openNew() {
  edited.value = blank()
  errorMsg.value = ''
  showEditDialog.value = true
}

function openEdit(c: Contact) {
  edited.value = { ...c }
  errorMsg.value = ''
  showEditDialog.value = true
}

function openDelete(c: Contact) {
  toDelete.value = c
  showDeleteDialog.value = true
}

async function save() {
  errorMsg.value = ''
  if (!edited.value.name?.trim()) { errorMsg.value = 'Name is required'; return }
  if (edited.value.province && edited.value.province.length > 2) { errorMsg.value = 'Province must be 2 characters'; return }
  saving.value = true
  try {
    const { id, created_at, ...payload } = edited.value
    if (id) {
      await axios.put(`/api/contacts/${id}`, payload)
    } else {
      await axios.post('/api/contacts', payload)
    }
    showEditDialog.value = false
    flash(id ? 'Contact updated' : 'Contact created')
    await loadContacts()
  } catch (e: any) {
    const d = e.response?.data
    errorMsg.value = typeof d === 'object'
      ? Object.entries(d).map(([k, v]) => `${k}: ${v}`).join('; ')
      : 'Failed to save contact'
  } finally {
    saving.value = false
  }
}

async function confirmDelete() {
  deleting.value = true
  try {
    await axios.delete(`/api/contacts/${toDelete.value?.id}`)
    showDeleteDialog.value = false
    flash('Contact deleted')
    await loadContacts()
  } catch (e: any) {
    errorMsg.value = e.response?.data?.error ?? 'Failed to delete'
    showDeleteDialog.value = false
  } finally {
    deleting.value = false
  }
}

function flash(msg: string) {
  successMsg.value = msg
  setTimeout(() => { successMsg.value = '' }, 3000)
}

onMounted(loadContacts)
</script>

<template>
  <div class="space-y-5">
    <!-- Page header -->
    <div class="flex items-start justify-between">
      <div>
        <h1 class="text-xl font-semibold text-gray-900">Contacts</h1>
        <p class="text-sm text-gray-500 mt-0.5">Manage your address book entries</p>
      </div>
      <Button variant="solid" theme="blue" @click="openNew">
        <template #prefix>
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
          </svg>
        </template>
        New Contact
      </Button>
    </div>

    <!-- Success / error banners -->
    <div v-if="successMsg" class="flex items-center gap-2 p-3 bg-green-50 border border-green-200 rounded-lg text-sm text-green-700">
      <svg class="w-4 h-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="m4.5 12.75 6 6 9-13.5" /></svg>
      {{ successMsg }}
    </div>
    <div v-if="errorMsg && !showEditDialog && !showDeleteDialog" class="flex items-center gap-2 p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">
      <svg class="w-4 h-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126ZM12 15.75h.007v.008H12v-.008Z" /></svg>
      {{ errorMsg }}
    </div>

    <!-- Table card -->
    <div class="bg-white rounded-xl border border-gray-200 overflow-hidden">
      <!-- Search bar -->
      <div class="px-5 py-3 border-b border-gray-100 flex items-center gap-3">
        <svg class="w-4 h-4 text-gray-400 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path stroke-linecap="round" stroke-linejoin="round" d="m21 21-5.197-5.197m0 0A7.5 7.5 0 1 0 5.196 5.196a7.5 7.5 0 0 0 10.607 10.607Z" />
        </svg>
        <input
          v-model="search"
          type="search"
          placeholder="Search by name, city, or province…"
          class="flex-1 text-sm bg-transparent focus:outline-none text-gray-700 placeholder-gray-400"
        />
        <Badge v-if="!loading" theme="gray">{{ filtered.length }}</Badge>
      </div>

      <!-- Loading -->
      <div v-if="loading" class="flex items-center justify-center py-12">
        <Spinner class="w-6 h-6 text-blue-600" />
      </div>

      <!-- Empty -->
      <div v-else-if="filtered.length === 0" class="text-center py-12 text-sm text-gray-500">
        {{ search ? 'No contacts match your search' : 'No contacts yet — click New Contact to add one' }}
      </div>

      <!-- Table -->
      <table v-else class="w-full text-sm">
        <thead class="bg-gray-50 border-b border-gray-100">
          <tr class="text-xs text-gray-500 uppercase tracking-wide">
            <th class="text-left px-5 py-2.5 font-medium">Name</th>
            <th class="text-left px-5 py-2.5 font-medium">City</th>
            <th class="text-left px-5 py-2.5 font-medium">Province</th>
            <th class="text-left px-5 py-2.5 font-medium">Postal Code</th>
            <th class="px-5 py-2.5" />
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-50">
          <tr v-for="contact in filtered" :key="contact.id" class="hover:bg-gray-50 transition-colors">
            <td class="px-5 py-3 font-medium text-gray-900">{{ contact.name }}</td>
            <td class="px-5 py-3 text-gray-600">{{ contact.city || '—' }}</td>
            <td class="px-5 py-3">
              <Badge v-if="contact.province" theme="gray">{{ contact.province }}</Badge>
              <span v-else class="text-gray-400">—</span>
            </td>
            <td class="px-5 py-3 text-gray-600">{{ contact.postal_code || '—' }}</td>
            <td class="px-5 py-3 text-right">
              <div class="flex items-center justify-end gap-1">
                <button
                  class="p-1.5 rounded-md text-gray-400 hover:text-blue-600 hover:bg-blue-50 transition-colors"
                  title="Edit"
                  @click="openEdit(contact)"
                >
                  <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                    <path stroke-linecap="round" stroke-linejoin="round" d="m16.862 4.487 1.687-1.688a1.875 1.875 0 1 1 2.652 2.652L10.582 16.07a4.5 4.5 0 0 1-1.897 1.13L6 18l.8-2.685a4.5 4.5 0 0 1 1.13-1.897l8.932-8.931Zm0 0L19.5 7.125" />
                  </svg>
                </button>
                <button
                  class="p-1.5 rounded-md text-gray-400 hover:text-red-600 hover:bg-red-50 transition-colors"
                  title="Delete"
                  @click="openDelete(contact)"
                >
                  <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                    <path stroke-linecap="round" stroke-linejoin="round" d="m14.74 9-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 0 1-2.244 2.077H8.084a2.25 2.25 0 0 1-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 0 0-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 0 1 3.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 0 0-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 0 0-7.5 0" />
                  </svg>
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Edit / Create Dialog -->
    <Dialog
      v-model="showEditDialog"
      :options="{ title: edited.id ? 'Edit Contact' : 'New Contact', size: 'md' }"
    >
      <template #body-content>
        <DialogDescription class="sr-only">Fill in the contact fields below</DialogDescription>
        <div class="space-y-3">
          <div v-if="errorMsg" class="p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">
            {{ errorMsg }}
          </div>

          <div>
            <label class="block text-xs font-medium text-gray-700 mb-1">Name <span class="text-red-500">*</span></label>
            <input
              v-model="edited.name"
              type="text"
              placeholder="Full name"
              class="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
            />
          </div>

          <div>
            <label class="block text-xs font-medium text-gray-700 mb-1">Address Line 1</label>
            <input
              v-model="edited.address1"
              type="text"
              class="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
            />
          </div>

          <div>
            <label class="block text-xs font-medium text-gray-700 mb-1">Address Line 2</label>
            <input
              v-model="edited.address2"
              type="text"
              class="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
            />
          </div>

          <div class="grid grid-cols-3 gap-3">
            <div class="col-span-1">
              <label class="block text-xs font-medium text-gray-700 mb-1">City</label>
              <input
                v-model="edited.city"
                type="text"
                class="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              />
            </div>
            <div>
              <label class="block text-xs font-medium text-gray-700 mb-1">Province</label>
              <input
                v-model="edited.province"
                type="text"
                maxlength="2"
                placeholder="ON"
                class="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent uppercase"
              />
            </div>
            <div>
              <label class="block text-xs font-medium text-gray-700 mb-1">Postal Code</label>
              <input
                v-model="edited.postal_code"
                type="text"
                placeholder="A1A 1A1"
                class="w-full px-3 py-2 text-sm border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              />
            </div>
          </div>
        </div>
      </template>
      <template #actions>
        <div class="flex justify-end gap-2">
          <Button variant="outline" theme="gray" @click="showEditDialog = false">Cancel</Button>
          <Button variant="solid" theme="blue" :loading="saving" @click="save">
            {{ edited.id ? 'Update' : 'Create' }}
          </Button>
        </div>
      </template>
    </Dialog>

    <!-- Delete Confirm Dialog -->
    <Dialog
      v-model="showDeleteDialog"
      :options="{
        title: 'Delete Contact',
        message: `Are you sure you want to delete ${toDelete?.name ?? 'this contact'}? This action cannot be undone.`,
        actions: [
          { label: 'Cancel', variant: 'outline', theme: 'gray', onClick: ({ close }) => close() },
          { label: deleting ? 'Deleting…' : 'Delete', variant: 'solid', theme: 'red', onClick: () => confirmDelete() },
        ],
      }"
    />
  </div>
</template>
