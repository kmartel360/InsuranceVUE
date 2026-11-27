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
        <div class="min-w-0">
          <div class="flex items-center gap-1.5 flex-wrap">
            <p class="text-sm font-semibold text-surface-900 m-0">{{ card.title }}</p>
            <div
              v-if="card.canToggleSize"
              class="inline-flex rounded border border-surface-200 bg-surface-100 p-0.5 text-[10px]"
              role="group"
              :aria-label="`${card.title} height`"
            >
              <button
                type="button"
                class="rounded-[2px] border-0 px-1.5 py-0.5 cursor-pointer transition-colors"
                :class="
                  card.size === 'compact'
                    ? 'bg-surface-0 font-semibold text-surface-900'
                    : 'bg-transparent font-medium text-surface-500 hover:text-surface-900'
                "
                :aria-pressed="card.size === 'compact'"
                @click="$emit('set-size', card.id, 'compact')"
              >
                Compact
              </button>
              <button
                type="button"
                class="rounded-[2px] border-0 px-1.5 py-0.5 cursor-pointer transition-colors"
                :class="
                  card.size === 'standard'
                    ? 'bg-surface-0 font-semibold text-surface-900'
                    : 'bg-transparent font-medium text-surface-500 hover:text-surface-900'
                "
                :aria-pressed="card.size === 'standard'"
                @click="$emit('set-size', card.id, 'standard')"
              >
                Standard
              </button>
            </div>
            <span
              v-else-if="card.sizeLabel"
              class="rounded-[2px] border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-[10px] font-semibold text-surface-500"
            >
              {{ card.sizeLabel }}
            </span>
          </div>
          <p class="text-xs text-surface-500 m-0 mt-0.5">{{ card.description }}</p>
        </div>
        <Button
          v-if="activeIds.includes(card.id)"
          icon="pi pi-minus"
          text
          severity="danger"
          size="small"
          class="h-7! w-7! shrink-0"
          aria-label="Remove dashboard card"
          @click="$emit('remove', card.id)"
        />
        <Button
          v-else
          icon="pi pi-plus"
          text
          severity="success"
          size="small"
          class="h-7! w-7! shrink-0"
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
  sizeLabel?: string;
  size?: "compact" | "standard" | "grow";
  canToggleSize?: boolean;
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
  "set-size": [id: string, size: "compact" | "standard"];
}>();
</script>
