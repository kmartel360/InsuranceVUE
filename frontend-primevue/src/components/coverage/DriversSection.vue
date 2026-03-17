<template>
  <div>
    <div class="flex items-center justify-between mb-4">
      <div>
        <h3 class="text-base font-semibold text-surface-900 m-0">Drivers</h3>
        <p class="text-sm text-surface-500 m-0 mt-0.5">Manage drivers on this auto policy</p>
      </div>
      <Button label="Add Driver" icon="pi pi-plus" size="small" @click="openAdd" />
    </div>

    <div v-if="drivers.length === 0" class="text-sm text-surface-500 italic py-4 text-center">
      No drivers added yet.
    </div>

    <div v-else class="flex flex-col gap-3">
      <div
        v-for="(driver, index) in drivers"
        :key="driver.id ?? index"
        class="border border-surface-200 rounded-lg p-4"
      >
        <div class="flex items-start justify-between">
          <div class="flex-1 min-w-0">
            <div class="flex items-center gap-2 mb-1">
              <span class="text-sm font-semibold text-surface-900">{{ driver.name || 'Unnamed Driver' }}</span>
              <Tag v-if="driver.is_principal" value="Principal" severity="info" class="text-xs" />
            </div>
            <div class="grid grid-cols-2 gap-x-6 gap-y-1 mt-2">
              <div v-if="driver.date_of_birth" class="text-xs text-surface-500">
                DOB: <span class="text-surface-700">{{ driver.date_of_birth }}</span>
              </div>
              <div v-if="driver.license_number" class="text-xs text-surface-500">
                Licence: <span class="text-surface-700">{{ driver.license_number }}</span>
                <span v-if="driver.license_class" class="ml-1 text-surface-400">({{ driver.license_class }})</span>
              </div>
              <div v-if="driver.years_licensed != null" class="text-xs text-surface-500">
                Years Licensed: <span class="text-surface-700">{{ driver.years_licensed }}</span>
              </div>
              <div v-if="driver.relationship" class="text-xs text-surface-500">
                Relationship: <span class="text-surface-700">{{ driver.relationship }}</span>
              </div>
              <div v-if="driver.gender" class="text-xs text-surface-500">
                Gender: <span class="text-surface-700">{{ driver.gender }}</span>
              </div>
              <div v-if="driver.marital_status" class="text-xs text-surface-500">
                Marital Status: <span class="text-surface-700">{{ driver.marital_status }}</span>
              </div>
            </div>
          </div>
          <div class="flex gap-1 ml-2 shrink-0">
            <Button icon="pi pi-pencil" text severity="secondary" size="small" @click="openEdit(index)" />
            <Button icon="pi pi-trash" text severity="danger" size="small" @click="removeDriver(index)" />
          </div>
        </div>
      </div>
    </div>

    <!-- Add / Edit Dialog -->
    <Dialog v-model:visible="showDialog" modal :header="editingIndex === null ? 'Add Driver' : 'Edit Driver'" :style="{ width: '520px' }">
      <div class="flex flex-col gap-4 pt-2">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Full Name *</label>
          <InputText v-model="form.name" placeholder="Driver's full name" class="w-full" />
        </div>

        <div class="grid grid-cols-2 gap-4">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Date of Birth</label>
            <InputText v-model="form.date_of_birth" placeholder="YYYY-MM-DD" class="w-full" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Gender</label>
            <Select v-model="form.gender" :options="genderOptions" optionLabel="label" optionValue="value" placeholder="Select" class="w-full" />
          </div>
        </div>

        <div class="grid grid-cols-2 gap-4">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Licence Number</label>
            <InputText v-model="form.license_number" placeholder="e.g. A1234-56789-00000" class="w-full" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Licence Class</label>
            <Select v-model="form.license_class" :options="licenseClasses" optionLabel="label" optionValue="value" placeholder="Select" class="w-full" />
          </div>
        </div>

        <div class="grid grid-cols-2 gap-4">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Years Licensed</label>
            <InputNumber v-model="form.years_licensed" :min="0" :max="80" class="w-full" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Marital Status</label>
            <Select v-model="form.marital_status" :options="maritalStatusOptions" optionLabel="label" optionValue="value" placeholder="Select" class="w-full" />
          </div>
        </div>

        <div class="grid grid-cols-2 gap-4">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Relationship</label>
            <Select v-model="form.relationship" :options="relationshipOptions" optionLabel="label" optionValue="value" placeholder="Select" class="w-full" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Occupation</label>
            <InputText v-model="form.occupation" placeholder="e.g. Accountant" class="w-full" />
          </div>
        </div>

        <div class="flex items-center gap-2">
          <Checkbox v-model="form.is_principal" :binary="true" inputId="is_principal" />
          <label for="is_principal" class="text-sm text-surface-700 cursor-pointer">Principal driver on this policy</label>
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
          <Textarea v-model="form.notes" rows="2" placeholder="Optional notes" class="w-full" autoResize />
        </div>
      </div>

      <template #footer>
        <Button label="Cancel" text severity="secondary" @click="showDialog = false" />
        <Button label="Save Driver" @click="saveDriver" :disabled="!form.name?.trim()" />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import type { Driver } from '@/services/coverageApi'

