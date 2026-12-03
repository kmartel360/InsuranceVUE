<script setup lang="ts">
import type {
  RewriteCommercialLocation,
  RewriteCommercialLocationInformation,
} from "@/services/policyRewriteApi";
import RewriteCommercialCoverageGroup from "./RewriteCommercialCoverageGroup.vue";
import RewriteCommercialAddressFields from "./RewriteCommercialAddressFields.vue";
import RewriteCommercialLocationField, {
  type CommercialLocationFieldKind,
} from "./RewriteCommercialLocationField.vue";

const props = defineProps<{ modelValue: RewriteCommercialLocation; readonly?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: RewriteCommercialLocation] }>();
type Field = {
  key?: keyof RewriteCommercialLocationInformation;
  label: string;
  inputLabel?: string;
  kind?: CommercialLocationFieldKind;
  full?: boolean;
  options?: ReadonlyArray<{ label: string; value: string }>;
  when?: { key: keyof RewriteCommercialLocationInformation; value: boolean | string };
};

const toOptions = (values: readonly string[]) =>
  values.map((value) => ({ label: value, value }));

const updateOptions = [
  { label: "Complete", value: "complete" },
  { label: "Partial", value: "partial" },
];

const exteriorWallOptions = toOptions([
  "Poured Concrete",
  "HCB – Hollow Concrete Block",
  "Frame and all other",
  "Frame w/ brick veneer",
  "Frame metal clad",
  "Solid Brick",
  "Concrete panels on steel structure",
  "Steel on steel",
  "Metallic panels on steel structure",
  "Wood",
  "Fire resistive",
  "Non-combustible with masonry walls",
  "Non-combustible with non-masonry walls",
  "Masonry",
  "Masonry veneer",
]);

const floorOptions = toOptions([
  "Poured concrete or fire resistive material",
  "Frame and all other",
  "Masonry",
  "Concrete panels on steel structure",
  "Masonry on wood structure or other combustible material",
  'Heavy Beam or "Mill"',
  "Non-combustible with masonry",
  "Non-combustible without masonry",
  "Wood",
  "Steel",
  "Brick or stone",
]);

const basementOptions = toOptions([
  "Poured concrete",
  "HCB – Hollow concrete block",
  "No basement",
  "Fire resistive",
  "Non-combustible with masonry",
  "Non-combustible without masonry",
  "Masonry with combustible ceiling",
  "Masonry veneer",
  "Frame and all other",
  "Unfinished (crawl space)",
]);

const roofConstructionOptions = toOptions([
  "Frame on steel joists",
  "Frame on wood joists",
  'Heavy beam or "mill"',
  "Poured Concrete",
  "Steel Beam",
  "Steel Deck",
]);

const roofCoveringOptions = toOptions([
  "Asphalt shingles",
  "Steel Deck",
  "Tar and gravel",
  "Concrete on steel structure",
  "Concrete Tiles",
  "Metal",
  "Wood shakes",
  "Tile",
  "Slate",
  "Rubber/Polymer",
  "Tar Paper",
  "Plastic",
  "Glass dome/skylight",
  "Wood Shingles",
  "Glass/poly on metal",
]);

const electricalSystemOptions = toOptions(["Breakers", "Fuses", "Breakers & Fuses"]);

const plumbingOptions = toOptions([
  "Copper",
  "Lead",
  "Plastic (PVC or CPVC)",
  "Galvanized",
  "Stainless Steel",
  "Steel",
  "Copper/plastic PVC mix",
]);

const primaryHeatingOptions = toOptions([
  "None",
  "Boiler",
  "Radiant",
  "Electric",
  "Heat pump",
  "Combined primary outside risk unit & inside auxiliary",
  "Wood burning kitchen stove",
  "Woodstove, not airtight",
  "Slow wood burning/air tight stove",
  "Pellet stove",
  "ACORN stove, Franklin or Potbelly Stove (loose fitting or no doors)",
  "Furnace (central) with add-on wood burning unit",
  "Wood furnace",
  "Wood furnace add on",
  "Fireplace insert",
  "Masonry fireplace",
  "Furnace (central)",
  "Bi-energy/combination",
  "Wood/oil combination",
  "Stove",
  "Cookstove",
  "Solid fuel heating unit-indoor",
  "Solid fuel heating unit-outdoor",
  "220 Watt electric furnace (ie: Kalor)",
  "Floor furnace",
  "Wood burning unit-indoor",
  "Wall furnace",
  "Space heater",
  "Magazine type coal burning stove",
  "Recessed heater",
  "Water heaters",
  "Pipeless warm air furnace",
  "Suspended heaters",
  "Roof mounted HVAC",
  "Geothermal",
]);

