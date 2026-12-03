<template>
  <section class="space-y-4" aria-labelledby="auto-offerings-title">
    <!-- Header & Action Bar -->
    <header class="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
      <div class="min-w-0">
        <div class="flex flex-wrap items-center gap-2">
          <h3 id="auto-offerings-title" class="m-0 text-base font-semibold text-surface-900">
            Ontario Private Passenger Auto Offerings
          </h3>
          <span
            v-if="profile"
            class="inline-flex items-center gap-1.5 rounded-[2px] border px-2 py-0.5 text-[11px] font-semibold"
            :class="
              profile.is_configured
                ? 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/35 dark:text-emerald-300'
                : 'border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/35 dark:text-amber-300'
            "
          >
            <span
              class="h-1.5 w-1.5 shrink-0"
              :class="profile.is_configured ? 'bg-emerald-600' : 'bg-amber-500'"
            />
            {{ profile.is_configured ? "Configured" : "Not configured" }}
          </span>
        </div>
        <p class="m-0 mt-1 text-xs text-surface-500">
          Manage carrier-specific liability limits, deductibles, endorsements, optional protections,
          and endorsement bundles.
          <span v-if="profile?.updated_by" class="ml-1 tabular-nums text-surface-400">
            Last updated by {{ profile.updated_by }}
            <template v-if="profile.updated_at">
              · {{ formatUpdatedAt(profile.updated_at) }}
            </template>
          </span>
        </p>
      </div>

      <div v-if="canManageInsurers" class="flex flex-wrap items-center gap-2">
        <Button
          v-if="profile?.has_preset"
          label="Apply manual preset"
          icon="pi pi-download"
          severity="secondary"
          outlined
          size="small"
          :loading="applyingPreset"
          :disabled="saving || loading"
          @click="handleApplyPreset"
        />
        <Button
          label="Discard"
          severity="secondary"
          outlined
          size="small"
          :disabled="!isDirty || saving || applyingPreset"
          @click="discardChanges"
        />
        <Button
          label="Save matrix"
          icon="pi pi-check"
          size="small"
          :loading="saving"
          :disabled="!isDirty || applyingPreset"
          @click="saveMatrix"
        />
      </div>
    </header>

    <Message v-if="error" severity="error" :closable="false">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <span>{{ error }}</span>
        <Button label="Retry" size="small" text @click="loadData" />
      </div>
    </Message>

    <Message v-if="saveFeedback" :severity="saveFeedback.severity" :closable="true" @close="saveFeedback = null">
      {{ saveFeedback.message }}
    </Message>

    <div v-if="loading" class="space-y-3" role="status" aria-label="Loading carrier auto offerings">
      <Skeleton height="5rem" />
      <Skeleton v-for="row in 5" :key="row" height="3rem" />
    </div>

    <template v-else-if="catalogue && profile">
      <!-- Carrier Profile Hairline Strip -->
      <section class="im-panel overflow-hidden" aria-label="Carrier auto profile settings">
        <div
          class="grid grid-cols-1 gap-px bg-surface-200 md:grid-cols-2 xl:grid-cols-4"
        >
          <!-- Market Segment -->
          <div class="bg-surface-0 px-4 py-3">
            <label
              for="ao-market-segment"
              class="mb-1.5 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Market Segment
            </label>
            <Select
              input-id="ao-market-segment"
              v-model="draft.market_segment"
              :options="marketSegmentOptions"
              option-label="label"
              option-value="value"
              class="w-full"
              size="small"
              aria-label="Market segment"
              :disabled="!canManageInsurers"
              @update:model-value="markDirty"
            />
          </div>

          <!-- Policy Terms -->
          <div class="bg-surface-0 px-4 py-3">
            <span
              class="mb-1.5 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Policy Terms
            </span>
            <div class="flex items-center gap-4 pt-1">
              <label
                v-for="term in catalogue.policy_term_options"
                :key="term"
                class="flex cursor-pointer items-center gap-2 text-sm text-surface-800"
              >
                <Checkbox
                  :model-value="draft.policy_terms_months.includes(term)"
                  :binary="true"
                  :input-id="`ao-term-${term}`"
                  :disabled="!canManageInsurers"
                  @update:model-value="togglePolicyTerm(term, Boolean($event))"
                />
                <span class="tabular-nums">{{ term }} months</span>
              </label>
            </div>
          </div>

          <!-- Optional Accident Benefits Scope -->
          <div class="bg-surface-0 px-4 py-3">
            <label
              for="ao-ab-scope"
              class="mb-1.5 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Optional AB Scope
            </label>
            <div class="flex flex-col gap-1.5">
              <Select
                input-id="ao-ab-scope"
                v-model="draft.ab_scope"
                :options="abScopeOptions"
                option-label="label"
                option-value="value"
                class="w-full"
                size="small"
                aria-label="Optional Accident Benefits scope"
                :disabled="!canManageInsurers"
                @update:model-value="markDirty"
              />
              <label class="flex cursor-pointer items-center gap-2 text-xs text-surface-600">
                <Checkbox
                  v-model="draft.ab_death_funeral_coupled"
                  :binary="true"
                  input-id="ao-ab-coupled"
                  :disabled="!canManageInsurers"
                  @update:model-value="markDirty"
                />
                <span>Increased Death &amp; Funeral coupled</span>
              </label>
            </div>
          </div>

          <!-- Status Totals -->
          <div class="bg-surface-0 px-4 py-3" aria-label="Offering status totals">
            <span
              class="mb-1.5 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Matrix Coverage
            </span>
            <div class="flex flex-wrap gap-x-3 gap-y-1 text-xs tabular-nums text-surface-700">
              <span>
                <strong class="text-emerald-700">{{ statusCounts.available }}</strong> available
              </span>
              <span v-if="statusCounts.bundled_only">
                <strong class="text-amber-800">{{ statusCounts.bundled_only }}</strong> bundled
              </span>
              <span v-if="statusCounts.built_in">
                <strong class="text-surface-900">{{ statusCounts.built_in }}</strong> built-in
              </span>
              <span>
                <strong class="text-surface-900">{{ draft.bundles.length }}</strong>
                {{ draft.bundles.length === 1 ? "bundle" : "bundles" }}
              </span>
              <span>
                <strong class="text-surface-500">{{ statusCounts.unavailable }}</strong> unavailable
              </span>
              <span v-if="statusCounts.unverified">
                <strong class="text-amber-700">{{ statusCounts.unverified }}</strong> unverified
              </span>
            </div>
          </div>
        </div>

        <!-- Carrier Notes Row -->
        <div class="border-t border-surface-200 bg-surface-50 px-4 py-2.5">
          <div class="flex flex-col gap-1.5 sm:flex-row sm:items-center sm:gap-3">
            <label
              for="ao-carrier-notes"
              class="shrink-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Carrier Notes
            </label>
            <InputText
              id="ao-carrier-notes"
              v-model="draft.notes"
              class="w-full"
              size="small"
              placeholder="Summary notes from underwriting / product manual…"
              :disabled="!canManageInsurers"
              @update:model-value="markDirty"
            />
          </div>
        </div>
      </section>

      <!-- Segmented Sub-View Switcher -->
      <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div
          class="inline-flex rounded bg-surface-100 p-0.5 border border-surface-200"
          role="tablist"
          aria-label="Auto offerings sections"
        >
          <button
            type="button"
            role="tab"
            :aria-selected="activeSection === 'core_pd'"
            class="cursor-pointer rounded border-none px-3 py-1.5 text-xs font-semibold transition-colors"
            :class="
              activeSection === 'core_pd'
                ? 'bg-surface-0 text-surface-900 shadow-xs'
                : 'bg-transparent text-surface-600 hover:text-surface-900'
            "
            @click="activeSection = 'core_pd'"
          >
            Core &amp; Physical Damage
            <span class="ml-1 tabular-nums text-surface-400">({{ corePdRows.length }})</span>
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="activeSection === 'endorsements'"
            class="cursor-pointer rounded border-none px-3 py-1.5 text-xs font-semibold transition-colors"
            :class="
              activeSection === 'endorsements'
                ? 'bg-surface-0 text-surface-900 shadow-xs'
                : 'bg-transparent text-surface-600 hover:text-surface-900'
            "
            @click="activeSection = 'endorsements'"
          >
            Endorsements &amp; Protections
            <span class="ml-1 tabular-nums text-surface-400">({{ endorsementRows.length }})</span>
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="activeSection === 'bundles'"
            class="cursor-pointer rounded border-none px-3 py-1.5 text-xs font-semibold transition-colors"
            :class="
              activeSection === 'bundles'
                ? 'bg-surface-0 text-surface-900 shadow-xs'
                : 'bg-transparent text-surface-600 hover:text-surface-900'
            "
            @click="activeSection = 'bundles'"
          >
            Bundles &amp; Packages
            <span class="ml-1 tabular-nums text-surface-400">({{ draft.bundles.length }})</span>
          </button>
        </div>

        <!-- Filters for Endorsements & Protections -->
        <div
          v-if="activeSection === 'endorsements'"
          class="flex flex-wrap items-center gap-2"
        >
          <div class="relative w-full sm:w-64">
            <i
              class="pi pi-search pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-xs text-surface-400"
            />
            <InputText
              v-model="search"
              class="w-full pl-8!"
              size="small"
              placeholder="Search code, form, or name…"
              aria-label="Search endorsements and protections"
            />
          </div>
          <Select
            v-model="groupFilter"
            :options="groupFilterOptions"
            option-label="label"
            option-value="value"
            class="w-36"
            size="small"
            aria-label="Filter by offering group"
          />
          <Select
            v-model="statusFilter"
            :options="statusFilterOptions"
            option-label="label"
            option-value="value"
            class="w-40"
            size="small"
            aria-label="Filter by offering status"
          />
        </div>

        <!-- Action for Bundles section -->
        <div v-if="activeSection === 'bundles' && canManageInsurers">
          <Button
            label="Add bundle"
            icon="pi pi-plus"
            size="small"
            @click="openNewBundleDialog"
          />
        </div>
      </div>

      <!-- ─── Section 1 & 2: Coverage / Endorsement Matrix Table ───────────── -->
      <section v-if="activeSection !== 'bundles'" class="im-panel overflow-hidden">
        <DataTable
          :value="visibleRows"
          data-key="code"
          size="small"
          row-hover
          striped-rows
          responsive-layout="scroll"
        >
          <template #empty>
            <div class="py-8 text-center text-sm text-surface-500">
              No offerings match these filters.
            </div>
          </template>

          <Column header="Offering" style="min-width: 17rem">
            <template #body="{ data }: { data: EnrichedOfferingRow }">
              <div class="min-w-0">
                <div class="flex flex-wrap items-center gap-1.5">
                  <span class="text-sm font-semibold text-surface-900">
                    {{ data.item.carrier_label || data.definition.label }}
                  </span>
                  <span
                    v-if="data.item.carrier_form_code"
                    class="rounded-[2px] border border-surface-200 bg-surface-100 px-1.5 py-0.2 text-[11px] font-semibold text-surface-700"
                  >
                    {{ data.item.carrier_form_code }}
                  </span>
                </div>
                <p class="m-0 mt-0.5 text-xs text-surface-500">
                  {{ groupLabel(data.definition.group) }}
                  <span aria-hidden="true"> · </span>
                  <span>{{ data.code.toUpperCase() }}</span>
                  <span v-if="data.item.scope !== 'vehicle'" class="ml-1.5 font-medium text-surface-700">
                    · {{ scopeLabel(data.item.scope) }}
                  </span>
                </p>
              </div>
            </template>
          </Column>

          <Column header="Status" style="width: 12.5rem">
            <template #body="{ data }: { data: EnrichedOfferingRow }">
              <Select
                :model-value="data.item.availability"
                :options="availabilityOptions"
                option-label="label"
                option-value="value"
                class="w-full"
                size="small"
                :disabled="!canManageInsurers"
                :aria-label="`${data.definition.label} offering status`"
                @update:model-value="setItemAvailability(data.code, $event)"
              >
                <template #value="{ value }">
                  <span
                    v-if="value"
                    class="inline-flex items-center gap-1.5 rounded-[2px] border px-1.5 py-0.5 text-[11px] font-semibold"
                    :class="availabilityBadgeClass(value)"
                  >
                    <span class="h-1.5 w-1.5 shrink-0" :class="availabilityDotClass(value)" />
                    {{ availabilityLabel(value) }}
                  </span>
                </template>
              </Select>
            </template>
          </Column>

          <Column header="Limits, Deductibles & Durations" style="min-width: 19rem">
            <template #body="{ data }: { data: EnrichedOfferingRow }">
              <div
                v-if="isInactiveStatus(data.item.availability)"
                class="text-xs text-surface-400"
              >
                {{ data.item.notes || "—" }}
              </div>
              <div v-else class="space-y-1">
                <div class="flex flex-wrap gap-1 tabular-nums">
                  <span
                    v-for="summary in summarizeItemOptions(data.item)"
                    :key="summary"
                    class="rounded-[2px] border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-xs text-surface-800"
                  >
                    {{ summary }}
                  </span>
                  <span
                    v-if="summarizeItemOptions(data.item).length === 0"
                    class="text-xs text-surface-400"
                  >
                    {{ hasConfigurableOptions(data.definition) ? "No specific limits set" : "Standard / boolean" }}
                  </span>
                </div>
                <p v-if="data.item.notes" class="m-0 text-xs text-surface-500">
                  {{ data.item.notes }}
                </p>
              </div>
            </template>
          </Column>

          <Column v-if="canManageInsurers" header="" style="width: 5.5rem">
            <template #body="{ data }: { data: EnrichedOfferingRow }">
              <div class="flex justify-end">
                <Button
                  label="Edit"
                  icon="pi pi-sliders-h"
                  severity="secondary"
                  text
                  size="small"
                  :aria-label="`Configure ${data.definition.label}`"
                  @click="openOfferingEditor(data.code)"
                />
              </div>
            </template>
          </Column>
        </DataTable>
      </section>

      <!-- ─── Section 3: Carrier Bundles & Packages ────────────────────────── -->
      <section v-else class="space-y-3">
        <div
          v-if="draft.bundles.length === 0"
          class="im-panel px-6 py-10 text-center"
        >
          <p class="m-0 text-sm font-medium text-surface-700">
            No endorsement bundles or packages configured for this carrier.
          </p>
          <p class="m-0 mt-1 text-xs text-surface-500">
            Add mandatory bundles (e.g. NPCF 20/27), fixed packages (e.g. Plus Pac, Protection Plus),
            or multi-endorsement discount bundles.
          </p>
          <Button
            v-if="canManageInsurers"
            label="Add bundle"
            icon="pi pi-plus"
            size="small"
            class="mt-3"
            @click="openNewBundleDialog"
          />
        </div>

        <div
          v-for="(bundle, idx) in draft.bundles"
          :key="bundle.code"
          class="im-panel overflow-hidden"
        >
          <div class="im-panel-header">
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-sm font-semibold text-surface-900">{{ bundle.label }}</span>
              <span
                v-if="bundle.carrier_form_code"
                class="rounded-[2px] border border-surface-200 bg-surface-100 px-1.5 py-0.5 text-[11px] font-semibold text-surface-700"
              >
                {{ bundle.carrier_form_code }}
              </span>
              <span
                class="rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[11px] font-medium text-surface-600"
              >
                {{ bundleKindLabel(bundle.bundle_kind) }}
              </span>
              <span
                v-for="pak in bundle.applied_pak_codes"
                :key="pak"
                class="rounded-[2px] border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/35 dark:text-emerald-300"
              >
                Applied {{ pak }}
              </span>
            </div>
            <div v-if="canManageInsurers" class="flex items-center gap-1">
              <Button
                icon="pi pi-pencil"
                text
                size="small"
                severity="secondary"
                :aria-label="`Edit bundle ${bundle.label}`"
                @click="openEditBundleDialog(idx)"
              />
              <Button
                icon="pi pi-trash"
                text
                size="small"
                severity="danger"
                :aria-label="`Remove bundle ${bundle.label}`"
                @click="removeBundle(idx)"
              />
            </div>
          </div>

          <div class="space-y-2 p-4">
            <div class="flex flex-wrap gap-2">
              <div
                v-for="item in bundle.included_items"
                :key="`${bundle.code}-${item.coverage_code}`"
                class="rounded-[2px] border border-surface-200 bg-surface-50 px-2.5 py-1.5 text-xs"
              >
                <span class="font-semibold text-surface-900">
                  {{ definitionLabel(item.coverage_code) }}
                </span>
                <span
                  v-if="summarizeBundleItem(item)"
                  class="ml-1.5 tabular-nums text-surface-600"
                >
                  · {{ summarizeBundleItem(item) }}
                </span>
              </div>
            </div>
            <p v-if="bundle.notes" class="m-0 text-xs text-surface-500">
              {{ bundle.notes }}
            </p>
          </div>
        </div>
      </section>
    </template>

    <!-- ─── Offering Detail Editor Dialog ──────────────────────────────────── -->
    <Dialog
      v-model:visible="offeringDialogVisible"
      :header="editingDefinition ? `Configure ${editingDefinition.label}` : 'Configure Offering'"
      modal
      :style="{ width: '36rem', maxWidth: '95vw' }"
    >
      <div v-if="editingOffering && editingDefinition" class="space-y-4">
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label
              for="edit-ao-status"
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Availability
            </label>
            <Select
              input-id="edit-ao-status"
              v-model="editingOffering.availability"
              :options="availabilityOptions"
              option-label="label"
              option-value="value"
              class="w-full"
              size="small"
            />
          </div>
          <div>
            <label
              for="edit-ao-scope"
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Application Scope
            </label>
            <Select
              input-id="edit-ao-scope"
              v-model="editingOffering.scope"
              :options="scopeOptions"
              option-label="label"
              option-value="value"
              class="w-full"
              size="small"
            />
          </div>
        </div>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label
              for="edit-ao-form-code"
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Carrier Form Code
            </label>
            <InputText
              id="edit-ao-form-code"
              v-model="editingOffering.carrier_form_code"
              class="w-full"
              size="small"
              placeholder="e.g. NPCF 20/27, Form 39W"
            />
          </div>
          <div>
            <label
              for="edit-ao-label"
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Carrier Display Label Override
            </label>
            <InputText
              id="edit-ao-label"
              v-model="editingOffering.carrier_label"
              class="w-full"
              size="small"
              :placeholder="editingDefinition.label"
            />
          </div>
        </div>

        <!-- Limits Section -->
        <div
          v-if="editingDefinition.supports_limits"
          class="space-y-2 rounded-[2px] border border-surface-200 bg-surface-50 p-3"
        >
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Allowed Limits
            </span>
            <Select
              v-if="editingDefinition.supports_day_limits"
              :model-value="editingOffering.limit_unit"
              :options="limitUnitOptions"
              option-label="label"
              option-value="value"
              class="w-36"
              size="small"
              aria-label="Limit unit"
              @update:model-value="onLimitUnitChange($event)"
            />
          </div>

          <MultiSelect
            v-model="editingOffering.allowed_limits"
            :options="activeLimitPresetOptions"
            :placeholder="editingOffering.limit_unit === 'days' ? 'Select day limits' : 'Select allowed limits'"
            class="w-full"
            size="small"
          >
            <template #option="{ option }">
              {{ formatLimitValue(option, editingOffering.limit_unit) }}
            </template>
            <template #value="{ value, placeholder }">
              <span v-if="value?.length" class="tabular-nums">
                {{ value.map((v: number) => formatLimitValue(v, editingOffering!.limit_unit)).join(", ") }}
              </span>
              <span v-else>{{ placeholder }}</span>
            </template>
          </MultiSelect>

          <div class="flex items-center gap-2">
            <InputText
              v-model="customLimitInput"
              class="w-full"
              size="small"
              placeholder="Add custom limit number…"
              @keyup.enter="addCustomNumber('limits')"
            />
            <Button
              label="Add"
              severity="secondary"
              outlined
              size="small"
              @click="addCustomNumber('limits')"
            />
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-1">
            <div>
              <label class="mb-0.5 block text-[11px] text-surface-500">Range Min</label>
              <InputText v-model="limitRangeMin" class="w-full" size="small" placeholder="e.g. 200000" />
            </div>
            <div>
              <label class="mb-0.5 block text-[11px] text-surface-500">Range Max</label>
              <InputText v-model="limitRangeMax" class="w-full" size="small" placeholder="e.g. 2000000" />
            </div>
            <div>
              <label class="mb-0.5 block text-[11px] text-surface-500">Increment</label>
              <InputText v-model="limitRangeInc" class="w-full" size="small" placeholder="Optional" />
            </div>
          </div>
        </div>

        <!-- Deductibles Section -->
        <div
          v-if="editingDefinition.supports_deductibles"
          class="space-y-2 rounded-[2px] border border-surface-200 bg-surface-50 p-3"
        >
          <span class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Allowed Deductibles
          </span>
          <MultiSelect
            v-model="editingOffering.allowed_deductibles"
            :options="activeDeductiblePresetOptions"
            placeholder="Select allowed deductibles"
            class="w-full"
            size="small"
          >
            <template #option="{ option }">{{ formatCurrency(option) }}</template>
            <template #value="{ value, placeholder }">
              <span v-if="value?.length" class="tabular-nums">
                {{ value.map((v: number) => formatCurrency(v)).join(", ") }}
              </span>
              <span v-else>{{ placeholder }}</span>
            </template>
          </MultiSelect>
          <div class="flex items-center gap-2">
            <InputText
              v-model="customDeductibleInput"
              class="w-full"
              size="small"
              placeholder="Add custom deductible…"
              @keyup.enter="addCustomNumber('deductibles')"
            />
            <Button
              label="Add"
              severity="secondary"
              outlined
              size="small"
              @click="addCustomNumber('deductibles')"
            />
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-1">
            <div>
              <label class="mb-0.5 block text-[11px] text-surface-500">Range Min</label>
              <InputText v-model="dedRangeMin" class="w-full" size="small" placeholder="e.g. 300" />
            </div>
            <div>
              <label class="mb-0.5 block text-[11px] text-surface-500">Range Max</label>
              <InputText v-model="dedRangeMax" class="w-full" size="small" placeholder="e.g. 5000" />
            </div>
            <div>
              <label class="mb-0.5 block text-[11px] text-surface-500">Increment</label>
              <InputText v-model="dedRangeInc" class="w-full" size="small" placeholder="e.g. 250" />
            </div>
          </div>
        </div>

        <!-- Durations Section -->
        <div
          v-if="editingDefinition.supports_durations"
          class="space-y-2 rounded-[2px] border border-surface-200 bg-surface-50 p-3"
        >
          <span class="block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Allowed Durations (Months)
          </span>
          <MultiSelect
            v-model="editingOffering.allowed_durations_months"
            :options="activeDurationPresetOptions"
            placeholder="Select allowed durations"
            class="w-full"
            size="small"
          >
            <template #option="{ option }">{{ option }} months</template>
            <template #value="{ value, placeholder }">
              <span v-if="value?.length" class="tabular-nums">
                {{ value.map((v: number) => `${v} mo`).join(", ") }}
              </span>
              <span v-else>{{ placeholder }}</span>
            </template>
          </MultiSelect>
          <div class="flex items-center gap-2">
            <InputText
              v-model="customDurationInput"
              class="w-full"
              size="small"
              placeholder="Add custom months (e.g. 36)…"
              @keyup.enter="addCustomNumber('durations')"
            />
            <Button
              label="Add"
              severity="secondary"
              outlined
              size="small"
              @click="addCustomNumber('durations')"
            />
          </div>
        </div>

        <div>
          <label
            for="edit-ao-notes"
            class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >
            Notes
          </label>
          <InputText
            id="edit-ao-notes"
            v-model="editingOffering.notes"
            class="w-full"
            size="small"
            placeholder="Carrier nuances, caps, or cross-reference notes…"
          />
        </div>

        <Message v-if="offeringValidationError" severity="error" :closable="false">
          {{ offeringValidationError }}
        </Message>
      </div>

      <template #footer>
        <Button label="Cancel" severity="secondary" text size="small" @click="offeringDialogVisible = false" />
        <Button label="Apply" icon="pi pi-check" size="small" @click="applyOfferingEdit" />
      </template>
    </Dialog>

    <!-- ─── Bundle Editor Dialog ───────────────────────────────────────────── -->
    <Dialog
      v-model:visible="bundleDialogVisible"
      :header="editingBundleIndex === null ? 'Add Carrier Bundle' : 'Edit Carrier Bundle'"
      modal
      :style="{ width: '40rem', maxWidth: '95vw' }"
    >
      <div v-if="editingBundle" class="space-y-4">
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Bundle Code <span class="text-red-600">*</span>
            </label>
            <InputText
              v-model="editingBundle.code"
              class="w-full"
              size="small"
              placeholder="e.g. NPCF_CSD, PLUS_PAC_E"
            />
          </div>
          <div>
            <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Carrier Form Code
            </label>
            <InputText
              v-model="editingBundle.carrier_form_code"
              class="w-full"
              size="small"
              placeholder="e.g. NPCF CSD, Plus Pac E"
            />
          </div>
        </div>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Display Label <span class="text-red-600">*</span>
            </label>
            <InputText
              v-model="editingBundle.label"
              class="w-full"
              size="small"
              placeholder="e.g. Worry Free Bundle"
            />
          </div>
          <div>
            <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Bundle Type
            </label>
            <Select
              v-model="editingBundle.bundle_kind"
              :options="bundleKindOptions"
              option-label="label"
              option-value="value"
              class="w-full"
              size="small"
            />
          </div>
        </div>

        <div>
          <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Applied Rating PAK Mapping (Optional)
          </label>
          <MultiSelect
            v-model="editingBundle.applied_pak_codes"
            :options="catalogue?.pak_codes ?? []"
            placeholder="Map to Applied PAK codes (e.g. PAK5, PAK6, PAK8)"
            class="w-full"
            size="small"
          />
        </div>

        <div class="space-y-2 rounded-[2px] border border-surface-200 bg-surface-50 p-3">
          <div class="flex items-center justify-between">
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Included Coverages
            </span>
            <Button
              label="Add item"
              icon="pi pi-plus"
              severity="secondary"
              outlined
              size="small"
              @click="addBundleItemRow"
            />
          </div>

          <div
            v-for="(item, itemIdx) in editingBundle.included_items"
            :key="itemIdx"
            class="grid grid-cols-1 gap-2 rounded-[2px] border border-surface-200 bg-surface-0 p-2 sm:grid-cols-12 sm:items-center"
          >
            <div class="sm:col-span-5">
              <Select
                v-model="item.coverage_code"
                :options="bundleCoverageOptions"
                option-label="label"
                option-value="value"
                class="w-full"
                size="small"
                filter
              />
            </div>
            <div class="sm:col-span-3">
              <InputText
                :model-value="item.fixed_limit != null ? String(item.fixed_limit) : ''"
                class="w-full"
                size="small"
                placeholder="Fixed limit"
                @update:model-value="item.fixed_limit = parseOptionalInt($event)"
              />
            </div>
            <div class="sm:col-span-3">
              <InputText
                :model-value="item.fixed_duration_months != null ? String(item.fixed_duration_months) : ''"
                class="w-full"
                size="small"
                placeholder="Fixed months"
                @update:model-value="item.fixed_duration_months = parseOptionalInt($event)"
              />
            </div>
            <div class="flex justify-end sm:col-span-1">
              <Button
                icon="pi pi-times"
                text
                size="small"
                severity="danger"
                aria-label="Remove bundle item"
                :disabled="(editingBundle.included_items?.length ?? 0) <= 1"
                @click="editingBundle.included_items?.splice(itemIdx, 1)"
              />
            </div>
          </div>
        </div>

        <div>
          <label class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Bundle Notes
          </label>
          <InputText
            v-model="editingBundle.notes"
            class="w-full"
            size="small"
            placeholder="Deductible caps, discount percentage, or eligibility notes…"
          />
        </div>

        <Message v-if="bundleValidationError" severity="error" :closable="false">
          {{ bundleValidationError }}
        </Message>
      </div>

      <template #footer>
        <Button label="Cancel" severity="secondary" text size="small" @click="bundleDialogVisible = false" />
        <Button label="Apply bundle" icon="pi pi-check" size="small" @click="applyBundleEdit" />
      </template>
    </Dialog>

    <ConfirmDialog group="ao-preset" />
  </section>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { useConfirm } from "primevue/useconfirm";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Column from "primevue/column";
