<script setup lang="ts">
import Checkbox from "primevue/checkbox";
import InputNumber from "primevue/inputnumber";
import type { RewriteCommercialEquipmentBreakdown } from "@/services/policyRewriteApi";
import RewriteCommercialCoverageGroup from "./RewriteCommercialCoverageGroup.vue";
import RewriteCommercialYesNo from "./RewriteCommercialYesNo.vue";

const props = defineProps<{
  modelValue: RewriteCommercialEquipmentBreakdown;
  readonly?: boolean;
  collapsible?: boolean;
}>();
const emit = defineEmits<{ "update:modelValue": [value: RewriteCommercialEquipmentBreakdown] }>();
const moneyFields = ["deductible", "limit"] as const;
const questions = [
  {
    key: "temperature_rise_alarms",
    label: "Is the equipment equipped with temperature rise alarms?",
  },
  { key: "alarms_monitored", label: "Are the alarms monitored?" },
  { key: "backup_power", label: "Is there backup power?" },
] as const;
function update(changes: Partial<RewriteCommercialEquipmentBreakdown>) {
  if (
    (changes.deductible !== undefined || changes.limit !== undefined) &&
    !props.modelValue.included
  )
    return;
  if (changes.spoilage_limit !== undefined && !props.modelValue.consequential_loss) return;
  if (!props.readonly) emit("update:modelValue", { ...props.modelValue, ...changes });
}
</script>

<template>
  <RewriteCommercialCoverageGroup
    title="Equipment Breakdown (also referred to as Boiler & Machinery)"
    :collapsible="collapsible"
  >
    <div class="equipment-table" role="table" aria-label="Equipment Breakdown">
      <div role="row" class="equipment-row equipment-head">
        <span role="columnheader">Coverage</span><span role="columnheader">Deductible</span
        ><span role="columnheader">Limit</span>
      </div>
      <div role="row" class="equipment-row">
        <div role="rowheader">
          <label class="check-line text-sm font-semibold text-surface-700">
            <Checkbox
              :model-value="modelValue.included"
              binary
              :disabled="readonly"
              @update:model-value="update({ included: $event })"
            />Equipment Breakdown - Quote Broadest Coverage
          </label>
          <p class="note">
            Covers damage to equipment by perils (accidents) that are excluded under the property
            wordings, e.g. explosion, overheating, cracking, electric arcing, power surge,
            mechanical breakdown and human failure. Requested limit must match the property limits
            above. Also covers resultant property damage and business interruption.
          </p>
          <p class="note mb-0">Examples of covered equipment:</p>
          <ul class="note list-disc pl-5">
            <li>
              Pressure vessels (boilers, hot water tanks, air tanks, hydraulic cylinders,
              sterilizers)
            </li>
            <li>
              Electrical equipment (electrical transformers, panels, cables, circuit breakers,
              motors)
            </li>
            <li>
              Electronic equipment (computers, communications, phone systems, retail point-of-sale
              systems, security systems)
            </li>
            <li>Mechanical equipment (pumps, compressors, fans, gearboxes, alternators)</li>
            <li>Air conditioning &amp; refrigeration systems</li>
            <li>
              Production machines, e.g. printing presses, lathes, milling presses, packaging
              machines
            </li>
          </ul>
          <label class="check-line text-sm text-surface-700">
            <Checkbox
              :model-value="modelValue.production_machinery"
              binary
              :disabled="readonly || !modelValue.included"
              @update:model-value="update({ production_machinery: $event })"
            />Include Production Machinery
          </label>
          <p class="note">
            Production Machinery is any machine which shapes, cuts, processes, grinds, conveys or
            molds any product or material, or material in process.
          </p>
          <label class="check-line text-sm text-surface-700">
            <Checkbox
              :model-value="modelValue.consequential_loss"
              binary
              :disabled="readonly || !modelValue.included"
              @update:model-value="update({ consequential_loss: $event })"
            />Include Consequential Loss (Spoilage) as a result of equipment breakdown
          </label>
          <div class="detail-field">
            <span class="text-sm text-surface-700">Required Limit</span>
            <InputNumber
              :model-value="modelValue.spoilage_limit"
              aria-label="Consequential Loss (Spoilage) required limit"
              :readonly="readonly"
              :disabled="!modelValue.included || !modelValue.consequential_loss"
              :min="0"
              :max="9999999999.99"
              :max-fraction-digits="2"
              mode="currency"
              currency="CAD"
              locale="en-CA"
              size="small"
              fluid
              @update:model-value="update({ spoilage_limit: $event })"
            />
          </div>
          <p class="note">If the required limit is over $25,000, advise the following:</p>
          <div v-for="question in questions" :key="question.key" class="detail-field">
            <span class="text-sm text-surface-700">{{ question.label }}</span>
            <RewriteCommercialYesNo
              :model-value="modelValue[question.key]"
              :label="question.label"
              :readonly="readonly || !modelValue.included || !modelValue.consequential_loss"
              @update:model-value="update({ [question.key]: $event })"
            />
          </div>
          <label class="check-line follow-forms text-sm text-surface-700">
            <Checkbox
              :model-value="modelValue.business_interruption_follows_forms"
              binary
              :disabled="readonly || !modelValue.included"
              @update:model-value="update({ business_interruption_follows_forms: $event })"
            />Business Interruption Follow Forms
          </label>
        </div>
        <div v-for="field in moneyFields" :key="field" role="cell">
          <span class="cell-label">{{ field === "deductible" ? "Deductible" : "Limit" }}</span>
          <InputNumber
            :model-value="modelValue[field]"
            :aria-label="`Equipment Breakdown ${field}`"
            :readonly="readonly"
            :disabled="!modelValue.included"
            :min="0"
            :max-fraction-digits="2"
            mode="currency"
            currency="CAD"
            locale="en-CA"
            size="small"
            fluid
            @update:model-value="update({ [field]: $event })"
          />
        </div>
      </div>
    </div>
  </RewriteCommercialCoverageGroup>
</template>

<style scoped>
.equipment-table {
  container: equipment-table / inline-size;
}
.equipment-row {
  display: grid;
  grid-template-columns: minmax(0, 4fr) repeat(2, minmax(0, 1fr));
  gap: 0.75rem;
  align-items: start;
  padding: var(--row-pad-y) var(--row-pad-x);
}
.equipment-row + .equipment-row {
  border-top: 1px solid var(--group-line);
}
.equipment-row > * {
  min-width: 0;
}
.equipment-head {
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--group-head-text);
}
.check-line {
  display: flex;
  align-items: start;
  gap: 0.5rem;
}
.check-line :deep(.p-checkbox) {
  flex: none;
}
.note {
  font-size: 0.875rem;
  line-height: 1.5;
  margin-block: 0.5rem;
  max-width: 75ch;
  color: var(--p-text-color);
}
.detail-field {
  display: grid;
  grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr);
  align-items: center;
  gap: 0.5rem;
  padding-block: 0.4rem;
}
.follow-forms {
  margin-top: 1rem;
}
.cell-label {
  display: none;
  font-size: 0.75rem;
  color: var(--p-text-color);
  margin-bottom: 0.2rem;
}
@container equipment-table (max-width: 48rem) {
  .equipment-head {
    display: none;
  }
  .equipment-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .equipment-row > :first-child {
    grid-column: 1 / -1;
  }
  .cell-label {
    display: block;
  }
}
@container equipment-table (max-width: 26rem) {
  .detail-field {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