const heatingFuelOptions = toOptions([
  "Butane",
  "Coal",
  "Electric",
  "Electric/Oil",
  "Electric/Wood",
  "Kerosene",
  "Liquefied Petroleum Gas",
  "Naphtha Gas",
  "Natural Gas",
  "Oil",
  "Oil/Wood",
  "Other Solid Fuel",
  "Pellet",
  "Propane",
  "Solar",
  "Steam",
  "Wood",
  "Combination",
]);

const hydrantDistanceOptions = toOptions([
  "Unprotected",
  "Within 150m",
  "Within 300m",
  "Over 300m",
]);

const fireHallDistanceOptions = toOptions([
  "Within 5k",
  "Within 8k",
  "Within 13k",
  "Over 13k",
]);

const extinguishingAgentOptions = toOptions([
  "Wet Chemical",
  "Carbon Dioxide",
  "Foam",
  "Halon",
  "Dry Chemical",
]);

const fireAlarmOptions = toOptions(["None", "Local", "Central Station"]);

const burglarAlarmOptions = toOptions(["None", "Local", "Central Station", "Other (Describe)"]);

const safeTypeOptions = toOptions(["Fire", "Burglary", "Vault", "None"]);

const safeClassOptions = [
  { label: "Class 1 — Fire-resistive safe / steel container with combination lock", value: "Class 1" },
  {
    label: 'Class 2 — Min 1" steel body, 1.5" steel door (ULC TL-15 / ATM)',
    value: "Class 2",
  },
  {
    label: "Class 3 — Burglar-resistant safe (ULC TL-30 / TRTL-15)",
    value: "Class 3",
  },
];

const otherProtectionOptions = toOptions([
  "Doors – deadbolt",
  "Breakage resistant glass",
  "Windows – barred",
  "Windows – wire mesh",
  "Steel bars on openings",
  "Surveillance cameras",
  "Watchmen/security guards",
  "Fence",
  "Guard Dog",
  "Windows – ULC security film",
  "Additional combination lock",
  "Additional key",
  "Alarm 'fine wire' protecting openings",
  "Camera with concealed VCR recording on film",
  "Common tenant walls reinforced with steel mesh",
  "Electronic lock",
  "Entrance visible from street",
  "Exterior doors of sturdy construction, inside hinges",
  "Exterior lighting",
  "Hold-up buttons",
  "Metal loading doors, secured internally",
  "Motion sensitive lighting",
  "Multiple lock styles",
  "Perimeter fence and lockable gate",
  "Property/lot illuminated at night",
  "Skylight/Roof AC openings blocked off",
  "Steel post (front & rear) to prevent vehicle entry",
  "Stock secured – separate enclosure",
  "Stockroom ceiling entirely covered by motion sensor",
  "Warehouse area alarmed separately from office",
  "Warning signs",
  "Windows – Glass breakage detectors",
  "Exterior Openings/Doors – Deadbolt",
]);

