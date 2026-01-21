<template>
  <v-form ref="form">
    <v-row>
      <v-col cols="12">
        <h3 class="text-h5 mb-4">Location & Premises Information</h3>
      </v-col>

      <!-- PHYSICAL ADDRESS -->
      <v-col cols="12">
        <h4 class="text-h6 mb-3">Physical Address of Insured Location</h4>
      </v-col>

      <v-col cols="12">
        <v-checkbox
          v-model="sameAsBusinessAddress"
          label="Same as business address"
          density="compact"
          @update:modelValue="prefillBusinessAddress"
        />
      </v-col>

      <v-col cols="12">
        <v-text-field
          v-model="localFormData.location.physical_address"
          label="Street Address *"
          variant="outlined"
          :rules="[rules.required]"
        />
      </v-col>

      <v-col cols="12" md="4">
        <v-text-field
          v-model="localFormData.location.city"
          label="City *"
          variant="outlined"
          :rules="[rules.required]"
        />
      </v-col>

      <v-col cols="12" md="4">
        <v-select
          v-model="localFormData.location.province"
          label="Province *"
          variant="outlined"
          :items="provinces"
          :rules="[rules.required]"
        />
      </v-col>

      <v-col cols="12" md="4">
        <v-text-field
          v-model="localFormData.location.postal_code"
          label="Postal Code *"
          variant="outlined"
          :rules="[rules.required]"
        />
      </v-col>

      <!-- HAS BROKER VISITED -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Broker Site Visit</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12">
                <v-radio-group
                  v-model="localFormData.location.broker_visited"
                  inline
                >
                  <template #label>
                    <span class="text-body-2 font-weight-medium">Has the broker visited this building?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>

              <template v-if="localFormData.location.broker_visited === 'Yes'">
                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.location.broker_inside"
                    label="Inside"
                    density="compact"
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-checkbox
                    v-model="localFormData.location.broker_outside"
                    label="Outside"
                    density="compact"
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-text-field
                    v-model="localFormData.location.broker_visit_date"
                    label="Date of Visit"
                    type="date"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>

                <v-col cols="12">
                  <v-select
                    v-model="localFormData.location.broker_assessment"
                    label="Broker's Assessment of Risk"
                    variant="outlined"
                    density="compact"
                    :items="['Excellent', 'Very Good', 'Good', 'Average', 'Fair', 'Poor']"
                  />
                </v-col>
              </template>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- OPERATIONAL STATUS -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Operational Status</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12">
                <v-radio-group
                  v-model="localFormData.location.is_operational"
                  inline
                >
                  <template #label>
                    <span class="text-body-2 font-weight-medium">Will the insured be operational in this building on the effective date?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>

              <v-col cols="12" v-if="localFormData.location.is_operational === 'No'">
                <v-textarea
                  v-model="localFormData.location.not_operational_reason"
                  label="If no, explain *"
                  variant="outlined"
                  rows="3"
                  :rules="[rules.required]"
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- RENOVATIONS -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Renovations</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12">
                <v-radio-group
                  v-model="localFormData.location.renovations.will_renovate"
                  inline
                >
                  <template #label>
                    <span class="text-body-2 font-weight-medium">Will any renovations be undertaken?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>

              <template v-if="localFormData.location.renovations.will_renovate === 'Yes'">
                <v-col cols="12" md="6">
                  <v-text-field
                    v-model="localFormData.location.renovations.start_date"
                    label="Start Date"
                    type="date"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model="localFormData.location.renovations.completion_date"
                    label="Completion Date"
                    type="date"
                    variant="outlined"
                    density="compact"
                  />
                </v-col>

                <v-col cols="12">
                  <v-textarea
                    v-model="localFormData.location.renovations.description"
                    label="What specific renovations will be undertaken? *"
                    variant="outlined"
                    rows="3"
                    density="compact"
                    :rules="[rules.required]"
                  />
                </v-col>

                <v-col cols="12">
                  <v-radio-group
                    v-model="localFormData.location.renovations.structural_work"
                    inline
                  >
                    <template #label>
                      <span class="text-body-2 font-weight-medium">Will there be any structural work?</span>
                    </template>
                    <v-radio label="Yes" value="Yes" />
                    <v-radio label="No" value="No" />
                  </v-radio-group>
                </v-col>

                <v-col cols="12" v-if="localFormData.location.renovations.structural_work === 'Yes'">
                  <v-textarea
                    v-model="localFormData.location.renovations.structural_details"
                    label="If yes, details *"
                    variant="outlined"
                    rows="2"
                    density="compact"
                    :rules="[rules.required]"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-text-field
                    v-model="localFormData.location.renovations.renovation_value"
                    label="Value of the renovation"
                    variant="outlined"
                    density="compact"
                    prefix="$"
                    type="number"
                    min="0"
                  />
                </v-col>

                <v-col cols="12" md="6">
                  <v-radio-group
                    v-model="localFormData.location.renovations.occupied_during"
                    inline
                  >
                    <template #label>
                      <span class="text-body-2 font-weight-medium">Premises occupied during renovation?</span>
                    </template>
                    <v-radio label="Yes" value="Yes" />
                    <v-radio label="No" value="No" />
                  </v-radio-group>
                </v-col>

                <v-col cols="12" v-if="localFormData.location.renovations.occupied_during === 'Yes'">
                  <v-textarea
                    v-model="localFormData.location.renovations.occupied_explain"
                    label="If yes, explain *"
                    variant="outlined"
                    rows="2"
                    density="compact"
                    :rules="[rules.required]"
                  />
                </v-col>

                <v-col cols="12">
                  <v-radio-group
                    v-model="localFormData.location.renovations.performed_by"
                    inline
                  >
                    <template #label>
                      <span class="text-body-2 font-weight-medium">Who is performing the renovations?</span>
                    </template>
                    <v-radio label="Insured" value="Insured" />
                    <v-radio label="Contractors" value="Contractors" />
                  </v-radio-group>
                </v-col>

                <v-col cols="12" v-if="localFormData.location.renovations.performed_by === 'Insured'">
                  <v-textarea
                    v-model="localFormData.location.renovations.insured_experience"
                    label="Advise insured's experience performing renovations"
                    variant="outlined"
                    rows="2"
                    density="compact"
                  />
                </v-col>

                <v-col cols="12" v-if="localFormData.location.renovations.performed_by === 'Contractors'">
                  <v-radio-group
                    v-model="localFormData.location.renovations.contractors_have_cgl"
                    inline
                  >
                    <template #label>
                      <span class="text-body-2 font-weight-medium">Do contractors have CGL in force?</span>
                    </template>
                    <v-radio label="Yes" value="Yes" />
                    <v-radio label="No" value="No" />
                  </v-radio-group>
                </v-col>
              </template>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- CONSTRUCTION -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Construction Details</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.location.construction.stories"
                  label="Number of Stories *"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="1"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.location.construction.year_built"
                  label="Year Built *"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="1800"
                  :max="currentYear"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.location.construction.total_sq_ft"
                  label="Total Square Feet *"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="0"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-select
                  v-model="localFormData.location.construction.exterior_walls"
                  label="Exterior Walls *"
                  variant="outlined"
                  density="compact"
                  :items="[
                    'Poured Concrete',
                    'HCB Hollow Concrete Block',
                    'Frame and all other',
                    'Frame w/ brick veneer',
                    'Frame metal clad',
                    'Solid Brick',
                    'Concrete panels on steel structure',
                    'Steel on steel',
                    'Metallic panels on steel structure',
                    'Wood',
                    'Fire resistive',
                    'Non-combustible with masonry walls',
                    'Non-combustible with non-masonry walls',
                    'Masonry Masonry veneer',
                    'Masonry'
                  ]"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.construction.floors"
                  label="Floors *"
                  variant="outlined"
                  density="compact"
                  :items="[
                    'Poured concrete or fire resistive material',
                    'Frame and all other',
                    'Masonry',
                    'Concrete panels on steel structure',
                    'Masonry on wood structure or other combustible material',
                    'Heavy Beam or Mill',
                    'Non-combustible with masonry',
                    'Non-combustible without masonry',
                    'Wood',
                    'Steel',
                    'Brick or stone'
                  ]"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.construction.basement"
                  label="Basement *"
                  variant="outlined"
                  density="compact"
                  :items="[
                    'Poured concrete',
                    'HCB Hollow concrete block',
                    'No basement',
                    'Fire resistive',
                    'Non-combustible with masonry',
                    'Non-combustible without masonry',
                    'Masonry with combustible ceiling',
                    'Masonry veneer',
                    'Frame and all other',
                    'Unfinished crawl space'
                  ]"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.construction.roof_construction"
                  label="Roof Construction *"
                  variant="outlined"
                  density="compact"
                  :items="[
                    'Frame on steel joists',
                    'Frame on wood joists',
                    'Heavy beam or mill',
                    'Poured Concrete',
                    'Steel Beam',
                    'Steel Deck'
                  ]"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.construction.roof_covering"
                  label="Roof Covering *"
                  variant="outlined"
                  density="compact"
                  :items="[
                    'Asphalt shingles',
                    'Steel Deck',
                    'Tar and gravel',
                    'Concrete on steel structure',
                    'Concrete Tiles',
                    'Metal',
                    'Wood shakes',
                    'Tile',
                    'Slate',
                    'Rubber/Polymer',
                    'Tar Paper',
                    'Plastic',
                    'Glass dome/skylight',
                    'Wood Shingles',
                    'Glass/poly on metal'
                  ]"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.construction.plumbing_type"
                  label="Plumbing Type *"
                  variant="outlined"
                  density="compact"
                  :items="['Copper', 'Lead', 'Plastic (PVS or CVS)', 'Galvanized', 'Stainless Steel', 'Steel', 'Copper/plastic PVC mix']"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.construction.heating_type"
                  label="Heating Type *"
                  variant="outlined"
                  density="compact"
                  :items="[
                    'None',
                    'Boiler',
                    'Radiant',
                    'Electric',
                    'Heat pump',
                    'Combined primary outside risk unit & inside auxiliary',
                    'Wood burning kitchen stove',
                    'Woodstove, not airtight',
                    'Slow wood burning/air tight stove',
                    'Pellet stove ACORN stove, Franklin or Potbelly Stove (loose fitting or no doors)',
                    'Furnace (central) with add-on wood burning unit',
                    'Wood furnace',
                    'Wood furnace add on',
                    'Fireplace insert',
                    'Masonry fireplace',
                    'Furnace (central)',
                    'Bi-energy/combination',
                    'Wood/oil combination',
                    'Stove',
                    'Cookstove',
                    'Solid fuel heating unit-indoor',
                    'Solid fuel heating unit-outdoor',
                    '220 Watt electric furnace (ie: Kalor)',
                    'Floor furnace',
                    'Wood burning unit-indoor',
                    'Wall furnace',
                    'Space heater',
                    'Magazine type coal burning stove',
                    'Recessed heater',
                    'Water heaters',
                    'Pipeless warm air furnace',
                    'Suspended heaters',
                    'Roof mounted HVAC',
                    'Geothermal'
                  ]"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-select
                  v-model="localFormData.location.construction.fuel"
                  label="Fuel *"
                  variant="outlined"
                  density="compact"
                  :items="[
                    'Butane',
                    'Coal',
                    'Electric',
                    'Electric/Oil',
                    'Electric/Wood',
                    'Kerosene',
                    'Liquefied Petroleum Gas',
                    'Naptha Gas',
                    'Natural Gas',
                    'Oil',
                    'Oil/Wood',
                    'Other Solid Fuel',
                    'Pellet',
                    'Propane',
                    'Solar',
                    'Steam',
                    'Wood',
                    'Combination'
                  ]"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-select
                  v-model="localFormData.location.construction.electrical"
                  label="Electrical *"
                  variant="outlined"
                  density="compact"
                  :items="['100 Amp', '200 Amp', '400 Amp', 'Other']"
                  :rules="[rules.required]"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-select
                  v-model="localFormData.location.construction.breakers_or_fuses"
                  label="Breakers or Fuses *"
                  variant="outlined"
                  density="compact"
                  :items="['Breakers', 'Fuses']"
                  :rules="[rules.required]"
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- UPDATES -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Building Updates</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.location.updates.electrical_year"
                  label="Electrical Updated (Year)"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="1900"
                  :max="currentYear"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-select
                  v-model="localFormData.location.updates.electrical_extent"
                  label="Extent"
                  variant="outlined"
                  density="compact"
                  :items="['Complete', 'Partial', 'N/A']"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.location.updates.plumbing_year"
                  label="Plumbing Updated (Year)"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="1900"
                  :max="currentYear"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-select
                  v-model="localFormData.location.updates.plumbing_extent"
                  label="Extent"
                  variant="outlined"
                  density="compact"
                  :items="['Complete', 'Partial', 'N/A']"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.location.updates.heating_year"
                  label="Heating Updated (Year)"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="1900"
                  :max="currentYear"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-select
                  v-model="localFormData.location.updates.heating_extent"
                  label="Extent"
                  variant="outlined"
                  density="compact"
                  :items="['Complete', 'Partial', 'N/A']"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-text-field
                  v-model.number="localFormData.location.updates.roof_year"
                  label="Roof Updated (Year)"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="1900"
                  :max="currentYear"
                />
              </v-col>

              <v-col cols="12" md="3">
                <v-select
                  v-model="localFormData.location.updates.roof_extent"
                  label="Extent"
                  variant="outlined"
                  density="compact"
                  :items="['Complete', 'Partial', 'N/A']"
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- FIRE PROTECTION -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Fire Protection</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.fire_protection.hydrants_distance"
                  label="Distance to Hydrants"
                  variant="outlined"
                  density="compact"
                  :items="['Unprotected', 'Within 150m', 'Within 300m', 'Over 300m']"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.fire_protection.fire_dept_distance"
                  label="Distance to Fire Department"
                  variant="outlined"
                  density="compact"
                  :items="['Within 5k', 'Within 8k', 'Within 13k', 'Over 13k']"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-radio-group
                  v-model="localFormData.location.fire_protection.portable_extinguishers"
                  inline
                  density="compact"
                >
                  <template #label>
                    <span class="text-body-2">Portable Fire Extinguishers?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>

              <v-col cols="12" md="4" v-if="localFormData.location.fire_protection.portable_extinguishers === 'Yes'">
                <v-select
                  v-model="localFormData.location.fire_protection.extinguishing_agent"
                  label="Extinguishing Agent Type"
                  variant="outlined"
                  density="compact"
                  :items="['Wet Chemical', 'Carbon Dioxide', 'Foam', 'Halon', 'Dry Chemical']"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-radio-group
                  v-model="localFormData.location.fire_protection.has_sprinkler"
                  inline
                  density="compact"
                >
                  <template #label>
                    <span class="text-body-2">Sprinkler System?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>

              <v-col cols="12" md="4" v-if="localFormData.location.fire_protection.has_sprinkler === 'Yes'">
                <v-text-field
                  v-model.number="localFormData.location.fire_protection.sprinkler_percentage"
                  label="% Sprinklered"
                  type="number"
                  variant="outlined"
                  density="compact"
                  suffix="%"
                  min="0"
                  max="100"
                />
              </v-col>

              <v-col cols="12" v-if="localFormData.location.fire_protection.has_sprinkler === 'Yes'">
                <v-textarea
                  v-model="localFormData.location.fire_protection.sprinkler_design_occupancy"
                  label="Was the sprinkler system designed for this current occupancy, or was it designed for a previous occupancy?"
                  variant="outlined"
                  rows="2"
                  density="compact"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-radio-group
                  v-model="localFormData.location.fire_protection.standpipe_and_hose"
                  inline
                  density="compact"
                >
                  <template #label>
                    <span class="text-body-2">Standpipe & Hose?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>

              <v-col cols="12" md="6">
                <v-select
                  v-model="localFormData.location.fire_protection.fire_alarm_type"
                  label="Fire Alarm Type"
                  variant="outlined"
                  density="compact"
                  :items="['Local', 'Central Station', 'Direct to Fire Dept', 'None']"
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- CRIME PROTECTION -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Crime Protection</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12" md="4">
                <v-select
                  v-model="localFormData.location.crime_protection.burglar_alarm_type"
                  label="Burglar Alarm Type"
                  variant="outlined"
                  density="compact"
                  :items="['Local', 'Central Station', 'Direct to Police', 'None']"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-text-field
                  v-model="localFormData.location.crime_protection.safe_type"
                  label="Safe Type"
                  variant="outlined"
                  density="compact"
                  placeholder="e.g., TL-15, TL-30"
                />
              </v-col>

              <v-col cols="12" md="4">
                <v-text-field
                  v-model="localFormData.location.crime_protection.safe_class"
                  label="Safe Class"
                  variant="outlined"
                  density="compact"
                />
              </v-col>

              <v-col cols="12">
                <v-textarea
                  v-model="localFormData.location.crime_protection.other_protection"
                  label="Other Crime Protection Measures"
                  variant="outlined"
                  rows="2"
                  density="compact"
                  placeholder="Cameras, security guards, etc."
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- OCCUPANCY -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Occupancy</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model.number="localFormData.location.occupancy.sq_ft_by_insured"
                  label="Square Footage Occupied by the Insured"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="0"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-select
                  v-model="localFormData.location.occupancy.occupied_as"
                  label="Occupied by the Insured as"
                  variant="outlined"
                  density="compact"
                  :items="['Owner', 'Tenant']"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model.number="localFormData.location.occupancy.sq_ft_by_others"
                  label="Square Footage Occupied by Other Occupants"
                  type="number"
                  variant="outlined"
                  density="compact"
                  min="0"
                />
              </v-col>

              <!-- Other Occupants Table -->
              <v-col cols="12">
                <v-card variant="outlined">
                  <v-card-title class="bg-grey-lighten-4">
                    List all other occupants in the building
                  </v-card-title>
                  <v-card-text>
                    <v-data-table
                      :headers="occupantHeaders"
                      :items="localFormData.location.occupancy.other_occupants"
                      class="elevation-0"
                      density="comfortable"
                      hide-default-footer
                    >
                      <template v-slot:item.occupant="{ item }">
                        <v-text-field
                          v-model="item.occupant"
                          variant="plain"
                          density="compact"
                          hide-details
                          placeholder="Business/Tenant Name and Type"
                        />
                      </template>
                    </v-data-table>
                  </v-card-text>
                </v-card>
              </v-col>

              <!-- Building Owner Section -->
              <v-col cols="12" v-if="localFormData.location.occupancy.occupied_as === 'Owner'">
                <v-divider class="my-2" />
                <h5 class="text-subtitle-2 mb-3 font-weight-bold">If the Insured owns this building</h5>
              </v-col>

              <v-col cols="12" v-if="localFormData.location.occupancy.occupied_as === 'Owner'">
                <v-radio-group
                  v-model="localFormData.location.occupancy.portion_vacant"
                  inline
                  density="compact"
                >
                  <template #label>
                    <span class="text-body-2">Is any portion of this building currently vacant/unoccupied?</span>
                  </template>
                  <v-radio label="Yes" value="Yes" />
                  <v-radio label="No" value="No" />
                </v-radio-group>
              </v-col>

              <template v-if="localFormData.location.occupancy.occupied_as === 'Owner' && localFormData.location.occupancy.portion_vacant === 'Yes'">
                <v-col cols="12" md="4">
                  <v-text-field
                    v-model.number="localFormData.location.occupancy.vacant_sq_ft"
                    label="Square footage vacant/unoccupied"
                    type="number"
                    variant="outlined"
                    density="compact"
                    min="0"
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-textarea
                    v-model="localFormData.location.occupancy.vacancy_reason"
                    label="Reason for vacancy/unoccupancy"
                    variant="outlined"
                    rows="2"
                    density="compact"
                  />
                </v-col>

                <v-col cols="12" md="4">
                  <v-textarea
                    v-model="localFormData.location.occupancy.vacancy_duration"
                    label="Expected duration of vacancy/unoccupancy"
                    variant="outlined"
                    rows="2"
                    density="compact"
                  />
                </v-col>
              </template>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>

      <!-- EXPOSURES -->
      <v-col cols="12">
        <v-divider class="my-4" />
        <h4 class="text-h6 mb-3">Exposures (Surrounding Buildings)</h4>
      </v-col>

      <v-col cols="12">
        <v-card variant="outlined">
          <v-card-text>
            <v-row>
              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.exposures.left_distance"
                  label="Left - Distance (feet)"
                  variant="outlined"
                  density="compact"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.exposures.left_occupancy"
                  label="Left - Occupancy"
                  variant="outlined"
                  density="compact"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.exposures.right_distance"
                  label="Right - Distance (feet)"
                  variant="outlined"
                  density="compact"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.exposures.right_occupancy"
                  label="Right - Occupancy"
                  variant="outlined"
                  density="compact"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.exposures.behind_distance"
                  label="Behind - Distance (feet)"
                  variant="outlined"
                  density="compact"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.exposures.behind_occupancy"
                  label="Behind - Occupancy"
                  variant="outlined"
                  density="compact"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.exposures.front_distance"
                  label="Front - Distance (feet)"
                  variant="outlined"
                  density="compact"
                  type="number"
                  min="0"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-text-field
                  v-model="localFormData.location.exposures.front_occupancy"
                  label="Front - Occupancy"
                  variant="outlined"
                  density="compact"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-checkbox
                  v-model="localFormData.location.exposures.clear_all_directions"
                  label="Clear All Directions"
                  density="compact"
                />
              </v-col>

              <v-col cols="12" md="6">
                <v-checkbox
                  v-model="localFormData.location.exposures.exposures_unknown"
                  label="Exposures Unknown"
                  density="compact"
                />
              </v-col>
            </v-row>
          </v-card-text>
        </v-card>
      </v-col>
    </v-row>
  </v-form>