import ConfirmDialog from "primevue/confirmdialog";
import DataTable from "primevue/datatable";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import MultiSelect from "primevue/multiselect";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import { useAuthStore } from "@/stores/auth";
import { fmtDate } from "@/utils/datetime";
import {
  autoOfferingsApi,
  type AutoAbScope,
  type AutoBundleKind,
  type AutoCarrierBundle,
  type AutoCarrierBundleItem,
  type AutoCarrierOfferingItem,
  type AutoCarrierOfferingProfile,
  type AutoLimitUnit,
  type AutoMarketSegment,
  type AutoOfferingAvailability,
  type AutoOfferingCatalogue,
  type AutoOfferingCatalogueDefinition,
  type AutoOfferingGroup,
  type AutoOfferingScope,
  type NumericRange,
} from "@/services/autoOfferingsApi";

type SectionTab = "core_pd" | "endorsements" | "bundles";

interface EnrichedOfferingRow {
  code: string;
  definition: AutoOfferingCatalogueDefinition;
  item: AutoCarrierOfferingItem;
}

const props = defineProps<{ companyId: number }>();
const emit = defineEmits<{ saved: [isConfigured: boolean] }>();

const confirm = useConfirm();
const authStore = useAuthStore();
const canManageInsurers = computed(
  () =>
    authStore.isAdmin ||
    (typeof authStore.hasPermission === "function"
      ? authStore.hasPermission("insurers.manage")
      : false),
);

