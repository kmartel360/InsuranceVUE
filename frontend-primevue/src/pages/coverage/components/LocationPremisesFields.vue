<template>
  <div class="flex flex-col gap-6">
    <!-- Address & Broker Visit -->
    <div>
      <div class="mb-2 flex items-center justify-between">
        <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
          Address
        </p>
        <Button
          v-if="accountAddress"
          label="Same as Account Address"
          icon="pi pi-clone"
          text
          size="small"
          severity="secondary"
          @click="copyAccountAddress"
        />
      </div>
      <div class="grid grid-cols-1 md:grid-cols-4 gap-4 mb-4">
        <div class="flex flex-col gap-1 md:col-span-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Address</label>
          <InputText v-model="model.location_address" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">City</label>
          <InputText v-model="model.location_city" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Province</label>
          <InputText v-model="model.location_province" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Postal Code</label
          >
          <InputText v-model="model.location_postal_code" class="w-full" />
        </div>
      </div>

      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
        Broker Visit
      </p>
      <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Has Broker Visited?</label
          >
          <Select v-model="model.broker_visited" :options="['Yes', 'No']" class="w-full" showClear />
        </div>
        <div class="flex items-center gap-4 md:col-span-2">
          <div class="flex items-center gap-2">
            <Checkbox inputId="broker_visit_inside" v-model="model.broker_visit_inside" binary />
            <label for="broker_visit_inside" class="text-sm text-surface-700 cursor-pointer"
              >Inside</label
            >
          </div>
          <div class="flex items-center gap-2">
            <Checkbox inputId="broker_visit_outside" v-model="model.broker_visit_outside" binary />
            <label for="broker_visit_outside" class="text-sm text-surface-700 cursor-pointer"
              >Outside</label
            >
          </div>
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Date of Visit</label
          >
          <DatePicker v-model="brokerVisitDate" dateFormat="yy-mm-dd" class="w-full" showIcon />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Broker Assessment</label
          >
          <Select
            v-model="model.broker_assessment"
            :options="['Excellent', 'Very Good', 'Good', 'Average', 'Fair', 'Poor']"
            class="w-full"
            showClear
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Operational on Effective Date?</label
          >
          <Select
            v-model="model.operational_on_effective_date"
            :options="['Yes', 'No']"
            class="w-full"
            showClear
          />
        </div>
        <div v-if="model.operational_on_effective_date === 'No'" class="flex flex-col gap-1 md:col-span-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >If No, Please Explain</label
          >
          <InputText v-model="model.not_operational_reason" class="w-full" />
        </div>
      </div>
    </div>

    <Divider />

    <!-- Construction -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
        Construction
      </p>
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Year Built</label
          >
          <InputNumber v-model="model.year_built" class="w-full" inputClass="w-full" :useGrouping="false" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Total Sq. Ft.</label
          >
          <InputNumber v-model="model.total_sq_ft" class="w-full" inputClass="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Number of Stories</label
          >
          <InputNumber
            v-model="model.number_of_stories"
            class="w-full"
            inputClass="w-full"
            :useGrouping="false"
          />
        </div>
        <div class="flex flex-col gap-1 md:col-span-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Exterior Walls</label
          >
          <Select
            v-model="model.construction_walls"
            :options="CONSTRUCTION_WALLS"
            class="w-full"
            showClear
            filter
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Floors</label>
          <Select v-model="model.construction_floors" :options="CONSTRUCTION_FLOORS" class="w-full" showClear filter />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Basement</label>
          <Select
            v-model="model.construction_basement"
            :options="CONSTRUCTION_BASEMENT"
            class="w-full"
            showClear
            filter
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Roof Construction</label
          >
          <Select v-model="model.construction_roof" :options="CONSTRUCTION_ROOF" class="w-full" showClear filter />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Roof Covering</label
          >
          <Select v-model="model.roof_covering" :options="ROOF_COVERING" class="w-full" showClear filter />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Electrical System</label
          >
          <Select v-model="model.electrical_type" :options="['Breakers', 'Fuses', 'Breakers/Fuses']" class="w-full" showClear />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Plumbing</label>
          <Select v-model="model.plumbing_type" :options="PLUMBING_TYPE" class="w-full" showClear filter />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Primary Heating</label
          >
          <Select v-model="model.heating_type" :options="HEATING_TYPE" class="w-full" showClear filter />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Heating Fuel</label
          >
          <Select v-model="model.heating_fuel" :options="HEATING_FUEL" class="w-full" showClear filter />
        </div>
      </div>
    </div>

    <Divider />

    <!-- Building Updates -->
    <div>
      <div class="mb-3 flex items-center gap-2">
        <Checkbox inputId="updates_none_known" v-model="model.updates_none_known" binary />
        <label for="updates_none_known" class="text-sm font-semibold text-surface-700 cursor-pointer uppercase tracking-wider"
          >Building Updates — None Known</label
        >
      </div>
      <div v-if="!model.updates_none_known" class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Electrical Update Year</label
          >
          <InputNumber v-model="model.electrical_update_year" class="w-full" inputClass="w-full" :useGrouping="false" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Extent of Update</label
          >
          <InputText v-model="model.electrical_update_extent" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Plumbing Update Year</label
          >
          <InputNumber v-model="model.plumbing_update_year" class="w-full" inputClass="w-full" :useGrouping="false" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Extent of Update</label
          >
          <InputText v-model="model.plumbing_update_extent" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Heating Update Year</label
          >
          <InputNumber v-model="model.heating_update_year" class="w-full" inputClass="w-full" :useGrouping="false" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Extent of Update</label
          >
          <InputText v-model="model.heating_update_extent" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Roof Update Year</label
          >
          <InputNumber v-model="model.roof_update_year" class="w-full" inputClass="w-full" :useGrouping="false" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Extent of Update</label
          >
          <InputText v-model="model.roof_update_extent" class="w-full" />
        </div>
      </div>
    </div>

    <Divider />

    <!-- Planned Renovations -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
        Planned Renovations
      </p>
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Will Any Renovations Be Undertaken?</label
          >
          <Select v-model="model.renovations_planned" :options="['Yes', 'No']" class="w-full" showClear />
        </div>
      </div>
      <template v-if="model.renovations_planned === 'Yes'">
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4 mt-4">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Start Date</label
            >
            <DatePicker v-model="renovationStartDate" dateFormat="yy-mm-dd" class="w-full" showIcon />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Completion Date</label
            >
            <DatePicker v-model="renovationCompletionDate" dateFormat="yy-mm-dd" class="w-full" showIcon />
          </div>
          <div class="flex flex-col gap-1 md:col-span-2">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Description of Renovations</label
            >
            <Textarea v-model="model.renovation_description" rows="2" class="w-full" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Renovation Value</label
            >
            <InputText v-model="model.renovation_value" placeholder="e.g. $50,000" class="w-full" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Will There Be Structural Work?</label
            >
            <Select v-model="model.renovation_structural_work" :options="['Yes', 'No']" class="w-full" showClear />
          </div>
          <div v-if="model.renovation_structural_work === 'Yes'" class="flex flex-col gap-1 md:col-span-2">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Structural Details</label
            >
            <InputText v-model="model.renovation_structural_details" class="w-full" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Occupied During Renovation?</label
            >
            <Select v-model="model.renovation_occupied_during" :options="['Yes', 'No']" class="w-full" showClear />
          </div>
          <div v-if="model.renovation_occupied_during === 'Yes'" class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >If Yes, Explain</label
            >
            <InputText v-model="model.renovation_occupied_explain" class="w-full" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Who Is Performing the Renovations?</label
            >
            <Select v-model="model.renovation_performed_by" :options="['Insured', 'Contractor']" class="w-full" showClear />
          </div>
          <div v-if="model.renovation_performed_by === 'Insured'" class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Insured's Experience</label
            >
            <InputText v-model="model.renovation_insured_experience" class="w-full" />
          </div>
          <div v-if="model.renovation_performed_by === 'Contractor'" class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Do Contractors Have CGL in Force?</label
            >
            <Select v-model="model.renovation_contractor_cgl" :options="['Yes', 'No']" class="w-full" showClear />
          </div>
        </div>
      </template>
    </div>

    <Divider />

    <!-- Fire & Crime Protection -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
        Fire &amp; Crime Protection
      </p>
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Distance to Fire Hydrant</label
          >
          <Select
            v-model="model.hydrants_distance"
            :options="['Unprotected', 'Within 150m', 'Within 300m', 'Over 300m']"
            class="w-full"
            showClear
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Distance to Fire Hall</label
          >
          <Select
            v-model="model.fire_dept_distance"
            :options="['Within 5k', 'Within 8k', 'Within 13k', 'Over 13k']"
            class="w-full"
            showClear
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Portable Extinguishers?</label
          >
          <Select v-model="model.portable_extinguishers" :options="['Yes', 'No']" class="w-full" showClear />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Extinguishing Agent</label
          >
          <Select
            v-model="model.extinguishing_agent"
            :options="['Wet Chemical', 'Carbon Dioxide', 'Foam', 'Halon', 'Dry Chemical']"
            class="w-full"
            showClear
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Sprinkler System?</label
          >
          <Select v-model="model.sprinkler_system" :options="['Yes', 'No']" class="w-full" showClear />
        </div>
        <div v-if="model.sprinkler_system === 'Yes'" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >% Area Sprinklered</label
          >
          <InputNumber v-model="model.sprinkler_coverage_pct" class="w-full" inputClass="w-full" suffix="%" />
        </div>
        <div v-if="model.sprinkler_system === 'Yes'" class="flex flex-col gap-1 md:col-span-3">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Designed for Current Occupancy, or Previous Occupancy?</label
          >
          <Textarea v-model="model.sprinkler_design_occupancy" rows="2" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Fire Alarm Type</label
          >
          <Select v-model="model.fire_alarm_type" :options="['None', 'Local', 'Central Station']" class="w-full" showClear />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Standpipe &amp; Hose</label
          >
          <Select v-model="model.standpipe_hose" :options="['Yes', 'No']" class="w-full" showClear />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Burglar Alarm Type</label
          >
          <Select v-model="model.burglar_alarm_type" :options="['None', 'Local', 'Central Station']" class="w-full" showClear />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Safe Type</label
          >
          <Select v-model="model.safe_type" :options="['Fire', 'Burglary', 'Vault', 'None']" class="w-full" showClear />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Safe Class/Rating</label
          >
          <Select v-model="model.safe_class" :options="['1', '2', '3']" class="w-full" showClear />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Other Protection (Bars, Cameras)</label
          >
          <InputText v-model="model.other_protection" class="w-full" />
        </div>
      </div>
    </div>

    <Divider />

    <!-- Occupancy & Exposures -->
    <div>
      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
        Occupancy &amp; Exposures
      </p>
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Sq. Ft. Occupied by Insured</label
          >
          <InputNumber v-model="model.sq_ft_occupied_by_insured" class="w-full" inputClass="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Occupied As</label
          >
          <InputText v-model="model.occupied_as" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Sq. Ft. Occupied by Others</label
          >
          <InputNumber v-model="model.sq_ft_occupied_by_others" class="w-full" inputClass="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Any Portion Vacant?</label
          >
          <Select v-model="model.portion_vacant" :options="['Yes', 'No']" class="w-full" showClear />
        </div>
        <template v-if="model.portion_vacant === 'Yes'">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Vacant Sq. Ft.</label
            >
            <InputNumber v-model="model.vacant_sq_ft" class="w-full" inputClass="w-full" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >Reason for Vacancy</label
            >
            <InputText v-model="model.vacancy_reason" class="w-full" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
              >How Long Vacant?</label
            >
            <InputText v-model="model.vacancy_duration" class="w-full" />
          </div>
        </template>
      </div>

      <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2">
        Exposures (Not in the Same Building, but Surrounding)
      </p>
      <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Distance Left (ft)</label
          >
          <InputText v-model="model.exposure_left_distance" class="w-full" />
        </div>
        <div class="flex flex-col gap-1 md:col-span-3">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Occupancy Left</label
          >
          <InputText v-model="model.exposure_left_occupancy" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Distance Right (ft)</label
          >
          <InputText v-model="model.exposure_right_distance" class="w-full" />
        </div>
        <div class="flex flex-col gap-1 md:col-span-3">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Occupancy Right</label
          >
          <InputText v-model="model.exposure_right_occupancy" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Distance Behind (ft)</label
          >
          <InputText v-model="model.exposure_behind_distance" class="w-full" />
        </div>
        <div class="flex flex-col gap-1 md:col-span-3">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Occupancy Behind</label
          >
          <InputText v-model="model.exposure_behind_occupancy" class="w-full" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Distance Front (ft)</label
          >
          <InputText v-model="model.exposure_front_distance" class="w-full" />
        </div>
        <div class="flex flex-col gap-1 md:col-span-3">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Occupancy Front</label
          >
          <InputText v-model="model.exposure_front_occupancy" class="w-full" />
        </div>
      </div>
    </div>

    <Divider />

    <!-- Other Occupants -->
    <div>
      <div class="mb-3 flex items-center justify-between">
        <p class="text-xs font-semibold text-surface-500 uppercase tracking-wider m-0">
          Other Occupants
        </p>
        <Button label="Add Occupant" icon="pi pi-plus" text size="small" @click="addOccupant" />
      </div>
      <div v-if="!model.other_occupants?.length" class="text-sm text-surface-500">
        No other occupants added.
      </div>
      <div v-else class="flex flex-col gap-2">
        <div
          v-for="(occupant, idx) in model.other_occupants"
          :key="idx"
          class="flex items-center gap-2"
        >
          <InputText
            v-model="occupant.name"
            placeholder="Occupant Name / Business"
            class="w-full"
          />
          <Button
            icon="pi pi-trash"
            text
            rounded
            severity="danger"
            size="small"
            aria-label="Remove occupant"
            @click="removeOccupant(idx)"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import Checkbox from "primevue/checkbox";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Select from "primevue/select";
