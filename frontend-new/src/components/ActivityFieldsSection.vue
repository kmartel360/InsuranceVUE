<script setup>
import { computed } from 'vue'

const props = defineProps({
  modelValue: {
    type: Object,
    default: () => ({
      status: 'closed',
      priority: 'medium',
      description: '',
      follow_up_date: null,
    }),
  },
  hideStatus: {
    type: Boolean,
    default: false,
  },
  defaultOpen: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['update:modelValue'])

// Use computed with getter/setter to avoid infinite loops
const localValue = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const statusOptions = [
  { value: 'open', title: 'Open', color: 'success' },
  { value: 'closed', title: 'Closed', color: 'default' },
]

const priorityOptions = [
  { value: 'low', title: 'Low', color: 'success' },
  { value: 'medium', title: 'Medium', color: 'info' },
  { value: 'high', title: 'High', color: 'warning' },
  { value: 'urgent', title: 'Urgent', color: 'error' },
]
</script>

<template>
  <VCard
    variant="tonal"
    color="primary"
    class="mb-4"
  >
    <VCardTitle class="text-body-1 d-flex align-center">
      <VIcon
        icon="ri-file-list-3-line"
        size="20"
        class="me-2"
      />
      Activity Tracking
    </VCardTitle>

    <VCardText>
      <VRow>
        <VCol
          v-if="!hideStatus"
          cols="12"
          md="6"
        >
          <VSelect
            v-model="localValue.status"
            :items="statusOptions"
            label="Status"
            hint="Open activities require follow-up"
            persistent-hint
          >
            <template #selection="{ item }">
              <VChip
                :color="item.raw.color"
                size="small"
              >
                {{ item.title }}
              </VChip>
            </template>
            <template #item="{ item, props: itemProps }">
              <VListItem v-bind="itemProps">
                <template #prepend>
                  <VChip
                    :color="item.raw.color"
                    size="small"
                  >
                    {{ item.title }}
                  </VChip>
                </template>
              </VListItem>
            </template>
          </VSelect>
        </VCol>

        <VCol
          cols="12"
          :md="hideStatus ? 12 : 6"
        >
          <VSelect
            v-model="localValue.priority"
            :items="priorityOptions"
            label="Priority"
            hint="Importance level for tracking"
            persistent-hint
          >
            <template #selection="{ item }">
              <VChip
                :color="item.raw.color"
                size="small"
              >
                {{ item.title }}
              </VChip>
            </template>
            <template #item="{ item, props: itemProps }">
              <VListItem v-bind="itemProps">
                <template #prepend>
                  <VChip
                    :color="item.raw.color"
                    size="small"
                  >
                    {{ item.title }}
                  </VChip>
                </template>
              </VListItem>
            </template>
          </VSelect>
        </VCol>

        <VCol
          v-if="localValue.status === 'open'"
          cols="12"
        >
          <VTextField
            v-model="localValue.follow_up_date"
            label="Follow-up Date"
            type="date"
            hint="When to follow up on this activity"
            persistent-hint
            clearable
          />
        </VCol>

        <VCol cols="12">
          <VTextarea
            v-model="localValue.description"
            label="Notes / Description"
            rows="3"
            hint="Additional details about this action"
            persistent-hint
            counter="1000"
          />
        </VCol>
      </VRow>
    </VCardText>
  </VCard>
</template>