const marketSegmentOptions: Array<{ label: string; value: AutoMarketSegment }> = [
  { label: "Standard market", value: "standard" },
  { label: "Non-standard market", value: "non_standard" },
];

const abScopeOptions: Array<{ label: string; value: AutoAbScope }> = [
  { label: "Per vehicle", value: "vehicle" },
  { label: "Policy-level", value: "policy" },
  { label: "Hybrid (policy + vehicle)", value: "hybrid" },
  { label: "Unverified", value: "unverified" },
];

const availabilityOptions: Array<{ label: string; value: AutoOfferingAvailability }> = [
  { label: "Available", value: "available" },
  { label: "Bundled only", value: "bundled_only" },
  { label: "Built-in", value: "built_in" },
  { label: "Grandfathered", value: "grandfathered" },
  { label: "Unavailable", value: "unavailable" },
  { label: "Unverified", value: "unverified" },
];

const statusFilterOptions = [
  { label: "All statuses", value: "all" as const },
  ...availabilityOptions,
];

const groupFilterOptions: Array<{ label: string; value: "all" | "endorsement" | "protection" }> = [
  { label: "All groups", value: "all" },
  { label: "Endorsements", value: "endorsement" },
  { label: "Protections", value: "protection" },
];

const scopeOptions: Array<{ label: string; value: AutoOfferingScope }> = [
  { label: "Per vehicle", value: "vehicle" },
  { label: "Policy-level", value: "policy" },
  { label: "Per operator", value: "operator" },
];