import DatePicker from "primevue/datepicker";
import Textarea from "primevue/textarea";
import Divider from "primevue/divider";
import Button from "primevue/button";
import type { LocationData } from "@/services/coverageApi";

const model = defineModel<LocationData>({ required: true });

const props = defineProps<{
  accountAddress?: {
    address1?: string | null;
    city?: string | null;
    province?: string | null;
    postal_code?: string | null;
  } | null;
}>();

function copyAccountAddress() {
  if (!props.accountAddress) return;
  model.value.location_address = props.accountAddress.address1 ?? model.value.location_address ?? null;
  model.value.location_city = props.accountAddress.city ?? model.value.location_city ?? null;
  model.value.location_province =
    props.accountAddress.province ?? model.value.location_province ?? null;
  model.value.location_postal_code =
    props.accountAddress.postal_code ?? model.value.location_postal_code ?? null;
}

function dateProxy(key: "broker_visit_date" | "renovation_start_date" | "renovation_completion_date") {
  return computed<Date | null>({
    get: () => (model.value[key] ? new Date(model.value[key] as string) : null),
    set: (val) => {
      model.value[key] = val ? val.toISOString().slice(0, 10) : null;
    },
  });
}

const brokerVisitDate = dateProxy("broker_visit_date");
const renovationStartDate = dateProxy("renovation_start_date");
const renovationCompletionDate = dateProxy("renovation_completion_date");

