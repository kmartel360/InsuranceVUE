<script setup lang="ts">
import { computed, ref, useId } from "vue";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import Textarea from "primevue/textarea";
import { useToast } from "primevue/usetoast";
import { downloadNative } from "@/utils/native";
import {
  policyRewriteApi,
  type RewriteAutoApplicationRemarks,
  type RewriteAutoCoverage,
  type RewriteAutoDriver,
  type RewriteAutoDiscussionAnswer,
  type RewriteAutoDiscussionKey,
  type RewriteAutoOtherOperator,
  type RewriteAutoRemarksPrintSource,
  type RewriteAutoVehicleRemarks,
  type RewriteAutoVehicle,
} from "@/services/policyRewriteApi";
import { driverName } from "../services/driverPresentation";
import { formatDate } from "@/utils/formatters";

const props = defineProps<{
  modelValue: RewriteAutoApplicationRemarks;
  vehicles: readonly {
    vehicle_key: string;
    year: number | null;
    make: string;
    model: string;
    use_code?: RewriteAutoVehicle["use_code"];
    business_pct?: RewriteAutoVehicle["business_pct"];
    coverages: readonly Pick<RewriteAutoCoverage, "coverage_code" | "state">[];
  }[];
  drivers?: readonly RewriteAutoDriver[];
  customerCode: string;
  quoteId?: number | undefined;
  printSource?: RewriteAutoRemarksPrintSource | undefined;
  printDisabled?: boolean;
  readonly?: boolean;
}>();
const emit = defineEmits<{ "update:modelValue": [value: RewriteAutoApplicationRemarks] }>();
const id = useId();
const toast = useToast();
const printing = ref(false);
const lapseHistory = computed(() =>
  (props.drivers ?? []).filter((driver) => driver.lapses?.length),
);
function recordedUse(vehicle: (typeof props.vehicles)[number]) {
  return vehicle.use_code
    ? vehicle.use_code.charAt(0).toUpperCase() + vehicle.use_code.slice(1)
    : "";
}
const applicability = [
  { label: "Applicable", value: "applicable" },
  { label: "Not applicable", value: "not_applicable" },
];
const decisions = [
  { label: "Applicable", value: "applicable" },
  { label: "Declined", value: "declined" },
  { label: "Does not qualify", value: "does_not_qualify" },
];
const telematicsDecisions = [{ label: "Accepted", value: "accepted" }, ...decisions.slice(1)];
const textFields = [
  { key: "underwriter_name", label: "Underwriter who approved the risk", type: "text", max: 255 },
  { key: "account_executive", label: "Account executive", type: "text", max: 255 },
  { key: "bound_date", label: "Date bound", type: "date", max: undefined },
  { key: "bound_time", label: "Time bound (Toronto)", type: "time", max: undefined },
  { key: "home_policy_number", label: "Home cross-file policy number", type: "text", max: 128 },
] as const;
const noteFields = [
  { key: "referral_reason", label: "Reason for referral" },
  { key: "insured_relationship", label: "Relationship between named insureds" },
  { key: "company_approval_explanation", label: "Company underwriting approval explanation" },
  { key: "opcf28a_details", label: "OPCF 28A details" },
  { key: "non_payment_details", label: "Lapse / non-payment cancellation details" },
  { key: "spouse_unlicensed_reason", label: "Reason spouse does not have a licence" },
  { key: "commercial_ridesharing_details", label: "Commercial use / ridesharing details" },
] as const;
const statusFields = [
  { key: "home_cross_file", label: "Homeowners cross-file" },
  { key: "opcf28a", label: "OPCF 28A" },
  { key: "non_payment_history", label: "Lapse / cancellation for non-payment" },
  { key: "spouse_unlicensed", label: "Spouse does not have a licence" },
  { key: "commercial_ridesharing", label: "Commercial use / ridesharing" },
] as const;
const operatorSections = [
  {
    key: "autoplus_operators",
    status: "autoplus_other_operators",
    label: "Other operators on Autoplus / DASH",
  },
  {
    key: "household_operators",
    status: "household_other_operators",
    label: "Other operators in the household",
  },
] as const;
const operatorFields = [
  { key: "name", label: "Name", type: "text", max: 255 },
  { key: "relationship", label: "Relationship", type: "text", max: 255 },
  { key: "licence_number", label: "Driver's licence number", type: "text", max: 100 },
  { key: "insurance_company", label: "Insurance company", type: "text", max: 255 },
  { key: "policy_number", label: "Policy number", type: "text", max: 128 },
  { key: "expiry_date", label: "Expiry date", type: "date", max: undefined },
] as const;
const coverages = [
  { key: "collision", label: "Collision" },
  { key: "comprehensive", label: "Comprehensive" },
  { key: "all_perils", label: "All Perils" },
  { key: "opcf_43", label: "OPCF 43 - Waiver of Depreciation" },
  { key: "loss_of_use", label: "OPCF 20 - Loss of Use" },
  { key: "opcf27", label: "OPCF 27 - Non-Owned Automobile" },
  { key: "accident_forgiveness", label: "Accident Waiver" },
  { key: "conviction_protection", label: "Minor Conviction Protection" },
  { key: "telematics", label: "UBI / Telematics" },
] as const;

