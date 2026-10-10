<template>
  <div class="flex flex-col gap-6">
    <!-- Operations Description -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
        Operations Description
      </p>
      <div class="flex flex-col gap-1">
        <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
          >Describe your business operations in detail</label
        >
        <Textarea
          v-model="model.operations_description"
          rows="4"
          class="w-full"
          placeholder="Include types of work performed, typical project size, geographic area"
        />
      </div>
    </div>

    <Divider />

    <!-- Revenue Breakdown -->
    <div>
      <div class="mb-3 flex items-center justify-between">
        <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
          Revenue Breakdown
        </p>
        <Button label="Add Revenue Line" icon="pi pi-plus" text size="small" @click="addRevenueLine" />
      </div>
      <div v-if="!model.revenue_breakdown?.length" class="text-sm text-surface-500">
        No revenue lines added.
      </div>
      <div v-else class="flex flex-col gap-2">
        <div
          v-for="(line, idx) in model.revenue_breakdown"
          :key="idx"
          class="grid grid-cols-1 md:grid-cols-[1fr_1fr_auto] gap-2 items-end"
        >
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Operation / Classification</label
            >
            <InputText
              v-model="line.operation"
              placeholder="e.g., General Contracting"
              class="w-full"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Annual Revenue</label
            >
            <InputNumber
              v-model="line.operation_revenue"
              class="w-full"
              inputClass="w-full"
              mode="currency"
              currency="CAD"
              locale="en-CA"
            />
          </div>
          <Button
            icon="pi pi-trash"
            text
            rounded
            severity="danger"
            size="small"
            aria-label="Remove revenue line"
            @click="removeRevenueLine(idx)"
          />
        </div>
      </div>
    </div>

    <Divider />

    <!-- Professional Liability Exposure -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
        Professional Liability Exposure
      </p>
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-3">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Describe Exposure</label
          >
          <InputText v-model="model.professional_liability_exposure" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Does the Insured have a Professional Liability Exposure?</label
          >
          <Select
            v-model="model.has_professional_liability_exposure"
            :options="['Yes', 'No']"
            class="w-full"
            showClear
          />
        </div>
      </div>
      <div class="flex flex-col gap-2">
        <div class="flex items-center gap-2">
          <Checkbox
            inputId="professional_liability_elsewhere"
            v-model="model.professional_liability_elsewhere"
            binary
          />
          <label for="professional_liability_elsewhere" class="text-sm text-surface-700 cursor-pointer"
            >The Insured has professional liability coverage elsewhere</label
          >
        </div>
        <div class="flex items-center gap-2">
          <Checkbox
            inputId="professional_liability_quote_requested"
            v-model="model.professional_liability_quote_requested"
            binary
          />
          <label
            for="professional_liability_quote_requested"
            class="text-sm text-surface-700 cursor-pointer"
            >The Insured wants a quote for Professional Liability</label
          >
        </div>
        <div class="flex items-center gap-2">
          <Checkbox
            inputId="professional_liability_declined"
            v-model="model.professional_liability_declined"
            binary
          />
          <label for="professional_liability_declined" class="text-sm text-surface-700 cursor-pointer"
            >The Insured is choosing to operate without Professional Liability</label
          >
        </div>
      </div>
    </div>

    <Divider />

    <!-- Business Operations -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
        Business Operations
      </p>
      <div class="flex flex-col gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Operations of Insured</label
          >
          <Textarea v-model="model.operations_of_insured" rows="3" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Are there any other operations or property under the insured name listed above?</label
          >
          <Select
            v-model="model.other_operations_under_insured_name"
            :options="['Yes', 'No']"
            class="w-full md:w-64"
            showClear
          />
        </div>
        <div v-if="model.other_operations_under_insured_name === 'Yes'" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >If Yes, Describe</label
          >
          <Textarea v-model="model.other_operations_description" rows="3" class="w-full" />
        </div>
      </div>
    </div>

    <Divider />

    <!-- Subcontracting Details -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
        Subcontracting Details
      </p>
      <div class="flex flex-col gap-4">
        <div class="flex flex-col gap-1 md:w-64">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Are Sub-Contractors Hired by the Insured?</label
          >
          <Select v-model="model.subcontractors_hired" :options="['Yes', 'No']" class="w-full" showClear />
        </div>
        <div v-if="model.subcontractors_hired === 'Yes'" class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >% of Annual Gross Revenue from Sub-Contractors</label
            >
            <InputNumber
              v-model="model.subcontracted_revenue_percentage"
              class="w-full"
              inputClass="w-full"
              suffix="%"
              :min="0"
              :max="100"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Type of Work Performed by Sub-Contractors</label
            >
            <InputText v-model="model.subcontractor_work_type" class="w-full" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Required to Provide Proof of Liability Insurance?</label
            >
            <Select
              v-model="model.subcontractor_insurance_required"
              :options="['Yes', 'No']"
              class="w-full"
              showClear
            />
          </div>
          <div v-if="model.subcontractor_insurance_required === 'Yes'" class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Minimum Limit Required</label
            >
            <InputText v-model="model.subcontractor_min_limit" class="w-full" />
          </div>
        </div>
      </div>
    </div>

    <Divider />

    <!-- Business Experience -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
        Business Experience
      </p>
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Principal's Years of Experience in These Operations</label
          >
          <InputNumber v-model="model.years_experience" class="w-full" inputClass="w-full" :min="0" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Years in Business Under Current Name</label
          >
          <InputNumber v-model="model.years_in_business" class="w-full" inputClass="w-full" :min="0" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Have you operated under a different name?</label
          >
          <Select
            v-model="model.operated_under_different_name"
            :options="['Yes', 'No']"
            class="w-full"
            showClear
          />
        </div>
        <div v-if="model.operated_under_different_name === 'Yes'" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Previous Business Names</label
          >
          <InputText v-model="model.previous_business_names" class="w-full" />
        </div>
        <div class="flex flex-col gap-1 md:col-span-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Insured's Related Business Experience</label
          >
          <InputText v-model="model.related_experience" class="w-full" />
        </div>
      </div>
    </div>

    <Divider />

    <!-- Employee Information -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
        Employee Information
      </p>
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Full-Time Employees</label
          >
          <InputNumber v-model="model.employees_full_time" class="w-full" inputClass="w-full" :min="0" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Part-Time Employees</label
          >
          <InputNumber v-model="model.employees_part_time" class="w-full" inputClass="w-full" :min="0" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Are all employees covered by WSIB (Worker's Compensation)?</label
          >
          <Select v-model="model.wsib_coverage" :options="['Yes', 'No']" class="w-full" showClear />
        </div>
        <div v-if="model.wsib_coverage === 'No'" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Details</label>
          <Textarea v-model="model.wsib_not_covered_details" rows="2" class="w-full" />
        </div>
      </div>
    </div>

    <Divider />

    <!-- Lease Agreements -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
        Lease Agreements
      </p>
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Is the Insured a Tenant?</label
          >
          <Select v-model="model.insured_is_tenant" :options="['Yes', 'No']" class="w-full" showClear />
        </div>
        <div v-if="model.insured_is_tenant === 'Yes'" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Has the Insured's lease agreement been reviewed to determine required coverage?</label
          >
          <Select
            v-model="model.lease_agreement_reviewed"
            :options="['Yes', 'No']"
            class="w-full"
            showClear
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import Divider from "primevue/divider";
import Button from "primevue/button";
import type { OperationsData } from "@/services/coverageApi";

const model = defineModel<OperationsData>({ required: true });

function addRevenueLine() {
  if (!model.value.revenue_breakdown) model.value.revenue_breakdown = [];
  model.value.revenue_breakdown.push({ operation: "", operation_revenue: null });
}

function removeRevenueLine(idx: number) {
  model.value.revenue_breakdown?.splice(idx, 1);
}
</script>