</template>

<script setup>
import { ref, watch, computed } from 'vue'

const props = defineProps({
  modelValue: {
    type: Object,
    required: true
  }
})

const emit = defineEmits(['update:modelValue'])

const form = ref(null)

const occupantHeaders = [
  { title: 'Other Occupant', key: 'occupant', sortable: false }
]

const currentYear = new Date().getFullYear()

const provinces = [
  'AB', 'BC', 'MB', 'NB', 'NL', 'NS', 'NT', 'NU', 'ON', 'PE', 'QC', 'SK', 'YT'
]

const localFormData = ref({
  location: {
    physical_address: '',
    city: '',
    province: '',
    postal_code: '',
    broker_visited: 'No',
    broker_inside: false,
    broker_outside: false,
    broker_visit_date: '',
    broker_assessment: '',
    is_operational: 'Yes',
    not_operational_reason: '',
    renovations: {
      will_renovate: 'No',
      start_date: '',
      completion_date: '',
      description: '',
      structural_work: 'No',
      structural_details: '',
      renovation_value: '',
      occupied_during: 'No',
      occupied_explain: '',
      performed_by: '',
      insured_experience: '',
      contractors_have_cgl: 'No'
    },
    construction: {
      stories: 1,
      year_built: 2000,
      total_sq_ft: 0,
      exterior_walls: '',
      floors: '',
      basement: '',
      roof_construction: '',
      roof_covering: '',
      plumbing_type: '',
      heating_type: '',
      fuel: '',
      electrical: '',
      breakers_or_fuses: ''
    },
    updates: {
      electrical_year: null,
      electrical_extent: 'N/A',
      plumbing_year: null,
      plumbing_extent: 'N/A',
      heating_year: null,
      heating_extent: 'N/A',
      roof_year: null,
      roof_extent: 'N/A'
    },
    fire_protection: {
      hydrants_distance: '',
      fire_dept_distance: '',
      portable_extinguishers: 'No',
      extinguishing_agent: '',
      has_sprinkler: 'No',
      sprinkler_percentage: 0,
      sprinkler_design_occupancy: '',
      standpipe_and_hose: 'No',
      fire_alarm_type: 'None'
    },
    crime_protection: {
      burglar_alarm_type: 'None',
      safe_type: '',
      safe_class: '',
      other_protection: ''
    },
    occupancy: {
      sq_ft_by_insured: 0,
      occupied_as: 'Owner',
      sq_ft_by_others: 0,
      other_occupants: [
        { occupant: '' },
        { occupant: '' },
        { occupant: '' },
        { occupant: '' },
        { occupant: '' }
      ],
      portion_vacant: 'No',
      vacant_sq_ft: 0,
      vacancy_reason: '',
      vacancy_duration: ''
    },
    exposures: {
      left_distance: '',
      left_occupancy: '',
      right_distance: '',
      right_occupancy: '',
      behind_distance: '',
      behind_occupancy: '',
      front_distance: '',
      front_occupancy: '',
      clear_all_directions: false,
      exposures_unknown: false
    }
  }
})