function update<K extends keyof RewriteAutoApplicationRemarks>(
  key: K,
  value: RewriteAutoApplicationRemarks[K],
) {
  if (props.readonly) return;
  emit("update:modelValue", { ...props.modelValue, [key]: value });
}
type OperatorCollection = "autoplus_operators" | "household_operators";
function updateOperator(
  collection: OperatorCollection,
  index: number,
  key: keyof RewriteAutoOtherOperator,
  value: string | null,
) {
  update(
    collection,
    (props.modelValue[collection] ?? []).map((row, position) =>
      position === index ? { ...row, [key]: value } : row,
    ),
  );
}
function addOperator(collection: OperatorCollection) {
  update(collection, [...(props.modelValue[collection] ?? []), {}]);
}
function removeOperator(collection: OperatorCollection, index: number) {
  update(
    collection,
    (props.modelValue[collection] ?? []).filter((_, position) => position !== index),
  );
}
function vehicleRecord(key: string): RewriteAutoVehicleRemarks {
  return (
    props.modelValue.vehicle_records?.find((row) => row.vehicle_key === key) ?? { vehicle_key: key }
  );
}
function updateVehicle(key: string, patch: Partial<RewriteAutoVehicleRemarks>) {
  const records = props.modelValue.vehicle_records ?? [];
  const record = { ...vehicleRecord(key), ...patch };
  update(
    "vehicle_records",
    records.some((row) => row.vehicle_key === key)
      ? records.map((row) => (row.vehicle_key === key ? record : row))
      : [...records, record],
  );
}
function updateCoverage(
  vehicleKey: string,
  key: RewriteAutoDiscussionKey,
  value: RewriteAutoDiscussionAnswer | null,
) {
  updateVehicle(vehicleKey, {
    coverage_discussions: { ...vehicleRecord(vehicleKey).coverage_discussions, [key]: value },
  });
}
function savedCoverage(vehicle: (typeof props.vehicles)[number], key: RewriteAutoDiscussionKey) {
  if (key === "telematics") return "Discussion only";
  const state = vehicle.coverages.find((row) => row.coverage_code === key)?.state;
  return state === "included" ? "Included" : state === "excluded" ? "Excluded" : "Not recorded";
}
async function print() {
  if (!props.quoteId || !props.printSource || props.printDisabled || printing.value) return;
  printing.value = true;
  try {
    const blob = await policyRewriteApi.downloadAutoRemarks(
      props.customerCode,
      props.quoteId,
      props.printSource,
    );
    const message = await downloadNative(
      `Auto Application Remarks - Quote ${props.quoteId}.pdf`,
      blob,
    );
    if (message)
      toast.add({
        severity: "success",
        summary: "Remarks downloaded",
        detail: message,
        life: 5000,
      });
  } catch (error: unknown) {
    const message =
      error instanceof Error
        ? error.message
        : typeof error === "object" &&
            error !== null &&
            "message" in error &&
            typeof error.message === "string"
          ? error.message
          : "The application remarks could not be printed. Reload the saved source and try again.";
    toast.add({ severity: "error", summary: "Printing failed", detail: message, life: 6000 });
  } finally {
    printing.value = false;
  }
}
</script>

