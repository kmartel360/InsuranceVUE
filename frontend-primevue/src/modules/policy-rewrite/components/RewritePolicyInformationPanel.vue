<template>
  <div class="policy-information-panel bg-surface-50 flex flex-col gap-5">
    <div class="policy-information-columns">
      <section class="policy-people-pane min-w-0">
        <h4 class="m-0 mb-3 text-xs font-semibold uppercase text-surface-500">Named Insureds</h4>
        <!-- Named Insureds -->
        <div class="policy-insured-fields flex flex-col gap-1.5">
          <div v-if="eligibleMembers.length === 0" class="text-sm text-surface-400 py-1">
            No eligible members on this account.
          </div>
          <div v-else class="flex flex-col gap-1.5">
            <div
              v-for="m in eligibleMembers"
              :key="m.id"
              class="flex items-center gap-3 px-3 py-2 rounded-[2px] border transition-colors"
              :class="
                selectedMemberIds.includes(m.id)
                  ? 'border-primary bg-primary/5'
                  : 'border-surface-200 bg-surface-0 hover:border-surface-300'
              "
            >
              <i
                class="pi pi-building text-sm text-surface-400 shrink-0"
                v-if="m.member_type === 'entity'"
              />
              <i class="pi pi-user text-sm text-surface-400 shrink-0" v-else />
              <div class="flex-1 min-w-0">
                <span class="text-sm font-semibold text-surface-900">
                  {{
                    m.member_type === "entity"
                      ? (m.company_name ?? "—")
                      : `${m.first_name ?? ""} ${m.last_name ?? ""}`.trim()
                  }}
                </span>
                <Tag v-if="m.is_primary" value="Primary" severity="info" class="ml-2 text-xs!" />
              </div>
              <Button
                v-if="!readonly && !selectedMemberIds.includes(m.id)"
                icon="pi pi-plus"
                text
                size="small"
                class="h-7! w-7!"
                aria-label="Add as named insured"
                v-tooltip.top="'Add as named insured'"
                @click="toggleMember(m.id)"
              />
              <Button
                v-else-if="!readonly"
                icon="pi pi-check"
                text
                size="small"
                class="h-7! w-7!"
                severity="secondary"
                aria-label="Remove named insured"
                v-tooltip.top="'Remove'"
                @click="toggleMember(m.id)"
              />
            </div>
          </div>
        </div>
      </section>
      <section class="policy-details-pane min-w-0">
        <h4 class="m-0 mb-3 text-xs font-semibold uppercase text-surface-500">Policy Details</h4>
        <div class="policy-details-fields">
          <div v-if="$slots.line" class="policy-line-field"><slot name="line" /></div>
          <div class="policy-field-row flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
              >Policy Number</label
            >
            <InputText
              v-model="form.policy_number"
              class="w-full"
              :disabled="readonly || lockedIdentity || renewalIdentity"
            />
          </div>
          <!-- Insurance Company + dates + premium (locked after issue) -->
          <div class="policy-field-row flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
              >Insurance Company</label
            >
            <Select
              v-model="form.insurance_company_id"
              :options="companyOptions"
              option-label="name"
              option-value="id"
              placeholder="Select company..."
              class="w-full"
              filter
              :disabled="readonly || lockedIdentity || renewalIdentity"
            />
          </div>
          <div class="policy-agreement-field"><slot name="agreement" /></div>

          <div class="policy-date-fields grid grid-cols-2 gap-4">
            <div class="policy-field-row flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                >Start Date</label
              >
              <DatePicker
                v-model="startDateObj"
                date-format="yy-mm-dd"
                class="w-full"
                :disabled="readonly || lockedIdentity || renewalIdentity"
              />
            </div>
            <div class="policy-field-row flex flex-col gap-1">
              <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                >Expiry Date</label
              >
              <DatePicker
                v-model="expiryDateObj"
                date-format="yy-mm-dd"
                class="w-full"
                :disabled="readonly || lockedIdentity"
              />
            </div>
          </div>

          <div class="policy-field-row flex flex-col gap-1 max-w-60">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
              >Premium</label
            >
            <InputNumber
              v-model="form.premium"
              mode="currency"
              currency="CAD"
              locale="en-CA"
              :min-fraction-digits="2"
              class="w-full"
              :disabled="readonly || lockedIdentity"
            />
          </div>
        </div>
      </section>
      <section class="policy-address-pane min-w-0">
        <h4 class="m-0 mb-3 text-xs font-semibold uppercase text-surface-500">Addresses</h4>
        <div class="policy-address-fields">
          <!-- Mailing Address -->
          <div class="flex flex-col gap-2 pt-2 border-t border-surface-100">
            <div class="flex items-center gap-2">
              <Checkbox
                v-model="form.mailing_same_as_account"
                binary
                :input-id="mailingSameId"
                :disabled="readonly"
              />
              <label :for="mailingSameId" class="text-sm text-surface-700"
                >Mailing address same as account</label
              >
            </div>
            <div v-if="!form.mailing_same_as_account" class="grid grid-cols-2 gap-4">
              <div class="flex flex-col gap-1 col-span-2">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Address Line 1</label
                >
                <InputText v-model="form.mailing_address1" class="w-full" :disabled="readonly" />
              </div>
              <div class="flex flex-col gap-1 col-span-2">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Address Line 2</label
                >
                <InputText v-model="form.mailing_address2" class="w-full" :disabled="readonly" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >City</label
                >
                <InputText v-model="form.mailing_city" class="w-full" :disabled="readonly" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Province</label
                >
                <InputText v-model="form.mailing_province" class="w-full" :disabled="readonly" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Postal Code</label
                >
                <InputText v-model="form.mailing_postal_code" class="w-full" :disabled="readonly" />
              </div>
            </div>
            <div v-else class="text-sm text-surface-500">
              {{ accountAddressDisplay }}
            </div>
          </div>

          <!-- Risk Address -->
          <div v-if="!hideRiskAddress" class="flex flex-col gap-2 pt-2 border-t border-surface-100">
            <div class="flex items-center gap-2">
              <Checkbox
                v-model="form.risk_same_as_mailing"
                binary
                :input-id="riskSameId"
                :disabled="readonly"
              />
              <label :for="riskSameId" class="text-sm text-surface-700"
                >Risk address same as mailing address</label
              >
            </div>
            <div v-if="!form.risk_same_as_mailing" class="grid grid-cols-2 gap-4">
              <div class="flex flex-col gap-1 col-span-2">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Address Line 1</label
                >
                <InputText v-model="form.risk_address1" class="w-full" :disabled="readonly" />
              </div>
              <div class="flex flex-col gap-1 col-span-2">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Address Line 2</label
                >
                <InputText v-model="form.risk_address2" class="w-full" :disabled="readonly" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >City</label
                >
                <InputText v-model="form.risk_city" class="w-full" :disabled="readonly" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Province</label
                >
                <InputText v-model="form.risk_province" class="w-full" :disabled="readonly" />
              </div>
              <div class="flex flex-col gap-1">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1"
                  >Postal Code</label
                >
                <InputText v-model="form.risk_postal_code" class="w-full" :disabled="readonly" />
              </div>
            </div>
            <div v-else class="text-sm text-surface-500">{{ resolvedMailingDisplay }}</div>
          </div>
        </div>
      </section>
    </div>
    <slot />
    <div v-if="!readonly && showSave">
      <Button
        :label="saveLabel ?? 'Save'"
        icon="pi pi-check"
        :loading="saveLoading"
        @click="save"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, useId, watch } from "vue";