const limitUnitOptions: Array<{ label: string; value: AutoLimitUnit }> = [
  { label: "CAD ($)", value: "cad" },
  { label: "Days", value: "days" },
];

const bundleKindOptions: Array<{ label: string; value: AutoBundleKind }> = [
  { label: "Mandatory bundle", value: "mandatory_bundle" },
  { label: "Fixed package", value: "fixed_package" },
  { label: "Discount bundle", value: "discount_bundle" },
];

const catalogue = ref<AutoOfferingCatalogue | null>(null);
const profile = ref<AutoCarrierOfferingProfile | null>(null);
const loading = ref(false);
const saving = ref(false);
const applyingPreset = ref(false);
const error = ref("");
const saveFeedback = ref<{ severity: "success" | "error"; message: string } | null>(null);
const isDirty = ref(false);

const activeSection = ref<SectionTab>("core_pd");
const search = ref("");
const groupFilter = ref<"all" | "endorsement" | "protection">("all");
const statusFilter = ref<"all" | AutoOfferingAvailability>("all");

const draft = reactive<{
  market_segment: AutoMarketSegment;
  policy_terms_months: number[];
  ab_scope: AutoAbScope;
  ab_death_funeral_coupled: boolean;
  notes: string;
  offerings: AutoCarrierOfferingItem[];
  bundles: AutoCarrierBundle[];
}>({
  market_segment: "standard",
  policy_terms_months: [12],
  ab_scope: "unverified",
  ab_death_funeral_coupled: false,
  notes: "",
  offerings: [],
  bundles: [],
});

