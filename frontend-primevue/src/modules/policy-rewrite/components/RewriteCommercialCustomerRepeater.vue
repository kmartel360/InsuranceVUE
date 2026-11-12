<script setup lang="ts" generic="T extends { id: string }">
import { computed } from "vue";
import Button from "primevue/button";

const props = defineProps<{
  rows: T[];
  columns: Array<{ key: string; label: string; weight?: number }>;
  label: string;
  itemLabel: string;
  readonly?: boolean;
  minRows?: number;
  maxRows?: number;
  indexed?: boolean;
}>();
const emit = defineEmits<{ add: []; remove: [id: string] }>();
defineSlots<{ cell(props: { row: T; column: string; index: number }): unknown }>();
const tracks = computed(() =>
  [
    ...(props.indexed ? ["2rem"] : []),
    ...props.columns.map((column) => `minmax(0, ${column.weight ?? 1}fr)`),
    ...(!props.readonly ? ["2.5rem"] : []),
  ].join(" "),
);
</script>

<template>
  <div class="customer-repeater">
    <div role="table" :aria-label="label">
      <div role="row" class="repeat-row repeat-head" :style="{ gridTemplateColumns: tracks }">
        <span v-if="indexed" role="columnheader"
          ><span class="sr-only">{{ itemLabel }}</span></span
        >
        <span v-for="column in columns" :key="column.key" role="columnheader">{{
          column.label
        }}</span>
        <span v-if="!readonly" role="columnheader" class="sr-only">Actions</span>
      </div>
      <div
        v-for="(row, index) in rows"
        :key="row.id"
        role="row"
        class="repeat-row"
        :style="{ '--repeat-tracks': tracks }"
      >
        <span v-if="indexed" role="rowheader" class="repeat-index text-sm text-surface-700">
          <span class="repeat-index-prefix">{{ `${itemLabel} ` }}</span
          >{{ index + 1 }}
        </span>
        <div v-for="column in columns" :key="column.key" role="cell" class="repeat-cell">
          <span class="repeat-cell-label" aria-hidden="true">{{ column.label }}</span>
          <slot name="cell" :row="row" :column="column.key" :index="index" />
        </div>
        <div v-if="!readonly" role="cell" class="repeat-actions">
          <Button
            icon="pi pi-trash"
            :aria-label="`Remove ${itemLabel} ${index + 1}`"
            text
            severity="danger"
            size="small"
            :disabled="rows.length <= (minRows ?? 0)"
            @click="!readonly && rows.length > (minRows ?? 0) && emit('remove', row.id)"
          />
        </div>
      </div>
    </div>
    <p v-if="!rows.length" class="repeat-empty m-0 text-sm">
      {{
        readonly
          ? `No ${itemLabel} entries recorded.`
          : `Add a ${itemLabel} to record these details.`
      }}
    </p>
    <div v-if="!readonly" class="repeat-footer">
      <Button
        :label="`Add ${itemLabel}`"
        icon="pi pi-plus"
        text
        size="small"
        :disabled="maxRows !== undefined && rows.length >= maxRows"
        @click="!readonly && (maxRows === undefined || rows.length < maxRows) && emit('add')"
      />
    </div>
  </div>
</template>

<style scoped>
.customer-repeater {
  container: customer-repeater / inline-size;
  min-width: 0;
}
.repeat-row {
  display: grid;
  grid-template-columns: var(--repeat-tracks);
  gap: 0.5rem;
  padding: var(--row-pad-y) var(--row-pad-x);
  align-items: start;
}
.repeat-row + .repeat-row {
  border-top: 1px solid var(--group-line);
}
.repeat-head {
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--p-text-color);
}
.repeat-cell {
  min-width: 0;
}
.repeat-index-prefix {
  display: none;
}
.repeat-cell :deep(input) {
  min-width: 0;
  width: 100%;
}
.repeat-cell-label {
  display: none;
  font-size: 0.75rem;
  color: var(--commercial-muted);
  margin-bottom: 0.2rem;
}
.repeat-empty,
.repeat-footer {
  padding: var(--row-pad-y) var(--row-pad-x);
}
.repeat-empty {
  color: var(--commercial-muted);
}
@container customer-repeater (max-width: 64rem) {
  .repeat-head {
    display: none;
  }
  .repeat-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .repeat-cell-label {
    display: block;
  }
  .repeat-actions {
    grid-column: 1 / -1;
    justify-self: end;
  }
  .repeat-index {
    grid-column: 1 / -1;
  }
  .repeat-index-prefix {
    display: inline;
  }
}
@container customer-repeater (max-width: 26rem) {
  .repeat-row {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
