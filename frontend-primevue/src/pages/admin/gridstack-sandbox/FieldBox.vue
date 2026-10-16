<template>
  <div
    ref="rootEl"
    class="h-full w-full flex flex-col border rounded-lg p-2 overflow-hidden cursor-pointer transition-shadow"
    :class="isSelected ? 'border-primary ring-2 ring-primary' : 'border-surface-200'"
    :style="containerStyle"
    @click="select"
  >
    <div class="flex items-center justify-between gap-1 mb-1 shrink-0">
      <span class="text-[10px] font-semibold text-surface-400 uppercase tracking-wider truncate">{{
        fieldType
      }}</span>
      <Button
        icon="pi pi-times"
        text
        rounded
        size="small"
        class="!w-5 !h-5 shrink-0"
        @click.stop="remove"
      />
    </div>

    <InputText
      v-if="fieldType !== 'divider'"
      v-model="localLabel"
      size="small"
      class="w-full mb-1.5 text-xs! font-semibold!"
      :style="textStyle"
      @click.stop
    />

    <div class="flex-1 min-h-0" :style="{ textAlign: fieldStyle.align }">
      <InputText
        v-if="['text', 'email', 'tel'].includes(fieldType)"
        placeholder="Sample input"
        disabled
        class="w-full"
        size="small"
      />
      <InputNumber
        v-else-if="['number', 'currency'].includes(fieldType)"
        placeholder="0"
        disabled
        class="w-full"
        size="small"
      />
      <DatePicker v-else-if="fieldType === 'date'" disabled class="w-full" />
      <Select
        v-else-if="['select', 'radio'].includes(fieldType)"
        :options="['Option A', 'Option B']"
        placeholder="Select…"
        disabled
        class="w-full"
        size="small"
      />
      <MultiSelect
        v-else-if="fieldType === 'multiselect'"
        :options="['Option A', 'Option B']"
        placeholder="Select…"
        disabled
        class="w-full"
      />
      <Textarea
        v-else-if="fieldType === 'textarea'"
        rows="2"
        disabled
        class="w-full"
        placeholder="Sample text"
      />
      <ToggleSwitch v-else-if="fieldType === 'switch'" disabled />
      <Rating v-else-if="fieldType === 'rating'" :model-value="3" disabled />
      <ColorPicker v-else-if="fieldType === 'color'" model-value="2563eb" disabled />
      <FileUpload
        v-else-if="fieldType === 'file'"
        mode="basic"
        disabled
        choose-label="Choose File"
      />
      <div v-else-if="fieldType === 'checkbox'" class="flex items-center gap-2 h-full">
        <Checkbox disabled binary />
        <span class="text-xs text-surface-500">Sample checkbox</span>
      </div>
      <h3
        v-else-if="fieldType === 'heading'"
        class="m-0"
        :class="fontSizeHeadingClass"
        :style="textStyle"
      >
        {{ localLabel }}
      </h3>
      <Button v-else-if="fieldType === 'button'" :label="localLabel" disabled :style="textStyle" />
      <Divider v-else-if="fieldType === 'divider'" />
      <div
        v-else-if="fieldType === 'container'"
        class="h-full w-full border-2 border-dashed border-surface-300 rounded-md flex items-center justify-center text-xs text-surface-400 italic"
      >
        Container -- visually groups nearby fields
      </div>
      <div v-else-if="fieldType === 'columns-2'" class="h-full w-full grid grid-cols-2 gap-2">
        <div
          v-for="n in 2"
          :key="n"
          class="border border-dashed border-surface-300 rounded flex items-center justify-center text-xs text-surface-400"
        >
          Column {{ n }}
        </div>
      </div>
      <div v-else-if="fieldType === 'columns-3'" class="h-full w-full grid grid-cols-3 gap-2">
        <div
          v-for="n in 3"
          :key="n"
          class="border border-dashed border-surface-300 rounded flex items-center justify-center text-xs text-surface-400"
        >
          Column {{ n }}
        </div>
      </div>
      <Tabs v-else-if="fieldType === 'tabs'" value="0" class="h-full w-full" @click.stop>
        <TabList>
          <Tab value="0">Tab 1</Tab>
          <Tab value="1">Tab 2</Tab>
        </TabList>
        <TabPanels class="text-xs text-surface-400 italic">
          <TabPanel value="0">Tab 1 content area</TabPanel>
          <TabPanel value="1">Tab 2 content area</TabPanel>
        </TabPanels>
      </Tabs>
      <div
        v-else-if="fieldType === 'grid-section'"
        class="h-full w-full border-2 border-dashed border-surface-300 rounded-md bg-surface-50 flex items-center justify-center text-xs text-surface-400 italic"
      >
        Grid Section -- visual placeholder
      </div>
      <div v-else class="text-xs text-surface-400 italic">Preview not available</div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, inject, ref } from "vue";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import MultiSelect from "primevue/multiselect";
import Checkbox from "primevue/checkbox";
import Textarea from "primevue/textarea";
import DatePicker from "primevue/datepicker";
import ToggleSwitch from "primevue/toggleswitch";
import Rating from "primevue/rating";
import ColorPicker from "primevue/colorpicker";
import FileUpload from "primevue/fileupload";
import Divider from "primevue/divider";
import Button from "primevue/button";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import { useGridStack, useGridStackItem, useWidgetSerializer } from "gridstack/dist/vue";
import { SELECTION_KEY, DEFAULT_FIELD_STYLE } from "./selection";

const props = defineProps<{ label: string; fieldType: string }>();

const rootEl = ref<HTMLElement | null>(null);
const localLabel = ref(props.label);

const { id } = useGridStackItem();
const { removeWidget } = useGridStack();
const selection = inject(SELECTION_KEY)!;

const isSelected = computed(() => selection.selectedId === id);
const fieldStyle = computed(() => selection.styles[id] ?? DEFAULT_FIELD_STYLE);

const textStyle = computed(() => ({
  fontWeight: fieldStyle.value.bold ? "700" : undefined,
  fontStyle: fieldStyle.value.italic ? "italic" : undefined,
  color: fieldStyle.value.color ? `#${fieldStyle.value.color}` : undefined,
  textAlign: fieldStyle.value.align,
}));

const containerStyle = computed(() => ({
  backgroundColor: fieldStyle.value.bgColor ? `#${fieldStyle.value.bgColor}` : undefined,
}));

const fontSizeHeadingClass = computed(
  () => ({ sm: "text-sm", base: "text-lg", lg: "text-2xl" })[fieldStyle.value.fontSize],
);

// Merges live-edited label/style back into grid.save() output since widget `props` are static at creation.
useWidgetSerializer({
  serialize: () => ({
    label: localLabel.value,
    fieldType: props.fieldType,
    style: fieldStyle.value,
  }),
});

function select() {
  selection.selectedId = id;
  if (!selection.styles[id]) selection.styles[id] = { ...DEFAULT_FIELD_STYLE };
}

function remove() {
  const itemEl = rootEl.value?.closest<HTMLElement>(".grid-stack-item");
  if (itemEl) removeWidget(itemEl);
  if (selection.selectedId === id) selection.selectedId = null;
  delete selection.styles[id];
}
</script>
