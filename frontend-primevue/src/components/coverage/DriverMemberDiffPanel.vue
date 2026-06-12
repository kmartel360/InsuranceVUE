<template>
  <div>
    <!-- Header -->
    <div class="flex items-center gap-2 mb-2">
      <span class="text-xs font-semibold text-surface-400 uppercase tracking-wider">PDF vs. on file</span>
      <span v-if="hasDiffs"
        class="text-xs text-amber-600 bg-amber-50 border border-amber-200 px-1.5 py-0.5 rounded font-medium leading-none">
        <i class="pi pi-exclamation-triangle mr-1 text-xs" />{{ diffCount }} discrepanc{{ diffCount === 1 ? 'y' : 'ies' }}
      </span>
      <span v-else class="text-xs text-emerald-600 font-medium">
        <i class="pi pi-check-circle mr-1" />all fields match
      </span>
    </div>

    <!-- Diff grid -->
    <div class="grid gap-x-4 gap-y-1 text-xs" style="grid-template-columns: 90px 1fr 1fr;">
      <span class="text-surface-400 font-semibold uppercase tracking-wider text-[10px]">Field</span>
      <span class="text-surface-400 font-semibold uppercase tracking-wider text-[10px]">PDF</span>
      <span class="text-surface-400 font-semibold uppercase tracking-wider text-[10px]">On file</span>
      <template v-for="row in diffs" :key="row.label">
        <span class="text-surface-500">{{ row.label }}</span>
        <span :class="row.differs ? 'text-amber-700 font-semibold' : 'text-surface-700'">{{ row.pdf || '—' }}</span>
        <span :class="row.differs ? 'text-amber-700 font-semibold' : 'text-surface-700'">{{ row.member || '—' }}</span>
      </template>
    </div>

    <!-- Update checkbox — only relevant when there are diffs -->
    <div v-if="hasDiffs" class="flex items-center gap-2 mt-2.5">
      <Checkbox :inputId="'update-'+driverId" :model-value="update"
        @update:model-value="$emit('update:update', $event)" :binary="true" />
      <label :for="'update-'+driverId" class="text-xs text-surface-700 cursor-pointer">
        Update member record with PDF data
      </label>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

interface DiffRow { label: string; pdf: string | null; member: string | null; differs: boolean }

const props = defineProps<{
  diffs: DiffRow[]
  driverId: string
  update: boolean
}>()

defineEmits<{ (e: 'update:update', val: boolean): void }>()

const hasDiffs = computed(() => props.diffs.some(r => r.differs))
const diffCount = computed(() => props.diffs.filter(r => r.differs).length)
</script>