<template>
  <section class="auto-remarks space-y-4" aria-label="Auto application remarks">
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div class="min-w-0 max-w-[70ch]">
        <h3 class="m-0 text-base font-semibold text-surface-900">Application Remarks</h3>
        <p class="m-0 mt-1 text-sm text-surface-500">
          Optional recorded information. These answers do not change purchased coverage, premium or
          commissions. Renewals start with blank remarks.
        </p>
      </div>
      <Button
        label="Print Application Remarks"
        icon="pi pi-print"
        size="small"
        :loading="printing"
        :disabled="!quoteId || !printSource || printDisabled"
        @click="print"
      />
    </div>
    <p class="m-0 text-sm text-surface-500">
      {{
        !printSource || printDisabled
          ? "          Save changes before printing. The PDF uses saved policy information."
          : "Printing uses the saved source shown here, with all vehicles in one paginated PDF and blank signature lines."
      }}
    </p>
    <fieldset class="remarks-group">
      <legend>Underwriting and application details</legend>
      <div class="remarks-fields">
        <div v-for="field in textFields" :key="field.key" class="remarks-field">
          <label :for="`${id}-${field.key}`">{{ field.label }}</label>
          <InputText
            :id="`${id}-${field.key}`"
            :model-value="modelValue[field.key]"
            :type="field.type"
            :maxlength="field.max"
            size="small"
            class="w-full min-w-0"
            :readonly="readonly"
            @update:model-value="update(field.key, $event || null)"
          />
        </div>
        <div v-for="field in statusFields" :key="field.key" class="remarks-field">
          <label :for="`${id}-${field.key}`">{{ field.label }}</label>
          <Select
            :input-id="`${id}-${field.key}`"
            :model-value="modelValue[field.key] ?? null"
            :options="applicability"
            option-label="label"
            option-value="value"
            placeholder="Not answered"
            show-clear
            size="small"
            class="w-full min-w-0"
            :disabled="readonly"
            @update:model-value="update(field.key, $event)"
          />
        </div>
        <div class="remarks-field">
          <label :for="`${id}-payment`">Premium payment</label>
          <Select
            :input-id="`${id}-payment`"
            :model-value="modelValue.payment_method ?? null"
            :options="[
              { label: 'Full pay', value: 'full_pay' },
              { label: 'Monthly', value: 'monthly' },
            ]"
            option-label="label"
            option-value="value"
            show-clear
            placeholder="Not answered"
            size="small"
            class="w-full min-w-0"
            :disabled="readonly"
            @update:model-value="update('payment_method', $event)"
          />
        </div>
        <div class="remarks-field">
          <label :for="`${id}-ownership`">Ownership received and reviewed for accuracy</label>
          <Select
            :input-id="`${id}-ownership`"
            :model-value="modelValue.ownership_reviewed ?? null"
            :options="[
              { label: 'Yes', value: true },
              { label: 'No', value: false },
            ]"
            option-label="label"
            option-value="value"
            show-clear
            placeholder="Not answered"
            size="small"
            class="w-full min-w-0"
            :disabled="readonly"
            @update:model-value="update('ownership_reviewed', $event)"
          />
        </div>
        <div class="remarks-field">
          <label :for="`${id}-approval`">Company underwriting approval on file</label>
          <Select
            :input-id="`${id}-approval`"
            :model-value="modelValue.company_approval ?? null"
            :options="[
              { label: 'Yes', value: 'yes' },
              { label: 'No', value: 'no' },
              { label: 'Not applicable', value: 'not_applicable' },
            ]"
            option-label="label"
            option-value="value"
            show-clear
            placeholder="Not answered"
            size="small"
            class="w-full min-w-0"
            :disabled="readonly"
            @update:model-value="update('company_approval', $event)"
          />
        </div>
      </div>
      <p class="px-3 m-0 mt-3 text-sm text-surface-500">
        Not applicable selections retain recorded details but omit them from the PDF. For no
        commercial use, confirm with the insured that there are no deliveries, ridesharing or
        food-delivery services.
      </p>
      <div v-for="field in noteFields" :key="field.key" class="remarks-note">
        <label :for="`${id}-${field.key}`">{{ field.label }}</label>
        <Textarea
          :id="`${id}-${field.key}`"
          :model-value="modelValue[field.key]"
          rows="2"
          auto-resize
          maxlength="5000"
          class="w-full"
          :readonly="readonly"
          @update:model-value="update(field.key, $event || null)"
        />
      </div>
    </fieldset>
    <fieldset class="remarks-group">
      <legend>Recorded lapse history — reference only</legend>
      <p class="m-0 mb-3 text-sm text-surface-500">
        A recorded lapse does not confirm non-payment. Review this history, then answer the
        non-payment question and enter any relevant details above.
      </p>
      <p v-if="!lapseHistory.length" class="m-0 text-sm text-surface-500">
        No lapse history is recorded on this application.
      </p>
      <section v-for="driver in lapseHistory" :key="driver.member_id" class="py-2">
        <h4 class="m-0 mb-1 text-sm font-semibold text-surface-900">{{ driverName(driver) }}</h4>
        <ul class="m-0 pl-5 space-y-2 text-sm text-surface-700">
          <li v-for="(lapse, index) in driver.lapses" :key="index" class="break-words">
            {{ lapse.date ? formatDate(lapse.date) : "Date not recorded" }}
            <template v-if="lapse.description"> — {{ lapse.description }}</template>
            <template v-if="lapse.duration_months != null">
              · Duration: {{ lapse.duration_months }} months
            </template>
            <template v-if="lapse.reinstate_date">
              · Reinstated: {{ formatDate(lapse.reinstate_date) }}
            </template>
          </li>
        </ul>
      </section>
    </fieldset>
    <fieldset v-for="section in operatorSections" :key="section.key" class="remarks-group">
      <legend>{{ section.label }}</legend>
      <p class="m-0 mb-3 text-sm text-surface-500">
        Operators not listed on this application. Recording them here does not add them as policy
        drivers. Review DASH / Autoplus for discrepancies in use, rating, assignments, cancellations
        and claims.
      </p>
      <div class="remarks-field">
        <label :for="`${id}-${section.status}`">Applicable to this application</label>
        <Select
          :input-id="`${id}-${section.status}`"
          :model-value="modelValue[section.status] ?? null"
          :options="applicability"
          option-label="label"
          option-value="value"
          show-clear
          placeholder="Not answered"
          size="small"
          class="w-full min-w-0"
          :disabled="readonly"
          @update:model-value="update(section.status, $event)"
        />
      </div>
      <div
        v-for="(operator, index) in modelValue[section.key] ?? []"
        :key="index"
        class="operator-row"
      >
        <div class="flex justify-between items-center gap-2 py-2">
          <h4 class="m-0 text-sm font-semibold text-surface-900">Operator {{ index + 1 }}</h4>
          <Button
            v-if="!readonly"
            icon="pi pi-trash"
            :aria-label="`Remove ${section.label} operator ${index + 1}`"
            severity="danger"
            text
            size="small"
            class="h-7! w-7!"
            @click="removeOperator(section.key, index)"
          />
        </div>
        <div class="remarks-fields">
          <div v-for="field in operatorFields" :key="field.key" class="remarks-field">
            <label :for="`${id}-${section.key}-${index}-${field.key}`">{{ field.label }}</label>
            <InputText
              :id="`${id}-${section.key}-${index}-${field.key}`"
              :model-value="operator[field.key]"
              :type="field.type"
              :maxlength="field.max"
              size="small"
              class="w-full min-w-0"
              :readonly="readonly"
              @update:model-value="updateOperator(section.key, index, field.key, $event || null)"
            />
          </div>
        </div>
      </div>
      <Button
        v-if="!readonly"
        label="Add other operator"
        icon="pi pi-plus"
        text
        size="small"
        class="mt-2"
        :disabled="(modelValue[section.key]?.length ?? 0) >= 200"
        @click="addOperator(section.key)"
      />
    </fieldset>
    <fieldset class="remarks-group">
      <legend>Vehicle use and coverage discussion</legend>
      <p class="m-0 mb-3 text-sm text-surface-500">
        One form for all vehicles. Included / Excluded below shows the recorded coverage only; it
        does not imply Declined or Does not qualify. Leave unanswered decisions blank until
        discussed.
      </p>
      <p class="m-0 mb-3 text-sm text-surface-500">
        Recorded use and business percentage come from Vehicles &amp; Coverages. Correct them there;
        applicability and explanations are saved here.
      </p>
      <article
        v-for="(vehicle, index) in vehicles"
        :key="vehicle.vehicle_key"
        class="vehicle-remarks"
      >
        <h4 class="m-0 py-3 text-sm font-semibold text-surface-900">
          Vehicle {{ index + 1 }} -
          {{ [vehicle.year, vehicle.make, vehicle.model].filter(Boolean).join(" ") }}
        </h4>
        <div class="remarks-fields">
          <div class="remarks-field">
            <label :for="`${id}-${vehicle.vehicle_key}-recorded-use`">Recorded vehicle use</label>
            <InputText
              :id="`${id}-${vehicle.vehicle_key}-recorded-use`"
              :model-value="recordedUse(vehicle)"
              placeholder="Not recorded"
              readonly
              size="small"
              class="w-full min-w-0"
            />
          </div>
          <div class="remarks-field">
            <label :for="`${id}-${vehicle.vehicle_key}-pleasure`">Pleasure use (no commute)</label>
            <Select
              :input-id="`${id}-${vehicle.vehicle_key}-pleasure`"
              :model-value="vehicleRecord(vehicle.vehicle_key).pleasure_use ?? null"
              :options="applicability"
              option-label="label"
              option-value="value"
              show-clear
              placeholder="Not answered"
              size="small"
              class="w-full min-w-0"
              :disabled="readonly"
              @update:model-value="updateVehicle(vehicle.vehicle_key, { pleasure_use: $event })"
            />
          </div>
          <div class="remarks-field">
            <label :for="`${id}-${vehicle.vehicle_key}-business`">Business use</label>
            <Select
              :input-id="`${id}-${vehicle.vehicle_key}-business`"
              :model-value="vehicleRecord(vehicle.vehicle_key).business_use ?? null"
              :options="applicability"
              option-label="label"
              option-value="value"
              show-clear
              placeholder="Not answered"
              size="small"
              class="w-full min-w-0"
              :disabled="readonly"
              @update:model-value="updateVehicle(vehicle.vehicle_key, { business_use: $event })"
            />
          </div>
          <div class="remarks-field">
            <label :for="`${id}-${vehicle.vehicle_key}-percentage`">Business use percentage</label>
            <InputNumber
              :input-id="`${id}-${vehicle.vehicle_key}-percentage`"
              :model-value="vehicle.business_pct == null ? null : Number(vehicle.business_pct)"
              :min="0"
              :max="100"
              :max-fraction-digits="2"
              suffix="%"
              size="small"
              class="w-full min-w-0"
              input-class="w-full min-w-0"
              readonly
            />
          </div>
        </div>
        <div class="remarks-note">
          <label :for="`${id}-${vehicle.vehicle_key}-pleasure-reason`"
            >Pleasure-use reason (no commute to work, school, transit or carpool parking)</label
          >
          <Textarea
            :id="`${id}-${vehicle.vehicle_key}-pleasure-reason`"
            :model-value="vehicleRecord(vehicle.vehicle_key).pleasure_reason"
            rows="2"
            maxlength="5000"
            class="w-full"
            :readonly="readonly"
            @update:model-value="
              updateVehicle(vehicle.vehicle_key, { pleasure_reason: $event || null })
            "
          />
        </div>
        <div class="remarks-note">
          <label :for="`${id}-${vehicle.vehicle_key}-business-type`">Type of business use</label>
          <Textarea
            :id="`${id}-${vehicle.vehicle_key}-business-type`"
            :model-value="vehicleRecord(vehicle.vehicle_key).business_use_type"
            rows="2"
            maxlength="5000"
            class="w-full"
            :readonly="readonly"
            @update:model-value="
              updateVehicle(vehicle.vehicle_key, { business_use_type: $event || null })
            "
          />
        </div>
        <div v-for="coverage in coverages" :key="coverage.key" class="discussion-row">
          <label :for="`${id}-${vehicle.vehicle_key}-${coverage.key}`">{{ coverage.label }}</label>
          <span class="text-sm text-surface-500">{{ savedCoverage(vehicle, coverage.key) }}</span>
          <Select
            :input-id="`${id}-${vehicle.vehicle_key}-${coverage.key}`"
            :aria-label="`Vehicle ${index + 1} ${coverage.label} discussion`"
            :model-value="
              vehicleRecord(vehicle.vehicle_key).coverage_discussions?.[coverage.key] ?? null
            "
            :options="coverage.key === 'telematics' ? telematicsDecisions : decisions"
            option-label="label"
            option-value="value"
            show-clear
            placeholder="Not answered"
            size="small"
            class="w-full min-w-0"
            :disabled="readonly"
            @update:model-value="updateCoverage(vehicle.vehicle_key, coverage.key, $event)"
          />
        </div>
      </article>
    </fieldset>
    <p class="m-0 text-sm text-surface-500">
      The printed form includes the insured acknowledgement and blank signature lines. No signature
      or agreement is inferred or captured in the app.
    </p>
  </section>
