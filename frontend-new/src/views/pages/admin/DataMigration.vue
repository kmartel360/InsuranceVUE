<template>
  <VContainer fluid class="pa-6">
    <VRow>
      <VCol>
        <div class="d-flex align-center gap-3 mb-6">
          <VIcon icon="lucide:database-zap" size="28" color="primary" />
          <div>
            <h4 class="text-headline-medium font-weight-bold">Data Migration</h4>
            <p class="text-medium-emphasis text-body-medium mb-0">
              Assign writing users, company agreements, and recalculate commissions.
            </p>
          </div>
        </div>

        <!-- Status Banner -->
        <VAlert
          v-if="status"
          :type="status.complete ? 'success' : 'warning'"
          variant="tonal"
          class="mb-6"
          rounded="lg"
        >
          <template #prepend>
            <VIcon :icon="status.complete ? 'lucide:check-circle' : 'lucide:alert-triangle'" />
          </template>
          <template v-if="status.complete">
            All policies and events are fully assigned and have commission calculations.
          </template>
          <template v-else>
            <strong>Gaps detected:</strong>
            {{ status.policies.null_branch_id }} policies missing branch &bull;
            {{ status.policies.null_writing_user_id }} missing writing user &bull;
            {{ status.policies.null_commission_agreement_id }} missing agreement &bull;
            {{ status.events.missing_commission_calculation }} events missing calculation.
          </template>
        </VAlert>

        <!-- Step Stepper -->
        <VCard rounded="lg" elevation="0" border>
          <VCardText class="pa-0">
            <VTabs v-model="activeStep" color="primary" grow>
              <VTab value="user">
                <VIcon icon="lucide:user" start />
                1. Assign User
              </VTab>
              <VTab value="agreements">
                <VIcon icon="lucide:file-text" start />
                2. Review Agreements
              </VTab>
              <VTab value="commissions">
                <VIcon icon="lucide:calculator" start />
                3. Recalculate Commissions
              </VTab>
              <VTab value="run-all">
                <VIcon icon="lucide:zap" start />
                Run All
              </VTab>
              <VTab value="policy-review">
                <VIcon icon="lucide:layers" start />
                Policy Review
                <VChip
                  v-if="policyMismatchCount > 0"
                  size="x-small"
                  color="warning"
                  class="ml-2"
                >
                  {{ policyMismatchCount }}
                </VChip>
              </VTab>
              <VTab value="reconciliation">
                <VIcon icon="lucide:refresh-cw" start />
                Data Reconciliation
              </VTab>
            </VTabs>

            <VDivider />

            <VWindow v-model="activeStep" class="pa-6">

              <!-- ============================================================
                   STEP 1 – ASSIGN USER
                   ============================================================ -->
              <VWindowItem value="user">
                <VRow>
                  <VCol cols="12" md="7">
                    <p class="text-body-large mb-4 text-medium-emphasis">
                      All unassigned policies will be linked to the recommended user's branch and account.
                      The recommendation is based on commission agreement configuration, admin status, and brokerage match.
                    </p>

                    <!-- Loading skeleton -->
                    <template v-if="loadingRecommendation">
                      <VSkeletonLoader type="card" class="mb-4" />
                    </template>

                    <!-- Recommendation card -->
                    <template v-else-if="recommendation">
                      <!-- Confirmed state -->
                      <VAlert
                        v-if="userConfirmed"
                        type="success"
                        variant="tonal"
                        rounded="lg"
                        class="mb-4"
                      >
                        <div class="d-flex align-center justify-space-between flex-wrap gap-2">
                          <div>
                            <strong>{{ confirmedUser.full_name || confirmedUser.email }}</strong>
                            <span class="text-body-medium ml-2 text-medium-emphasis">{{ confirmedUser.email }}</span>
                            <div class="text-body-medium text-medium-emphasis mt-1">
                              {{ confirmedUser.brokerage_name }} &mdash; {{ confirmedUser.branch_name || 'No branch' }}
                            </div>
                          </div>
                          <div class="d-flex align-center gap-2">
                            <VChip color="success" size="small" prepend-icon="lucide:check">Confirmed</VChip>
                            <VBtn size="small" variant="text" @click="userConfirmed = false">Change</VBtn>
                          </div>
                        </div>
                      </VAlert>

                      <!-- Recommendation display -->
                      <template v-else>
                        <VCard
                          v-if="!showUserSelector"
                          variant="outlined"
                          rounded="lg"
                          class="mb-4"
                          color="primary"
                        >
                          <VCardItem>
                            <template #prepend>
                              <VAvatar color="primary" variant="tonal" size="48">
                                <VIcon icon="lucide:user" />
                              </VAvatar>
                            </template>
                            <VCardTitle>
                              {{ recommendation.full_name || recommendation.email }}
                            </VCardTitle>
                            <VCardSubtitle>{{ recommendation.email }}</VCardSubtitle>
                            <template #append>
                              <VChip color="primary" size="small" class="font-weight-bold">
                                Score: {{ recommendation.score }}
                              </VChip>
                            </template>
                          </VCardItem>
                          <VCardText>
                            <div class="d-flex flex-wrap gap-2 mb-3">
                              <VChip
                                v-for="reason in recommendation.reasons"
                                :key="reason"
                                size="small"
                                prepend-icon="lucide:check"
                                color="success"
                                variant="tonal"
                              >
                                {{ reason }}
                              </VChip>
                            </div>
                            <div class="text-body-medium text-medium-emphasis">
                              <VIcon icon="lucide:building" size="14" class="mr-1" />
                              {{ recommendation.brokerage_name || '—' }}
                              &nbsp;&mdash;&nbsp;
                              <VIcon icon="lucide:git-branch" size="14" class="mr-1" />
                              {{ recommendation.branch_name || 'No branch assigned' }}
                            </div>
                          </VCardText>
                          <VCardActions>
                            <VBtn
                              color="primary"
                              variant="flat"
                              prepend-icon="lucide:check"
                              @click="confirmUser(recommendation)"
                            >
                              Use this user
                            </VBtn>
                            <VBtn
                              variant="text"
                              @click="showUserSelector = true"
                            >
                              Choose different user
                            </VBtn>
                          </VCardActions>
                        </VCard>

                        <!-- Manual user selector (shown when "Choose different") -->
                        <VCard v-else variant="outlined" rounded="lg" class="mb-4">
                          <VCardText>
                            <p class="text-body-medium mb-3 text-medium-emphasis">Select a different user:</p>
                            <VTable density="compact">
                              <thead>
                                <tr>
                                  <th>User</th>
                                  <th>Brokerage</th>
                                  <th>Branch</th>
                                  <th>Score</th>
                                  <th></th>
                                </tr>
                              </thead>
                              <tbody>
                                <tr
                                  v-for="candidate in allCandidates"
                                  :key="candidate.id"
                                  :class="{ 'bg-primary-lighten': candidate === confirmedUser }"
                                >
                                  <td>
                                    <div class="font-weight-medium">{{ candidate.full_name || candidate.email }}</div>
                                    <div class="text-body-small text-medium-emphasis">{{ candidate.email }}</div>
                                  </td>
                                  <td>{{ candidate.brokerage_name || '—' }}</td>
                                  <td>{{ candidate.branch_name || '—' }}</td>
                                  <td>
                                    <VChip size="x-small" :color="candidate.score > 30 ? 'primary' : 'default'">
                                      {{ candidate.score }}
                                    </VChip>
                                  </td>
                                  <td>
                                    <VBtn size="small" variant="tonal" @click="confirmUser(candidate)">Select</VBtn>
                                  </td>
                                </tr>
                              </tbody>
                            </VTable>
                            <VBtn size="small" variant="text" class="mt-2" @click="showUserSelector = false">
                              Cancel
                            </VBtn>
                          </VCardText>
                        </VCard>
                      </template>
                    </template>

                    <!-- Run options -->
                    <template v-if="userConfirmed">
                      <VCheckbox
                        v-model="userStep.dryRun"
                        label="Dry run (preview only, no DB changes)"
                        density="compact"
                        class="mb-2"
                      />
                      <VCheckbox
                        v-model="userStep.overwrite"
                        label="Overwrite existing assignments"
                        density="compact"
                        class="mb-4"
                      />
                      <VBtn
                        color="primary"
                        :loading="userStep.loading"
                        prepend-icon="lucide:play"
                        @click="runAssignUser"
                      >
                        {{ userStep.dryRun ? 'Preview Changes' : 'Apply Assignment' }}
                      </VBtn>
                    </template>

                    <!-- Result -->
                    <VAlert
                      v-if="userStep.result"
                      :type="userStep.dryRun ? 'info' : 'success'"
                      variant="tonal"
                      class="mt-4"
                      rounded="lg"
                    >
                      <div class="font-weight-bold mb-1">
                        {{ userStep.result.dry_run ? 'Dry run result' : 'Applied successfully' }}
                      </div>
                      <div>Policies evaluated: <strong>{{ userStep.result.policies_evaluated }}</strong></div>
                      <div>branch_id updated: <strong>{{ userStep.result.branch_id_updated }}</strong></div>
                      <div>writing_user_id updated: <strong>{{ userStep.result.writing_user_id_updated }}</strong></div>
                    </VAlert>

                    <VAlert v-if="userStep.error" type="error" variant="tonal" class="mt-3" rounded="lg">
                      {{ userStep.error }}
                    </VAlert>
                  </VCol>
                </VRow>
              </VWindowItem>

              <!-- ============================================================
                   STEP 2 – REVIEW AGREEMENTS
                   ============================================================ -->
              <VWindowItem value="agreements">
                <p class="text-body-large mb-4 text-medium-emphasis">
                  Review how each insurer + line-of-business combination will be matched to a commission agreement.
                  You can override the proposed agreement per row before applying.
                </p>

                <div class="d-flex align-center gap-3 mb-4">
                  <VBtn
                    variant="tonal"
                    prepend-icon="lucide:refresh-cw"
                    :loading="loadingPreview"
                    @click="loadAgreementPreview"
                  >
                    Refresh Preview
                  </VBtn>
                  <VTextField
                    v-model="agreementFilter"
                    density="compact"
                    placeholder="Filter by insurer or LOB…"
                    prepend-inner-icon="lucide:search"
                    clearable
                    hide-details
                    style="max-width:280px"
                  />
                  <VSpacer />
                  <div class="d-flex align-center gap-2 text-body-medium text-medium-emphasis">
                    <VChip size="x-small" color="success" variant="tonal">agreement</VChip>
                    <span>= formal agreement found</span>
                    <VChip size="x-small" color="warning" variant="tonal">policy_rate</VChip>
                    <span>= avg from existing policies</span>
                    <VChip size="x-small" color="default" variant="tonal">no_data</VChip>
                    <span>= no rate available</span>
                  </div>
                </div>

                <VSkeletonLoader v-if="loadingPreview" type="table-row@6" />

                <VTable v-else-if="filteredPreviewRows.length" fixed-header density="compact" class="rounded-lg border">
                  <thead>
                    <tr>
                      <th>Insurance Company</th>
                      <th>Line of Business</th>
                      <th class="text-center">Policies</th>
                      <th class="text-center">Match</th>
                      <th class="text-right">Rate %</th>
                      <th style="min-width:260px">Agreement Override</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="row in filteredPreviewRows" :key="`${row.insurance_company_id}-${row.line_of_business_id}`">
                      <td>{{ row.insurance_company_name }}</td>
                      <td>{{ row.line_of_business_name }}</td>
                      <td class="text-center">{{ row.policy_count }}</td>
                      <td class="text-center">
                        <VChip
                          size="x-small"
                          :color="matchTypeColor(row.match_type)"
                          variant="tonal"
                        >
                          {{ row.match_type }}
                        </VChip>
                      </td>
                      <td class="text-right">
                        {{ row.proposed_rate != null ? (row.proposed_rate * 100).toFixed(2) + '%' : '—' }}
                      </td>
                      <td>
                        <VSelect
                          v-model="agreementOverrides[`${row.insurance_company_id}-${row.line_of_business_id}`]"
                          :items="agreementSelectItems(row)"
                          item-title="label"
                          item-value="id"
                          density="compact"
                          hide-details
                          clearable
                          :placeholder="row.proposed_agreement_label || 'Auto (no agreement)'"
                          style="min-width:220px"
                        />
                      </td>
                    </tr>
                  </tbody>
                </VTable>

                <VAlert v-else-if="!loadingPreview" type="info" variant="tonal" rounded="lg">
                  No data — click Refresh Preview to load.
                </VAlert>

                <div v-if="filteredPreviewRows.length" class="d-flex align-center gap-3 mt-4">
                  <VCheckbox
                    v-model="agreementStep.dryRun"
                    label="Dry run"
                    density="compact"
                    hide-details
                  />
                  <VBtn
                    color="primary"
                    :loading="agreementStep.loading"
                    prepend-icon="lucide:play"
                    @click="runAssignAgreements"
                  >
                    {{ agreementStep.dryRun ? 'Preview' : 'Apply Agreements' }}
                  </VBtn>
                </div>

                <VAlert
                  v-if="agreementStep.result"
                  :type="agreementStep.dryRun ? 'info' : 'success'"
                  variant="tonal"
                  class="mt-4"
                  rounded="lg"
                >
                  <div class="font-weight-bold mb-1">{{ agreementStep.result.dry_run ? 'Dry run result' : 'Applied' }}</div>
                  <div>Policies matched: <strong>{{ agreementStep.result.policies?.matched }}</strong> / unmatched: {{ agreementStep.result.policies?.unmatched }}</div>
                  <div>Events matched: <strong>{{ agreementStep.result.events?.matched }}</strong> / unmatched: {{ agreementStep.result.events?.unmatched }}</div>
                </VAlert>

                <VAlert v-if="agreementStep.error" type="error" variant="tonal" class="mt-3" rounded="lg">
                  {{ agreementStep.error }}
                </VAlert>
              </VWindowItem>

              <!-- ============================================================
                   STEP 3 – RECALCULATE COMMISSIONS
                   ============================================================ -->
              <VWindowItem value="commissions">
                <p class="text-body-large mb-4 text-medium-emphasis">
                  Run the commission calculator on all events that do not yet have a commission_calculation record.
                </p>
                <VCheckbox v-model="commissionStep.dryRun" label="Dry run" density="compact" class="mb-4" hide-details />
                <VBtn
                  color="primary"
                  :loading="commissionStep.loading"
                  prepend-icon="lucide:calculator"
                  @click="runRecalculate"
                >
                  {{ commissionStep.dryRun ? 'Preview' : 'Recalculate Commissions' }}
                </VBtn>

                <VAlert
                  v-if="commissionStep.result"
                  :type="commissionStep.result.error_count > 0 ? 'warning' : (commissionStep.dryRun ? 'info' : 'success')"
                  variant="tonal"
                  class="mt-4"
                  rounded="lg"
                >
                  <div class="font-weight-bold mb-2">
                    {{ commissionStep.result.dry_run ? 'Dry run result' : 'Calculation complete' }}
                  </div>
                  <div>Events evaluated: <strong>{{ commissionStep.result.events_evaluated }}</strong></div>
                  <div>Calculated: <strong>{{ commissionStep.result.calculated }}</strong></div>
                  <div>Zero premium skipped: {{ commissionStep.result.skipped_zero_premium }}</div>
                  <div>Errors: {{ commissionStep.result.error_count }}</div>
                  <div v-if="!commissionStep.result.dry_run">
                    Total user commission: <strong>${{ commissionStep.result.total_user_commission?.toFixed(2) }}</strong>
                  </div>
                  <div v-if="commissionStep.result.errors?.length" class="mt-2">
                    <div class="font-weight-medium mb-1">First errors:</div>
                    <div v-for="e in commissionStep.result.errors" :key="e.event_id" class="text-body-small">
                      Event #{{ e.event_id }}: {{ e.error }}
                    </div>
                  </div>
                </VAlert>
                <VAlert v-if="commissionStep.error" type="error" variant="tonal" class="mt-3" rounded="lg">
                  {{ commissionStep.error }}
                </VAlert>
              </VWindowItem>

              <!-- ============================================================
                   RUN ALL
                   ============================================================ -->
              <VWindowItem value="run-all">
                <p class="text-body-large mb-4 text-medium-emphasis">
                  Execute all three steps in sequence using the recommended user and your agreement overrides from Step 2.
                </p>

                <VAlert
                  v-if="!userConfirmed"
                  type="warning"
                  variant="tonal"
                  rounded="lg"
                  class="mb-4"
                >
                  Go to <strong>Step 1</strong> and confirm a user before running all steps.
                </VAlert>

                <template v-else>
                  <VCard variant="outlined" rounded="lg" class="mb-4 pa-4">
                    <div class="text-body-medium mb-1 text-medium-emphasis font-weight-medium">Target user</div>
                    <div class="font-weight-bold">{{ confirmedUser.full_name || confirmedUser.email }}</div>
                    <div class="text-body-medium text-medium-emphasis">
                      {{ confirmedUser.brokerage_name }} &mdash; {{ confirmedUser.branch_name }}
                    </div>
                  </VCard>

                  <div class="d-flex flex-wrap align-center gap-4 mb-4">
                    <VCheckbox v-model="runAll.dryRun" label="Dry run" density="compact" hide-details />
                    <VCheckbox v-model="runAll.overwrite" label="Overwrite existing assignments" density="compact" hide-details />
                  </div>

                  <VBtn
                    color="primary"
                    size="large"
                    :loading="runAll.loading"
                    prepend-icon="lucide:zap"
                    @click="runAllSteps"
                  >
                    {{ runAll.dryRun ? 'Preview all steps' : 'Run all steps' }}
                  </VBtn>
                </template>

                <!-- Run all result -->
                <template v-if="runAll.result">
                  <VDivider class="my-4" />
                  <h6 class="text-headline-small mb-3">Results</h6>

                  <!-- Step cards -->
                  <VRow>
                    <VCol v-for="(step, key) in runAll.result.steps" :key="key" cols="12" md="4">
                      <VCard variant="tonal" color="primary" rounded="lg">
                        <VCardTitle class="text-label-large pt-3 text-capitalize">
                          {{ stepLabel(key) }}
                        </VCardTitle>
                        <VCardText>
                          <div v-for="(val, k) in step" :key="String(k)" class="text-body-medium">
                            <template v-if="typeof val !== 'object'">
                              <span class="text-medium-emphasis">{{ String(k).replace(/_/g, ' ') }}:</span>
                              <strong class="ml-1">{{ val }}</strong>
                            </template>
                          </div>
                        </VCardText>
                      </VCard>
                    </VCol>
                  </VRow>

                  <!-- Final status -->
                  <VAlert
                    :type="runAll.result.final_status?.all_complete ? 'success' : 'warning'"
                    variant="tonal"
                    class="mt-4"
                    rounded="lg"
                  >
                    <template v-if="runAll.result.final_status?.all_complete">
                      <strong>Migration complete!</strong> All policies and events are fully assigned.
                    </template>
                    <template v-else>
                      <strong>Gaps remain:</strong>
                      Policies missing branch: {{ runAll.result.final_status?.policies_null_branch }} &bull;
                      Missing writing user: {{ runAll.result.final_status?.policies_null_writing_user }} &bull;
                      Missing agreement: {{ runAll.result.final_status?.policies_null_agreement }} &bull;
                      Events no calc: {{ runAll.result.final_status?.events_no_calc }}
                    </template>
                  </VAlert>
                </template>

                <VAlert v-if="runAll.error" type="error" variant="tonal" class="mt-3" rounded="lg">
                  {{ runAll.error }}
                </VAlert>
              </VWindowItem>

              <!-- ============================================================
                   POLICY REVIEW – all policies grouped by insurer
                   ============================================================ -->
              <VWindowItem value="policy-review">
                <!-- Toolbar -->
                <div class="d-flex align-center flex-wrap gap-3 mb-4">
                  <VBtn
                    variant="tonal"
                    prepend-icon="lucide:refresh-cw"
                    :loading="policyReview.loading"
                    size="small"
                    @click="loadPolicies"
                  >
                    Refresh
                  </VBtn>
                  <VTextField
                    v-model="policyReview.search"
                    density="compact"
                    placeholder="Search policy #, client…"
                    prepend-inner-icon="lucide:search"
                    clearable
                    hide-details
                    style="max-width:260px"
                  />
                  <VSelect
                    v-model="policyReview.filterCompany"
                    :items="policyCompanyOptions"
                    item-title="label"
                    item-value="id"
                    density="compact"
                    placeholder="All companies"
                    clearable
                    hide-details
                    style="max-width:240px"
                  />
                  <VCheckbox
                    v-model="policyReview.mismatchOnly"
                    label="Mismatch only"
                    density="compact"
                    hide-details
                    color="warning"
                  />
                  <VSpacer />
                  <span class="text-body-medium text-medium-emphasis">
                    {{ filteredPolicies.length }} policies
                    <span v-if="policyMismatchCount > 0" class="text-warning ml-1">
                      · {{ policyMismatchCount }} mismatches
                    </span>
                  </span>
                </div>

                <!-- LOB save error -->
                <VAlert
                  v-if="lobError"
                  type="error"
                  variant="tonal"
                  closable
                  class="mb-3"
                  @click:close="lobError = null"
                >
                  {{ lobError }}
                </VAlert>

                <!-- Bulk action toolbar -->
                <Transition name="slide-y-transition">
                  <VCard
                    v-if="selectedPolicies.size > 0"
                    class="mb-4 pa-3"
                    color="primary"
                    variant="tonal"
                    rounded="lg"
                  >
                    <div class="d-flex align-center flex-wrap gap-3">
                      <VChip color="primary" variant="flat">{{ selectedPolicies.size }} selected</VChip>

                      <VDivider vertical />

                      <!-- Bulk LOB -->
                      <VSelect
                        v-model="bulkLob"
                        :items="bulkLobItems"
                        item-title="name"
                        item-value="id"
                        density="compact"
                        placeholder="Set LOB for all…"
                        hide-details
                        clearable
                        style="max-width:200px"
                      />
                      <VBtn
                        :disabled="!bulkLob"
                        :loading="bulkSaving"
                        size="small"
                        color="primary"
                        variant="flat"
                        prepend-icon="lucide:check"
                        @click="applyBulkLob"
                      >
                        Apply LOB
                      </VBtn>

                      <VDivider vertical />

                      <!-- Bulk Agreement (single-company only) -->
                      <VTooltip :disabled="!!bulkSameCompany" text="Select policies from one company to bulk-assign agreements">
                        <template #activator="{ props }">
                          <div v-bind="props" class="d-flex align-center gap-2">
                            <VSelect
                              v-model="bulkAgreement"
                              :items="bulkAgreementItems"
                              item-title="label"
                              item-value="id"
                              density="compact"
                              placeholder="Set agreement…"
                              hide-details
                              clearable
                              :disabled="!bulkSameCompany"
                              style="max-width:320px"
                            />
                            <VBtn
                              :disabled="!bulkAgreement || !bulkSameCompany"
                              :loading="bulkSaving"
                              size="small"
                              color="success"
                              variant="flat"
                              prepend-icon="lucide:check"
                              @click="applyBulkAgreement"
                            >
                              Apply Agreement
                            </VBtn>
                          </div>
                        </template>
                      </VTooltip>

                      <!-- Apply Both -->
                      <VBtn
                        v-if="bulkLob && bulkAgreement && bulkSameCompany"
                        :loading="bulkSaving"
                        size="small"
                        color="primary"
                        variant="flat"
                        prepend-icon="lucide:zap"
                        @click="applyBulkBoth"
                      >
                        Apply Both
                      </VBtn>

                      <VSpacer />
                      <VBtn size="small" variant="text" @click="selectedPolicies = new Set(); bulkError = null">
                        Clear
                      </VBtn>
                    </div>
                    <div v-if="bulkError" class="px-3 pb-2">
                      <VAlert type="error" variant="tonal" density="compact" closable @click:close="bulkError = null">
                        {{ bulkError }}
                      </VAlert>
                    </div>
                  </VCard>
                </Transition>

                <VSkeletonLoader v-if="policyReview.loading" type="table-row@8" />

                <template v-else-if="groupedPolicies.length">
                  <div
                    v-for="group in groupedPolicies"
                    :key="group.company_id"
                    class="mb-6"
                  >
                    <!-- Group header -->
                    <div
                      class="d-flex align-center gap-2 px-3 py-2 rounded-t-lg"
                      style="background: rgba(var(--v-theme-primary), 0.08)"
                    >
                      <!-- Select-all checkbox for this group -->
                      <VCheckbox
                        :model-value="isGroupAllSelected(group)"
                        :indeterminate="isGroupPartialSelected(group)"
                        density="compact"
                        hide-details
                        color="primary"
                        style="flex:0 0 auto"
                        @update:modelValue="toggleGroupSelection(group)"
                        @click.stop
                      />
                      <div
                        class="d-flex align-center gap-2 flex-grow-1"
                        style="cursor:pointer"
                        @click="toggleGroup(group.company_id)"
                      >
                      <VIcon
                        :icon="collapsedGroups.has(group.company_id) ? 'lucide:chevron-right' : 'lucide:chevron-down'"
                        size="18"
                      />
                      <span class="font-weight-bold text-body-large">{{ group.company_name }}</span>
                      <VChip size="x-small">{{ group.policies.length }} policies</VChip>
                      <VChip v-if="group.noAgreementCount > 0" size="x-small" color="error" variant="tonal">
                        {{ group.noAgreementCount }} no agreement
                      </VChip>
                      <VChip v-if="group.mismatchCount > 0" size="x-small" color="warning" variant="tonal">
                        {{ group.mismatchCount }} LOB mismatch
                      </VChip>
                      <!-- Agreement count for this company -->
                        <VSpacer />
                        <span class="text-body-small text-medium-emphasis">
                          {{ group.agreementCount }} agreement{{ group.agreementCount !== 1 ? 's' : '' }} available
                        </span>
                      </div>
                    </div>

                    <VTable
                      v-if="!collapsedGroups.has(group.company_id)"
                      density="compact"
                      class="rounded-b-lg border border-t-0"
                    >
                      <thead>
                        <tr>
                          <th style="width:40px; padding-right:0"></th>
                          <th style="min-width:120px">Policy #</th>
                          <th style="min-width:160px">Client</th>
                          <th>LOB</th>
                          <th class="text-right" style="min-width:90px">Premium</th>
                          <th>Start</th>
                          <th>Expiry</th>
                          <th style="min-width:320px">Commission Agreement</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr
                          v-for="pol in group.policies"
                          :key="pol.policy_id"
                          :class="pol.suspected_mismatch ? 'bg-warning-subtle' : ''"
                        >
                          <td style="padding-right:0">
                            <VCheckbox
                              :model-value="selectedPolicies.has(pol.policy_id)"
                              density="compact"
                              hide-details
                              color="primary"
                              @update:modelValue="togglePolicySelection(pol.policy_id)"
                            />
                          </td>
                          <td class="font-weight-medium text-no-wrap">{{ pol.policy_number }}</td>
                          <td>
                            <div class="text-body-medium">{{ pol.client_name }}</div>
                            <div class="text-body-small text-medium-emphasis">{{ pol.client_code }}</div>
                          </td>
                          <td>
                            <!-- LOB display + inline change -->
                            <div class="d-flex align-center gap-1">
                              <VSelect
                                v-model="lobEdits[pol.policy_id]"
                                :items="lobsForPolicy(pol)"
                                item-title="name"
                                item-value="id"
                                density="compact"
                                hide-details
                                variant="plain"
                                :style="pol.suspected_mismatch ? 'color: rgb(var(--v-theme-warning))' : ''"
                                style="min-width:130px; max-width:170px"
                              />
                              <VBtn
                                v-if="Number(lobEdits[pol.policy_id]) !== Number(pol.line_of_business_id)"
                                size="x-small"
                                color="primary"
                                variant="flat"
                                icon="lucide:check"
                                :loading="lobSaving[pol.policy_id]"
                                @click="saveLobChange(pol)"
                              />
                              <VIcon
                                v-else-if="lobSaved[pol.policy_id]"
                                icon="lucide:check-circle"
                                color="success"
                                size="18"
                              />
                            </div>
                          </td>
                          <td class="text-right text-no-wrap">
                            {{ pol.premium != null ? '$' + pol.premium.toLocaleString('en-CA', {minimumFractionDigits:2, maximumFractionDigits:2}) : '—' }}
                          </td>
                          <td class="text-no-wrap text-body-small">{{ pol.start_date || '—' }}</td>
                          <td class="text-no-wrap text-body-small">{{ pol.expiry_date || '—' }}</td>
                          <td>
                            <div class="d-flex align-center gap-1">
                              <VSelect
                                v-model="agreementEdits[pol.policy_id]"
                                :items="agreementItemsFor(pol)"
                                item-title="label"
                                item-value="id"
                                density="compact"
                                hide-details
                                clearable
                                :placeholder="pol.company_agreements.length ? 'Pick agreement…' : 'No agreements for this insurer'"
                                :disabled="pol.company_agreements.length === 0"
                                style="min-width:260px"
                                @update:modelValue="val => onAgreementSelected(pol, val)"
                              />
                              <!-- Saving spinner -->
                              <VProgressCircular
                                v-if="agreementSaving[pol.policy_id]"
                                indeterminate
                                size="18"
                                width="2"
                                color="primary"
                              />
                              <!-- Saved tick -->
                              <VIcon
                                v-else-if="agreementSaved[pol.policy_id]"
                                icon="lucide:check-circle"
                                color="success"
                                size="18"
                              />
                              <!-- No agreement warning -->
                              <VIcon
                                v-else-if="!pol.commission_agreement_id && pol.company_agreements.length > 0"
                                icon="lucide:alert-circle"
                                color="error"
                                size="18"
                              />
                            </div>
                          </td>
                        </tr>
                      </tbody>
                    </VTable>
                  </div>
                </template>

                <VAlert v-else-if="!policyReview.loading" type="info" variant="tonal" rounded="lg">
                  No policies found.
                </VAlert>
              </VWindowItem>

              <!-- ============================================================
                   DATA RECONCILIATION TAB
                   ============================================================ -->
              <VWindowItem value="reconciliation">
                <div class="d-flex align-center gap-3 mb-4">
                  <VIcon icon="lucide:refresh-cw" color="primary" />
                  <div>
                    <div class="text-body-large font-weight-semibold">Data Reconciliation</div>
                    <div class="text-body-medium text-medium-emphasis">
                      Backfills missing event fields, sets transaction categories, syncs policy status, and recalculates commissions.
                      Run a dry run first to preview before/after totals and any commission drift.
                    </div>
                  </div>
                </div>

                <VCard variant="outlined" rounded="lg" class="mb-5">
                  <VCardText class="d-flex align-center justify-space-between flex-wrap gap-4">
                    <div class="d-flex align-center gap-6 flex-wrap">
                      <VSwitch
                        v-model="reconciliation.dryRun"
                        color="warning"
                        label="Dry Run (preview only — no changes saved)"
                        hide-details
                      />
                    </div>
                    <VBtn
                      :color="reconciliation.dryRun ? 'warning' : 'primary'"
                      :loading="reconciliation.loading"
                      :prepend-icon="reconciliation.dryRun ? 'lucide:eye' : 'lucide:play'"
                      @click="runReconciliation"
                    >
                      {{ reconciliation.dryRun ? 'Preview (Dry Run)' : 'Run Reconciliation' }}
                    </VBtn>
                  </VCardText>
                </VCard>

                <VAlert v-if="reconciliation.error" type="error" variant="tonal" rounded="lg" class="mb-4" closable @click:close="reconciliation.error = null">
                  {{ reconciliation.error }}
                </VAlert>

                <template v-if="reconciliation.result">
                  <VAlert
                    :type="reconciliation.dryRun ? 'info' : 'success'"
                    variant="tonal"
                    rounded="lg"
                    class="mb-5"
                  >
                    {{ reconciliation.dryRun ? 'Dry run complete — no data was changed.' : 'Reconciliation applied successfully.' }}
                  </VAlert>

                  <!-- Before / After Totals -->
                  <VRow class="mb-5">
                    <VCol cols="12" sm="4">
                      <VCard variant="tonal" color="secondary" rounded="lg">
                        <VCardText class="text-center">
                          <div class="text-body-small text-medium-emphasis mb-1">Total Premium (events)</div>
                          <div class="text-headline-small font-weight-bold">${{ fmtNum(reconciliation.result.totals.premium_before) }}</div>
                          <div class="text-body-medium text-medium-emphasis mt-1">unchanged</div>
                        </VCardText>
                      </VCard>
                    </VCol>
                    <VCol cols="12" sm="4">
                      <VCard variant="tonal" color="primary" rounded="lg">
                        <VCardText class="text-center">
                          <div class="text-body-small text-medium-emphasis mb-1">Commission Before</div>
                          <div class="text-headline-small font-weight-bold">${{ fmtNum(reconciliation.result.totals.commission_before) }}</div>
                          <div class="text-body-medium text-medium-emphasis mt-1">current agent share (all events)</div>
                        </VCardText>
                      </VCard>
                    </VCol>
                    <VCol cols="12" sm="4">
                      <VCard variant="tonal" :color="reconciliation.result.dry_run ? (reconciliation.result.totals.commission_delta !== 0 ? 'warning' : 'success') : (reconciliation.result.totals.commission_delta !== 0 ? 'warning' : 'success')" rounded="lg">
                        <VCardText class="text-center">
                          <div class="text-body-small text-medium-emphasis mb-1">Commission After</div>
                          <div class="text-headline-small font-weight-bold">${{ fmtNum(reconciliation.result.totals.commission_after) }}</div>
                          <div class="text-body-medium mt-1" :class="reconciliation.result.totals.commission_delta > 0 ? 'text-warning' : (reconciliation.result.totals.commission_delta < 0 ? 'text-error' : 'text-success')">
                            {{ reconciliation.result.totals.commission_delta >= 0 ? '+' : '' }}${{ fmtNum(reconciliation.result.totals.commission_delta) }}
                            {{ reconciliation.result.dry_run ? '(projected)' : 'drift' }}
                          </div>
                        </VCardText>
                      </VCard>
                    </VCol>
                  </VRow>

                  <!-- Dry run info note -->
                  <VAlert v-if="reconciliation.result.dry_run && step7info" :type="reconciliation.result.totals.commission_delta !== 0 ? 'warning' : 'success'" variant="tonal" rounded="lg" class="mb-4">
                    <div class="font-weight-semibold mb-1">
                      {{ reconciliation.result.totals.commission_delta !== 0 ? 'Commission drift detected' : 'No commission drift' }}
                    </div>
                    <div class="text-body-medium">
                      <strong>{{ step7info.events_evaluated }}</strong> events will receive a new commission calculation.
                      Their current agent commission total is <strong>${{ fmtNum(step7info.current_commission_on_targets) }}</strong>.
                      After recalculation using the configured commission structures, the projected total is <strong>${{ fmtNum(step7info.calculated_user_commission) }}</strong>
                      (delta: <strong>{{ reconciliation.result.totals.commission_delta >= 0 ? '+' : '' }}${{ fmtNum(reconciliation.result.totals.commission_delta) }}</strong>).
                      These numbers are exact — calculated using the real commission calculator in a rollback-safe transaction.
                      <span v-if="step7info.savepoint_backfilled > 0" class="d-block mt-1 text-medium-emphasis">
                        <VIcon icon="lucide:info" size="13" class="me-1" />
                        {{ step7info.savepoint_backfilled }} events had missing fields (LOB / company / agreement / branch / user) filled from their parent policy inside the preview — these will also be fixed by running Steps 1–4 live.
                      </span>
                      <span v-if="step7info.error_count > 0" class="d-block mt-1 text-error">
                        <VIcon icon="lucide:alert-circle" size="13" class="me-1" />
                        {{ step7info.error_count }} events could not be calculated (see step detail below).
                      </span>
                    </div>
                  </VAlert>

                  <!-- Drift table -->
                  <template v-if="reconciliationDrift.length > 0">
                    <div class="text-label-large font-weight-semibold mb-2 d-flex align-center gap-2">
                      <VIcon icon="lucide:alert-triangle" color="warning" size="16" />
                      Commission Drift Detected ({{ reconciliationDrift.length }} policies)
                    </div>
                    <VTable density="compact" class="mb-5 rounded-lg border">
                      <thead>
                        <tr>
                          <th>Policy Number</th>
                          <th class="text-right">Before</th>
                          <th class="text-right">After</th>
                          <th class="text-right">Delta</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr v-for="d in reconciliationDrift" :key="d.policy_id">
                          <td>{{ d.policy_number }}</td>
                          <td class="text-right">${{ fmtNum(d.commission_before) }}</td>
                          <td class="text-right">${{ fmtNum(d.commission_after) }}</td>
                          <td class="text-right" :class="d.delta < 0 ? 'text-error' : 'text-warning'">
                            {{ d.delta >= 0 ? '+' : '' }}${{ fmtNum(d.delta) }}
                          </td>
                        </tr>
                      </tbody>
                    </VTable>
                  </template>

                  <!-- Step details -->
                  <div class="text-label-large font-weight-semibold mb-3">Step Details</div>
                  <VExpansionPanels variant="accordion" class="rounded-lg border">
                    <VExpansionPanel
                      v-for="step in reconciliation.result.steps"
                      :key="step.step"
                    >
                      <VExpansionPanelTitle class="font-weight-medium">
                        <VIcon icon="lucide:check-circle" size="16" color="success" class="mr-2" />
                        Step {{ step.step }}: {{ step.name }}
                      </VExpansionPanelTitle>
                      <VExpansionPanelText>
                        <pre class="text-body-medium text-medium-emphasis" style="white-space: pre-wrap; word-break: break-word;">{{ JSON.stringify(step, null, 2) }}</pre>
                      </VExpansionPanelText>
                    </VExpansionPanel>
                  </VExpansionPanels>
                </template>
              </VWindowItem>

            </VWindow>
          </VCardText>
        </VCard>
      </VCol>
    </VRow>
  </VContainer>
