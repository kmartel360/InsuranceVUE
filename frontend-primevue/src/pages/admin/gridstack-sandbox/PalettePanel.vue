<template>
  <div
    class="w-64 shrink-0 h-full flex flex-col bg-white border border-surface-200 rounded-lg overflow-hidden"
  >
    <Tabs value="fields" class="flex-1 min-h-0 flex flex-col">
      <TabList>
        <Tab value="fields">Fields</Tab>
        <Tab value="static">Static</Tab>
        <Tab value="structure">Structure</Tab>
      </TabList>
      <TabPanels class="flex-1 min-h-0 overflow-auto p-2">
        <TabPanel value="fields">
          <div class="flex flex-col gap-1.5">
            <Button
              v-for="item in FIELD_ITEMS"
              :key="item.type"
              :label="item.label"
              size="small"
              severity="secondary"
              outlined
              class="justify-start!"
              @click="addItem(item)"
            />
          </div>
        </TabPanel>
        <TabPanel value="static">
          <div class="flex flex-col gap-1.5">
            <Button
              v-for="item in STATIC_ITEMS"
              :key="item.type"
              :label="item.label"
              size="small"
              severity="secondary"
              outlined
              class="justify-start!"
              @click="addItem(item)"
            />
          </div>
        </TabPanel>
        <TabPanel value="structure">
          <div class="flex flex-col gap-1.5">
            <Button
              v-for="item in STRUCTURE_ITEMS"
              :key="item.type"
              :label="item.label"
              size="small"
              severity="secondary"
              outlined
              class="justify-start!"
              @click="addItem(item)"
            />
          </div>
        </TabPanel>
      </TabPanels>
    </Tabs>

    <div class="flex items-center gap-2 p-2 border-t border-surface-200 shrink-0">
      <Button
        label="Export JSON"
        icon="pi pi-code"
        size="small"
        severity="info"
        outlined
        class="flex-1"
        @click="exportLayout"
      />
      <Button icon="pi pi-trash" size="small" severity="danger" outlined @click="removeAll()" />
    </div>
  </div>
</template>

<script setup lang="ts">
import Button from "primevue/button";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import { useGridStack } from "gridstack/dist/vue";

interface PaletteItem {
  label: string;
  type: string;
  w: number;
  h: number;
}

// Data-entry field types — rendered by FieldBox with a real input preview.
const FIELD_ITEMS: PaletteItem[] = [
  { label: "Text", type: "text", w: 4, h: 2 },
  { label: "Number", type: "number", w: 4, h: 2 },
  { label: "Currency", type: "currency", w: 4, h: 2 },
  { label: "Date", type: "date", w: 4, h: 2 },
  { label: "Select", type: "select", w: 4, h: 2 },
  { label: "Multi-Select", type: "multiselect", w: 4, h: 2 },
  { label: "Checkbox", type: "checkbox", w: 4, h: 2 },
  { label: "Switch", type: "switch", w: 3, h: 2 },
  { label: "Textarea", type: "textarea", w: 6, h: 3 },
  { label: "Rating", type: "rating", w: 3, h: 2 },
  { label: "Color", type: "color", w: 3, h: 2 },
  { label: "File Upload", type: "file", w: 4, h: 2 },
];

// Non-input, presentational items.
const STATIC_ITEMS: PaletteItem[] = [
  { label: "Heading", type: "heading", w: 6, h: 2 },
  { label: "Button", type: "button", w: 3, h: 2 },
  { label: "Divider", type: "divider", w: 12, h: 1 },
  { label: "Container", type: "container", w: 6, h: 4 },
];

// Layout/structure items — visual placeholders, not functional nested grids.
const STRUCTURE_ITEMS: PaletteItem[] = [
  { label: "2 Columns", type: "columns-2", w: 12, h: 3 },
  { label: "3 Columns", type: "columns-3", w: 12, h: 3 },
  { label: "Tabs", type: "tabs", w: 8, h: 4 },
  { label: "Grid Section", type: "grid-section", w: 12, h: 4 },
];

const emit = defineEmits<{ exportJson: [data: unknown] }>();

const { addWidget, removeAll, save } = useGridStack();

let counter = 0;

function addItem(item: PaletteItem) {
  counter += 1;
  addWidget({
    id: `field_${Date.now()}_${counter}`,
    w: item.w,
    h: item.h,
    component: "FieldBox",
    props: { label: item.label, fieldType: item.type },
  });
}

function exportLayout() {
  emit("exportJson", save(true));
}
</script>