import Button from "primevue/button";
import Select from "primevue/select";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import DatePicker from "primevue/datepicker";
import Checkbox from "primevue/checkbox";
import Tag from "primevue/tag";
import type { Account, AccountMember } from "@/services/accountsApi";
import type { RewritePolicyInformationDraft } from "@/services/policyRewriteApi";

const props = withDefaults(
  defineProps<{
    account: Account | null;
    members?: AccountMember[];
    readonly?: boolean;
    modelValue: RewritePolicyInformationDraft;
    companyChoices: { id: number; name: string }[];
    saveLabel?: string;
    saveLoading?: boolean;
    lockedIdentity?: boolean;
    renewalIdentity?: boolean;
    hideRiskAddress?: boolean;
    showSave?: boolean;
  }>(),
  { readonly: false, hideRiskAddress: false, showSave: true },
);

const emit = defineEmits<{
  "update:modelValue": [value: RewritePolicyInformationDraft];
  "save-draft": [];
}>();

const companyOptions = computed(() => props.companyChoices);
const mailingSameId = useId();
const riskSameId = useId();
const selectedMemberIds = ref<number[]>([]);

// Entity first, then insured only — contacts are never named insureds
const eligibleMembers = computed(() => [
  ...(props.members ?? []).filter((m) => m.member_type === "entity"),
  ...(props.members ?? []).filter((m) => m.member_type === "insured"),
]);

function toggleMember(id: number) {
  const idx = selectedMemberIds.value.indexOf(id);
  if (idx === -1) selectedMemberIds.value.push(id);
  else selectedMemberIds.value.splice(idx, 1);
}

