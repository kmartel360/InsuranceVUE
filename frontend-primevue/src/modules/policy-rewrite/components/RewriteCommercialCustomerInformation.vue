<script setup lang="ts">
import { computed, useId } from "vue";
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
const id = useId();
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
  <div class="customer-information">
    <section aria-label="Customer name" class="customer-group">
      <div class="customer-row customer-field">
        <span :id="`${id}-customer-name`" class="customer-label text-sm text-surface-700">
          Customer Name
        </span>
        <div
          v-if="namedInsuredNames.length"
          role="group"
          :aria-labelledby="`${id}-customer-name`"
          class="min-w-0 space-y-2"
        >
          <InputText
            v-for="(name, index) in namedInsuredNames"
            :key="index"
            :model-value="name"
            :aria-label="`Named insured ${index + 1}`"
            readonly
            size="small"
            class="w-full"
          />
        </div>
        <p v-else class="customer-helper m-0 text-sm">
          Select named insureds on Policy Information.
        </p>
      </div>
    </section>
    <section :aria-labelledby="`${id}-postal-title`" class="customer-group">
      <h3 :id="`${id}-postal-title`" class="customer-title m-0 text-sm font-semibold">
        Postal Address
      </h3>
      <div class="customer-row">
        <RewriteCommercialAddressFields
          :model-value="postalAddress ?? modelValue.postal_address"
          readonly
          sourced
          aria-label="Postal Address"
        />
        <p class="customer-helper m-0 mt-1 text-xs">
          <i class="pi pi-lock mr-1" aria-hidden="true" />From the account address.
        </p>
      </div>
    </section>
    <section :aria-labelledby="`${id}-credit-title`" class="customer-group customer-credit-consent">
      <h3 :id="`${id}-credit-title`" class="customer-title m-0 text-sm font-semibold">
        Credit Consent
      </h3>
      <div class="customer-row customer-field">
        <label for="commercial-credit-consent" class="customer-label text-sm text-surface-700">
          Consent has been received (verbal or written) from the Insured
        </label>
        <Checkbox
          input-id="commercial-credit-consent"
          :model-value="consent.received"
          binary
          :disabled="readonly"
          @update:model-value="update({ received: $event })"
        />
      </div>
      <template v-if="consent.received">
        <div class="customer-line customer-line--names">
          <div v-for="field in nameFields" :key="field.key" class="customer-row customer-field">
            <label
              :for="`commercial-consent-${field.key}`"
              class="customer-label text-sm text-surface-700"
              >{{ field.label }}</label
            >
            <InputText
              :id="`commercial-consent-${field.key}`"
              :model-value="consent[field.key]"
              :readonly="readonly"
              size="small"
              class="w-full"
              @update:model-value="update({ [field.key]: $event || null })"
            />
          </div>
        </div>
        <div class="customer-row customer-field">
          <label for="commercial-consent-dob" class="customer-label text-sm text-surface-700"
            >Date of Birth</label
          >
          <InputText
            id="commercial-consent-dob"
            type="date"
            :model-value="consent.date_of_birth"
            :readonly="readonly"
            size="small"
            class="w-full"
            @update:model-value="update({ date_of_birth: $event || null })"
          />
        </div>
        <div class="customer-row customer-field">
          <label for="commercial-consent-phone" class="customer-label text-sm text-surface-700"
            >Primary Phone Number</label
          >
          <InputText
            id="commercial-consent-phone"
            type="tel"
            :model-value="consent.phone"
            :readonly="readonly"
            size="small"
            class="w-full"
            @update:model-value="update({ phone: $event || null })"
          />
        </div>
        <div class="customer-row customer-field customer-field--address">
          <span :id="`${id}-home-address`" class="customer-label text-sm text-surface-700">
            Home Address
          </span>
          <RewriteCommercialAddressFields
            :model-value="consent.home_address"
            :readonly="readonly"
            :aria-labelledby="`${id}-home-address`"
            @update:model-value="update({ home_address: $event })"
          />
        </div>
      </template>
    </section>
  </div>
</template>

<style scoped>
.customer-information {
  container: commercial-customer / inline-size;
  --commercial-control-height: calc(
    var(--p-form-field-sm-font-size) * 1.5 + var(--p-form-field-sm-padding-y) * 2 + 2px
  );
  --row-pad-x: 0.85rem;
  --row-pad-y: 0.5rem;
  --band-pad-y: calc(var(--row-pad-y) + (var(--commercial-control-height) - 1.25rem) / 2);
  --group-line: color-mix(in srgb, var(--p-blue-500) 30%, var(--p-content-background));
  --commercial-muted: color-mix(in srgb, var(--p-text-muted-color) 80%, var(--p-text-color));
  display: grid;
  gap: 1rem;
  min-width: 0;
}
.customer-group {
  container: commercial-customer-group / inline-size;
  min-width: 0;
  border: 1px solid var(--group-line);
  border-radius: 0.5rem;
  background: color-mix(in srgb, var(--p-blue-500) 6%, var(--p-content-background));
  overflow-wrap: anywhere;
}
.customer-title {
  padding: var(--band-pad-y) var(--row-pad-x);
  line-height: 1.25rem;
  color: color-mix(in srgb, var(--p-blue-500) 50%, var(--p-text-hover-color));
  background: color-mix(in srgb, var(--p-blue-500) 13%, var(--p-content-background));
  border-bottom: 1px solid var(--group-line);
  border-radius: 0.5rem 0.5rem 0 0;
}
.customer-row {
  padding: var(--row-pad-y) var(--row-pad-x);
}
.customer-row + .customer-row,
.customer-row + .customer-line,
.customer-line + .customer-row {
  border-top: 1px solid var(--group-line);
}
.customer-field {
  display: grid;
  grid-template-columns: minmax(0, 42fr) minmax(0, 58fr);
  align-items: center;
  gap: 0.5rem;
  min-height: var(--commercial-control-height);
}
.customer-label {
  line-height: calc(var(--commercial-control-height) / 2);
}
.customer-field--address {
  align-items: start;
}
.customer-field--address > .customer-label {
  padding-top: calc(1.2rem + var(--commercial-control-height) / 4);
}
.customer-helper {
  color: var(--commercial-muted);
}
@container commercial-customer-group (min-width: 60rem) {
  .customer-line--names {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .customer-line--names > .customer-row {
    border: 0;
    box-shadow: inset 1px 0 var(--group-line);
  }
}
@container commercial-customer (max-width: 30rem) {
  .customer-field--address {
    grid-template-columns: minmax(0, 1fr);
  }
  .customer-field--address > .customer-label {
    padding-top: 0;
  }
}
</style>
