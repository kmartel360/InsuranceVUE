<template>
  <div class="phone-email-editor">
    <!-- Phones Section -->
    <div class="mb-4">
      <div class="d-flex align-center justify-space-between mb-2">
        <h6 class="text-subtitle-2">Phone Numbers</h6>
        <VBtn
          size="small"
          variant="tonal"
          prepend-icon="ri-add-line"
          @click="addPhone"
        >
          Add Phone
        </VBtn>
      </div>

      <div v-for="(phone, index) in localPhones" :key="`phone-${index}`" class="mb-3">
        <VRow>
          <VCol cols="12" md="3">
            <VCombobox
              v-model="phone.type"
              :items="phoneTypes"
              label="Type"
              density="compact"
            />
          </VCol>
          <VCol cols="12" md="7">
            <VTextField
              v-model="phone.number"
              label="Phone Number"
              placeholder="555-1234"
              density="compact"
            />
          </VCol>
          <VCol cols="12" md="2" class="d-flex align-center">
            <VBtn
              icon="ri-delete-bin-line"
              size="small"
              variant="text"
              color="error"
              @click="removePhone(index)"
            />
          </VCol>
        </VRow>
      </div>

      <div v-if="localPhones.length === 0" class="text-caption text-disabled mb-3">
        No phone numbers added
      </div>
    </div>

    <!-- Emails Section -->
    <div>
      <div class="d-flex align-center justify-space-between mb-2">
        <h6 class="text-subtitle-2">Email Addresses</h6>
        <VBtn
          size="small"
          variant="tonal"
          prepend-icon="ri-add-line"
          @click="addEmail"
        >
          Add Email
        </VBtn>
      </div>

      <div v-for="(email, index) in localEmails" :key="`email-${index}`" class="mb-3">
        <VRow>
          <VCol cols="12" md="3">
            <VCombobox
              v-model="email.type"
              :items="emailTypes"
              label="Type"
              density="compact"
            />
          </VCol>
          <VCol cols="12" md="7">
            <VTextField
              v-model="email.email"
              label="Email Address"
              placeholder="name@example.com"
              type="email"
              density="compact"
              :error-messages="getEmailError(email.email)"
              :rules="[emailRule]"
            />
          </VCol>
          <VCol cols="12" md="2" class="d-flex align-center">
            <VBtn
              icon="ri-delete-bin-line"
              size="small"
              variant="text"
              color="error"
              @click="removeEmail(index)"
            />
          </VCol>
        </VRow>
      </div>

      <div v-if="localEmails.length === 0" class="text-caption text-disabled">
        No email addresses added
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'

const props = defineProps({
  phones: {
    type: Array,
    default: () => []
  },
  emails: {
    type: Array,
    default: () => []
  },
  // Legacy fallback values
  legacyPhone: {
    type: String,
    default: null
  },
  legacyEmail: {
    type: String,
    default: null
  }
})

const emit = defineEmits(['update:phones', 'update:emails'])

const phoneTypes = ['primary', 'mobile', 'home', 'work', 'other']
const emailTypes = ['primary', 'personal', 'work', 'other']

const localPhones = ref([])
const localEmails = ref([])

// Initialize from props
onMounted(() => {
  // Initialize phones
  if (props.phones && props.phones.length > 0) {
    localPhones.value = JSON.parse(JSON.stringify(props.phones))
  } else if (props.legacyPhone) {
    // Migrate legacy phone
    localPhones.value = [{ type: 'primary', number: props.legacyPhone }]
  }

  // Initialize emails
  if (props.emails && props.emails.length > 0) {
    localEmails.value = JSON.parse(JSON.stringify(props.emails))
  } else if (props.legacyEmail) {
    // Migrate legacy email
    localEmails.value = [{ type: 'primary', email: props.legacyEmail }]
  }
})

// Watch for changes and emit
watch(localPhones, (newVal) => {
  emit('update:phones', newVal)
}, { deep: true })

watch(localEmails, (newVal) => {
  emit('update:emails', newVal)
}, { deep: true })

// Methods
const addPhone = () => {
  localPhones.value.push({ type: 'mobile', number: '' })
}

const removePhone = (index) => {
  localPhones.value.splice(index, 1)
}

const addEmail = () => {
  localEmails.value.push({ type: 'personal', email: '' })
}

const removeEmail = (index) => {
  localEmails.value.splice(index, 1)
}

// Email validation
const emailRule = (value) => {
  if (!value) return true // Empty is allowed (will be handled by required validation if needed)
  const pattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
  return pattern.test(value) || 'Invalid email address'
}

const getEmailError = (email) => {
  if (!email || email.trim() === '') return []
  const pattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
  return pattern.test(email) ? [] : ['Invalid email address']
}
</script>
