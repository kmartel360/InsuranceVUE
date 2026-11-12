<script setup lang="ts">
import Checkbox from "primevue/checkbox";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import type {
  RewriteCommercialBusinessInterruption,
  RewriteCommercialProfitForm,
  RewriteCommercialInterruptionExtension,
} from "@/services/policyRewriteApi";
import RewriteCommercialCoverageGroup from "./RewriteCommercialCoverageGroup.vue";

const props = defineProps<{
  modelValue: RewriteCommercialBusinessInterruption;
  readonly?: boolean;
  collapsible?: boolean;
}>();
const emit = defineEmits<{ "update:modelValue": [value: RewriteCommercialBusinessInterruption] }>();
type Basis = NonNullable<RewriteCommercialBusinessInterruption["basis"]>;
type Extension = "off_premises" | "recipient_properties" | "contributing_properties";
const forms = [
  { key: "actual_loss_sustained", label: "Profits - Actual Loss Sustained" },
  { key: "specified_limit", label: "Profits - Specified Limit" },
] as const;
const months = [12, 18, 24] as const;
const days = [90, 180] as const;
const extensions: Array<{ key: Extension; label: string; note: string }> = [
  {
    key: "off_premises",
    label: "Off Premises Services/Utilities Interruption Extension",
    note: "Covers loss resulting from the necessary interruption of business caused by damage to off-premises utilities. Limit is typically $25,000 or $50,000; however, a higher limit can be requested.",
  },
  {
    key: "recipient_properties",
    label: "Contingent Loss of Income - Recipient Properties",
    note: "Limit is typically $25,000 or $50,000; however, a higher limit can be requested.",
  },
  {
    key: "contributing_properties",
    label: "Contingent Loss of Income - Contributing Properties",
    note: "Limit is typically $25,000 or $50,000; however, a higher limit can be requested.",
  },
];
const additional = [
  {
    key: "gross_rent",
    label: "Gross Rent or Rental Value",
    coinsurance: "100%",
    note: "Covers loss of rental income following damage to the insured building by an insured peril while tenants must move out during repairs.",
  },
  {
    key: "extra_expense",
    label: "Extra Expense - 100% Payable in 1st Month",
    coinsurance: "—",
    note: "Can be purchased in addition to or instead of Profits coverage. Covers extra expense, over and above normal operating expenses, incurred to keep the business going or get it going as soon as possible following damage to the insured property by an insured peril. Examples include renting temporary premises, temporary furniture/equipment, or overtime to keep operating and reduce continuing expenses or fixed charges. Extra Expense is included in some companies' Profits ALS wordings, but not all. Please specify your requirement for Extra Expense specifically.",
  },
] as const;
function update(changes: Partial<RewriteCommercialBusinessInterruption>) {
  if (!props.readonly) emit("update:modelValue", { ...props.modelValue, ...changes });
}
function selectBasis(basis: Basis, checked: boolean) {
  if (checked) update({ basis });
  else if (props.modelValue.basis === basis) update({ basis: null });
}
function updateForm(basis: Basis, changes: Partial<RewriteCommercialProfitForm>) {
  if (props.modelValue.basis !== basis) return;
  update({ [basis]: { ...props.modelValue[basis], ...changes } });
}
function updateSpecified(
  changes: Partial<RewriteCommercialBusinessInterruption["specified_limit"]>,
) {
  if (props.modelValue.basis !== "specified_limit") return;
  update({ specified_limit: { ...props.modelValue.specified_limit, ...changes } });
}
function updatePayrollLimit(day: 90 | 180, value: number | null) {
  const form = props.modelValue.specified_limit;
  if (!form.ordinary_payroll || form.payroll_days !== day) return;
  updateSpecified(day === 90 ? { payroll_90_limit: value } : { payroll_180_limit: value });
}
function updateExtension(
  basis: Basis,
  key: Extension,
  changes: Partial<RewriteCommercialInterruptionExtension>,
) {
  if (changes.included === undefined && !props.modelValue[basis][key].included) return;
  updateForm(basis, { [key]: { ...props.modelValue[basis][key], ...changes } });
}
function updateAdditional(
  key: "gross_rent" | "extra_expense" | "other",
  changes: Partial<RewriteCommercialBusinessInterruption["other"]>,
) {
  if (changes.included === undefined && !props.modelValue[key].included) return;
  update({ [key]: { ...props.modelValue[key], ...changes } });
}
</script>