function addOccupant() {
  if (!model.value.other_occupants) model.value.other_occupants = [];
  model.value.other_occupants.push({ name: "" });
}

function removeOccupant(idx: number) {
  model.value.other_occupants?.splice(idx, 1);
}

const CONSTRUCTION_WALLS = [
  "Poured Concrete", "HCB – Hollow Concrete Block", "Frame and all other", "Frame w/ brick veneer",
  "Frame metal clad", "Solid Brick", "Concrete panels on steel structure", "Steel on steel",
  "Metallic panels on steel structure", "Wood", "Fire resistive", "Non-combustible with masonry walls",
  "Non-combustible with non-masonry walls", "Masonry", "Masonry veneer",
];
const CONSTRUCTION_FLOORS = [
  "Poured concrete or fire resistive material", "Frame and all other", "Masonry",
  "Concrete panels on steel structure", "Masonry on wood structure or other combustible material",
  "Heavy Beam or \u201cMill\u201d", "Non-combustible with masonry", "Non-combustible without masonry",
  "Wood", "Steel", "Brick or stone",
];
const CONSTRUCTION_BASEMENT = [
  "Poured concrete", "HCB – Hollow concrete block", "No basement", "Fire resistive",
  "Non-combustible with masonry", "Non-combustible without masonry", "Masonry with combustible ceiling",
  "Masonry veneer", "Frame and all other", "Unfinished (crawl space)",
];
const CONSTRUCTION_ROOF = [
  "Frame on steel joists", "Frame on wood joists", "Heavy beam or \u201cmill\u201d",
  "Poured Concrete", "Steel Beam", "Steel Deck",
];
const ROOF_COVERING = [
  "Asphalt shingles", "Steel Deck", "Tar and gravel", "Concrete on steel structure", "Concrete Tiles",
  "Metal", "Wood shakes", "Tile", "Slate", "Rubber/Polymer", "Tar Paper", "Plastic",
  "Glass dome/skylight", "Wood Shingles", "Glass/poly on metal",
];
const PLUMBING_TYPE = [
  "Copper", "Lead", "Plastic (PVS or CVS)", "Galvanized", "Stainless Steel", "Steel", "Copper/Plastic PVC Mix",
];
const HEATING_TYPE = [
  "None", "Boiler", "Radiant", "Electric", "Heat pump",
  "Combined primary outside risk unit & inside auxiliary", "Wood burning kitchen stove",
  "Woodstove not airtight", "Slow wood burning/air tight stove",
  "Pellet stove ACORN stove Franklin or Potbelly Stove (loose fitting or no doors)",
  "Furnace (central) with add-on wood burning unit", "Wood furnace", "Wood furnace add on",
  "Fireplace insert", "Masonry fireplace", "Furnace (central)", "Bi-energy/combination",
  "Wood/oil combination", "Stove", "Cookstove", "Solid fuel heating unit-indoor",
  "Solid fuel heating unit-outdoor", "220 Watt electric furnace (ie: Kalor)", "Floor furnace",
  "Wood burning unit-indoor", "Wall furnace", "Space heater", "Magazine type coal burning stove",
  "Recessed heater", "Water heaters", "Pipeless warm air furnace", "Suspended heaters",
  "Roof mounted HVAC", "Geothermal",
];
const HEATING_FUEL = [
  "Butane", "Coal", "Electric", "Electric/Oil", "Electric/Wood", "Kerosene",
  "Liquefied Petroleum Gas", "Naptha Gas", "Natural Gas", "Oil", "Oil/Wood", "Other Solid Fuel",
  "Pellet", "Propane", "Solar", "Steam", "Wood", "Combination",
];
</script>