</template>

<script setup lang="ts">

import { ref, computed, onMounted } from 'vue'
import axios from 'axios'

// ── State ───────────────────────────────────────────────────────────────────

const API = import.meta.env.VITE_API_URL || ''

// Policy review
const policyReview = ref({
  loading: false,
  search: '',
  filterCompany: null,
  mismatchOnly: false,
})
const allPolicies = ref<any[]>([])
const availableLobs = ref<any[]>([])
const lobEdits = ref<Record<string,any>>({})          // policy_id -> lob_id (always Number)
const lobSaving = ref<Record<string,any>>({})         // policy_id -> bool
const lobSaved = ref<Record<string,any>>({})          // policy_id -> bool (flash indicator)
const lobError = ref<any>(null)        // error string to show in tab
const agreementEdits = ref<Record<string,any>>({})    // policy_id -> agreement_id
const agreementSaving = ref<Record<string,any>>({})   // policy_id -> bool
const agreementSaved = ref<Record<string,any>>({})    // policy_id -> bool (flash indicator)
const collapsedGroups = ref<Set<any>>(new Set())

// Multiselect
const selectedPolicies = ref<Set<any>>(new Set())  // set of policy_ids
const bulkLob = ref<any>(null)
const bulkAgreement = ref<any>(null)
const bulkSaving = ref(false)
const bulkError = ref<any>(null)

