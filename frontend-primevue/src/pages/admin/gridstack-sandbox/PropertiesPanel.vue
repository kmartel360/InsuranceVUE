<template>
  <div class="w-72 shrink-0 flex flex-col gap-3 bg-white border border-surface-200 rounded-lg p-3">
    <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
      >Field Settings</span
    >

    <p v-if="!selection.selectedId" class="text-sm text-surface-500 m-0">
      Select a field on the canvas to edit its style.
    </p>

    <template v-else>
      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
          >Style</label
        >
        <div class="flex items-center gap-2">
          <ToggleButton v-model="style.bold" on-label="B" off-label="B" class="w-10 font-bold" />
          <ToggleButton v-model="style.italic" on-label="I" off-label="I" class="w-10 italic" />
        </div>
      </div>

      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
          >Alignment</label
        >
        <SelectButton
          v-model="style.align"
          :options="alignOptions"
          option-label="label"
          option-value="value"
          :allow-empty="false"
        />
      </div>

      <div>
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
          >Font Size</label
        >
        <Select
          v-model="style.fontSize"
          :options="fontSizeOptions"
          option-label="label"
          option-value="value"
          class="w-full"
        />
      </div>

      <div class="flex items-end gap-4">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Text Color</label
          >
          <ColorPicker v-model="textColorModel" format="hex" />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Background</label
          >
          <ColorPicker v-model="bgColorModel" format="hex" />
        </div>
      </div>

      <Button
        label="Reset Style"
        icon="pi pi-replay"
        size="small"
        severity="secondary"
        outlined
        @click="resetStyle"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, inject } from "vue";
import ToggleButton from "primevue/togglebutton";
import SelectButton from "primevue/selectbutton";
import Select from "primevue/select";
import ColorPicker from "primevue/colorpicker";
import Button from "primevue/button";
import { SELECTION_KEY, DEFAULT_FIELD_STYLE, type FieldStyle } from "./selection";

const selection = inject(SELECTION_KEY)!;

const alignOptions = [
  { label: "Left", value: "left" },
  { label: "Center", value: "center" },
  { label: "Right", value: "right" },
];

const fontSizeOptions = [
  { label: "Small", value: "sm" },
  { label: "Normal", value: "base" },
  { label: "Large", value: "lg" },
];

// Field-box selection guarantees `styles[selectedId]` exists before this panel can render.
const style = computed<FieldStyle>(
  () => (selection.selectedId && selection.styles[selection.selectedId]) || DEFAULT_FIELD_STYLE,
);

const textColorModel = computed({
  get: () => style.value.color || "000000",
  set: (v: string) => {
    if (selection.selectedId) selection.styles[selection.selectedId].color = v;
  },
});

const bgColorModel = computed({
  get: () => style.value.bgColor || "ffffff",
  set: (v: string) => {
    if (selection.selectedId) selection.styles[selection.selectedId].bgColor = v;
  },
});

function resetStyle() {
  if (selection.selectedId) selection.styles[selection.selectedId] = { ...DEFAULT_FIELD_STYLE };
}
</script>