const visitFields: Field[] = [
  { key: "broker_visited", label: "Has Broker Visited", kind: "yes-no" },
  {
    key: "visit_areas",
    label: "If yes, specify",
    kind: "areas",
    when: { key: "broker_visited", value: true },
  },
  { key: "visit_date", label: "Date of Visit", kind: "date" },
  {
    key: "broker_assessment",
    label: "Broker Assessment",
    kind: "select",
    options: [
      { label: "Excellent", value: "excellent" },
      { label: "Very Good", value: "very_good" },
      { label: "Good", value: "good" },
      { label: "Average", value: "average" },
      { label: "Fair", value: "fair" },
      { label: "Poor", value: "poor" },
    ],
  },
  {
    key: "operational_on_effective_date",
    label: "Will the insured be operational in this building on effective date?",
    kind: "yes-no",
  },
  {
    key: "not_operational_explanation",
    label: "If no, please explain",
    when: { key: "operational_on_effective_date", value: false },
  },
];
const constructionFields: Field[] = [
  { key: "stories", label: "Stories" },
  { key: "year_built", label: "Year Built" },
  {
    key: "total_building_square_feet",
    label: "Sq Ft of Entire Bldg (not just Insured's portion)",
  },
  { key: "exterior_walls", label: "Exterior Walls", kind: "select", options: exteriorWallOptions },
  { key: "floors", label: "Floors", kind: "select", options: floorOptions },
  { key: "basement", label: "Basement", kind: "select", options: basementOptions },
  {
    key: "roof_construction",
    label: "Roof Construction",
    kind: "select",
    options: roofConstructionOptions,
  },
  { key: "roof_covering", label: "Roof Covering", kind: "select", options: roofCoveringOptions },
  {
    key: "electrical_system",
    label: "Electrical System",
    kind: "select",
    options: electricalSystemOptions,
  },
  { key: "plumbing", label: "Plumbing", kind: "select", options: plumbingOptions },
  {
    key: "primary_heating",
    label: "Primary Heating",
    kind: "select",
    options: primaryHeatingOptions,
  },
  { key: "heating_fuel", label: "Heating Fuel", kind: "select", options: heatingFuelOptions },
  { key: "updates_none_known", label: "Updates — None Known", kind: "checkbox" },
  { key: "roof_update_year", label: "Roof Year Update" },
  {
    key: "roof_update_details",
    label: "Roofing Update Details",
    kind: "select",
    options: updateOptions,
  },
  { key: "electrical_update_year", label: "Electrical Year Update" },
  {
    key: "electrical_update_details",
    label: "Electrical Update Details",
    kind: "select",
    options: updateOptions,
  },
  { key: "plumbing_update_year", label: "Plumbing Year Update" },
  {
    key: "plumbing_update_details",
    label: "Plumbing Update Details",
    kind: "select",
    options: updateOptions,
  },
  { key: "heating_update_year", label: "Heating Year Update" },
  {
    key: "heating_update_details",
    label: "Heating Update Details",
    kind: "select",
    options: updateOptions,
  },
];
const protectionFields: Field[] = [
  {
    key: "hydrant_distance",
    label: "Distance to Fire Hydrant",
    kind: "select",
    options: hydrantDistanceOptions,
  },
  {
    key: "fire_hall_distance",
    label: "Distance to Fire Hall",
    kind: "select",
    options: fireHallDistanceOptions,
  },
  { key: "portable_extinguishers", label: "Portable Extinguishers?", kind: "yes-no" },
  {
    key: "extinguishing_agent",
    label: "Extinguishing Agent",
    kind: "select",
    options: extinguishingAgentOptions,
  },
  { key: "sprinkler_system", label: "Sprinkler System?", kind: "yes-no" },
  { key: "sprinkler_coverage_percent", label: "Sprinkler Coverage %" },
  {
    key: "sprinkler_design",
    label:
      "If sprinklered, was the sprinkler system designed for this current occupancy, or was it designed for a previous occupancy?",
    kind: "textarea",
  },
  {
    key: "fire_alarm_type",
    label: "Fire Alarm Type",
    kind: "select",
    options: fireAlarmOptions,
  },
  { key: "standpipe_hose", label: "Standpipe & Hose", kind: "yes-no" },
  {
    key: "burglar_alarm_type",
    label: "Burglar Alarm Type",
    kind: "select",
    options: burglarAlarmOptions,
  },
  {
    key: "burglar_alarm_other",
    label: "Burglar Alarm — Other (Describe)",
    when: { key: "burglar_alarm_type", value: "Other (Describe)" },
  },
  { key: "safe_type", label: "Safe Type", kind: "select", options: safeTypeOptions },
  {
    key: "safe_class_rating",
    label: "Safe Class/Rating",
    kind: "select",
    options: safeClassOptions,
  },
  {
    key: "other_protection",
    label: "Other Protection",
    kind: "multi-select-text",
    options: otherProtectionOptions,
    full: true,
  },
];
const occupancyFields: Field[] = [
  { key: "insured_square_feet", label: "Sq. Ft. Occupied by Insured", full: true },
  { key: "occupied_as", label: "Occupied As", full: true },
  { key: "annual_revenue", label: "Annual Revenue (Location)", full: true },
  { key: "others_square_feet", label: "Sq. Ft. Occupied by Others", full: true },
  {
    key: "other_occupants",
    label: "List all other occupants in the building",
    kind: "textarea",
    full: true,
  },
  {
    label: "IF THE INSURED OWNS THIS BUILDING, ANSWER THE QUESTIONS BELOW",
    kind: "label",
    full: true,
  },
  {
    key: "building_vacant",
    label: "Is any portion of this building currently vacant/unoccupied?",
    kind: "yes-no",
    full: true,
  },
  {
    key: "vacant_square_feet",
    label: "If yes, what square footage is vacant/unoccupied?",
    full: true,
  },
  {
    key: "vacancy_reason",
    label: "If yes, what is the reason for the vacancy/unoccupancy?",
    full: true,
  },
  {
    key: "vacancy_duration",
    label: "If yes, what is the expected duration of the vacancy/unoccupancy?",
    full: true,
  },
  { label: "", kind: "spacer", full: true },
  {
    label: "EXPOSURES (NOT IN SAME BUILDING, BUT RATHER IN SURROUNDING BUILDINGS)",
    kind: "label",
    full: true,
  },
  { label: "Left of Insured:", kind: "label" },
  {
    key: "left_distance",
    label: "Distance in Meters",
    inputLabel: "Left of insured distance in meters",
  },
  { key: "left_occupancy", label: "Occupancy", inputLabel: "Left of insured occupancy" },
  { label: "Right of Insured:", kind: "label" },
  {
    key: "right_distance",
    label: "Distance in Meters",
    inputLabel: "Right of insured distance in meters",
  },
  { key: "right_occupancy", label: "Occupancy", inputLabel: "Right of insured occupancy" },
  { label: "Behind Insured:", kind: "label" },
  {
    key: "behind_distance",
    label: "Distance in Meters",
    inputLabel: "Behind insured distance in meters",
  },
  { key: "behind_occupancy", label: "Occupancy", inputLabel: "Behind insured occupancy" },
  { key: "front_description", label: "Front of Insured" },
  {
    key: "front_distance",
    label: "Distance in Meters",
    inputLabel: "In front of insured distance in meters",
  },
  { key: "front_occupancy", label: "Occupancy", inputLabel: "In front of insured occupancy" },
  {
    key: "exposures_clear_all_directions",
    label: "Clear all directions",
    kind: "checkbox",
  },
  {
    key: "exposures_unknown",
    label: "Exposures unknown",
    kind: "checkbox",
  },
];
const renovationFields: Field[] = [
  {
    key: "renovations_planned",
    label: "Will any renovations be undertaken?",
    kind: "yes-no",
    full: true,
  },
  { key: "renovation_start_date", label: "Start Date", kind: "date" },
  { key: "renovation_completion_date", label: "Completion Date", kind: "date" },
  {
    key: "renovation_description",
    label: "What specific renovations will be undertaken?",
    full: true,
  },
  { key: "structural_work", label: "Will there be any structural work?", kind: "yes-no" },
  { key: "structural_work_details", label: "If yes, details" },
  { key: "renovation_value", label: "Value of Renovation", full: true },
  {
    key: "occupied_during_renovations",
    label: "Will the premises be occupied during the renovation period?",
    kind: "yes-no",
    full: true,
  },
  { key: "renovation_occupancy_explanation", label: "If yes, explain", full: true },
  {
    key: "renovation_performer",
    label: "Who is performing the renovations?",
    kind: "performer",
    full: true,
  },
  {
    key: "insured_renovation_experience",
    label: "If insured is performing the renovations, advise experience",
    full: true,
  },
  {
    key: "contractor_cgl",
    label: "If contractors are performing the renovations, do the contractors have CGL in force?",
    kind: "yes-no",
    full: true,
  },
];
const lowerGroups = [
  { title: "Protection and Occupancy", fields: protectionFields, layout: "protection" },
  { title: "Occupancy & Exposures", fields: occupancyFields, layout: "exposures" },
  { title: "Will Any Renovations Be Undertaken?", fields: renovationFields, layout: "renovations" },
];