const activeStep = ref('user')
const status = ref<any>(null)

// User step
const loadingRecommendation = ref(false)
const recommendation = ref<any>(null)
const allCandidates = ref<any[]>([])
const showUserSelector = ref(false)
const userConfirmed = ref(false)
const confirmedUser = ref<any>(null)
const userStep = ref<Record<string,any>>({ dryRun: true, overwrite: false, loading: false, result: null, error: null })

// Agreement step
const loadingPreview = ref(false)
const previewRows = ref<any[]>([])
const agreementFilter = ref('')
const agreementOverrides = ref<Record<string,any>>({})   // key: `${ic_id}-${lob_id}`, value: agreement_id or null
const agreementStep = ref<Record<string,any>>({ dryRun: true, loading: false, result: null, error: null })

// Commission step
const commissionStep = ref<Record<string,any>>({ dryRun: true, loading: false, result: null, error: null })

// Run all
const runAll = ref<Record<string,any>>({ dryRun: true, overwrite: false, loading: false, result: null, error: null })

// Data Reconciliation
const reconciliation = ref<Record<string,any>>({ dryRun: true, loading: false, result: null, error: null })

// ── Lifecycle ────────────────────────────────────────────────────────────────

onMounted(async () => {
  await Promise.all([fetchStatus(), fetchRecommendation(), loadAgreementPreview(), loadPolicies(), loadLobs()])
})

