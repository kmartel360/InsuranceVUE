<script setup lang="ts">
import { computed, useId } from "vue";
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import Textarea from "primevue/textarea";
import {
  defaultCommercialOperations,
  type RewriteCommercialContract,
  type RewriteCommercialOperations,
  type RewriteCommercialHighHazard,
  type RewriteCommercialOperationRevenue,
} from "@/services/policyRewriteApi";
import RewriteCommercialCoverageGroup from "./RewriteCommercialCoverageGroup.vue";
import RewriteCommercialCustomerRepeater from "./RewriteCommercialCustomerRepeater.vue";
import RewriteCommercialYesNo from "./RewriteCommercialYesNo.vue";

const props = defineProps<{ modelValue: RewriteCommercialContract; readonly?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: RewriteCommercialContract] }>();
const id = useId();
const operations = computed(() => props.modelValue.operations ?? defaultCommercialOperations());
const employees = computed(
  () =>
    operations.value.employees ?? {
      full_time: null,
      part_time: null,
      annual_payroll: null,
      wsib_covered: null,
      wsib_not_covered_details: null,
    },
);
const revenueColumns = [
  { key: "description", label: "Description of Operations" },
  { key: "estimated_gross_revenue", label: "Estimate Gross Revenue" },
];
const subcontractQuestions = [
  { key: "subcontractors_hired", label: "Are sub-contractors hired by the insured" },
  {
    key: "subcontractor_insurance_required",
    label:
      "Are sub-contractors required to provide proof of liability insurance coverage to the Insured?",
  },
] as const;
const hazardChoices: Array<{ key: RewriteCommercialHighHazard; label: string }> = [
  { key: "airport", label: "Airport (work at)" },
  { key: "alarm_systems", label: "Alarm System Installation or Repair" },
  { key: "asbestos", label: "Asbestos Removal" },
  { key: "blasting", label: "Blasting" },
  { key: "bridge_dam", label: "Bridge or Dam Work" },
  { key: "caisson", label: "Caisson Work" },
  { key: "cranes", label: "Cranes (use of)" },
  { key: "demolition", label: "Demolition or Wrecking" },
  { key: "dock_wharf", label: "Dock, Breakwater, Pier or Wharf Work" },
  { key: "excavation", label: "Excavation" },
  { key: "explosives", label: "Explosives (handling of)" },
  { key: "fire_restoration", label: "Fire Restoration Work" },
  { key: "gas_oil_field", label: "Gas or Oil Field Work" },
  { key: "hot_tarring", label: "Hot Tarring" },
  { key: "land_clearing", label: "Land Clearing" },
  { key: "mould", label: "Mould Remediation" },
  { key: "pesticides", label: "Pesticides (use of)" },
  { key: "pile_driving", label: "Pile Driving" },
  { key: "moving_structures", label: "Raising or Moving of Structures" },
  { key: "shoring", label: "Shoring" },
  { key: "snow_removal", label: "Snow Removal" },
  { key: "sprinkler_systems", label: "Sprinkler System Installation or Repair" },
  { key: "tunnelling", label: "Tunneling" },
  { key: "underpinning", label: "Underpinning" },
  { key: "welding", label: "Welding or Cutting" },
];
type TextKey = {
  [K in keyof RewriteCommercialOperations]-?: RewriteCommercialOperations[K] extends string | null
    ? K
    : never;
}[keyof RewriteCommercialOperations];
type BooleanKey = {
  [K in keyof RewriteCommercialOperations]-?: RewriteCommercialOperations[K] extends boolean | null
    ? K
    : never;
}[keyof RewriteCommercialOperations];
type Field =
  | { key: TextKey; label: string; kind: "text" | "textarea" }
  | { key: BooleanKey; label: string; kind: "yes-no" }
  | { label: string; kind: "label" };
