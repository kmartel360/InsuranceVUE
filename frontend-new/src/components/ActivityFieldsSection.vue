<script setup lang="ts">
import { computed, type ComputedRef } from 'vue'

interface ActivityData {
  status: 'open' | 'closed'
  priority: 'low' | 'medium' | 'high' | 'urgent'
  description: string
  follow_up_date: string | null
}

interface Props {
  modelValue?: ActivityData
  hideStatus?: boolean
  defaultOpen?: boolean
}

interface Emits {
  (e: 'update:modelValue', value: ActivityData): void
}

const props = withDefaults(defineProps<Props>(), {
  modelValue: () => ({
    status: 'closed',
    priority: 'medium',
    description: '',
    follow_up_date: null,
  }),
  hideStatus: false,
  defaultOpen: false,
})

const emit = defineEmits<Emits>()

interface StatusOption {
  value: 'open' | 'closed'
  title: string
  color: string
}

interface PriorityOption {
  value: 'low' | 'medium' | 'high' | 'urgent'
  title: string
  color: string
}

// Use computed with getter/setter to avoid infinite loops
const localValue: ComputedRef<ActivityData> = computed({
  get: (): ActivityData => props.modelValue!,
  set: (value: ActivityData): void => emit('update:modelValue', value),
})

const statusOptions: StatusOption[] = [
  { value: 'open', title: 'Open', color: 'success' },
  { value: 'closed', title: 'Closed', color: 'default' },
]

const priorityOptions: PriorityOption[] = [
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