const props = defineProps<{ modelValue: Driver[] }>()
const emit = defineEmits<{ (e: 'update:modelValue', v: Driver[]): void }>()

const drivers = computed(() => props.modelValue ?? [])

const showDialog = ref(false)
const editingIndex = ref<number | null>(null)

const emptyForm = (): Driver => ({
  id: `driver-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
  name: '',
  date_of_birth: '',
  license_number: '',
  license_class: '',
  years_licensed: undefined,
  is_principal: false,
  relationship: '',
  gender: '',
  marital_status: '',
  occupation: '',
  notes: '',
  claims_history: [],
})

const form = reactive<Driver>(emptyForm())

const licenseClasses = [
  { label: 'G', value: 'G' },
  { label: 'G2', value: 'G2' },
  { label: 'G1', value: 'G1' },
  { label: 'M', value: 'M' },
  { label: 'M2', value: 'M2' },
  { label: 'M1', value: 'M1' },
  { label: 'A', value: 'A' },
  { label: 'B', value: 'B' },
  { label: 'C', value: 'C' },
  { label: 'D', value: 'D' },
  { label: 'E', value: 'E' },
  { label: 'F', value: 'F' },
]

const genderOptions = [
  { label: 'Male', value: 'Male' },
  { label: 'Female', value: 'Female' },
  { label: 'Non-binary', value: 'Non-binary' },
  { label: 'Prefer not to say', value: 'Prefer not to say' },
]

const maritalStatusOptions = [
  { label: 'Single', value: 'Single' },
  { label: 'Married', value: 'Married' },
  { label: 'Common-law', value: 'Common-law' },
  { label: 'Divorced', value: 'Divorced' },
  { label: 'Widowed', value: 'Widowed' },
]

const relationshipOptions = [
  { label: 'Self', value: 'Self' },
  { label: 'Spouse', value: 'Spouse' },
  { label: 'Child', value: 'Child' },
  { label: 'Parent', value: 'Parent' },
  { label: 'Sibling', value: 'Sibling' },
  { label: 'Other', value: 'Other' },
]

function openAdd() {
  Object.assign(form, emptyForm())
  editingIndex.value = null
  showDialog.value = true
}

function openEdit(index: number) {
  Object.assign(form, { ...props.modelValue[index] })
  editingIndex.value = index
  showDialog.value = true
}

function saveDriver() {
  const list = [...props.modelValue]
  const snapshot: Driver = { ...form }
  if (editingIndex.value !== null) {
    list[editingIndex.value] = snapshot
  } else {
    list.push(snapshot)
  }
  emit('update:modelValue', list)
  showDialog.value = false
}

function removeDriver(index: number) {
  const list = [...props.modelValue]
  list.splice(index, 1)
  emit('update:modelValue', list)
}

import { computed } from 'vue'
</script>