// ── Computed ─────────────────────────────────────────────────────────────────

const policyMismatchCount = computed(() =>
  allPolicies.value.filter(p => p.suspected_mismatch).length
)

const reconciliationDrift = computed(() => {
  const steps = reconciliation.value.result?.steps || []
  const step7 = steps.find((s: any) => s.step === 7)
  return step7?.drift_policies || []
})

const step7info = computed(() => {
  const steps = reconciliation.value.result?.steps || []
  return steps.find((s: any) => s.step === 7) || null
})

const filteredPolicies = computed(() => {
  let rows = allPolicies.value
  if (policyReview.value.mismatchOnly) rows = rows.filter(r => r.suspected_mismatch)
  if (policyReview.value.filterCompany) rows = rows.filter(r => r.insurance_company_id === policyReview.value.filterCompany)
  const q = (policyReview.value.search || '').toLowerCase()
  if (q) rows = rows.filter(r =>
    (r.policy_number || '').toLowerCase().includes(q) ||
    (r.client_name || '').toLowerCase().includes(q) ||
    (r.insurance_company_name || '').toLowerCase().includes(q) ||
    (r.line_of_business_name || '').toLowerCase().includes(q)
  )
  return rows
})

const groupedPolicies = computed(() => {
  const map = new Map()
  for (const pol of filteredPolicies.value) {
    const key = pol.insurance_company_id ?? 0
    if (!map.has(key)) {
      map.set(key, {
        company_id: key,
        company_name: pol.insurance_company_name,
        policies: [],
        mismatchCount: 0,
        noAgreementCount: 0,
        agreementCount: pol.company_agreements?.length ?? 0,
      })
    }
    const g = map.get(key)
    g.policies.push(pol)
    if (pol.suspected_mismatch) g.mismatchCount++
    if (!pol.commission_agreement_id) g.noAgreementCount++
    if ((pol.company_agreements?.length ?? 0) > g.agreementCount)
      g.agreementCount = pol.company_agreements.length
  }
  // Sort groups: no-agreement first, then by name
  return [...map.values()].sort((a, b) => {
    if (b.noAgreementCount !== a.noAgreementCount) return b.noAgreementCount - a.noAgreementCount
    return a.company_name.localeCompare(b.company_name)
  })
})

