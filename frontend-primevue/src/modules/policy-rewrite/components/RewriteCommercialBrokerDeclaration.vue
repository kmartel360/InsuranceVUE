<script setup lang="ts">
import { useId } from "vue";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import type {
  RewriteBrokerInformation,
  RewriteCommercialContract,
} from "@/services/policyRewriteApi";

const idPrefix = useId();

const props = defineProps<{
  modelValue: RewriteCommercialContract["broker_declaration"];
  broker?: RewriteBrokerInformation | undefined;
  readonly?: boolean;
}>();
const emit = defineEmits<{
  "update:modelValue": [value: RewriteCommercialContract["broker_declaration"]];
}>();
function update(value: Partial<RewriteCommercialContract["broker_declaration"]>) {
  if (!props.readonly) emit("update:modelValue", { ...props.modelValue, ...value });
}
</script>

<template>
  <div class="space-y-4">
    <section aria-label="Assigned broker" class="grid grid-cols-1 gap-3 md:grid-cols-3">
      <div
        v-for="field in [
          { key: 'branch', label: 'Branch', value: broker?.branch_name },
          { key: 'name', label: 'Broker Name', value: broker?.broker_name },
          { key: 'phone', label: 'Broker Phone', value: broker?.broker_phone },
        ]"
        :key="field.key"
        class="flex flex-col gap-1"
      >
        <label
          :for="`${idPrefix}-broker-${field.key}`"
          class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider"
          >{{ field.label }}</label
        >
        <InputText
          :id="`${idPrefix}-broker-${field.key}`"
          :model-value="field.value ?? ''"
          placeholder="Not recorded"
          readonly
          size="small"
          class="w-full"
        />
      </div>
    </section>
    <fieldset class="im-panel m-0 p-4">
      <legend class="px-1.5 text-xs font-semibold uppercase tracking-wider text-surface-700">
        Broker Declaration
      </legend>
      <div class="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div class="flex flex-col gap-1">
          <label
            :for="`${idPrefix}-applicant-since`"
            class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider"
            >I have known this applicant since</label
          >
          <InputText
            :id="`${idPrefix}-applicant-since`"
            type="month"
            :model-value="modelValue.applicant_since"
            :readonly="readonly"
            size="small"
            class="w-full tabular-nums"
            @update:model-value="update({ applicant_since: $event || null })"
          />
          <span class="text-xs text-surface-500">Month and year (YYYY-MM)</span>
        </div>
        <div class="flex flex-col gap-1">
          <label
            :for="`${idPrefix}-new-business`"
            class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider"
            >This is new business to my office</label
          >
          <Select
            :input-id="`${idPrefix}-new-business`"
            :model-value="modelValue.new_business_to_office"
            :options="[
              { label: 'Yes', value: true },
              { label: 'No', value: false },
            ]"
            option-label="label"
            option-value="value"
            placeholder="Not answered"
            show-clear
            :disabled="readonly"
            size="small"
            class="w-full"
            @update:model-value="update({ new_business_to_office: $event ?? null })"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label
            :for="`${idPrefix}-recommend-risk`"
            class="text-[11px] font-semibold text-surface-500 uppercase tracking-wider"
            >Do you recommend this risk in every respect?</label
          >
          <Select
            :input-id="`${idPrefix}-recommend-risk`"
            :model-value="modelValue.recommend_risk ?? null"
            :options="[
              { label: 'Yes', value: true },
              { label: 'No', value: false },
            ]"
            option-label="label"
            option-value="value"
            placeholder="Not answered"
            show-clear
            :disabled="readonly"
            size="small"
            class="w-full"
            @update:model-value="update({ recommend_risk: $event ?? null })"
          />
        </div>
      </div>
    </fieldset>
  </div>
</template>