let loadSequence = 0;

// Offering editor dialog state
const offeringDialogVisible = ref(false);
const editingOffering = ref<AutoCarrierOfferingItem | null>(null);
const editingDefinition = ref<AutoOfferingCatalogueDefinition | null>(null);
const offeringValidationError = ref("");
const customLimitInput = ref("");
const customDeductibleInput = ref("");
const customDurationInput = ref("");
const limitRangeMin = ref("");
const limitRangeMax = ref("");
const limitRangeInc = ref("");
const dedRangeMin = ref("");
const dedRangeMax = ref("");
const dedRangeInc = ref("");

// Bundle editor dialog state
const bundleDialogVisible = ref(false);
const editingBundleIndex = ref<number | null>(null);
const editingBundle = ref<AutoCarrierBundle | null>(null);
const bundleValidationError = ref("");

const definitionsByCode = computed(() => {
  const map: Record<string, AutoOfferingCatalogueDefinition> = {};
  for (const defn of catalogue.value?.definitions ?? []) {
    map[defn.code] = defn;
  }
  return map;
});

const enrichedRows = computed<EnrichedOfferingRow[]>(() =>
  draft.offerings
    .map((item) => {
      const definition = definitionsByCode.value[item.code];
      return definition ? { code: item.code, definition, item } : null;
    })
    .filter((row): row is EnrichedOfferingRow => row !== null),
);

const corePdRows = computed(() =>
  enrichedRows.value.filter(
    (row) => row.definition.group === "core" || row.definition.group === "physical_damage",
  ),
);

const endorsementRows = computed(() =>
  enrichedRows.value.filter(
    (row) => row.definition.group === "endorsement" || row.definition.group === "protection",
  ),
);

const visibleRows = computed(() => {
  if (activeSection.value === "core_pd") return corePdRows.value;
  const query = search.value.trim().toLocaleLowerCase();
  return endorsementRows.value.filter((row) => {
    const matchesGroup =
      groupFilter.value === "all" || row.definition.group === groupFilter.value;
    const matchesStatus =
      statusFilter.value === "all" || row.item.availability === statusFilter.value;
    const matchesQuery =
      !query ||
      row.definition.label.toLocaleLowerCase().includes(query) ||
      row.code.toLocaleLowerCase().includes(query) ||
      (row.item.carrier_form_code ?? "").toLocaleLowerCase().includes(query) ||
      (row.item.carrier_label ?? "").toLocaleLowerCase().includes(query);
    return matchesGroup && matchesStatus && matchesQuery;
  });
});

const statusCounts = computed(() => {
  const counts: Record<AutoOfferingAvailability, number> = {
    available: 0,
    bundled_only: 0,
    built_in: 0,
    grandfathered: 0,
    unavailable: 0,
    unverified: 0,
  };
  for (const item of draft.offerings) {
    counts[item.availability ?? "unverified"] += 1;
  }
  return counts;
});