const policyCompanyOptions = computed(() => {
  const seen = new Map()
  for (const p of allPolicies.value) {
    if (!seen.has(p.insurance_company_id)) {
      seen.set(p.insurance_company_id, { id: p.insurance_company_id, label: p.insurance_company_name })
    }
  }
  return [...seen.values()].sort((a, b) => a.label.localeCompare(b.label))
})

const filteredPreviewRows = computed(() => {
  const q = (agreementFilter.value || '').toLowerCase()
  if (!q) return previewRows.value
  return previewRows.value.filter(r =>
    r.insurance_company_name.toLowerCase().includes(q) ||
    r.line_of_business_name.toLowerCase().includes(q)
  )
})

const selectedPolicyObjs = computed(() =>
  allPolicies.value.filter(p => selectedPolicies.value.has(p.policy_id))
)

// If all selected policies belong to the same company, return that company_id; else null
const bulkSameCompany = computed(() => {
  const objs = selectedPolicyObjs.value
  if (objs.length === 0) return null
  const firstId = objs[0].insurance_company_id
  return objs.every(p => p.insurance_company_id === firstId) ? firstId : null
})

const bulkAgreementItems = computed(() => {
  if (!bulkSameCompany.value) return []
  const agreements = selectedPolicyObjs.value[0]?.company_agreements || []
  const filtered = bulkLob.value
    ? agreements.filter((a: any) => a.line_of_business_id === bulkLob.value)
    : agreements
  return filtered.map((ag: any) => ({
    id: ag.id,
    label: `${ag.label}  —  ${ag.line_of_business_name}  ·  ${(ag.commission_rate * 100).toFixed(2)}%`,
  }))
})