const groups: Array<{ title: string; fields: Field[] }> = [
  {
    title: "DESIGN EXPOSURE",
    fields: [
      {
        key: "registered_designer",
        kind: "yes-no",
        label:
          "Is the Insured or any employee (other than professional engineers or architects) qualified as a Registered Designer under Bill 124/Ontario Building Code?",
      },
      {
        key: "registered_code_agent",
        kind: "yes-no",
        label:
          "Is the Insured or any employee (other than professional engineers or architects) qualified as a Registered Code Agent?",
      },
    ],
  },
  {
    title: "XCU (EXPLOSION, COLLAPSE, UNDERGROUND)",
    fields: [
      { kind: "label", label: "Most CGL wordings contain an XCU EXCLUSION" },
      { key: "xcu_exposure", kind: "yes-no", label: "Does the Insured have an XCU exposure?" },
      {
        key: "xcu_details",
        kind: "textarea",
        label:
          "If yes, provide details of the work, revenue derived, and complete an XCU Supplement.",
      },
    ],
  },
  {
    title: "Operations in USA",
    fields: [
      {
        key: "usa_operations",
        kind: "yes-no",
        label:
          "Are there any operations in the USA (i.e. physical work, installations, repairs, trade shows, etc.)?",
      },
      { key: "usa_details", kind: "text", label: "If yes, provide details" },
      { key: "usa_revenue_percent", kind: "text", label: "Percent of Revenue" },
    ],
  },
  {
    title: "OPERATIONS IN FOREIGN COUNTRIES OTHER THAN USA",
    fields: [
      {
        key: "foreign_operations",
        kind: "text",
        label:
          "Are there any operations in foreign countries other than USA (i.e. physical work, installations, repairs, trade shows, etc.)?",
      },
      { key: "foreign_details", kind: "text", label: "If yes, provide details" },
      { key: "foreign_revenue_percent", kind: "text", label: "Percent of Revenue" },
    ],
  },
];
const professionalChoices = [
  {
    key: "covered_elsewhere",
    label: "The Insured has Professional Liability coverage in place elsewhere.",
  },
  {
    key: "seeking_coverage",
    label: "The Insured is seeking Professional Liability coverage (Supplement Required).",
  },
  {
    key: "without_coverage",
    label: "The Insured is choosing to operate without Professional Liability coverage.",
  },
] as const;
const revenueFields = [
  { key: "canada_revenue", label: "Revenue Derived from Canada" },
  { key: "usa_revenue", label: "Revenue Derived from USA" },
  { key: "foreign_revenue", label: "Revenue Derived from Foreign Countries (other than USA)" },
] as const;
function update<K extends keyof RewriteCommercialOperations>(
  key: K,
  value: RewriteCommercialOperations[K],
) {
  if (props.readonly) return;
  emit("update:modelValue", {
    ...props.modelValue,
    operations: { ...operations.value, [key]: value },
  });
}
function updateEmployees(changes: Partial<NonNullable<RewriteCommercialOperations["employees"]>>) {
  update("employees", { ...employees.value, ...changes });
}
function operationAnswer(
  key: "subcontractors_hired" | "subcontractor_insurance_required" | "hazards_by_others",
): boolean | null {
  const choices = operations.value[key];
  return choices.length === 1 ? choices[0] === "yes" : null;
}
function updateChoice(
  key: "subcontractors_hired" | "subcontractor_insurance_required" | "hazards_by_others",
  value: boolean | null,
) {
  update(key, value === null ? [] : [value ? "yes" : "no"]);
}
function updateRevenue(
  rowId: string,
  key: "description" | "estimated_gross_revenue",
  value: string | undefined,
) {
  update(
    "revenue_rows",
    operations.value.revenue_rows.map((row) =>
      row.id === rowId ? { ...row, [key]: value || null } : row,
    ),
  );
}
function addRevenue() {
  if (operations.value.revenue_rows.length >= 10) return;
  const row: RewriteCommercialOperationRevenue = {
    id: crypto.randomUUID(),
    description: null,
    estimated_gross_revenue: null,
  };
  update("revenue_rows", [...operations.value.revenue_rows, row]);
}
function removeRevenue(rowId: string) {
  if (operations.value.revenue_rows.length <= 1) return;
  update(
    "revenue_rows",
    operations.value.revenue_rows.filter((row) => row.id !== rowId),
  );
}
</script>

