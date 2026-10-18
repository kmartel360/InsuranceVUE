<template>
  <div class="space-y-3">
    <div v-for="opcf in availableOpcfs" :key="opcf.code" class="flex flex-col gap-1.5">
      <div class="flex items-center gap-2">
        <Checkbox
          :input-id="`opcf-${opcf.code}-${uid}`"
          :model-value="isSelected(opcf.code)"
          :binary="true"
          @update:model-value="toggle(opcf, $event as boolean)"
        />
        <label :for="`opcf-${opcf.code}-${uid}`" class="text-sm text-surface-700 cursor-pointer">
          {{ opcf.code }} — {{ opcf.label }}
        </label>
      </div>
      <div v-if="isSelected(opcf.code) && opcf.code === 'OPCF39'" class="ml-6">
        <InputText
          :model-value="getLienholder(opcf.code)"
          placeholder="Lienholder name"
          size="small"
          class="w-full"
          @update:model-value="setLienholder(opcf.code, $event as string)"
        />
      </div>
    </div>
    <p v-if="availableOpcfs.length === 0" class="text-xs text-surface-400 m-0">
      No OPCF endorsements available for this coverage.
    </p>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import type { OpcfEndorsement } from "@/services/autoPolicyApi";

const props = defineProps<{
  coverageCode: string;
  modelValue: OpcfEndorsement[];
}>();

const emit = defineEmits<{
  "update:modelValue": [value: OpcfEndorsement[]];
}>();

// stable uid so labels don't collide when multiple grids are on page
const uid = Math.random().toString(36).slice(2, 8);

const ALL_OPCFS: Array<{ code: string; label: string; applicableTo: string[] }> = [
  {
    code: "OPCF43",
    label: "Waiver of Depreciation",
    applicableTo: ["collision", "comprehensive", "all_perils"],
  },
  {
    code: "OPCF39",
    label: "Waiver of Lienholder's Rights",
    applicableTo: ["collision", "comprehensive", "all_perils"],
  },
  { code: "OPCF44", label: "Family Protection", applicableTo: ["tpl"] },
  {
    code: "OPCF20",
    label: "Coverage for Rental / Loss of Use",
    applicableTo: ["collision", "comprehensive", "all_perils"],
  },
  {
    code: "OPCF5c",
    label: "Excluded Driver",
    applicableTo: ["tpl", "collision", "comprehensive", "accident_benefits", "dcpd", "uninsured"],
  },
];

const availableOpcfs = computed(() =>
  ALL_OPCFS.filter((o) => o.applicableTo.includes(props.coverageCode)),
);

function isSelected(code: string) {
  return props.modelValue.some((e) => e.code === code);
}

function getLienholder(code: string) {
  return props.modelValue.find((e) => e.code === code)?.lienholder ?? "";
}

function toggle(opcf: { code: string; label: string }, selected: boolean) {
  if (selected) {
    emit("update:modelValue", [...props.modelValue, { code: opcf.code, label: opcf.label }]);
  } else {
    emit(
      "update:modelValue",
      props.modelValue.filter((e) => e.code !== opcf.code),
    );
  }
}

function setLienholder(code: string, value: string) {
  emit(
    "update:modelValue",
    props.modelValue.map((e) => (e.code === code ? { ...e, lienholder: value } : e)),
  );
}
</script>