// LOBs available for bulk — all LOBs (user picks target type regardless of whether
// agreements exist yet; agreements are a separate concern)
const bulkLobItems = computed(() => availableLobs.value)

// ── Helpers ──────────────────────────────────────────────────────────────────

function matchTypeColor(mt: any) {
  if (mt === 'agreement') return 'success'
  if (mt === 'policy_rate') return 'warning'
  return 'default'
}

function agreementSelectItems(row: any) {
  const items = row.available_agreements.map((a: any) => ({
    id: a.id,
    label: `${a.label} (${(a.commission_rate * 100).toFixed(2)}%)`,
  }))
  return items
}

function buildOverridesArray() {
  return Object.entries(agreementOverrides.value)
    .filter(([, v]) => v !== null && v !== undefined)
    .map(([key, agreement_id]) => {
      const [insurance_company_id, line_of_business_id] = key.split('-').map(Number)
      return { insurance_company_id, line_of_business_id, agreement_id }
    })
}

function agreementItemsFor(pol: any) {
  return (pol.company_agreements || []).map((ag: any) => ({
    id: ag.id,
    label: `${ag.label}  —  ${ag.line_of_business_name}  ·  ${(ag.commission_rate * 100).toFixed(2)}%${
      ag.transaction_types && ag.transaction_types !== 'All' ? '  [' + ag.transaction_types + ']' : ''
    }`,
  }))
}