<template>
  <div class="commercial-operations">
    <RewriteCommercialCoverageGroup title="Operations of Insured">
      <div class="field-row field-row--full">
        <label :for="`${id}-description`" class="sr-only">Operations of Insured</label>
        <Textarea
          :id="`${id}-description`"
          :model-value="operations.description"
          :readonly="readonly"
          rows="3"
          class="w-full"
          @update:model-value="update('description', $event || null)"
        />
      </div>
      <div class="field-row">
        <span class="text-sm text-surface-700"
          >Are there any other business operations under the named insured</span
        >
        <RewriteCommercialYesNo
          :model-value="operations.other_business_operations"
          label="Are there any other business operations under the named insured"
          :readonly="readonly"
          @update:model-value="update('other_business_operations', $event)"
        />
      </div>
      <div class="field-row">
        <label :for="`${id}-other-business`" class="text-sm text-surface-700"
          >If Yes, Describe</label
        >
        <InputText
          :id="`${id}-other-business`"
          :model-value="operations.other_business_details"
          :readonly="readonly"
          size="small"
          class="w-full"
          @update:model-value="update('other_business_details', $event || null)"
        />
      </div>
    </RewriteCommercialCoverageGroup>
    <RewriteCommercialCoverageGroup title="Operations and Revenue">
      <RewriteCommercialCustomerRepeater
        :rows="operations.revenue_rows"
        :columns="revenueColumns"
        label="Operations and Revenue"
        item-label="Item"
        indexed
        :min-rows="1"
        :max-rows="10"
        :readonly="readonly"
        @add="addRevenue"
        @remove="removeRevenue"
      >
        <template #cell="{ row, column, index }">
          <InputText
            v-if="column === 'description' || column === 'estimated_gross_revenue'"
            :model-value="row[column]"
            :aria-label="`Operation ${index + 1} ${column === 'description' ? 'description' : 'estimated gross revenue'}`"
            :readonly="readonly"
            size="small"
            class="w-full"
            @update:model-value="updateRevenue(row.id, column, $event)"
          />
        </template>
      </RewriteCommercialCustomerRepeater>
    </RewriteCommercialCoverageGroup>
    <RewriteCommercialCoverageGroup title="Work Subcontracted to Others">
      <template v-for="question in subcontractQuestions" :key="question.key">
        <div class="field-row subcontract-question">
          <span class="text-sm font-semibold text-surface-700">{{ question.label }}</span>
          <div role="group" :aria-label="question.label" class="choice-list">
            <RewriteCommercialYesNo
              :model-value="operationAnswer(question.key)"
              :label="question.label"
              :readonly="readonly"
              @update:model-value="updateChoice(question.key, $event)"
            />
            <p
              v-if="operations[question.key].length > 1"
              role="alert"
              class="m-0 text-sm text-red-600"
            >
              Conflicting saved answers: Yes and No. Choose one answer before saving.
            </p>
          </div>
        </div>
        <div class="field-row">
          <label :for="`${id}-${question.key}-details`" class="text-sm text-surface-700">{{
            question.key === "subcontractors_hired"
              ? "If Yes, what amount of annual gross revenue is from subcontractors?"
              : "If yes, for what minimum limit?"
          }}</label>
          <InputText
            :id="`${id}-${question.key}-details`"
            :model-value="
              question.key === 'subcontractors_hired'
                ? operations.subcontractor_annual_gross_revenue
                : operations.subcontractor_minimum_limit
            "
            :readonly="readonly"
            size="small"
            class="w-full"
            @update:model-value="
              update(
                question.key === 'subcontractors_hired'
                  ? 'subcontractor_annual_gross_revenue'
                  : 'subcontractor_minimum_limit',
                $event || null,
              )
            "
          />
        </div>
      </template>
      <div class="field-row">
        <label :for="`${id}-subcontractor-work`" class="text-sm text-surface-700"
          >Type of work performed by subcontractors?</label
        >
        <Textarea
          :id="`${id}-subcontractor-work`"
          :model-value="operations.subcontractor_work"
          :readonly="readonly"
          rows="3"
          class="w-full"
          @update:model-value="update('subcontractor_work', $event || null)"
        />
      </div>
    </RewriteCommercialCoverageGroup>
    <RewriteCommercialCoverageGroup title="Employees & WSIB">
      <div class="field-row">
        <label :for="`${id}-emp-ft`" class="text-sm text-surface-700"
          >Full Time Employees (other than Insured)</label
        >
        <InputText
          :id="`${id}-emp-ft`"
          :model-value="employees.full_time"
          :readonly="readonly"
          size="small"
          class="w-full tabular-nums"
          @update:model-value="updateEmployees({ full_time: $event || null })"
        />
      </div>
      <div class="field-row">
        <label :for="`${id}-emp-pt`" class="text-sm text-surface-700"
          >Part Time Employees (other than Insured)</label
        >
        <InputText
          :id="`${id}-emp-pt`"
          :model-value="employees.part_time"
          :readonly="readonly"
          size="small"
          class="w-full tabular-nums"
          @update:model-value="updateEmployees({ part_time: $event || null })"
        />
      </div>
      <div class="field-row">
        <label :for="`${id}-emp-payroll`" class="text-sm text-surface-700">Annual Payroll</label>
        <InputText
          :id="`${id}-emp-payroll`"
          :model-value="employees.annual_payroll"
          :readonly="readonly"
          size="small"
          class="w-full tabular-nums"
          @update:model-value="updateEmployees({ annual_payroll: $event || null })"
        />
      </div>
      <div class="field-row">
        <span class="text-sm text-surface-700"
          >Are all employees covered by WSIB (Worker's Compensation)?</span
        >
        <RewriteCommercialYesNo
          :model-value="employees.wsib_covered"
          label="Are all employees covered by WSIB?"
          :readonly="readonly"
          @update:model-value="updateEmployees({ wsib_covered: $event })"
        />
      </div>
      <div v-if="employees.wsib_covered === false" class="field-row">
        <label :for="`${id}-wsib-details`" class="text-sm text-surface-700"
          >If no, provide details of all employees NOT covered (number of employees and duties
          performed)</label
        >
        <Textarea
          :id="`${id}-wsib-details`"
          :model-value="employees.wsib_not_covered_details"
          :readonly="readonly"
          rows="2"
          class="w-full"
          @update:model-value="updateEmployees({ wsib_not_covered_details: $event || null })"
        />
      </div>
    </RewriteCommercialCoverageGroup>
    <RewriteCommercialCoverageGroup title="High Hazard Operations">
      <div class="hazard-grid">
        <label
          v-for="hazard in hazardChoices"
          :key="hazard.key"
          class="field-row checkbox-row text-sm text-surface-700"
        >
          <Checkbox
            :model-value="operations.high_hazards[hazard.key] ?? false"
            binary
            :disabled="readonly"
            @update:model-value="
              update('high_hazards', { ...operations.high_hazards, [hazard.key]: $event })
            "
          />{{ hazard.label }}
        </label>
      </div>
      <div class="field-row">
        <span class="text-sm text-surface-700"
          >ARE ANY OF THE ABOVE LISTED HIGH HAZARD OPERATIONS PERFORMED BY OTHERS ON BEHALF OF THE
          INSURED?</span
        >
        <div
          role="group"
          aria-label="Are any of the above listed high hazard operations performed by others on behalf of the insured?"
          class="choice-list choice-list--vertical"
        >
          <RewriteCommercialYesNo
            :model-value="operationAnswer('hazards_by_others')"
            label="Are high hazard operations performed by others?"
            :readonly="readonly"
            @update:model-value="updateChoice('hazards_by_others', $event)"
          />
          <p
            v-if="operations.hazards_by_others.length > 1"
            role="alert"
            class="m-0 text-sm text-red-600"
          >
            Conflicting saved answers: Yes and No. Choose one answer before saving.
          </p>
        </div>
      </div>
      <div class="field-row">
        <label :for="`${id}-hazard-details`" class="text-sm text-surface-700"
          >If Yes, Provide Details</label
        >
        <Textarea
          :id="`${id}-hazard-details`"
          :model-value="operations.hazards_by_others_details"
          :readonly="readonly"
          rows="3"
          class="w-full"
          @update:model-value="update('hazards_by_others_details', $event || null)"
        />
      </div>
    </RewriteCommercialCoverageGroup>
    <RewriteCommercialCoverageGroup v-for="group in groups" :key="group.title" :title="group.title">
      <template v-for="field in group.fields" :key="field.label">
        <p
          v-if="field.kind === 'label'"
          class="field-row field-row--full m-0 text-sm font-semibold text-surface-700"
        >
          {{ field.label }}
        </p>
        <div v-else class="field-row">
          <template v-if="field.kind === 'yes-no'">
            <span class="text-sm text-surface-700">{{ field.label }}</span>
            <RewriteCommercialYesNo
              :model-value="operations[field.key]"
              :label="field.label"
              :readonly="readonly"
              @update:model-value="update(field.key, $event)"
            />
          </template>
          <template v-else>
            <label :for="`${id}-${field.key}`" class="text-sm text-surface-700">{{
              field.label
            }}</label>
            <Textarea
              v-if="field.kind === 'textarea'"
              :id="`${id}-${field.key}`"
              :model-value="operations[field.key]"
              :readonly="readonly"
              rows="3"
              class="w-full"
              @update:model-value="update(field.key, $event || null)"
            />
            <InputText
              v-else
              :id="`${id}-${field.key}`"
              :model-value="operations[field.key]"
              :readonly="readonly"
              size="small"
              class="w-full"
              @update:model-value="update(field.key, $event || null)"
            />
          </template>
        </div>
      </template>
    </RewriteCommercialCoverageGroup>
    <RewriteCommercialCoverageGroup title="Professional Liability Exposure">
      <label
        v-for="choice in professionalChoices"
        :key="choice.key"
        class="field-row checkbox-row text-sm text-surface-700"
      >
        <Checkbox
          :model-value="operations.professional_liability[choice.key]"
          binary
          :disabled="readonly"
          @update:model-value="
            update('professional_liability', {
              ...operations.professional_liability,
              [choice.key]: $event,
            })
          "
        />{{ choice.label }}
      </label>
    </RewriteCommercialCoverageGroup>
    <RewriteCommercialCoverageGroup title="Revenue">
      <div class="field-row">
        <label :for="`${id}-annual-revenue`" class="text-sm text-surface-700"
          >Annual Gross Revenue (Including work sub-contracted to others)</label
        >
        <InputText
          :id="`${id}-annual-revenue`"
          :model-value="operations.annual_gross_revenue"
          :readonly="readonly"
          size="small"
          class="w-full"
          @update:model-value="update('annual_gross_revenue', $event || null)"
        />
      </div>
      <p class="field-row field-row--full m-0 text-sm font-semibold text-surface-700">
        Split in Annual Gross Revenue:
      </p>
      <div v-for="field in revenueFields" :key="field.key" class="field-row">
        <label :for="`${id}-${field.key}`" class="text-sm text-surface-700">{{
          field.label
        }}</label>
        <InputText
          :id="`${id}-${field.key}`"
          :model-value="operations[field.key]"
          :readonly="readonly"
          size="small"
          class="w-full"
          @update:model-value="update(field.key, $event || null)"
        />
      </div>
    </RewriteCommercialCoverageGroup>
  </div>
</template>

<style scoped>
.commercial-operations {
  container: commercial-operations / inline-size;
  display: grid;
  gap: 1rem;
  min-width: 0;
}
.field-row {
  display: grid;
  grid-template-columns: minmax(0, 42fr) minmax(0, 58fr);
  gap: 0.5rem;
  align-items: center;
  padding: var(--row-pad-y) var(--row-pad-x);
  min-height: calc(var(--control-height) + 2 * var(--row-pad-y));
}
.field-row + .field-row,
.hazard-grid + .field-row {
  border-top: 1px solid var(--group-line);
}
.field-row--full {
  grid-template-columns: minmax(0, 1fr);
}
.subcontract-question {
  grid-template-columns: minmax(0, 2fr) minmax(0, 1fr);
}
.hazard-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.hazard-grid > .field-row:nth-child(2) {
  border-top: 0;
}
.checkbox-row {
  grid-template-columns: auto minmax(0, 1fr);
}
.choice-list,
.choice-label {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}
.choice-list {
  gap: 0.5rem 1rem;
}
.choice-list--vertical {
  flex-direction: column;
  align-items: start;
}
@container commercial-operations (max-width: 40rem) {
  .hazard-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .hazard-grid > .field-row:nth-child(2) {
    border-top: 1px solid var(--group-line);
  }
}
@container commercial-operations (max-width: 26rem) {
  .field-row:not(.checkbox-row) {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