function updateInformation<K extends keyof RewriteCommercialLocationInformation>(
  key: K,
  value: RewriteCommercialLocationInformation[K],
) {
  update({ information: { ...props.modelValue.information, [key]: value } });
}
function update(changes: Partial<RewriteCommercialLocation>) {
  if (!props.readonly) emit("update:modelValue", { ...props.modelValue, ...changes });
}
function visible(field: Field) {
  return !field.when || props.modelValue.information[field.when.key] === field.when.value;
}
function updateField(
  field: Field,
  value: RewriteCommercialLocationInformation[keyof RewriteCommercialLocationInformation],
) {
  if (field.key) updateInformation(field.key, value);
}
</script>

<template>
  <div class="commercial-location-information">
    <div class="location-top">
      <div class="location-left">
        <RewriteCommercialCoverageGroup title="Location">
          <div class="location-address">
            <RewriteCommercialAddressFields
              :model-value="modelValue.address"
              :readonly="readonly"
              @update:model-value="update({ address: $event })"
            />
          </div>
        </RewriteCommercialCoverageGroup>
        <RewriteCommercialCoverageGroup aria-label="Broker visit and effective-date occupancy">
          <template v-for="field in visitFields" :key="field.key">
            <div v-if="field.key && visible(field)" class="location-cell">
              <RewriteCommercialLocationField
                :label="field.label"
                :input-label="field.inputLabel ?? field.label"
                :kind="field.kind ?? 'text'"
                :model-value="modelValue.information[field.key]"
                :options="field.options ?? []"
                :readonly="readonly"
                @update:model-value="updateField(field, $event)"
              />
            </div>
          </template>
        </RewriteCommercialCoverageGroup>
      </div>
      <RewriteCommercialCoverageGroup title="Construction Details">
        <div v-for="field in constructionFields" :key="field.key" class="location-cell">
          <RewriteCommercialLocationField
            v-if="field.key"
            :label="field.label"
            :input-label="field.inputLabel ?? field.label"
            :kind="field.kind ?? 'text'"
            :model-value="modelValue.information[field.key]"
            :options="field.options ?? []"
            :readonly="readonly"
            @update:model-value="updateField(field, $event)"
          />
        </div>
      </RewriteCommercialCoverageGroup>
    </div>
    <RewriteCommercialCoverageGroup
      v-for="group in lowerGroups"
      :key="group.title"
      :title="group.title"
    >
      <div class="location-fields" :class="`layout-${group.layout}`">
        <template v-for="(field, index) in group.fields" :key="index">
          <div v-if="visible(field)" class="location-cell" :class="{ 'cell-full': field.full }">
            <RewriteCommercialLocationField
              :label="field.label"
              :input-label="field.inputLabel ?? field.label"
              :kind="field.kind ?? 'text'"
              :model-value="field.key ? modelValue.information[field.key] : null"
              :options="field.options ?? []"
              :readonly="readonly"
              @update:model-value="updateField(field, $event)"
            />
          </div>
        </template>
      </div>
    </RewriteCommercialCoverageGroup>
  </div>
</template>

<style scoped>
.commercial-location-information {
  --commercial-muted: color-mix(in srgb, var(--p-text-muted-color) 80%, var(--p-text-color));
  display: grid;
  gap: 1rem;
  min-width: 0;
  container: commercial-location-information / inline-size;
}
.location-top {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  align-items: start;
  gap: 1rem;
}
.location-left {
  display: grid;
  gap: 1rem;
  min-width: 0;
}
.location-address {
  padding: var(--row-pad-y) var(--row-pad-x);
}
.location-cell + .location-cell {
  border-top: 1px solid var(--group-line);
}
.location-fields {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
}
.cell-full {
  grid-column: 1 / -1;
}
@container commercial-location-information (min-width: 40rem) {
  .layout-protection {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .layout-protection .location-cell:not(.cell-full) {
    grid-column: 1;
  }
  .layout-renovations {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .layout-exposures {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
@container commercial-location-information (max-width: 58rem) {
  .location-top {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
