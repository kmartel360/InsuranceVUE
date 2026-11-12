<script setup lang="ts">
import { computed } from "vue";
import InputText from "primevue/inputtext";
import Checkbox from "primevue/checkbox";
import type {
  RewriteCommercialContract,
  RewriteCommercialAddress,
} from "@/services/policyRewriteApi";
import RewriteCommercialAddressFields from "./RewriteCommercialAddressFields.vue";

const props = defineProps<{
  modelValue: RewriteCommercialContract;
  namedInsuredNames: string[];
  postalAddress?: RewriteCommercialAddress;
  readonly?: boolean;
}>();
const emit = defineEmits<{ "update:modelValue": [value: RewriteCommercialContract] }>();
const consent = computed(() => props.modelValue.credit_consent);
const nameFields = [
  { key: "first_name", label: "First Name" },
  { key: "middle_name", label: "Middle Name" },
  { key: "last_name", label: "Last Name" },
] as const;
function update(value: Partial<RewriteCommercialContract["credit_consent"]>) {
  if (!props.readonly)
    emit("update:modelValue", {
      ...props.modelValue,
      credit_consent: { ...consent.value, ...value },
    });
}
</script>

<template>
  <div class="space-y-5">
    <section aria-label="Customer name" class="rounded-md border border-surface-200 p-3">
      <h3 class="m-0 mb-2 text-sm font-semibold text-surface-900">Customer Name</h3>
      <div v-if="namedInsuredNames.length" class="space-y-2">
        <InputText
          v-for="(name, index) in namedInsuredNames"
          :key="index"
          :model-value="name"
          :aria-label="`Named insured ${index + 1}`"
          readonly
          class="w-full"
        />
      </div>
      <p v-else class="m-0 text-sm text-surface-500">
        Select named insureds on Policy Information.
      </p>
    </section>
    <div class="grid grid-cols-1 items-start gap-5 lg:grid-cols-2">
      <fieldset class="m-0 min-w-0 rounded-md border border-surface-200 p-3">
        <legend class="px-1 text-sm font-semibold text-surface-900">Postal Address</legend>
        <RewriteCommercialAddressFields
          :model-value="postalAddress ?? modelValue.postal_address"
          readonly
        />
        <p class="m-0 mt-2 text-sm text-surface-500">From the account address.</p>
      </fieldset>
      <fieldset class="m-0 min-w-0 rounded-md border border-surface-200 p-3">
        <legend class="px-1 text-sm font-semibold text-surface-900">Credit Consent</legend>
        <div class="flex items-start gap-2 mb-4">
          <Checkbox
            input-id="commercial-credit-consent"
            :model-value="consent.received"
            binary
            :disabled="readonly"
            @update:model-value="update({ received: $event })"
          />
          <label for="commercial-credit-consent" class="text-sm text-surface-700"
            >Consent has been received (verbal or written) from the Insured</label
          >
        </div>
        <div v-if="consent.received" class="grid grid-cols-1 gap-3 sm:grid-cols-3 mb-4">
          <div v-for="field in nameFields" :key="field.key" class="flex flex-col gap-1">
            <label
              :for="`commercial-consent-${field.key}`"
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >{{ field.label }}</label
            >
            <InputText
              :id="`commercial-consent-${field.key}`"
              :model-value="consent[field.key]"
              :readonly="readonly"
              class="w-full"
              @update:model-value="update({ [field.key]: $event || null })"
            />
          </div>
          <div class="flex flex-col gap-1 sm:col-span-3">
            <label
              for="commercial-consent-dob"
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Date of Birth</label
            >
            <InputText
              id="commercial-consent-dob"
              type="date"
              :model-value="consent.date_of_birth"
              :readonly="readonly"
              class="w-full"
              @update:model-value="update({ date_of_birth: $event || null })"
            />
          </div>
        </div>
        <div class="flex flex-col gap-1 mb-4">
          <label
            for="commercial-consent-phone"
            class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Primary Phone Number</label
          >
          <InputText
            id="commercial-consent-phone"
            type="tel"
            :model-value="consent.phone"
            :readonly="readonly"
            class="w-full"
            @update:model-value="update({ phone: $event || null })"
          />
        </div>
        <h4 class="m-0 mb-2 text-sm font-semibold text-surface-900">Home Address</h4>
        <RewriteCommercialAddressFields
          :model-value="consent.home_address"
          :readonly="readonly"
          @update:model-value="update({ home_address: $event })"
        />
      </fieldset>
    </div>
  </div>
</template>