const activeLimitPresetOptions = computed(() => {
  if (!editingDefinition.value || !editingOffering.value) return [];
  const base =
    editingOffering.value.limit_unit === "days"
      ? editingDefinition.value.day_limit_presets ?? []
      : editingDefinition.value.limit_presets ?? [];
  return Array.from(new Set([...base, ...(editingOffering.value.allowed_limits ?? [])])).sort(
    (a, b) => a - b,
  );
});

const activeDeductiblePresetOptions = computed(() => {
  if (!editingDefinition.value || !editingOffering.value) return [];
  const base = editingDefinition.value.deductible_presets ?? [];
  return Array.from(new Set([...base, ...(editingOffering.value.allowed_deductibles ?? [])])).sort(
    (a, b) => a - b,
  );
});

const activeDurationPresetOptions = computed(() => {
  if (!editingDefinition.value || !editingOffering.value) return [];
  const base = editingDefinition.value.duration_month_presets ?? [];
  return Array.from(
    new Set([...base, ...(editingOffering.value.allowed_durations_months ?? [])]),
  ).sort((a, b) => a - b);
});

const bundleCoverageOptions = computed(() =>
  (catalogue.value?.definitions ?? []).map((d) => ({
    label: `${d.label} (${d.code.toUpperCase()})`,
    value: d.code,
  })),
);

watch(
  () => props.companyId,
  (companyId) => {
    if (!Number.isInteger(companyId) || companyId <= 0) return;
    void loadData();
  },
  { immediate: true },
);

async function loadData() {
  if (!Number.isInteger(props.companyId) || props.companyId <= 0) return;
  const request = ++loadSequence;
  loading.value = true;
  error.value = "";
  saveFeedback.value = null;
  try {
    const [cat, prof] = await Promise.all([
      catalogue.value ? Promise.resolve(catalogue.value) : autoOfferingsApi.getCatalogue(),
      autoOfferingsApi.getForCompany(props.companyId),
    ]);
    if (request === loadSequence) {
      catalogue.value = cat;
      profile.value = prof;
      hydrateDraft(prof);
    }
  } catch {
    if (request === loadSequence) {
      error.value = "Could not load carrier auto offerings. Retry to try again.";
    }
  } finally {
    if (request === loadSequence) loading.value = false;
  }
}

function hydrateDraft(prof: AutoCarrierOfferingProfile) {
  draft.market_segment = prof.market_segment;
  draft.policy_terms_months = [...(prof.policy_terms_months ?? [12])];
  draft.ab_scope = prof.ab_scope;
  draft.ab_death_funeral_coupled = Boolean(prof.ab_death_funeral_coupled);
  draft.notes = prof.notes ?? "";
  draft.offerings = (prof.offerings ?? []).map((item) => ({
    ...item,
    allowed_limits: [...(item.allowed_limits ?? [])],
    limit_range: item.limit_range ? { ...item.limit_range } : null,
    allowed_deductibles: [...(item.allowed_deductibles ?? [])],
    deductible_range: item.deductible_range ? { ...item.deductible_range } : null,
    allowed_durations_months: [...(item.allowed_durations_months ?? [])],
  }));
  draft.bundles = (prof.bundles ?? []).map((bundle) => ({
    ...bundle,
    applied_pak_codes: [...(bundle.applied_pak_codes ?? [])],
    included_items: (bundle.included_items ?? []).map((item) => ({
      ...item,
      allowed_limits: [...(item.allowed_limits ?? [])],
      allowed_durations_months: [...(item.allowed_durations_months ?? [])],
    })),
  }));
  isDirty.value = false;
}

function markDirty() {
  isDirty.value = true;
  saveFeedback.value = null;
}

function discardChanges() {
  if (profile.value) hydrateDraft(profile.value);
}

function togglePolicyTerm(term: number, checked: boolean) {
  const prev = draft.policy_terms_months;
  const next = new Set(prev);
  if (checked) {
    next.add(term);
  } else if (next.size > 1) {
    next.delete(term);
  }
  const sorted = Array.from(next).sort((a, b) => a - b);
  if (sorted.length === prev.length && sorted.every((val, i) => val === prev[i])) {
    return;
  }
  draft.policy_terms_months = sorted;
  markDirty();
}

function setItemAvailability(code: string, availability: AutoOfferingAvailability) {
  const target = draft.offerings.find((item) => item.code === code);
  if (!target || target.availability === availability) return;
  target.availability = availability;
  markDirty();
}

async function saveMatrix() {
  const targetCompanyId = props.companyId;
  saving.value = true;
  saveFeedback.value = null;
  try {
    const saved = await autoOfferingsApi.saveForCompany(targetCompanyId, {
      market_segment: draft.market_segment,
      policy_terms_months: draft.policy_terms_months,
      ab_scope: draft.ab_scope,
      ab_death_funeral_coupled: draft.ab_death_funeral_coupled,
      notes: draft.notes.trim() || null,
      offerings: draft.offerings,
      bundles: draft.bundles,
    });
    if (props.companyId !== targetCompanyId) return;
    profile.value = saved;
    hydrateDraft(saved);
    emit("saved", Boolean(saved.is_configured));
    saveFeedback.value = {
      severity: "success",
      message: "Carrier auto offerings matrix saved.",
    };
  } catch (err: unknown) {
    if (props.companyId !== targetCompanyId) return;
    const msg =
      (err as { response?: { data?: { error?: string; message?: string } } })?.response?.data
        ?.error ??
      (err as { response?: { data?: { message?: string } } })?.response?.data?.message ??
      "Could not save carrier auto offerings.";
    saveFeedback.value = { severity: "error", message: msg };
  } finally {
    saving.value = false;
  }
}

async function executeApplyPreset() {
  const targetCompanyId = props.companyId;
  applyingPreset.value = true;
  saveFeedback.value = null;
  try {
    const saved = await autoOfferingsApi.applyPreset(targetCompanyId);
    if (props.companyId !== targetCompanyId) return;
    profile.value = saved;
    hydrateDraft(saved);
    emit("saved", Boolean(saved.is_configured));
    saveFeedback.value = {
      severity: "success",
      message: `Applied and saved the verified ${saved.preset_key ?? saved.insurance_company_name} manual preset.`,
    };
  } catch (err: unknown) {
    if (props.companyId !== targetCompanyId) return;
    const msg =
      (err as { response?: { data?: { error?: string; message?: string } } })?.response?.data
        ?.error ??
      (err as { response?: { data?: { message?: string } } })?.response?.data?.message ??
      "Could not apply manual preset.";
    saveFeedback.value = { severity: "error", message: msg };
  } finally {
    applyingPreset.value = false;
  }
}

function handleApplyPreset() {
  if (profile.value?.is_configured || isDirty.value) {
    confirm.require({
      group: "ao-preset",
      header: "Overwrite Auto Offerings Matrix",
      message:
        "Applying the manual preset will immediately overwrite and save this carrier's configured offerings and bundles. Continue?",
      icon: "pi pi-exclamation-triangle",
      acceptLabel: "Apply Preset",
      rejectLabel: "Cancel",
      acceptClass: "p-button-warning",
      accept: () => {
        void executeApplyPreset();
      },
    });
    return;
  }
  void executeApplyPreset();
}