const form = ref<Omit<RewritePolicyInformationDraft, "named_insured_ids">>({ ...props.modelValue });
let syncingFromProps = false;
watch(
  () => props.modelValue,
  (value) => {
    const { named_insured_ids, ...fields } = value;
    syncingFromProps = true;
    if (JSON.stringify(form.value) !== JSON.stringify(fields)) form.value = { ...fields };
    if (JSON.stringify(selectedMemberIds.value) !== JSON.stringify(named_insured_ids))
      selectedMemberIds.value = [...named_insured_ids];
    syncingFromProps = false;
  },
  { immediate: true, deep: true, flush: "sync" },
);
watch(
  [form, selectedMemberIds],
  () => {
    if (syncingFromProps) return;
    const value = { ...form.value, named_insured_ids: [...selectedMemberIds.value] };
    if (JSON.stringify(value) !== JSON.stringify(props.modelValue))
      emit("update:modelValue", value);
  },
  { deep: true, flush: "sync" },
);

const startDateObj = computed({
  get: () => (form.value.start_date ? new Date(`${form.value.start_date}T00:00:00`) : null),
  set: (d: Date | null) => {
    form.value.start_date = d ? toIso(d) : null;
  },
});
const expiryDateObj = computed({
  get: () => (form.value.expiry_date ? new Date(`${form.value.expiry_date}T00:00:00`) : null),
  set: (d: Date | null) => {
    form.value.expiry_date = d ? toIso(d) : null;
  },
});
function toIso(d: Date) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

const accountAddressDisplay = computed(() => {
  const a = props.account;
  if (!a) return "—";
  const parts = [
    a.address1,
    a.address2,
    [a.city, a.province].filter(Boolean).join(", "),
    a.postal_code,
  ].filter(Boolean);
  return parts.length ? parts.join(" · ") : "No address on file for this account.";
});

const resolvedMailingDisplay = computed(() => {
  if (!form.value.mailing_same_as_account) {
    const parts = [
      form.value.mailing_address1,
      form.value.mailing_address2,
      [form.value.mailing_city, form.value.mailing_province].filter(Boolean).join(", "),
      form.value.mailing_postal_code,
    ].filter(Boolean);
    return parts.length ? parts.join(" · ") : "—";
  }
  return accountAddressDisplay.value;
});

function save() {
  emit("save-draft");
}

const draftStartDate = computed(() => form.value.start_date);
defineExpose({ save, draftStartDate });
</script>

<style scoped>
.policy-information-panel {
  padding: 1rem;
}
.policy-information-columns {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  grid-template-areas: "details" "insureds" "addresses";
  align-items: start;
  gap: 1.5rem;
}
.policy-details-pane {
  grid-area: details;
}
.policy-people-pane {
  grid-area: insureds;
}
.policy-address-pane {
  grid-area: addresses;
}
.policy-details-fields,
.policy-insured-fields,
.policy-address-fields {
  display: flex;
  flex-direction: column;
  min-width: 0;
  gap: 0;
  border: 1px solid var(--p-content-border-color);
  border-radius: 2px;
  background: var(--p-content-background);
}
.policy-insured-fields,
.policy-address-fields {
  padding: 0.65rem;
}
.policy-field-row,
.policy-line-field :deep(.flex-col),
.policy-agreement-field :deep(.flex-col),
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
.policy-field-row > label,
.policy-agreement-field :deep(label),
.policy-address-fields .grid label {
  margin: 0;
  font-size: 0.8rem;
  font-weight: 400;
  text-transform: none;
  letter-spacing: 0;
  color: var(--p-text-color);
}
.policy-field-row > p,
.policy-agreement-field :deep(p),
.policy-agreement-field :deep(.p-message),
.policy-agreement-field :deep(button) {
  grid-column: 1 / -1;
}
.policy-date-fields {
  display: contents;
}
.policy-details-fields > :last-child {
  border-bottom: 0;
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
.policy-information-panel :deep(.p-inputtext),
.policy-information-panel :deep(.p-select-label) {
  min-width: 0;
  padding: 0.3rem 0.45rem;
  font-size: 0.8rem;
}
.policy-information-panel :deep(.p-inputnumber),
.policy-information-panel :deep(.p-datepicker) {
  min-width: 0;
  width: 100%;
}
.policy-information-panel :deep(.p-select-dropdown) {
  width: 1.8rem;
}
@media (min-width: 1280px) {
  .policy-information-columns {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    grid-template-areas: "details insureds" "details addresses";
  }
}
</style>