<template>
  <RewriteCommercialCoverageGroup title="Business Interruption" :collapsible="collapsible">
    <div role="table" aria-label="Business Interruption" class="interruption-table">
      <div role="row" class="bi-row bi-head">
        <span role="columnheader">Coverage</span><span role="columnheader">Co-Ins</span
        ><span role="columnheader">Limit</span>
      </div>
      <template v-for="form in forms" :key="form.key">
        <div role="row" class="bi-row">
          <div role="rowheader">
            <label class="check-line text-sm font-semibold text-surface-700">
              <Checkbox
                :model-value="modelValue.basis === form.key"
                binary
                :disabled="readonly"
                @update:model-value="selectBasis(form.key, $event)"
              />{{ form.label }}
            </label>
            <p class="note">
              Select one profits form. Indemnifies the Insured following an insured property loss
              that forces a suspension of operations for:
            </p>
            <ol class="note list-decimal pl-5">
              <li>
                Standing charges (fixed charges/expenses that continue during a suspension of
                business), such as rent, taxes, insurance premiums, loan payments and salaries for
                key executives.
              </li>
              <li>
                Lost profit (profit that would have been earned if the business had continued to
                operate).
              </li>
            </ol>
            <p v-if="form.key === 'actual_loss_sustained'" class="note">
              ALS form is not subject to a Limit of Insurance or Co-Insurance. A worksheet is
              usually not required. This form is available on preferred classes only, where annual
              sales are stable and easily determined. If the Insured is not eligible for this form,
              apply for Profits - Specified Limit below.
            </p>
            <template v-else>
              <p class="note">
                A Profits Worksheet will be required upon binding. It is recommended that a
                worksheet be completed by the Insured's accountant.
              </p>
              <p class="note">
                Limit of Insurance = Standing Charges (Operating Expenses) + Net Profit. Subject to
                100% Co-Ins.
              </p>
            </template>
            <div
              role="group"
              :aria-label="`${form.label} period of indemnity`"
              class="period-options"
            >
              <span class="text-sm text-surface-700">Period of Indemnity (choose one):</span>
              <label
                v-for="month in months"
                :key="month"
                class="check-line text-sm text-surface-700"
              >
                <Checkbox
                  :model-value="modelValue[form.key].indemnity_months === month"
                  binary
                  :disabled="readonly || modelValue.basis !== form.key"
                  @update:model-value="
                    updateForm(form.key, { indemnity_months: $event ? month : null })
                  "
                />{{ month }} Months{{ month === 12 ? " (Standard)" : "" }}
              </label>
            </div>
            <p class="note">
              NB: Salaries/wages for key personnel (officers, executives, managers and other
              important employees) are included in Standing Charges. Coverage for Ordinary Payroll
              for non-key personnel is not included unless specifically requested below. If choosing
              Ordinary Payroll, insure the ENTIRE payroll for ALL non-key personnel.{{
                form.key === "specified_limit" ? " This extension is subject to 80% Co-Ins." : ""
              }}
            </p>
          </div>
          <div role="cell" class="static-cell text-sm text-surface-700">
            <span class="cell-label">Co-Ins</span
            >{{ form.key === "actual_loss_sustained" ? "N/A" : "100%" }}
          </div>
          <div role="cell">
            <span class="cell-label">Limit</span>
            <span v-if="form.key === 'actual_loss_sustained'" class="text-sm text-surface-700"
              >Actual Loss Sustained</span
            >
            <InputNumber
              v-else
              :model-value="modelValue.specified_limit.limit"
              aria-label="Profits - Specified Limit limit"
              :readonly="readonly"
              :disabled="modelValue.basis !== form.key"
              :min="0"
              :max-fraction-digits="2"
              mode="currency"
              currency="CAD"
              locale="en-CA"
              size="small"
              fluid
              @update:model-value="updateSpecified({ limit: $event })"
            />
          </div>
        </div>
        <div role="row" class="bi-row">
          <label role="rowheader" class="check-line text-sm text-surface-700">
            <Checkbox
              :model-value="modelValue[form.key].ordinary_payroll"
              :aria-label="`${form.label} include ordinary payroll`"
              binary
              :disabled="readonly || modelValue.basis !== form.key"
              @update:model-value="updateForm(form.key, { ordinary_payroll: $event })"
            />Include Ordinary Payroll
          </label>
          <span role="cell"></span><span role="cell"></span>
        </div>
        <div v-for="day in days" :key="day" role="row" class="bi-row bi-subrow">
          <label role="rowheader" class="check-line text-sm text-surface-700">
            <Checkbox
              :model-value="modelValue[form.key].payroll_days === day"
              binary
              :aria-label="`${form.label} ordinary payroll ${day} days`"
              :disabled="
                readonly || modelValue.basis !== form.key || !modelValue[form.key].ordinary_payroll
              "
              @update:model-value="updateForm(form.key, { payroll_days: $event ? day : null })"
            />{{ day }} Days (choose one)
          </label>
          <div role="cell" class="text-sm text-surface-700">
            <span class="cell-label">Co-Ins</span
            >{{ form.key === "actual_loss_sustained" ? "N/A" : "80%" }}
          </div>
          <div role="cell">
            <span class="cell-label">Limit</span>
            <span v-if="form.key === 'actual_loss_sustained'" class="text-sm text-surface-700"
              >Actual Loss Sustained</span
            >
            <InputNumber
              v-else
              :model-value="
                day === 90
                  ? modelValue.specified_limit.payroll_90_limit
                  : modelValue.specified_limit.payroll_180_limit
              "
              :aria-label="`${form.label} ordinary payroll ${day} days limit`"
              :readonly="readonly"
              :disabled="
                modelValue.basis !== form.key ||
                !modelValue[form.key].ordinary_payroll ||
                modelValue[form.key].payroll_days !== day
              "
              :min="0"
              :max-fraction-digits="2"
              mode="currency"
              currency="CAD"
              locale="en-CA"
              size="small"
              fluid
              @update:model-value="updatePayrollLimit(day, $event)"
            />
          </div>
        </div>
        <div
          v-for="extension in extensions"
          :key="extension.key"
          role="row"
          class="bi-row bi-subrow"
        >
          <div role="rowheader">
            <label class="check-line text-sm text-surface-700">
              <Checkbox
                :model-value="modelValue[form.key][extension.key].included"
                :aria-label="`${form.label} ${extension.label}`"
                binary
                :disabled="readonly || modelValue.basis !== form.key"
                @update:model-value="updateExtension(form.key, extension.key, { included: $event })"
              />{{ extension.label }}
            </label>
            <p class="note">{{ extension.note }}</p>
          </div>
          <span
            role="cell"
            class="text-sm text-surface-300"
            aria-label="Co-insurance not applicable"
            >—</span
          >
          <div role="cell">
            <span class="cell-label">Limit</span>
            <InputNumber
              :model-value="modelValue[form.key][extension.key].limit"
              :aria-label="`${form.label} ${extension.label} limit`"
              :readonly="readonly"
              :disabled="
                modelValue.basis !== form.key || !modelValue[form.key][extension.key].included
              "
              :min="0"
              :max-fraction-digits="2"
              mode="currency"
              currency="CAD"
              locale="en-CA"
              size="small"
              fluid
              @update:model-value="updateExtension(form.key, extension.key, { limit: $event })"
            />
          </div>
        </div>
      </template>
      <div v-for="coverage in additional" :key="coverage.key" role="row" class="bi-row">
        <div role="rowheader">
          <label class="check-line text-sm text-surface-700">
            <Checkbox
              :model-value="modelValue[coverage.key].included"
              binary
              :disabled="readonly"
              @update:model-value="updateAdditional(coverage.key, { included: $event })"
            />{{ coverage.label }}
          </label>
          <p class="note">{{ coverage.note }}</p>
        </div>
        <div role="cell" class="text-sm text-surface-700">
          <span class="cell-label">Co-Ins</span>{{ coverage.coinsurance }}
        </div>
        <div role="cell">
          <span class="cell-label">Limit</span>
          <InputNumber
            :model-value="modelValue[coverage.key].limit"
            :aria-label="`${coverage.label} limit`"
            :readonly="readonly"
            :disabled="!modelValue[coverage.key].included"
            :min="0"
            :max-fraction-digits="2"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            size="small"
            fluid
            @update:model-value="updateAdditional(coverage.key, { limit: $event })"
          />
        </div>
      </div>
      <div role="row" class="bi-row">
        <div role="rowheader">
          <label class="check-line text-sm text-surface-700">
            <Checkbox
              :model-value="modelValue.other.included"
              binary
              :disabled="readonly"
              @update:model-value="updateAdditional('other', { included: $event })"
            />Other
          </label>
          <InputText
            :model-value="modelValue.other.description"
            aria-label="Other business interruption description"
            :readonly="readonly"
            :disabled="!modelValue.other.included"
            size="small"
            class="w-full mt-2"
            @update:model-value="updateAdditional('other', { description: $event || null })"
          />
        </div>
        <div role="cell">
          <span class="cell-label">Co-Ins</span>
          <InputText
            :model-value="modelValue.other.co_insurance"
            aria-label="Other business interruption co-insurance"
            :readonly="readonly"
            :disabled="!modelValue.other.included"
            size="small"
            class="w-full"
            @update:model-value="updateAdditional('other', { co_insurance: $event || null })"
          />
        </div>
        <div role="cell">
          <span class="cell-label">Limit</span>
          <InputNumber
            :model-value="modelValue.other.limit"
            aria-label="Other business interruption limit"
            :readonly="readonly"
            :disabled="!modelValue.other.included"
            :min="0"
            :max-fraction-digits="2"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            size="small"
            fluid
            @update:model-value="updateAdditional('other', { limit: $event })"
          />
        </div>
      </div>
    </div>
  </RewriteCommercialCoverageGroup>