// ─── Offering Dialog Helpers ─────────────────────────────────────────────────

function openOfferingEditor(code: string) {
  const existing = draft.offerings.find((item) => item.code === code);
  const defn = definitionsByCode.value[code];
  if (!existing || !defn) return;

  offeringValidationError.value = "";
  editingDefinition.value = defn;
  editingOffering.value = {
    ...existing,
    carrier_form_code: existing.carrier_form_code ?? "",
    carrier_label: existing.carrier_label ?? "",
    notes: existing.notes ?? "",
    allowed_limits: [...(existing.allowed_limits ?? [])],
    allowed_deductibles: [...(existing.allowed_deductibles ?? [])],
    allowed_durations_months: [...(existing.allowed_durations_months ?? [])],
  };
  limitRangeMin.value = existing.limit_range?.min != null ? String(existing.limit_range.min) : "";
  limitRangeMax.value = existing.limit_range?.max != null ? String(existing.limit_range.max) : "";
  limitRangeInc.value =
    existing.limit_range?.increment != null ? String(existing.limit_range.increment) : "";
  dedRangeMin.value =
    existing.deductible_range?.min != null ? String(existing.deductible_range.min) : "";
  dedRangeMax.value =
    existing.deductible_range?.max != null ? String(existing.deductible_range.max) : "";
  dedRangeInc.value =
    existing.deductible_range?.increment != null ? String(existing.deductible_range.increment) : "";
  customLimitInput.value = "";
  customDeductibleInput.value = "";
  customDurationInput.value = "";
  offeringDialogVisible.value = true;
}

function onLimitUnitChange(nextUnit: AutoLimitUnit) {
  if (!editingOffering.value || editingOffering.value.limit_unit === nextUnit) return;
  editingOffering.value.limit_unit = nextUnit;
  editingOffering.value.allowed_limits = [];
  limitRangeMin.value = "";
  limitRangeMax.value = "";
  limitRangeInc.value = "";
  customLimitInput.value = "";
  offeringValidationError.value = "";
}

function addCustomNumber(kind: "limits" | "deductibles" | "durations") {
  if (!editingOffering.value) return;
  offeringValidationError.value = "";
  const raw =
    kind === "limits"
      ? customLimitInput.value
      : kind === "deductibles"
        ? customDeductibleInput.value
        : customDurationInput.value;
  const parsed = parseOptionalInt(raw);
  const allowZero = kind === "deductibles" && editingOffering.value.code === "dcpd";
  if (parsed === null || parsed < 0 || (!allowZero && parsed === 0)) {
    offeringValidationError.value = allowZero
      ? "Enter a whole number greater than or equal to 0."
      : "Enter a positive whole number.";
    return;
  }

  if (kind === "limits") {
    editingOffering.value.allowed_limits = Array.from(
      new Set([...(editingOffering.value.allowed_limits ?? []), parsed]),
    ).sort((a, b) => a - b);
    customLimitInput.value = "";
  } else if (kind === "deductibles") {
    editingOffering.value.allowed_deductibles = Array.from(
      new Set([...(editingOffering.value.allowed_deductibles ?? []), parsed]),
    ).sort((a, b) => a - b);
    customDeductibleInput.value = "";
  } else {
    editingOffering.value.allowed_durations_months = Array.from(
      new Set([...(editingOffering.value.allowed_durations_months ?? []), parsed]),
    ).sort((a, b) => a - b);
    customDurationInput.value = "";
  }
}

function buildValidatedRange(
  minStr: string,
  maxStr: string,
  incStr: string,
  label: string,
  allowZeroMin = false,
): { range: NumericRange | null; error: string | null } {
  const minTrim = minStr.trim();
  const maxTrim = maxStr.trim();
  const incTrim = incStr.trim();
  if (!minTrim && !maxTrim && !incTrim) {
    return { range: null, error: null };
  }
  const min = parseOptionalInt(minTrim);
  const max = parseOptionalInt(maxTrim);
  const increment = parseOptionalInt(incTrim);
  if ((minTrim && min === null) || (maxTrim && max === null) || (incTrim && increment === null)) {
    return { range: null, error: `${label} range values must be whole numbers.` };
  }
  if (min !== null && (min < 0 || (!allowZeroMin && min === 0))) {
    return {
      range: null,
      error: allowZeroMin
        ? `${label} range min must be 0 or greater.`
        : `${label} range min must be a positive whole number.`,
    };
  }
  if (max !== null && max <= 0) {
    return { range: null, error: `${label} range max must be a positive whole number.` };
  }
  if (min !== null && max !== null && min > max) {
    return { range: null, error: `${label} range min cannot exceed max.` };
  }
  if (increment !== null && increment <= 0) {
    return { range: null, error: `${label} range increment must be a positive whole number.` };
  }
  return { range: { min, max, increment }, error: null };
}

function applyOfferingEdit() {
  if (!editingOffering.value) return;
  offeringValidationError.value = "";
  const idx = draft.offerings.findIndex((item) => item.code === editingOffering.value!.code);
  if (idx === -1) return;

  const limitRes = buildValidatedRange(limitRangeMin.value, limitRangeMax.value, limitRangeInc.value, "Limit");
  if (limitRes.error) {
    offeringValidationError.value = limitRes.error;
    return;
  }
  const dedRes = buildValidatedRange(
    dedRangeMin.value,
    dedRangeMax.value,
    dedRangeInc.value,
    "Deductible",
    editingOffering.value.code === "dcpd",
  );
  if (dedRes.error) {
    offeringValidationError.value = dedRes.error;
    return;
  }

  draft.offerings[idx] = {
    ...editingOffering.value,
    carrier_form_code: (editingOffering.value.carrier_form_code ?? "").trim() || null,
    carrier_label: (editingOffering.value.carrier_label ?? "").trim() || null,
    notes: (editingOffering.value.notes ?? "").trim() || null,
    limit_range: limitRes.range,
    deductible_range: dedRes.range,
  };
  offeringDialogVisible.value = false;
  markDirty();
}

// ─── Bundle Dialog Helpers ───────────────────────────────────────────────────

function openNewBundleDialog() {
  editingBundleIndex.value = null;
  bundleValidationError.value = "";
  editingBundle.value = {
    code: "",
    carrier_form_code: "",
    label: "",
    bundle_kind: "fixed_package",
    applied_pak_codes: [],
    included_items: [{ coverage_code: "loss_of_use", fixed_limit: null, fixed_duration_months: null }],
    notes: "",
  };
  bundleDialogVisible.value = true;
}

function openEditBundleDialog(index: number) {
  const existing = draft.bundles[index];
  if (!existing) return;
  editingBundleIndex.value = index;
  bundleValidationError.value = "";
  editingBundle.value = {
    ...existing,
    carrier_form_code: existing.carrier_form_code ?? "",
    notes: existing.notes ?? "",
    applied_pak_codes: [...(existing.applied_pak_codes ?? [])],
    included_items: (existing.included_items ?? []).map((item) => ({
      ...item,
      allowed_limits: [...(item.allowed_limits ?? [])],
      allowed_durations_months: [...(item.allowed_durations_months ?? [])],
    })),
  };
  bundleDialogVisible.value = true;
}

