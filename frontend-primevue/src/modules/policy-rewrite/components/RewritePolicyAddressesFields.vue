<template>
  <div class="policy-address-fields">
    <!-- Mailing Address -->
    <div class="flex flex-col gap-2 pt-2 border-t border-surface-100">
      <div class="flex items-center gap-2">
        <Checkbox
          :model-value="modelValue.mailing_same_as_account"
          binary
          :input-id="mailingSameId"
          :disabled="readonly"
          @update:model-value="toggleMailingSameAsAccount($event)"
        />
        <label :for="mailingSameId" class="text-sm text-surface-700"
          >Mailing address same as account</label
        >
      </div>
      <div v-if="!modelValue.mailing_same_as_account" class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-1 col-span-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Address Line 1</label
          >
          <InputText
            :model-value="modelValue.mailing_address1"
            class="w-full"
            :disabled="readonly"
            @update:model-value="patch({ mailing_address1: $event || null })"
          />
        </div>
        <div class="flex flex-col gap-1 col-span-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Address Line 2</label
          >
          <InputText
            :model-value="modelValue.mailing_address2"
            class="w-full"
            :disabled="readonly"
            @update:model-value="patch({ mailing_address2: $event || null })"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >City</label
          >
          <InputText
            :model-value="modelValue.mailing_city"
            class="w-full"
            :disabled="readonly"
            @update:model-value="patch({ mailing_city: $event || null })"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Province</label
          >
          <InputText
            :model-value="modelValue.mailing_province"
            class="w-full"
            :disabled="readonly"
            @update:model-value="patch({ mailing_province: $event || null })"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Postal Code</label
          >
          <InputText
            :model-value="modelValue.mailing_postal_code"
            class="w-full"
            :disabled="readonly"
            @update:model-value="patch({ mailing_postal_code: $event || null })"
          />
        </div>
      </div>
      <div v-else class="flex flex-col gap-2">
        <div class="text-sm text-surface-500">
          {{ displayedMailingFromAccount }}
        </div>
        <div
          v-if="accountAddressDiffers && !refreshAccountAddress"
          class="flex flex-wrap items-center justify-between gap-2 rounded-[2px] border border-amber-200 bg-amber-50/70 px-2.5 py-2 text-xs text-surface-700"
        >
          <span>
            Account address is now:
            <strong class="font-medium text-surface-900">{{ accountAddressDisplay }}</strong>
          </span>
          <Button
            v-if="!readonly"
            label="Use updated account address"
            icon="pi pi-refresh"
            size="small"
            severity="secondary"
            outlined
            @click="emit('update:refreshAccountAddress', true)"
          />
        </div>
        <div
          v-else-if="accountAddressDiffers && refreshAccountAddress"
          class="flex flex-wrap items-center justify-between gap-2 rounded-[2px] border border-primary/30 bg-primary/5 px-2.5 py-1.5 text-xs text-surface-700"
        >
          <span>Will update from the current account address on save.</span>
          <Button
            v-if="!readonly"
            label="Keep saved address"
            size="small"
            text
            @click="emit('update:refreshAccountAddress', false)"
          />
        </div>
      </div>
    </div>

    <!-- Risk Address -->
    <div v-if="!hideRiskAddress" class="flex flex-col gap-2 pt-2 border-t border-surface-100">
      <div class="flex items-center gap-2">
        <Checkbox
          :model-value="modelValue.risk_same_as_mailing"
          binary
          :input-id="riskSameId"
          :disabled="readonly"
          @update:model-value="patch({ risk_same_as_mailing: Boolean($event) })"
        />
        <label :for="riskSameId" class="text-sm text-surface-700"
          >Risk address same as mailing address</label
        >
      </div>
      <div v-if="!modelValue.risk_same_as_mailing" class="grid grid-cols-2 gap-4">
        <div class="flex flex-col gap-1 col-span-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Address Line 1</label
          >
          <InputText
            :model-value="modelValue.risk_address1"
            class="w-full"
            :disabled="readonly"
            @update:model-value="patch({ risk_address1: $event || null })"
          />
        </div>
        <div class="flex flex-col gap-1 col-span-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Address Line 2</label
          >
          <InputText
            :model-value="modelValue.risk_address2"
            class="w-full"
            :disabled="readonly"
            @update:model-value="patch({ risk_address2: $event || null })"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >City</label
          >
          <InputText
            :model-value="modelValue.risk_city"
            class="w-full"
            :disabled="readonly"
            @update:model-value="patch({ risk_city: $event || null })"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Province</label
          >
          <InputText
            :model-value="modelValue.risk_province"
            class="w-full"
            :disabled="readonly"
            @update:model-value="patch({ risk_province: $event || null })"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
            >Postal Code</label
          >
          <InputText
            :model-value="modelValue.risk_postal_code"
            class="w-full"
            :disabled="readonly"
            @update:model-value="patch({ risk_postal_code: $event || null })"
          />
        </div>
      </div>
      <div v-else class="text-sm text-surface-500">{{ resolvedMailingDisplay }}</div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, useId } from "vue";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import type { Account } from "@/services/accountsApi";
