<template>
  <div class="phone-email-display">
    <!-- Phones -->
    <div v-if="phones && phones.length > 0" class="mb-2">
      <div 
        v-for="(phone, index) in phones" 
        :key="`phone-${index}`"
        class="d-flex align-center mb-1"
      >
        <VIcon icon="lucide:phone" size="18" class="me-2" />
        <span class="text-body-medium">{{ phone.number }}</span>
        <VChip
          v-if="phone.type"
          size="x-small"
          class="ml-2"
          color="primary"
          variant="tonal"
        >
          {{ phone.type }}
        </VChip>
      </div>
    </div>
    <div v-else-if="fallbackPhone" class="d-flex align-center mb-2">
      <VIcon icon="lucide:phone" size="18" class="me-2" />
      <span class="text-body-medium">{{ fallbackPhone }}</span>
    </div>

    <!-- Emails -->
    <div v-if="emails && emails.length > 0">
      <div 
        v-for="(email, index) in emails" 
        :key="`email-${index}`"
        class="d-flex align-center mb-1"
      >
        <VIcon icon="lucide:mail" size="18" class="me-2" />
        <a :href="`mailto:${email.email}`" class="text-body-medium text-decoration-none">
          {{ email.email }}
        </a>
        <VChip
          v-if="email.type"
          size="x-small"
          class="ml-2"
          color="secondary"
          variant="tonal"
        >
          {{ email.type }}
        </VChip>
      </div>
    </div>
    <div v-else-if="fallbackEmail" class="d-flex align-center">
      <VIcon icon="lucide:mail" size="18" class="me-2" />
      <a :href="`mailto:${fallbackEmail}`" class="text-body-medium text-decoration-none">
        {{ fallbackEmail }}
      </a>
    </div>

    <!-- Empty state -->
    <div v-if="!hasAnyContact" class="text-body-small text-disabled">
      No contact information
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, type ComputedRef } from 'vue'

interface Phone {
  number: string
  type?: string
}

interface Email {
  email: string
  type?: string
}

interface Props {
  phones?: Phone[]
  emails?: Email[]
  fallbackPhone?: string | null
  fallbackEmail?: string | null
}

const props = withDefaults(defineProps<Props>(), {
  phones: () => [],
  emails: () => [],
  fallbackPhone: null,
  fallbackEmail: null,
})

const hasAnyContact: ComputedRef<boolean> = computed(() => {
  return (props.phones && props.phones.length > 0) ||
         (props.emails && props.emails.length > 0) ||
         !!props.fallbackPhone ||
         !!props.fallbackEmail
})
</script>

<style scoped>
.phone-email-display a {
  color: inherit;
}

.phone-email-display a:hover {
  color: rgb(var(--v-theme-primary));
}
</style>