function addBundleItemRow() {
  if (!editingBundle.value) return;
  editingBundle.value.included_items = [
    ...(editingBundle.value.included_items ?? []),
    { coverage_code: "opcf27", fixed_limit: null, fixed_duration_months: null },
  ];
}

function applyBundleEdit() {
  if (!editingBundle.value) return;
  const code = editingBundle.value.code.trim().toUpperCase();
  const label = editingBundle.value.label.trim();
  if (!code || !label) {
    bundleValidationError.value = "Bundle code and display label are required.";
    return;
  }
  const duplicate = draft.bundles.some(
    (b, idx) => b.code.toUpperCase() === code && idx !== editingBundleIndex.value,
  );
  if (duplicate) {
    bundleValidationError.value = `A bundle with code "${code}" already exists.`;
    return;
  }
  if (!editingBundle.value.included_items?.length) {
    bundleValidationError.value = "Include at least one coverage item.";
    return;
  }
  const seenCodes = new Set<string>();
  for (const item of editingBundle.value.included_items) {
    if (!item.coverage_code) {
      bundleValidationError.value = "Every included item must select a coverage.";
      return;
    }
    if (seenCodes.has(item.coverage_code)) {
      bundleValidationError.value = `Duplicate coverage "${definitionLabel(item.coverage_code)}" in bundle.`;
      return;
    }
    seenCodes.add(item.coverage_code);
    if (item.fixed_limit != null && item.fixed_limit <= 0) {
      bundleValidationError.value = `Fixed limit for ${definitionLabel(item.coverage_code)} must be greater than 0.`;
      return;
    }
    if (item.fixed_duration_months != null && item.fixed_duration_months <= 0) {
      bundleValidationError.value = `Fixed duration for ${definitionLabel(item.coverage_code)} must be greater than 0.`;
      return;
    }
  }

  const normalized: AutoCarrierBundle = {
    ...editingBundle.value,
    code,
    label,
    carrier_form_code: (editingBundle.value.carrier_form_code ?? "").trim() || null,
    notes: (editingBundle.value.notes ?? "").trim() || null,
  };
  if (editingBundleIndex.value === null) {
    draft.bundles.push(normalized);
  } else {
    draft.bundles[editingBundleIndex.value] = normalized;
  }
  bundleDialogVisible.value = false;
  markDirty();
}

function removeBundle(index: number) {
  draft.bundles.splice(index, 1);
  markDirty();
}

// ─── Formatting & Labels ─────────────────────────────────────────────────────

function parseOptionalInt(raw: string | undefined | null): number | null {
  const cleaned = String(raw ?? "").replace(/[,$\s]/g, "").trim();
  if (!cleaned) return null;
  const num = Number(cleaned);
  return Number.isInteger(num) ? num : null;
}

function formatCurrency(value: number) {
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    maximumFractionDigits: 0,
  }).format(value);
}

function formatLimitValue(value: number, unit: AutoLimitUnit | undefined | null = "cad") {
  return unit === "days" ? `${value} days` : formatCurrency(value);
}

function formatRange(range: NumericRange, unit: AutoLimitUnit = "cad"): string {
  const fmt = (v: number) => formatLimitValue(v, unit);
  const base =
    range.min != null && range.max != null
      ? `${fmt(range.min)}–${fmt(range.max)}`
      : range.min != null
        ? `Min ${fmt(range.min)}`
        : range.max != null
          ? `Up to ${fmt(range.max)}`
          : "";
  if (!base) return "";
  return range.increment ? `${base} (+${fmt(range.increment)})` : base;
}

function summarizeItemOptions(item: AutoCarrierOfferingItem): string[] {
  const parts: string[] = [];
  const unit = item.limit_unit ?? "cad";
  if (item.allowed_limits?.length) {
    parts.push(
      `Limits: ${item.allowed_limits.map((v) => formatLimitValue(v, unit)).join(", ")}`,
    );
  }
  if (item.limit_range) {
    const formatted = formatRange(item.limit_range, unit);
    if (formatted) parts.push(`Limit range: ${formatted}`);
  }
  if (item.allowed_deductibles?.length) {
    parts.push(`Ded: ${item.allowed_deductibles.map(formatCurrency).join(", ")}`);
  }
  if (item.deductible_range) {
    const formatted = formatRange(item.deductible_range, "cad");
    if (formatted) parts.push(`Ded range: ${formatted}`);
  }
  if (item.allowed_durations_months?.length) {
    parts.push(`Duration: ${item.allowed_durations_months.map((m) => `${m} mo`).join(", ")}`);
  }
  return parts;
}

function summarizeBundleItem(item: AutoCarrierBundleItem): string {
  const parts: string[] = [];
  const unit = item.limit_unit ?? "cad";
  if (item.fixed_limit != null) {
    parts.push(formatLimitValue(item.fixed_limit, unit));
  } else if (item.allowed_limits?.length) {
    parts.push(item.allowed_limits.map((v) => formatLimitValue(v, unit)).join(" / "));
  }
  if (item.fixed_duration_months != null) {
    parts.push(`${item.fixed_duration_months} mo`);
  } else if (item.allowed_durations_months?.length) {
    parts.push(item.allowed_durations_months.map((m) => `${m} mo`).join(" / "));
  }
  if (item.notes) parts.push(item.notes);
  return parts.join(" · ");
}

function definitionLabel(code: string) {
  return definitionsByCode.value[code]?.label ?? code.toUpperCase();
}

function hasConfigurableOptions(defn: AutoOfferingCatalogueDefinition) {
  return Boolean(defn.supports_limits || defn.supports_deductibles || defn.supports_durations);
}

function isInactiveStatus(status: AutoOfferingAvailability | undefined) {
  return status === "unavailable" || status === "unverified";
}

function groupLabel(group: AutoOfferingGroup) {
  if (group === "core") return "Core coverage";
  if (group === "physical_damage") return "Physical damage";
  if (group === "protection") return "Optional protection";
  return "Endorsement";
}

function scopeLabel(scope: AutoOfferingScope | undefined) {
  if (scope === "policy") return "Policy-level";
  if (scope === "operator") return "Per operator";
  return "Per vehicle";
}

function bundleKindLabel(kind: AutoBundleKind | undefined) {
  return bundleKindOptions.find((o) => o.value === kind)?.label ?? "Package";
}

function availabilityLabel(status: AutoOfferingAvailability) {
  return availabilityOptions.find((o) => o.value === status)?.label ?? "Unverified";
}

function availabilityBadgeClass(status: AutoOfferingAvailability) {
  if (status === "available" || status === "built_in") {
    return "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/35 dark:text-emerald-300";
  }
  if (status === "bundled_only" || status === "grandfathered" || status === "unverified") {
    return "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/70 dark:bg-amber-950/35 dark:text-amber-300";
  }
  return "border-surface-200 bg-surface-100 text-surface-600";
}

function availabilityDotClass(status: AutoOfferingAvailability) {
  if (status === "available" || status === "built_in") return "bg-emerald-600";
  if (status === "bundled_only" || status === "grandfathered" || status === "unverified") {
    return "bg-amber-500";
  }
  return "bg-surface-400";
}

function formatUpdatedAt(iso: string) {
  return fmtDate(iso);
}
</script>
