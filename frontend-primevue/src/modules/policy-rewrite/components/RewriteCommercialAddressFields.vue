<script setup lang="ts">
import { useId } from "vue";
import InputText from "primevue/inputtext";
import type { RewriteCommercialAddress } from "@/services/policyRewriteApi";
const props = defineProps<{
  modelValue: RewriteCommercialAddress;
  readonly?: boolean;
  sourced?: boolean;
}>();
const emit = defineEmits<{ "update:modelValue": [value: RewriteCommercialAddress] }>();
const id = useId();
const fields: Array<{ key: keyof RewriteCommercialAddress; label: string; full?: boolean }> = [
  { key: "address1", label: "Street address", full: true },
  { key: "address2", label: "Address line 2", full: true },
  { key: "city", label: "City" },
  { key: "province", label: "Province" },
  { key: "postal_code", label: "Postal code" },
];
function update(key: keyof RewriteCommercialAddress, value: string | undefined) {
  if (!props.readonly && !props.sourced)
    emit("update:modelValue", { ...props.modelValue, [key]: value || null });
}
</script>

<template>
  <div class="commercial-address" role="group">
    <div class="commercial-address-grid">
      <div
        v-for="field in fields"
        :key="field.key"
        class="commercial-address-part"
        :class="{
          'commercial-address-part--full': field.full,
          'commercial-address-part--city': field.key === 'city',
        }"
      >
        <label :for="`${id}-${field.key}`" class="commercial-address-label">{{
          field.label
        }}</label>
        <InputText
          :id="`${id}-${field.key}`"
          :model-value="modelValue[field.key]"
          :readonly="readonly || sourced"
          size="small"
          class="w-full"
          :class="{
            'commercial-address-sourced': sourced,
            'commercial-address-postal': field.key === 'postal_code',
          }"
          @update:model-value="update(field.key, $event)"
        />
        <i v-if="sourced" class="pi pi-lock commercial-address-lock" aria-hidden="true" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.commercial-address {
  container: commercial-address / inline-size;
  min-width: 0;
}
.commercial-address-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.5rem 0.625rem;
}
.commercial-address-part {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  min-width: 0;
}
.commercial-address-part--full,
.commercial-address-part--city {
  grid-column: 1 / -1;
}
.commercial-address-label {
  font-size: 0.75rem;
  line-height: 1rem;
  color: var(--commercial-muted);
}
.commercial-address-postal {
  text-transform: uppercase;
}
.commercial-address-sourced {
  padding-right: 1.8rem;
}
.commercial-address-lock {
  position: absolute;
  right: 0.6rem;
  bottom: calc((var(--commercial-control-height) - 0.75rem) / 2);
  font-size: 0.75rem;
  color: var(--commercial-muted);
  pointer-events: none;
}
@container commercial-address (min-width: 26rem) {
  .commercial-address-grid {
    grid-template-columns: minmax(0, 1fr) minmax(5.5rem, 8rem) minmax(6.5rem, 7.5rem);
  }
  .commercial-address-part--city {
    grid-column: auto;
  }
}
</style>
