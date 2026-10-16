<template>
  <div class="h-full flex flex-col gap-4">
    <div>
      <h2 class="text-2xl font-bold text-surface-900 m-0">GridStack Sandbox</h2>
      <p class="text-sm text-surface-500 m-0 mt-0.5">
        Experimental drag-and-resize canvas prototype for the Component Builder. 100% local state —
        no API calls, no production data, nothing here is wired to the real Component Library.
      </p>
    </div>

    <GridStack
      :options="gridOptions"
      :components="widgetComponents"
      class="flex-1 min-h-0 flex items-stretch gap-3 [&_.grid-stack]:order-2 [&_.grid-stack]:flex-1 [&_.grid-stack]:min-w-0 [&_.grid-stack]:min-h-[500px] [&_.grid-stack]:overflow-auto"
    >
      <PalettePanel class="order-1" @export-json="onExportJson" />
      <PropertiesPanel class="order-3" />
    </GridStack>

    <Dialog
      v-model:visible="exportDialog"
      header="Exported Layout JSON"
      :style="{ width: '640px' }"
      modal
    >
      <pre
        class="text-xs bg-surface-50 border border-surface-200 rounded-lg p-3 overflow-auto max-h-96"
        >{{ exportedJson }}</pre>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { provide, reactive, ref } from "vue";
import Dialog from "primevue/dialog";
import { GridStack, type GridStackOptions } from "gridstack/dist/vue";
import "gridstack/dist/gridstack.css";
import PalettePanel from "./gridstack-sandbox/PalettePanel.vue";
import PropertiesPanel from "./gridstack-sandbox/PropertiesPanel.vue";
import FieldBox from "./gridstack-sandbox/FieldBox.vue";
import { SELECTION_KEY, type SelectionStore } from "./gridstack-sandbox/selection";

const widgetComponents = { FieldBox };

const selection = reactive<SelectionStore>({ selectedId: null, styles: {} });
provide(SELECTION_KEY, selection);

const gridOptions: GridStackOptions = {
  column: 12,
  cellHeight: 60,
  margin: 8,
  mode: "float",
  children: [
    {
      id: "sample_1",
      x: 0,
      y: 0,
      w: 4,
      h: 2,
      component: "FieldBox",
      props: { label: "First Name", fieldType: "text" },
    },
    {
      id: "sample_2",
      x: 4,
      y: 0,
      w: 4,
      h: 2,
      component: "FieldBox",
      props: { label: "Last Name", fieldType: "text" },
    },
    {
      id: "sample_3",
      x: 8,
      y: 0,
      w: 4,
      h: 2,
      component: "FieldBox",
      props: { label: "Date of Birth", fieldType: "date" },
    },
  ],
};

const exportDialog = ref(false);
const exportedJson = ref("");

function onExportJson(data: unknown) {
  exportedJson.value = JSON.stringify(data, null, 2);
  exportDialog.value = true;
}
</script>