import type { RewritePolicyInformation } from "@/services/policyRewriteApi";

export type SavedPolicyAddresses = {
  mailing?: Record<string, string | null> | null;
  risk?: Record<string, string | null> | null;
};

const ADDRESS_KEYS = ["address1", "address2", "city", "province", "postal_code"] as const;

const props = withDefaults(
  defineProps<{
    modelValue: RewritePolicyInformation;
    account: Account | null;
    savedAddresses?: SavedPolicyAddresses | null;
    refreshAccountAddress?: boolean;
    readonly?: boolean;
    hideRiskAddress?: boolean;
  }>(),
  {
    savedAddresses: null,
    refreshAccountAddress: false,
    readonly: false,
    hideRiskAddress: false,
  },
);

const emit = defineEmits<{
  "update:modelValue": [value: RewritePolicyInformation];
  "update:refreshAccountAddress": [value: boolean];
}>();

const mailingSameId = useId();
const riskSameId = useId();

function normalizePart(value: string | null | undefined): string {
  return (value ?? "").trim();
}

function formatAddress(
  addr: Record<string, string | null | undefined> | null | undefined,
  emptyLabel = "—",
): string {
  if (!addr) return emptyLabel;
  const parts = [
    addr.address1,
    addr.address2,
    [addr.city, addr.province].filter(Boolean).join(", "),
    addr.postal_code,
  ]
    .map((part) => (part ?? "").trim())
    .filter(Boolean);
  return parts.length ? parts.join(" · ") : emptyLabel;
}

function addressesEqual(
  a: Record<string, string | null | undefined> | null | undefined,
  b: Record<string, string | null | undefined> | null | undefined,
): boolean {
  return ADDRESS_KEYS.every((key) => normalizePart(a?.[key]) === normalizePart(b?.[key]));
}

const accountAddressRecord = computed(() => {
  const a = props.account;
  if (!a) return null;
  return {
    address1: a.address1 ?? null,
    address2: a.address2 ?? null,
    city: a.city ?? null,
    province: a.province ?? null,
    postal_code: a.postal_code ?? null,
  };
});

const accountAddressDisplay = computed(() => {
  if (!props.account) return "—";
  return formatAddress(accountAddressRecord.value, "No address on file for this account.");
});

const savedMailingDisplay = computed(() =>
  formatAddress(props.savedAddresses?.mailing, "Not recorded"),
);

const accountAddressDiffers = computed(() => {
  if (!props.savedAddresses || !props.account || !props.modelValue.mailing_same_as_account) {
    return false;
  }
  return !addressesEqual(props.savedAddresses.mailing, accountAddressRecord.value);
});

const displayedMailingFromAccount = computed(() => {
  if (props.savedAddresses && !props.refreshAccountAddress) {
    return savedMailingDisplay.value;
  }
  return accountAddressDisplay.value;
});

const resolvedMailingDisplay = computed(() => {
  if (!props.modelValue.mailing_same_as_account) {
    return formatAddress({
      address1: props.modelValue.mailing_address1,
      address2: props.modelValue.mailing_address2,
      city: props.modelValue.mailing_city,
      province: props.modelValue.mailing_province,
      postal_code: props.modelValue.mailing_postal_code,
    });
  }
  return displayedMailingFromAccount.value;
});

function patch(updates: Partial<RewritePolicyInformation>) {
  emit("update:modelValue", { ...props.modelValue, ...updates });
}

function toggleMailingSameAsAccount(checked: boolean) {
  const next = Boolean(checked);
  patch({ mailing_same_as_account: next });
  if (!next) {
    if (props.refreshAccountAddress) emit("update:refreshAccountAddress", false);
  } else if (props.savedAddresses) {
    emit("update:refreshAccountAddress", true);
  }
}
</script>

<style scoped>
.policy-address-fields {
  display: flex;
  flex-direction: column;
  min-width: 0;
  gap: 0;
  border: 1px solid var(--p-content-border-color);
  border-radius: 2px;
  background: var(--p-content-background);
  padding: 0.65rem;
}
.policy-address-fields .grid > div {
  display: grid;
  grid-template-columns: minmax(0, 40%) minmax(0, 1fr);
  align-items: center;
  gap: 0.75rem;
  min-width: 0;
  max-width: none;
  min-height: 38px;
  padding: 0.4rem 0.65rem;
  border-bottom: 1px solid var(--p-content-border-color);
}
.policy-address-fields .grid label {
  margin: 0;
  font-size: 0.8rem;
  font-weight: 400;
  text-transform: none;
  letter-spacing: 0;
  color: var(--p-text-color);
}
.policy-address-fields > div {
  padding-block: 0.65rem;
}
.policy-address-fields > div:first-child {
  padding-top: 0;
  border-top: 0;
}
.policy-address-fields > div:last-child {
  padding-bottom: 0;
}
.policy-address-fields .grid {
  display: flex;
  flex-direction: column;
  gap: 0;
}
.policy-address-fields :deep(.p-inputtext) {
  min-width: 0;
  padding: 0.3rem 0.45rem;
  font-size: 0.8rem;
}
</style>