</template>

<style scoped>
.auto-remarks {
  container: auto-remarks / inline-size;
  min-width: 0;
}
.remarks-group {
  margin: 0;
  padding: 0.75rem;
  min-width: 0;
  border: 1px solid var(--p-surface-200);
  border-radius: 2px;
  background: var(--p-content-background);
  box-shadow: var(--im-panel-shadow);
}
.remarks-group legend {
  padding: 0 0.5rem;
  color: var(--p-surface-900);
  font-size: 0.933rem;
  font-weight: 600;
}
.remarks-fields {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.5rem 1rem;
}
.remarks-field {
  display: grid;
  grid-template-columns: minmax(0, 42fr) minmax(0, 58fr);
  align-items: center;
  gap: 0.5rem;
}
.remarks-field label,
.remarks-note label {
  color: var(--p-surface-500);
  font-size: 0.8rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}
.discussion-row label {
  color: var(--p-surface-700);
  font-size: 0.933rem;
}
.remarks-note {
  display: grid;
  gap: 0.4rem;
  margin-top: 0.75rem;
}
.operator-row,
.vehicle-remarks {
  border-top: 1px solid var(--p-surface-200);
  margin-top: 0.75rem;
}
.discussion-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 7rem 12rem;
  align-items: center;
  gap: 0.75rem;
  padding: 0.5rem 0;
  border-bottom: 1px solid var(--p-surface-100);
}
@container auto-remarks (max-width: 52rem) {
  .remarks-fields {
    grid-template-columns: minmax(0, 1fr);
  }
}
@container auto-remarks (max-width: 30rem) {
  .remarks-field {
    grid-template-columns: minmax(0, 1fr);
  }
  .discussion-row {
    grid-template-columns: minmax(0, 1fr) 7rem;
  }
  .discussion-row :deep(.p-select) {
    grid-column: 1 / -1;
  }
}
</style>