// Initialize from parent
watch(() => props.modelValue, (newVal) => {
  if (newVal?.location) {
    localFormData.value.location = {
      ...localFormData.value.location,
      ...newVal.location,
      renovations: {
        ...localFormData.value.location.renovations,
        ...(newVal.location.renovations || {})
      },
      construction: {
        ...localFormData.value.location.construction,
        ...(newVal.location.construction || {})
      },
      updates: {
        ...localFormData.value.location.updates,
        ...(newVal.location.updates || {})
      },
      fire_protection: {
        ...localFormData.value.location.fire_protection,
        ...(newVal.location.fire_protection || {})
      },
      crime_protection: {
        ...localFormData.value.location.crime_protection,
        ...(newVal.location.crime_protection || {})
      },
      occupancy: {
        ...localFormData.value.location.occupancy,
        ...(newVal.location.occupancy || {}),
        other_occupants: newVal.location.occupancy?.other_occupants || localFormData.value.location.occupancy.other_occupants
      },
      exposures: {
        ...localFormData.value.location.exposures,
        ...(newVal.location.exposures || {})
      }
    }
  }
}, { immediate: true })

// Emit changes to parent
watch(localFormData, (newVal) => {
  emit('update:modelValue', newVal)
}, { deep: true })

const sameAsBusinessAddress = ref(false)

const prefillBusinessAddress = (checked) => {
  if (checked && props.modelValue.insured_info) {
    localFormData.value.location.physical_address = props.modelValue.insured_info.mailing_address || ''
    localFormData.value.location.city = props.modelValue.insured_info.city || ''
    localFormData.value.location.province = props.modelValue.insured_info.province || ''
    localFormData.value.location.postal_code = props.modelValue.insured_info.postal_code || ''
  }
}

const rules = {
  required: (v) => !!v || 'This field is required'
}

async function validate() {
  const { valid } = await form.value.validate()
  return valid
}

defineExpose({
  validate
})
</script>

<style scoped>
.bg-primary-lighten-5 {
  background-color: rgba(var(--v-theme-primary), 0.05);
}
</style>