</template>

<style scoped>
.interruption-table {
  container: interruption-table / inline-size;
}
.bi-row {
  display: grid;
  grid-template-columns: minmax(0, 4fr) minmax(0, 0.8fr) minmax(0, 1.3fr);
  gap: 0.75rem;
  align-items: start;
  padding: var(--row-pad-y) var(--row-pad-x);
}
.bi-row + .bi-row {
  border-top: 1px solid var(--group-line);
}
.bi-row > * {
  min-width: 0;
}
.bi-head {
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--group-head-text);
}
.check-line,
.period-options {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}
.check-line {
  flex-wrap: nowrap;
}
.check-line :deep(.p-checkbox) {
  flex: none;
}
.period-options {
  gap: 0.5rem 1rem;
  margin-block: 0.75rem;
}
.note {
  font-size: 0.875rem;
  line-height: 1.5;
  margin-block: 0.5rem;
  max-width: 75ch;
  color: var(--p-text-color);
}
.bi-subrow {
  padding-left: calc(var(--row-pad-x) + 1rem);
}
.cell-label {
  display: none;
  font-size: 0.75rem;
  color: var(--p-text-color);
  margin-bottom: 0.2rem;
}
@container interruption-table (max-width: 42rem) {
  .bi-head {
    display: none;
  }
  .bi-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .bi-row > :first-child {
    grid-column: 1 / -1;
  }
  .cell-label {
    display: block;
  }
}
</style>
