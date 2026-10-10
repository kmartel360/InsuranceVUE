<template>
  <div class="flex flex-col gap-6">
    <!-- Website -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">Website</p>
      <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div class="flex flex-col gap-1 md:col-span-3">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Website Address</label>
          <InputText v-model="model.website" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Website Reviewed?</label
          >
          <Select v-model="model.website_reviewed" :options="['Yes', 'No']" class="w-full" showClear />
        </div>
      </div>
    </div>

    <Divider />

    <!-- Broker Declaration -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
        Broker Declaration
      </p>
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Known Applicant Since (Month)</label
          >
          <InputNumber
            v-model="model.known_since_month"
            class="w-full"
            inputClass="w-full"
            :min="1"
            :max="12"
            :useGrouping="false"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Known Applicant Since (Year)</label
          >
          <InputNumber
            v-model="model.known_since_year"
            class="w-full"
            inputClass="w-full"
            :useGrouping="false"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >New to Office?</label
          >
          <InputText v-model="model.new_to_office" class="w-full" />
        </div>
      </div>
    </div>

    <Divider />

    <!-- Principal Owners -->
    <div>
      <div class="mb-3 flex items-center justify-between">
        <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
          Principal Owners
        </p>
        <Button label="Add Owner" icon="pi pi-plus" text size="small" @click="addOwner" />
      </div>
      <div v-if="!model.principal_owners?.length" class="text-sm text-surface-500">
        No principal owners added.
      </div>
      <div v-else class="flex flex-col gap-2">
        <div v-for="(owner, idx) in model.principal_owners" :key="idx" class="flex items-center gap-2">
          <InputText v-model="owner.name" placeholder="Principal Owner Name" class="w-full" />
          <Button
            icon="pi pi-trash"
            text
            rounded
            severity="danger"
            size="small"
            aria-label="Remove owner"
            @click="removeOwner(idx)"
          />
        </div>
      </div>
    </div>

    <Divider />

    <!-- Credit Check Consent -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
        Consent to Credit Check
      </p>
      <p class="text-sm text-surface-500 mb-3">
        Select insurers offer a premium discount (up to 25%) to financially responsible business
        owners based on their credit score. This credit check is a "soft" inquiry and has no impact
        on the Insured's credit score.
      </p>
      <div class="mb-3 flex items-center gap-2">
        <Checkbox
          inputId="credit_check_consent_received"
          v-model="model.credit_check_consent_received"
          binary
        />
        <label for="credit_check_consent_received" class="text-sm text-surface-700 cursor-pointer"
          >Consent has been received (verbal or written) from the Insured</label
        >
      </div>
      <div v-if="model.credit_check_consent_received" class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">First Name</label>
          <InputText v-model="model.credit_consent_first_name" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Middle Name</label
          >
          <InputText v-model="model.credit_consent_middle_name" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Last Name</label>
          <InputText v-model="model.credit_consent_last_name" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">DOB Day</label>
          <InputText v-model="model.credit_consent_dob_day" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">DOB Month</label>
          <InputText v-model="model.credit_consent_dob_month" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">DOB Year</label>
          <InputText v-model="model.credit_consent_dob_year" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Phone Number</label
          >
          <InputText v-model="model.credit_consent_phone_number" class="w-full" />
        </div>
        <div class="flex flex-col gap-1 md:col-span-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Current Address</label
          >
          <InputText v-model="model.credit_consent_current_address" class="w-full" />
        </div>
        <div class="flex flex-col gap-1 md:col-span-3">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Previous Address (if at current address less than one year)</label
          >
          <InputText v-model="model.credit_consent_previous_address" class="w-full" />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import Divider from "primevue/divider";
import Button from "primevue/button";
import type { BusinessInformationData } from "@/services/coverageApi";

const model = defineModel<BusinessInformationData>({ required: true });

function addOwner() {
  if (!model.value.principal_owners) model.value.principal_owners = [];
  model.value.principal_owners.push({ name: "" });
}

function removeOwner(idx: number) {
  model.value.principal_owners?.splice(idx, 1);
}
</script>