// Return only LOBs for which this insurer has at least one agreement
function lobsForPolicy(pol: any) {
  const lobIds = new Set<any>((pol.company_agreements || []).map((a: any) => a.line_of_business_id))
  // Always include the policy's current LOB so the name displays correctly
  // even when no agreement exists for it
  if (pol.line_of_business_id) lobIds.add(pol.line_of_business_id)
  return availableLobs.value.filter(l => lobIds.has(l.id))
}

function isGroupAllSelected(group: any) {
  return group.policies.length > 0 && group.policies.every((p: any) => selectedPolicies.value.has(p.policy_id))
}

function isGroupPartialSelected(group: any) {
  return group.policies.some((p: any) => selectedPolicies.value.has(p.policy_id)) && !isGroupAllSelected(group)
}

function toggleGroupSelection(group: any) {
  const allSelected = isGroupAllSelected(group)
  const newSet = new Set(selectedPolicies.value)
  for (const p of group.policies) {
    if (allSelected) newSet.delete(p.policy_id)
    else newSet.add(p.policy_id)
  }
  selectedPolicies.value = newSet
}

function togglePolicySelection(policyId: any) {
  const newSet = new Set(selectedPolicies.value)
  if (newSet.has(policyId)) newSet.delete(policyId)
  else newSet.add(policyId)
  selectedPolicies.value = newSet
}

async function applyBulkLob() {
  if (!bulkLob.value || selectedPolicies.value.size === 0) return
  const pids = Array.from(selectedPolicies.value)  // snapshot before any async
  const lobId = Number(bulkLob.value)
  if (!lobId) return
  bulkSaving.value = true
  bulkError.value = null
  const errors = []
  for (const pid of pids) {
    try {
      await axios.patch(`${API}/api/migration/policy/${pid}/lob`, { line_of_business_id: lobId })
    } catch (e) {
      const err = e as any
      errors.push(`Policy ${pid}: ${err.response?.data?.error || err.message || 'failed'}`)
    }
  }
  bulkSaving.value = false
  if (errors.length) {
    bulkError.value = errors.join(' | ')
  } else {
    bulkLob.value = null
    bulkAgreement.value = null
    selectedPolicies.value = new Set()
    await loadPolicies()
    await fetchStatus()
  }
}

async function applyBulkAgreement() {
  if (!bulkAgreement.value || selectedPolicies.value.size === 0) return
  const pids = Array.from(selectedPolicies.value)  // snapshot before any async
  const agrId = Number(bulkAgreement.value)
  if (!agrId) return
  bulkSaving.value = true
  bulkError.value = null
  const errors = []
  for (const pid of pids) {
    try {
      await axios.patch(`${API}/api/migration/policy/${pid}/agreement`, { agreement_id: agrId })
    } catch (e) {
      const err = e as any
      errors.push(`Policy ${pid}: ${err.response?.data?.error || err.message || 'failed'}`)
    }
  }
  bulkSaving.value = false
  if (errors.length) {
    bulkError.value = errors.join(' | ')
  } else {
    bulkAgreement.value = null
    bulkLob.value = null
    selectedPolicies.value = new Set()
    await loadPolicies()
    await fetchStatus()
  }
}

watch(bulkLob, () => { bulkAgreement.value = null })

async function applyBulkBoth() {
  if (!bulkLob.value || !bulkAgreement.value || selectedPolicies.value.size === 0) return
  const pids = Array.from(selectedPolicies.value)
  const lobId = Number(bulkLob.value)
  const agrId = Number(bulkAgreement.value)
  if (!lobId || !agrId) return
  bulkSaving.value = true
  bulkError.value = null
  const errors = []
  for (const pid of pids) {
    try {
      await axios.patch(`${API}/api/migration/policy/${pid}/lob`, { line_of_business_id: lobId })
      await axios.patch(`${API}/api/migration/policy/${pid}/agreement`, { agreement_id: agrId })
    } catch (e) {
      const err = e as any
      errors.push(`Policy ${pid}: ${err.response?.data?.error || err.message || 'failed'}`)
    }
  }
  bulkSaving.value = false
  if (errors.length) {
    bulkError.value = errors.join(' | ')
  } else {
    bulkLob.value = null
    bulkAgreement.value = null
    selectedPolicies.value = new Set()
    await loadPolicies()
    await fetchStatus()
  }
}

async function onAgreementSelected(pol: any, agreementId: any) {
  // null means cleared
  const newId = agreementId ?? null
  if (newId === pol.commission_agreement_id) return
  agreementSaving.value[pol.policy_id] = true
  agreementSaved.value[pol.policy_id] = false
  try {
    await axios.patch(`${API}/api/migration/policy/${pol.policy_id}/agreement`, {
      agreement_id: newId,
    })
    // Update local row
    const idx = allPolicies.value.findIndex((p: any) => p.policy_id === pol.policy_id)
    if (idx !== -1) {
      const ag = (pol.company_agreements || []).find((a: any) => a.id === newId)
      allPolicies.value[idx] = {
        ...allPolicies.value[idx],
        commission_agreement_id: newId,
        commission_agreement_label: ag?.label ?? null,
      }
    }
    agreementSaved.value[pol.policy_id] = true
    setTimeout(() => { agreementSaved.value[pol.policy_id] = false }, 2000)
    await fetchStatus()
  } catch (e) {
    console.error('Failed to save agreement', e)
    // Revert edit
    agreementEdits.value[pol.policy_id] = pol.commission_agreement_id
  } finally {
    agreementSaving.value[pol.policy_id] = false
  }
}

