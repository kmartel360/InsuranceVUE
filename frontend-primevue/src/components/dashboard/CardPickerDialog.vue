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
        <Button
          v-if="activeIds.includes(card.id)"
          icon="pi pi-minus"
          rounded
          text
          severity="danger"
          size="small"
          class="shrink-0"
          aria-label="Remove dashboard card"
          @click="$emit('remove', card.id)"
        />
        <Button
          v-else
          icon="pi pi-plus"
          rounded
          text
          severity="success"
          size="small"
          class="shrink-0"
          aria-label="Add dashboard card"
          @click="$emit('add', card.id)"
        />
      </div>
    </div>
  </Dialog>
</template>

<script setup lang="ts">
import Button from "primevue/button";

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
