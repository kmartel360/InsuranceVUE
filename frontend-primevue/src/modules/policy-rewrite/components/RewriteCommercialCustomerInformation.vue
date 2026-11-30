<script setup lang="ts">
import { computed, useId } from "vue";
import InputText from "primevue/inputtext";
import Checkbox from "primevue/checkbox";
import RadioButton from "primevue/radiobutton";
import Button from "primevue/button";
import Message from "primevue/message";
import Textarea from "primevue/textarea";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import { defaultCommercialCustomerInformation } from "@/services/policyRewriteApi";
import type {
  RewriteCommercialContract,
  RewriteCommercialAddress,
  RewriteCommercialCustomerInformation,
  RewriteCommercialCurrentPolicy,
  RewriteCommercialOtherPolicy,
  RewriteCommercialClaim,
  RewriteCommercialLossPayee,
  RewriteCommercialAdditionalInsured,
} from "@/services/policyRewriteApi";
import RewriteCommercialAddressFields from "./RewriteCommercialAddressFields.vue";
import RewriteCommercialYesNo from "./RewriteCommercialYesNo.vue";
import RewriteCommercialCustomerRepeater from "./RewriteCommercialCustomerRepeater.vue";

const props = defineProps<{
  modelValue: RewriteCommercialContract;
  namedInsuredNames: string[];
  postalAddress?: RewriteCommercialAddress;
  readonly?: boolean;
}>();
const emit = defineEmits<{ "update:modelValue": [value: RewriteCommercialContract] }>();
const id = useId();
const consent = computed(() => props.modelValue.credit_consent);
const details = computed(
  () => props.modelValue.customer_information ?? defaultCommercialCustomerInformation(),
);
const situations = [
  { value: "new_venture", label: "N/A - New Venture" },
  { value: "currently_without_insurance", label: "Insured Is Currently Without Insurance" },
  { value: "other_explanation", label: "Other Explanation" },
] as const;
type InsuranceSituation = (typeof situations)[number]["value"];
const selectedSituations = computed(() =>
  situations.filter((item) => details.value.current_policies[item.value]),
);
const insuranceSituation = computed(() =>
  selectedSituations.value.length === 1 ? selectedSituations.value[0]!.value : null,
);
function setInsuranceSituation(value: InsuranceSituation | null) {
  updateSection("current_policies", {
    new_venture: value === "new_venture",
    currently_without_insurance: value === "currently_without_insurance",
    other_explanation: value === "other_explanation",
  });
}
const lossPayees = computed(() => details.value.loss_payees?.rows ?? []);
const leaseAgreements = computed(
  () => details.value.lease_agreements ?? { is_tenant: null, lease_reviewed: null },
);
const mortgagees = computed(() => details.value.mortgagees?.rows ?? []);
const additionalInsureds = computed(() => details.value.additional_insureds?.rows ?? []);
const lossPayeeColumns = [
  { key: "name_address", label: "Name and Address", weight: 2 },
  { key: "interest", label: "Interest" },
];
const additionalInsuredColumns = [
  { key: "name_address", label: "Additional Insured (Including Address)", weight: 2 },
  { key: "with_respect_to", label: "With Respect to" },
];
const policyTextLabels = { policy_type: "Policy Type", broker: "Broker", insurer: "Insurer" };
function isPolicyTextColumn(key: string): key is keyof typeof policyTextLabels {
  return key === "policy_type" || key === "broker" || key === "insurer";
}
const policyColumns = [
  { key: "policy_type", label: "Policy Type" },
  { key: "broker", label: "Broker" },
  { key: "insurer", label: "Insurer" },
  { key: "expiry_date", label: "Expiry Date" },
];
const currentColumns = [
  ...policyColumns,
  { key: "expiring_premium", label: "Expiring Premium" },
  { key: "target_premium", label: "Target Premium" },
  { key: "renewal_offered", label: "Renewal Offered?" },
];
const otherColumns = [
  ...policyColumns,
  { key: "marketing", label: "Are you marketing this policy as well?" },
];
const claimColumns = [
  { key: "loss_date", label: "Loss Date" },
  { key: "loss_type", label: "Type of Loss" },
  { key: "description", label: "Description of Loss", weight: 2 },
  { key: "amount_paid", label: "Amount Paid" },
  { key: "status", label: "Open or Closed" },
  { key: "reserve", label: "Reserve (if open)" },
];
const claimStatuses = [
  { label: "Open", value: "open" },
  { label: "Closed", value: "closed" },
];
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
function updateSection<K extends keyof RewriteCommercialCustomerInformation>(
  section: K,
  value: Partial<RewriteCommercialCustomerInformation[K]>,
) {
  if (!props.readonly)
    emit("update:modelValue", {
      ...props.modelValue,
      customer_information: {
        ...details.value,
        [section]: { ...details.value[section], ...value },
      },
    });
}
function policyRow() {
  return {
    id: crypto.randomUUID(),
    policy_type: null,
    broker: null,
    insurer: null,
    expiry_date: null,
  };
}
function addCurrent() {
  updateSection("current_policies", {
    rows: [
      ...details.value.current_policies.rows,
      {
        ...policyRow(),
        expiring_premium: null,
        target_premium: null,
        renewal_offered: null,
      },
    ],
  });
}
function addOther() {
  updateSection("other_policies", {
    rows: [
      ...details.value.other_policies.rows,
      {
        ...policyRow(),
        marketing: null,
      },
    ],
  });
}
function addClaim() {
  updateSection("claims", {
    rows: [
      ...details.value.claims.rows,
      {
        id: crypto.randomUUID(),
        loss_date: null,
        loss_type: null,
        description: null,
        amount_paid: null,
        status: null,
        reserve: null,
      },
    ],
  });
}
function updateCurrent(id: string, value: Partial<RewriteCommercialCurrentPolicy>) {
  updateSection("current_policies", {
    rows: details.value.current_policies.rows.map((row) =>
      row.id === id ? { ...row, ...value } : row,
    ),
  });
}
function updateOther(id: string, value: Partial<RewriteCommercialOtherPolicy>) {
  updateSection("other_policies", {
    rows: details.value.other_policies.rows.map((row) =>
      row.id === id ? { ...row, ...value } : row,
    ),
  });
}
function updateClaim(id: string, value: Partial<RewriteCommercialClaim>) {
  updateSection("claims", {
    rows: details.value.claims.rows.map((row) => (row.id === id ? { ...row, ...value } : row)),
  });
}
function addLossPayee() {
  updateSection("loss_payees", {
    rows: [...lossPayees.value, { id: crypto.randomUUID(), name_address: null, interest: null }],
  });
}
function updateLossPayee(id: string, value: Partial<RewriteCommercialLossPayee>) {
  updateSection("loss_payees", {
    rows: lossPayees.value.map((row) => (row.id === id ? { ...row, ...value } : row)),
  });
}
function addMortgagee() {
  updateSection("mortgagees", {
    rows: [...mortgagees.value, { id: crypto.randomUUID(), name_address: null, interest: null }],
  });
}
function updateMortgagee(id: string, value: Partial<RewriteCommercialLossPayee>) {
  updateSection("mortgagees", {
    rows: mortgagees.value.map((row) => (row.id === id ? { ...row, ...value } : row)),
  });
}
function addAdditionalInsured() {
  updateSection("additional_insureds", {
    rows: [
      ...additionalInsureds.value,
      { id: crypto.randomUUID(), name_address: null, with_respect_to: null },
    ],
  });
}
function updateAdditionalInsured(id: string, value: Partial<RewriteCommercialAdditionalInsured>) {
  updateSection("additional_insureds", {
    rows: additionalInsureds.value.map((row) => (row.id === id ? { ...row, ...value } : row)),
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
        <div class="customer-row customer-field">
          <label for="commercial-consent-prior-address" class="customer-label text-sm text-surface-700"
            >Prior Address (if less than one year at current address)</label
          >
          <InputText
            id="commercial-consent-prior-address"
            :model-value="consent.prior_address ?? null"
            :readonly="readonly"
            size="small"
            class="w-full"
            @update:model-value="update({ prior_address: $event || null })"
          />
        </div>
      </template>
    </section>
    <section :aria-labelledby="`${id}-website-title`" class="customer-group">
      <h3 :id="`${id}-website-title`" class="customer-title m-0 text-sm font-semibold">Website</h3>
      <div class="customer-row customer-field">
        <label :for="`${id}-website`" class="customer-label text-sm text-surface-700"
          >Website Address</label
        >
        <InputText
          :id="`${id}-website`"
          :model-value="details.website.address"
          :readonly="readonly"
          size="small"
          class="w-full"
          @update:model-value="updateSection('website', { address: $event || null })"
        />
      </div>
      <div class="customer-row customer-field">
        <span class="customer-label text-sm text-surface-700">Have you reviewed the website?</span>
        <RewriteCommercialYesNo
          :model-value="details.website.reviewed"
          label="Have you reviewed the website?"
          :readonly="readonly"
          @update:model-value="updateSection('website', { reviewed: $event })"
        />
      </div>
    </section>
    <section :aria-labelledby="`${id}-experience-title`" class="customer-group">
      <h3 :id="`${id}-experience-title`" class="customer-title m-0 text-sm font-semibold">
        Experience
      </h3>
      <div class="customer-row customer-field">
        <label :for="`${id}-experience`" class="customer-label text-sm text-surface-700"
          >What is the Insured's related business experience?</label
        >
        <Textarea
          :id="`${id}-experience`"
          :model-value="details.experience.related_experience"
          :readonly="readonly"
          rows="2"
          class="w-full"
          @update:model-value="updateSection('experience', { related_experience: $event || null })"
        />
      </div>
      <div class="customer-row customer-field">
        <label :for="`${id}-business-duration`" class="customer-label text-sm text-surface-700"
          >How long has the Insured been in business under the insured name listed above?</label
        >
        <InputText
          :id="`${id}-business-duration`"
          :model-value="details.experience.time_under_insured_name"
          :readonly="readonly"
          size="small"
          class="w-full"
          @update:model-value="
            updateSection('experience', { time_under_insured_name: $event || null })
          "
        />
      </div>
      <div class="customer-row customer-field">
        <span class="customer-label text-sm text-surface-700"
          >Has the Insured ever operated under a different name?</span
        >
        <RewriteCommercialYesNo
          :model-value="details.experience.operated_under_different_name"
          label="Has the Insured ever operated under a different name?"
          :readonly="readonly"
          @update:model-value="
            updateSection('experience', { operated_under_different_name: $event })
          "
        />
      </div>
      <div
        v-if="details.experience.operated_under_different_name === true"
        class="customer-row customer-field"
      >
        <label :for="`${id}-different-name`" class="customer-label text-sm text-surface-700"
          >If yes, provide details:</label
        >
        <Textarea
          :id="`${id}-different-name`"
          :model-value="details.experience.different_name_details"
          :readonly="readonly"
          rows="2"
          class="w-full"
          @update:model-value="
            updateSection('experience', { different_name_details: $event || null })
          "
        />
      </div>
    </section>
    <section :aria-labelledby="`${id}-current-title`" class="customer-group">
      <h3 :id="`${id}-current-title`" class="customer-title m-0 text-sm font-semibold">
        Current or Most Recent Policy for This Particular Risk
      </h3>
      <RewriteCommercialCustomerRepeater
        :rows="details.current_policies.rows"
        :columns="currentColumns"
        label="Current or most recent policies"
        item-label="policy"
        :readonly="readonly"
        @add="addCurrent"
        @remove="
          updateSection('current_policies', {
            rows: details.current_policies.rows.filter((row) => row.id !== $event),
          })
        "
      >
        <template #cell="{ row, column, index }">
          <InputText
            v-if="isPolicyTextColumn(column)"
            :model-value="row[column]"
            :aria-label="`Current policy ${index + 1} ${policyTextLabels[column]}`"
            :readonly="readonly"
            size="small"
            class="w-full"
            @update:model-value="updateCurrent(row.id, { [column]: $event || null })"
          />
          <InputText
            v-else-if="column === 'expiry_date'"
            type="date"
            :model-value="row.expiry_date"
            :aria-label="`Current policy ${index + 1} expiry date`"
            :readonly="readonly"
            size="small"
            class="w-full"
            @update:model-value="updateCurrent(row.id, { expiry_date: $event || null })"
          />
          <InputNumber
            v-else-if="column === 'expiring_premium' || column === 'target_premium'"
            :model-value="row[column]"
            :aria-label="`Current policy ${index + 1} ${column === 'expiring_premium' ? 'expiring' : 'target'} premium`"
            :readonly="readonly"
            :min="0"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            size="small"
            fluid
            @update:model-value="updateCurrent(row.id, { [column]: $event })"
          />
          <RewriteCommercialYesNo
            v-else
            :model-value="row.renewal_offered"
            :label="`Current policy ${index + 1} renewal offered?`"
            :readonly="readonly"
            @update:model-value="updateCurrent(row.id, { renewal_offered: $event })"
          />
        </template>
      </RewriteCommercialCustomerRepeater>
      <div class="customer-row customer-field customer-divider">
        <span class="customer-label text-sm text-surface-700">Current Insurance Situation</span>
        <div role="radiogroup" aria-label="Current Insurance Situation" class="space-y-2">
          <label
            v-for="situation in situations"
            :key="situation.value"
            class="flex items-center gap-2 text-sm text-surface-700"
          >
            <RadioButton
              :model-value="insuranceSituation"
              :value="situation.value"
              :name="`${id}-insurance-situation`"
              :disabled="readonly"
              size="small"
              @update:model-value="setInsuranceSituation(situation.value)"
            />
            {{ situation.label }}
          </label>
          <Message v-if="selectedSituations.length > 1" severity="error" :closable="false">
            Conflicting saved insurance situations. Choose one answer before saving.
          </Message>
          <Button
            v-if="insuranceSituation && !readonly"
            label="Clear"
            aria-label="Clear current insurance situation"
            text
            size="small"
            @click="setInsuranceSituation(null)"
          />
        </div>
      </div>
      <div v-if="details.current_policies.other_explanation" class="customer-row customer-field">
        <label
          :for="`${id}-other-explanation-details`"
          class="customer-label text-sm text-surface-700"
          >Other Explanation Details</label
        >
        <Textarea
          :id="`${id}-other-explanation-details`"
          :model-value="details.current_policies.other_explanation_details"
          :readonly="readonly"
          rows="2"
          class="w-full"
          @update:model-value="
            updateSection('current_policies', { other_explanation_details: $event || null })
          "
        />
      </div>
    </section>
    <section :aria-labelledby="`${id}-other-policies-title`" class="customer-group">
      <h3 :id="`${id}-other-policies-title`" class="customer-title m-0 text-sm font-semibold">
        List Other Policies Held by Insured (Commercial Lines and/or Personal Lines)
      </h3>
      <RewriteCommercialCustomerRepeater
        :rows="details.other_policies.rows"
        :columns="otherColumns"
        label="Other policies held by insured"
        item-label="policy"
        :readonly="readonly"
        @add="addOther"
        @remove="
          updateSection('other_policies', {
            rows: details.other_policies.rows.filter((row) => row.id !== $event),
          })
        "
      >
        <template #cell="{ row, column, index }">
          <InputText
            v-if="isPolicyTextColumn(column)"
            :model-value="row[column]"
            :aria-label="`Other policy ${index + 1} ${policyTextLabels[column]}`"
            :readonly="readonly"
            size="small"
            class="w-full"
            @update:model-value="updateOther(row.id, { [column]: $event || null })"
          />
          <InputText
            v-else-if="column === 'expiry_date'"
            type="date"
            :model-value="row.expiry_date"
            :aria-label="`Other policy ${index + 1} expiry date`"
            :readonly="readonly"
            size="small"
            class="w-full"
            @update:model-value="updateOther(row.id, { expiry_date: $event || null })"
          />
          <RewriteCommercialYesNo
            v-else
            :model-value="row.marketing"
            :label="`Other policy ${index + 1} are you marketing this policy as well?`"
            :readonly="readonly"
            @update:model-value="updateOther(row.id, { marketing: $event })"
          />
        </template>
      </RewriteCommercialCustomerRepeater>
    </section>
    <section :aria-labelledby="`${id}-insurance-history-title`" class="customer-group">
      <h3 :id="`${id}-insurance-history-title`" class="customer-title m-0 text-sm font-semibold">
        Commercial Insurance History
      </h3>
      <div class="customer-row customer-field">
        <span class="customer-label text-sm text-surface-700"
          >Has any insurer cancelled, declined or refused to renew commercial insurance to the
          Insured within the past 5 years?</span
        >
        <RewriteCommercialYesNo
          :model-value="details.insurance_history.cancelled_declined_or_refused"
          label="Has any insurer cancelled, declined or refused to renew commercial insurance to the Insured within the past 5 years?"
          :readonly="readonly"
          @update:model-value="
            updateSection('insurance_history', { cancelled_declined_or_refused: $event })
          "
        />
      </div>
      <div
        v-if="details.insurance_history.cancelled_declined_or_refused === true"
        class="customer-row customer-field"
      >
        <label :for="`${id}-insurance-explanation`" class="customer-label text-sm text-surface-700"
          >If yes, please explain:</label
        >
        <Textarea
          :id="`${id}-insurance-explanation`"
          :model-value="details.insurance_history.explanation"
          :readonly="readonly"
          rows="2"
          class="w-full"
          @update:model-value="updateSection('insurance_history', { explanation: $event || null })"
        />
      </div>
    </section>
    <section :aria-labelledby="`${id}-claims-title`" class="customer-group">
      <h3 :id="`${id}-claims-title`" class="customer-title m-0 text-sm font-semibold">
        Claims Information (5 Years)
      </h3>
      <RewriteCommercialCustomerRepeater
        :rows="details.claims.rows"
        :columns="claimColumns"
        label="Claims information (5 years)"
        item-label="claim"
        :readonly="readonly"
        @add="addClaim"
        @remove="
          updateSection('claims', { rows: details.claims.rows.filter((row) => row.id !== $event) })
        "
      >
        <template #cell="{ row, column, index }">
          <InputText
            v-if="column === 'loss_date'"
            type="date"
            :model-value="row.loss_date"
            :aria-label="`Claim ${index + 1} loss date`"
            :readonly="readonly"
            size="small"
            class="w-full"
            @update:model-value="updateClaim(row.id, { loss_date: $event || null })"
          />
          <InputText
            v-else-if="column === 'loss_type'"
            :model-value="row.loss_type"
            :aria-label="`Claim ${index + 1} type of loss`"
            :readonly="readonly"
            size="small"
            class="w-full"
            @update:model-value="updateClaim(row.id, { loss_type: $event || null })"
          />
          <Textarea
            v-else-if="column === 'description'"
            :model-value="row.description"
            :aria-label="`Claim ${index + 1} description of loss`"
            :readonly="readonly"
            rows="2"
            class="w-full"
            @update:model-value="updateClaim(row.id, { description: $event || null })"
          />
          <InputNumber
            v-else-if="column === 'amount_paid'"
            :model-value="row.amount_paid"
            :aria-label="`Claim ${index + 1} amount paid`"
            :readonly="readonly"
            :min="0"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            size="small"
            fluid
            @update:model-value="updateClaim(row.id, { amount_paid: $event })"
          />
          <Select
            v-else-if="column === 'status'"
            :model-value="row.status"
            :options="claimStatuses"
            option-label="label"
            option-value="value"
            :aria-label="`Claim ${index + 1} open or closed`"
            :disabled="readonly"
            show-clear
            size="small"
            class="w-full"
            @update:model-value="updateClaim(row.id, { status: $event })"
          />
          <InputNumber
            v-else-if="row.status === 'open'"
            :model-value="row.reserve"
            :aria-label="`Claim ${index + 1} reserve`"
            :readonly="readonly"
            :min="0"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            size="small"
            fluid
            @update:model-value="updateClaim(row.id, { reserve: $event })"
          />
          <span
            v-else
            class="text-sm text-surface-300"
            :aria-label="`Claim ${index + 1} reserve not applicable`"
            >—</span
          >
        </template>
      </RewriteCommercialCustomerRepeater>
      <div class="customer-row customer-field customer-divider">
        <label :for="`${id}-claims-new`" class="customer-label text-sm text-surface-700"
          >N/A - New Venture</label
        >
        <Checkbox
          :input-id="`${id}-claims-new`"
          :model-value="details.claims.new_venture"
          binary
          :disabled="readonly"
          @update:model-value="updateSection('claims', { new_venture: $event })"
        />
      </div>
      <div class="customer-row customer-field">
        <label :for="`${id}-no-losses`" class="customer-label text-sm text-surface-700"
          >No losses or claims in the last 5 years</label
        >
        <Checkbox
          :input-id="`${id}-no-losses`"
          :model-value="details.claims.no_losses"
          binary
          :disabled="readonly"
          @update:model-value="updateSection('claims', { no_losses: $event })"
        />
      </div>
      <div class="customer-row customer-field">
        <label :for="`${id}-claims-notes`" class="customer-label text-sm text-surface-700"
          >Additional Claims Notes</label
        >
        <Textarea
          :id="`${id}-claims-notes`"
          :model-value="details.claims.additional_notes"
          :readonly="readonly"
          rows="2"
          class="w-full"
          @update:model-value="updateSection('claims', { additional_notes: $event || null })"
        />
      </div>
    </section>
    <section :aria-labelledby="`${id}-lease-title`" class="customer-group">
      <h3 :id="`${id}-lease-title`" class="customer-title m-0 text-sm font-semibold">
        Lease Agreements
      </h3>
      <div class="customer-row customer-field">
        <span class="customer-label text-sm text-surface-700">Is the Insured a tenant?</span>
        <RewriteCommercialYesNo
          :model-value="leaseAgreements.is_tenant"
          label="Is the Insured a tenant?"
          :readonly="readonly"
          @update:model-value="updateSection('lease_agreements', { is_tenant: $event })"
        />
      </div>
      <div v-if="leaseAgreements.is_tenant === true" class="customer-row customer-field">
        <span class="customer-label text-sm text-surface-700"
          >If yes, has the Insured's lease agreement been reviewed to determine required
          coverage?</span
        >
        <RewriteCommercialYesNo
          :model-value="leaseAgreements.lease_reviewed"
          label="Has the Insured's lease agreement been reviewed?"
          :readonly="readonly"
          @update:model-value="updateSection('lease_agreements', { lease_reviewed: $event })"
        />
      </div>
    </section>
    <section :aria-labelledby="`${id}-loss-payees-title`" class="customer-group">
      <h3 :id="`${id}-loss-payees-title`" class="customer-title m-0 text-sm font-semibold">
        Loss Payees
      </h3>
      <RewriteCommercialCustomerRepeater
        :rows="lossPayees"
        :columns="lossPayeeColumns"
        label="Loss payees"
        item-label="loss payee"
        :readonly="readonly"
        @add="addLossPayee"
        @remove="
          updateSection('loss_payees', {
            rows: lossPayees.filter((row) => row.id !== $event),
          })
        "
      >
        <template #cell="{ row, column, index }">
          <Textarea
            v-if="column === 'name_address'"
            :model-value="row.name_address"
            :aria-label="`Loss payee ${index + 1} name and address`"
            :readonly="readonly"
            rows="2"
            class="w-full"
            @update:model-value="updateLossPayee(row.id, { name_address: $event || null })"
          />
          <InputText
            v-else
            :model-value="row.interest"
            :aria-label="`Loss payee ${index + 1} interest`"
            :readonly="readonly"
            size="small"
            class="w-full"
            @update:model-value="updateLossPayee(row.id, { interest: $event || null })"
          />
        </template>
      </RewriteCommercialCustomerRepeater>
    </section>
    <section :aria-labelledby="`${id}-mortgagees-title`" class="customer-group">
      <h3 :id="`${id}-mortgagees-title`" class="customer-title m-0 text-sm font-semibold">
        Mortgagees
      </h3>
      <RewriteCommercialCustomerRepeater
        :rows="mortgagees"
        :columns="lossPayeeColumns"
        label="Mortgagees"
        item-label="mortgagee"
        :readonly="readonly"
        @add="addMortgagee"
        @remove="
          updateSection('mortgagees', {
            rows: mortgagees.filter((row) => row.id !== $event),
          })
        "
      >
        <template #cell="{ row, column, index }">
          <Textarea
            v-if="column === 'name_address'"
            :model-value="row.name_address"
            :aria-label="`Mortgagee ${index + 1} name and address`"
            :readonly="readonly"
            rows="2"
            class="w-full"
            @update:model-value="updateMortgagee(row.id, { name_address: $event || null })"
          />
          <InputText
            v-else
            :model-value="row.interest"
            :aria-label="`Mortgagee ${index + 1} interest`"
            :readonly="readonly"
            size="small"
            class="w-full"
            @update:model-value="updateMortgagee(row.id, { interest: $event || null })"
          />
        </template>
      </RewriteCommercialCustomerRepeater>
    </section>
    <section :aria-labelledby="`${id}-additional-insureds-title`" class="customer-group">
      <h3 :id="`${id}-additional-insureds-title`" class="customer-title m-0 text-sm font-semibold">
        Additional Insureds (Liability)
      </h3>
      <RewriteCommercialCustomerRepeater
        :rows="additionalInsureds"
        :columns="additionalInsuredColumns"
        label="Additional insureds"
        item-label="additional insured"
        :readonly="readonly"
        @add="addAdditionalInsured"
        @remove="
          updateSection('additional_insureds', {
            rows: additionalInsureds.filter((row) => row.id !== $event),
          })
        "
      >
        <template #cell="{ row, column, index }">
          <Textarea
            v-if="column === 'name_address'"
            :model-value="row.name_address"
            :aria-label="`Additional insured ${index + 1} name and address`"
            :readonly="readonly"
            rows="2"
            class="w-full"
            @update:model-value="updateAdditionalInsured(row.id, { name_address: $event || null })"
          />
          <InputText
            v-else
            :model-value="row.with_respect_to"
            :aria-label="`Additional insured ${index + 1} with respect to`"
            :readonly="readonly"
            size="small"
            class="w-full"
            @update:model-value="
              updateAdditionalInsured(row.id, { with_respect_to: $event || null })
            "
          />
        </template>
      </RewriteCommercialCustomerRepeater>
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
  --group-line: var(--p-content-border-color);
  --commercial-muted: color-mix(in srgb, var(--p-text-muted-color) 80%, var(--p-text-color));
  display: grid;
  gap: 1rem;
  min-width: 0;
}
.customer-group {
  container: commercial-customer-group / inline-size;
  min-width: 0;
  border: 1px solid var(--group-line);
  border-radius: 2px;
  background: var(--p-content-background);
  box-shadow: var(--im-panel-shadow);
  overflow-wrap: anywhere;
}
.customer-title {
  padding: var(--band-pad-y) var(--row-pad-x);
  line-height: 1.25rem;
  color: var(--p-text-color);
  background: color-mix(in srgb, var(--p-primary-color) 5%, var(--p-content-background));
  border-bottom: 1px solid var(--group-line);
  border-radius: 2px 2px 0 0;
}
.customer-row {
  padding: var(--row-pad-y) var(--row-pad-x);
}
.customer-row + .customer-row,
.customer-row + .customer-line,
.customer-line + .customer-row {
  border-top: 1px solid var(--group-line);
}
.customer-divider {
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