function toggleGroup(companyId: any) {
  if (collapsedGroups.value.has(companyId)) {
    collapsedGroups.value.delete(companyId)
  } else {
    collapsedGroups.value.add(companyId)
  }
  // Trigger reactivity
  collapsedGroups.value = new Set(collapsedGroups.value)
}

function stepLabel(key: any) {
  const map: Record<string,string> = { assign_user: 'Assign User', assign_agreements: 'Assign Agreements', recalculate_commissions: 'Recalculate Commissions' }
  return map[key] || key
}

function confirmUser(user: any) {
  confirmedUser.value = user
  userConfirmed.value = true
  showUserSelector.value = false
}

// ── API Calls ─────────────────────────────────────────────────────────────────

async function loadLobs() {
  try {
    const r = await axios.get(`${API}/api/migration/lobs`)
    availableLobs.value = r.data
  } catch (e) {
    console.error('Failed to load LOBs', e)
  }
}

async function loadPolicies() {
  policyReview.value.loading = true
  try {
    const r = await axios.get(`${API}/api/migration/policies-by-company`)
    allPolicies.value = r.data
    // Seed both lob and agreement edits from current policy state
    const lobE: Record<string,any> = {}
    const agE: Record<string,any> = {}
    for (const p of r.data) {
      lobE[p.policy_id] = p.line_of_business_id   // guaranteed integer from backend
      agE[p.policy_id] = p.commission_agreement_id ?? null
    }
    lobEdits.value = lobE
    agreementEdits.value = agE
  } catch (e) {
    console.error('Failed to load policies', e)
  } finally {
    policyReview.value.loading = false
  }
}

async function saveLobChange(pol: any) {
  const newLobId = Number(lobEdits.value[pol.policy_id])
  const oldLobId = Number(pol.line_of_business_id)
  if (!newLobId || newLobId === oldLobId) return
  lobSaving.value[pol.policy_id] = true
  lobError.value = null
  try {
    await axios.patch(`${API}/api/migration/policy/${pol.policy_id}/lob`, {
      line_of_business_id: newLobId,
    })
    lobSaved.value[pol.policy_id] = true
    setTimeout(() => { lobSaved.value[pol.policy_id] = false }, 2000)
    // Reload just this policy's data — full refresh is simplest here
    await loadPolicies()
    await fetchStatus()
  } catch (e) {
    const err = e as any
    console.error('Failed to save LOB change', e)
    lobError.value = err.response?.data?.error || err.message || 'Failed to save LOB change'
    // Revert edit
    lobEdits.value[pol.policy_id] = pol.line_of_business_id
  } finally {
    lobSaving.value[pol.policy_id] = false
  }
}

async function fetchStatus() {
  try {
    const r = await axios.get(`${API}/api/migration/status`)
    status.value = r.data
  } catch (e) {
    console.error('Failed to load migration status', e)
  }
}

async function fetchRecommendation() {
  loadingRecommendation.value = true
  try {
    const r = await axios.get(`${API}/api/migration/recommend-user`)
    recommendation.value = r.data.recommended
    allCandidates.value = r.data.all_candidates || []
  } catch (e) {
    console.error('Failed to load recommendation', e)
  } finally {
    loadingRecommendation.value = false
  }
}

async function loadAgreementPreview() {
  loadingPreview.value = true
  try {
    const r = await axios.get(`${API}/api/migration/preview-agreements`)
    previewRows.value = r.data
    // Seed overrides from proposed (only for rows that already have an agreement)
    r.data.forEach((row: any) => {
      const key = `${row.insurance_company_id}-${row.line_of_business_id}`
      if (!(key in agreementOverrides.value) && row.proposed_agreement_id) {
        agreementOverrides.value[key] = row.proposed_agreement_id
      }
    })
  } catch (e) {
    console.error('Failed to load preview', e)
  } finally {
    loadingPreview.value = false
  }
}

async function runAssignUser() {
  if (!confirmedUser.value) return
  userStep.value.loading = true
  userStep.value.result = null
  userStep.value.error = null
  try {
    const r = await axios.post(`${API}/api/migration/assign-user`, {
      user_id: confirmedUser.value.id,
      dry_run: userStep.value.dryRun,
      overwrite_existing: userStep.value.overwrite,
    })
    userStep.value.result = r.data
    if (!userStep.value.dryRun) await fetchStatus()
  } catch (e) {
    userStep.value.error = (e as any).response?.data?.error || (e as any).message
  } finally {
    userStep.value.loading = false
  }
}

async function runAssignAgreements() {
  agreementStep.value.loading = true
  agreementStep.value.result = null
  agreementStep.value.error = null
  try {
    const r = await axios.post(`${API}/api/migration/assign-agreements`, {
      dry_run: agreementStep.value.dryRun,
      overrides: buildOverridesArray(),
    })
    agreementStep.value.result = r.data
    if (!agreementStep.value.dryRun) await fetchStatus()
  } catch (e) {
    agreementStep.value.error = (e as any).response?.data?.error || (e as any).message
  } finally {
    agreementStep.value.loading = false
  }
}

async function runRecalculate() {
  commissionStep.value.loading = true
  commissionStep.value.result = null
  commissionStep.value.error = null
  try {
    const r = await axios.post(`${API}/api/migration/recalculate-commissions`, {
      dry_run: commissionStep.value.dryRun,
      user_id: confirmedUser.value?.id || null,
    })
    commissionStep.value.result = r.data
    if (!commissionStep.value.dryRun) await fetchStatus()
  } catch (e) {
    commissionStep.value.error = (e as any).response?.data?.error || (e as any).message
  } finally {
    commissionStep.value.loading = false
  }
}

async function runAllSteps() {
  if (!confirmedUser.value) return
  runAll.value.loading = true
  runAll.value.result = null
  runAll.value.error = null
  try {
    const r = await axios.post(`${API}/api/migration/run-all`, {
      user_id: confirmedUser.value.id,
      dry_run: runAll.value.dryRun,
      overwrite_existing: runAll.value.overwrite,
      agreement_overrides: buildOverridesArray(),
    })
    runAll.value.result = r.data
    await fetchStatus()
  } catch (e) {
    runAll.value.error = (e as any).response?.data?.error || (e as any).message
  } finally {
    runAll.value.loading = false
  }
}

async function runReconciliation() {
  reconciliation.value.loading = true
  reconciliation.value.result = null
  reconciliation.value.error = null
  try {
    const r = await axios.post(`${API}/api/migration/data-reconciliation`, {
      dry_run: reconciliation.value.dryRun,
    })
    reconciliation.value.result = r.data
    if (!reconciliation.value.dryRun) await fetchStatus()
  } catch (e) {
    reconciliation.value.error = (e as any).response?.data?.error || (e as any).message
  } finally {
    reconciliation.value.loading = false
  }
}

function fmtNum(val: any) {
  if (val == null) return '0.00'
  return Number(val).toLocaleString('en-CA', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}
</script>
<style scoped>
.bg-warning-subtle {
  background-color: rgba(var(--v-theme-warning), 0.08) !important;
}
</style>
