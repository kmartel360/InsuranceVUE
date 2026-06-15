<template>
  <Dialog
    :visible="visible"
    header="Add Dashboard Cards"
    modal
    :style="{ width: '28rem' }"
    @update:visible="$emit('update:visible', $event)"
  >
    <div class="space-y-2">
      <div
        v-for="card in allCardDefs"
        :key="card.id"
        class="flex items-center justify-between gap-3 py-2 border-b border-surface-100 last:border-0"
      >
        <div>
          <p class="text-sm font-semibold text-surface-900 m-0">{{ card.title }}</p>
          <p class="text-xs text-surface-500 m-0">{{ card.description }}</p>
        </div>
        <button
          v-if="activeIds.includes(card.id)"
          class="w-7 h-7 rounded bg-red-50 hover:bg-red-100 flex items-center justify-center shrink-0"
          title="Remove"
          @click="$emit('remove', card.id)"
        >
          <i class="pi pi-minus text-red-500 text-xs" />
        </button>
        <button
          v-else
          class="w-7 h-7 rounded bg-emerald-50 hover:bg-emerald-100 flex items-center justify-center shrink-0"
          title="Add"
          @click="$emit('add', card.id)"
        >
          <i class="pi pi-plus text-emerald-600 text-xs" />
        </button>
      </div>
    </div>
  </Dialog>
</template>

<script setup lang="ts">
export interface CardDef {
  id: string;
  title: string;
  description: string;
}

defineProps<{
  visible: boolean;
  allCardDefs: CardDef[];
  activeIds: string[];
}>();

defineEmits<{
  "update:visible": [value: boolean];
  add: [id: string];
  remove: [id: string];
}>();
</script>
