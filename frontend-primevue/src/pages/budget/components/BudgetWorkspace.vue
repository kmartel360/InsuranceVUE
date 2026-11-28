<template>
  <div class="space-y-4">
    <!-- ── Period & Primary Actions Bar ───────────────────────────────────── -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-2">
        <!-- Month stepper -->
        <div
          class="inline-flex items-center rounded border border-surface-200 bg-surface-0 px-1 py-0.5"
        >
          <Button
            icon="pi pi-chevron-left"
            text
            size="small"
            severity="secondary"
            class="h-7! w-7!"
            aria-label="Previous month"
            @click="stepMonth(-1)"
          />
          <span class="min-w-[8.5rem] text-center text-sm font-semibold text-surface-900 tabular-nums">
            {{ periodMode === "ytd" ? `Jan–${MONTH_SHORT[month - 1]}` : MONTH_FULL[month - 1] }}
            {{ year }}
          </span>
          <Button
            icon="pi pi-chevron-right"
            text
            size="small"
            severity="secondary"
            class="h-7! w-7!"
            aria-label="Next month"
            @click="stepMonth(1)"
          />
        </div>

        <!-- Year quick jump -->
        <Select
          :model-value="year"
          :options="yearOptions"
          size="small"
          class="w-28"
          aria-label="Select year"
          @update:model-value="emit('update:year', $event)"
        />

        <!-- Month vs YTD toggle -->
        <div
          class="inline-flex rounded border border-surface-200 bg-surface-100 p-0.5 text-xs"
          role="group"
          aria-label="Period mode"
        >
          <button
            v-for="mode in (['month', 'ytd'] as const)"
            :key="mode"
            type="button"
            class="rounded-[2px] px-2.5 py-1 font-medium transition-colors cursor-pointer border-none"
            :class="
              periodMode === mode
                ? 'bg-surface-0 font-semibold text-surface-900'
                : 'bg-transparent text-surface-500 hover:text-surface-900'
            "
            @click="emit('update:periodMode', mode)"
          >
            {{ mode === "month" ? "Month" : "Year to Date" }}
          </button>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <Button
          label="Copy Year"
          icon="pi pi-copy"
          severity="secondary"
          outlined
          size="small"
          @click="openCopyYear"
        />
        <Button
          label="Add Category"
          icon="pi pi-plus"
          size="small"
          @click="openCreate('expense')"
        />
      </div>
    </div>

    <!-- ── Optional Tax Set-Aside Strip ───────────────────────────────────── -->
    <div
      class="im-panel flex flex-wrap items-center justify-between gap-3 px-4 py-2.5"
    >
      <div class="flex flex-wrap items-center gap-2.5">
        <Checkbox
          :model-value="taxSetAsideEnabled"
          input-id="budget-tax-set-aside"
          binary
          @update:model-value="emit('update:taxSetAsideEnabled', Boolean($event))"
        />
        <label
          for="budget-tax-set-aside"
          class="text-sm font-medium text-surface-800 cursor-pointer select-none"
        >
          Set aside
        </label>
        <InputNumber
          :model-value="taxSetAsidePct"
          suffix="%"
          :min="0"
          :max="60"
          :min-fraction-digits="0"
          :max-fraction-digits="1"
          size="small"
          input-class="w-16 text-center font-semibold tabular-nums"
          :disabled="!taxSetAsideEnabled"
          aria-label="Tax set-aside percentage"
          @update:model-value="emit('update:taxSetAsidePct', Number($event ?? 0))"
        />
        <span class="text-sm text-surface-600">
          of commission income for taxes
        </span>
        <span
          v-if="taxSetAsideEnabled"
          class="rounded-[2px] bg-amber-50 border border-amber-200 px-2 py-0.5 text-xs font-semibold text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/50 dark:text-amber-300 tabular-nums"
        >
          −{{ fmt(cashFlow.taxSetAside) }} reserved
        </span>
      </div>

      <button
        type="button"
        class="border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline cursor-pointer tabular-nums"
        @click="emit('open-tax-estimator')"
      >
        Deductible YTD: {{ fmt(cashFlow.deductibleActualYtd) }} · Open Tax Estimator →
      </button>
    </div>

    <!-- ── Hero Cash-Flow Strip (Honest Remaining Check-In) ───────────────── -->
    <div v-if="loading" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
      <Skeleton v-for="n in 4" :key="n" height="6.5rem" border-radius="2px" />
    </div>

    <div v-else class="im-kpi-strip grid-cols-1 sm:grid-cols-2 lg:grid-cols-4">
      <!-- 1. Income -->
      <div class="im-kpi-cell space-y-1">
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            {{ taxSetAsideEnabled ? "Spendable Income" : "Income" }}
          </span>
          <Tag
            :value="cashFlow.incomeBasisSource === 'actual' ? 'Actual' : 'Planned'"
            :severity="cashFlow.incomeBasisSource === 'actual' ? 'success' : 'secondary'"
            class="text-[11px]!"
          />
        </div>
        <p class="m-0 text-2xl font-bold tracking-tight tabular-nums text-surface-900">
          {{ fmt(cashFlow.spendableIncome) }}
        </p>
        <p class="m-0 text-xs text-surface-500 tabular-nums">
          <template v-if="taxSetAsideEnabled">
            Gross {{ fmt(cashFlow.incomeBasis) }} − {{ fmt(cashFlow.taxSetAside) }} tax
          </template>
          <template v-else-if="cashFlow.hasCommissionData">
            Commissions: {{ fmt(cashFlow.commissionIncome) }}
            <span v-if="cashFlow.plannedIncome > 0"> · Plan {{ fmt(cashFlow.plannedIncome) }}</span>
          </template>
          <template v-else>
            Planned: {{ fmt(cashFlow.plannedIncome) }}
          </template>
        </p>
      </div>

      <!-- 2. Budgeted Expenses -->
      <div class="im-kpi-cell space-y-1">
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Budgeted Expenses
          </span>
          <span class="text-xs text-surface-500 tabular-nums">
            {{ cashFlow.loggedExpenseCount }}/{{ cashFlow.totalExpenseCount }} logged
          </span>
        </div>
        <p class="m-0 text-2xl font-bold tracking-tight tabular-nums text-surface-900">
          {{ fmt(cashFlow.plannedExpenses) }}
        </p>
        <p class="m-0 text-xs text-surface-500 tabular-nums">
          Actual logged:
          <span
            class="font-semibold"
            :class="
              cashFlow.actualExpenses > cashFlow.plannedExpenses
                ? 'text-red-600'
                : 'text-surface-800'
            "
          >
            {{ fmt(cashFlow.actualExpenses) }}
          </span>
          <span v-if="cashFlow.overBudgetCount > 0" class="ml-1 text-red-600 font-semibold">
            · {{ cashFlow.overBudgetCount }} over
          </span>
        </p>
      </div>

      <!-- 3. Remaining After Budget -->
      <div
        class="im-kpi-cell space-y-1 border-l-[3px]"
        :class="
          cashFlow.remainingAfterBudget >= 0
            ? 'border-l-emerald-600'
            : 'border-l-red-600'
        "
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Left After Budget
          </span>
          <span class="text-[11px] font-semibold text-surface-500 tabular-nums">
            {{ budgetedPctLabel }}
          </span>
        </div>
        <p
          class="m-0 text-2xl font-bold tracking-tight tabular-nums"
          :class="cashFlow.remainingAfterBudget >= 0 ? 'text-emerald-700' : 'text-red-600'"
        >
          {{ fmt(cashFlow.remainingAfterBudget) }}
        </p>
        <p class="m-0 text-xs text-surface-500">
          {{
            cashFlow.remainingAfterBudget >= 0
              ? "Surplus if you stay on budget"
              : "Budget exceeds income for this period"
          }}
        </p>
      </div>

      <!-- 4. Remaining After Actuals -->
      <div class="im-kpi-cell space-y-1">
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Left After Spent
          </span>
          <span
            class="text-[11px] font-semibold tabular-nums"
            :class="cashFlow.budgetRoomLeft >= 0 ? 'text-surface-500' : 'text-red-600'"
          >
            {{
              cashFlow.budgetRoomLeft >= 0
                ? `${fmtCompact(cashFlow.budgetRoomLeft)} room`
                : `${fmtCompact(Math.abs(cashFlow.budgetRoomLeft))} over`
            }}
          </span>
        </div>
        <p
          class="m-0 text-2xl font-bold tracking-tight tabular-nums"
          :class="cashFlow.remainingAfterActuals >= 0 ? 'text-surface-900' : 'text-red-600'"
        >
          {{ fmt(cashFlow.remainingAfterActuals) }}
        </p>
        <p class="m-0 text-xs text-surface-500">
          {{
            cashFlow.loggedExpenseCount === 0
              ? "Log actuals below to track real spending"
              : "Based on recorded actuals so far"
          }}
        </p>
      </div>
    </div>

    <!-- ── Unified Grouped Budget Ledger ──────────────────────────────────── -->
    <div class="im-panel overflow-hidden">
      <!-- Filter bar -->
      <div
        class="flex flex-wrap items-center justify-between gap-3 border-b border-surface-200 bg-surface-50 px-4 py-2.5"
      >
        <div class="flex flex-wrap items-center gap-1.5" role="group" aria-label="Filter categories">
          <button
            v-for="pill in filterPills"
            :key="pill.value"
            type="button"
            class="inline-flex items-center gap-1.5 rounded-[2px] border px-2 py-1 text-xs font-medium transition-colors cursor-pointer"
            :class="
              rowFilter === pill.value
                ? 'border-navy-900 bg-navy-900 text-white font-semibold dark:border-surface-0 dark:bg-surface-0 dark:text-surface-900'
                : 'border-surface-200 bg-surface-0 text-surface-700 hover:bg-surface-100 hover:text-surface-900'
            "
            @click="rowFilter = pill.value"
          >
            <span>{{ pill.label }}</span>
            <span
              class="rounded-[2px] px-1 py-0.5 text-[10px] leading-none font-semibold tabular-nums"
              :class="
                rowFilter === pill.value
                  ? 'bg-white/20 text-white dark:bg-surface-900/20 dark:text-surface-900'
                  : 'border border-surface-200 bg-surface-50 text-surface-600'
              "
            >
              {{ pill.count }}
            </span>
          </button>
        </div>

        <div class="flex items-center gap-3 w-full sm:w-auto">
          <span v-if="periodMode === 'month'" class="hidden md:inline text-xs text-surface-400">
            Click any Budget or Actual amount to edit inline
          </span>
          <IconField class="w-full sm:w-auto">
            <InputIcon class="pi pi-search" />
            <InputText
              v-model="search"
              placeholder="Filter categories…"
              size="small"
              class="w-full sm:w-48"
            />
          </IconField>
        </div>
      </div>

      <!-- Column Headers -->
      <div
        class="hidden md:grid grid-cols-12 items-center gap-3 border-b border-surface-200 bg-surface-50 px-4 py-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
      >
        <div class="col-span-4">Category</div>
        <div class="col-span-2 text-right">
          {{ periodMode === "ytd" ? "YTD Budget" : "Budget" }}
        </div>
        <div class="col-span-2 text-right">
          {{ periodMode === "ytd" ? "YTD Actual" : "Actual" }}
        </div>
        <div class="col-span-3">Remaining / Status</div>
        <div class="col-span-1 text-right">Actions</div>
      </div>

      <!-- Empty State -->
      <div
        v-if="!loading && !hasAnyVisibleRows"
        class="flex flex-col items-center gap-3 py-12 px-4 text-center"
      >
        <i class="pi pi-wallet text-3xl text-surface-300" />
        <div class="space-y-1">
          <p class="m-0 text-sm font-semibold text-surface-800">
            {{
              yearBudgets.length === 0
                ? `No budget categories for ${year} yet`
                : "No categories match the current filter"
            }}
          </p>
          <p class="m-0 text-xs text-surface-500">
            {{
              yearBudgets.length === 0
                ? "Add your first income or expense category, or copy your plan from last year."
                : "Try switching filters or clearing your search."
            }}
          </p>
        </div>
        <div v-if="yearBudgets.length === 0" class="flex gap-2">
          <Button
            label="Copy Previous Year"
            icon="pi pi-copy"
            severity="secondary"
            outlined
            size="small"
            @click="openCopyYear"
          />
          <Button
            label="Add Expense"
            icon="pi pi-plus"
            size="small"
            @click="openCreate('expense')"
          />
        </div>
      </div>

      <!-- Ledger Groups -->
      <div v-else-if="!loading" class="divide-y divide-surface-200">
        <!-- ── INCOME GROUP ──────────────────────────────────────────────── -->
        <section v-if="showIncomeSection">
          <div
            class="grid grid-cols-12 items-center gap-3 bg-emerald-50/40 px-4 py-2.5 cursor-pointer select-none hover:bg-emerald-50/70 dark:bg-emerald-950/25 dark:hover:bg-emerald-950/40 transition-colors"
            @click="toggleGroup('__income__')"
          >
            <div class="col-span-6 md:col-span-4 flex items-center gap-2 min-w-0">
              <i
                class="pi text-[11px] text-surface-400"
                :class="collapsedGroups['__income__'] ? 'pi-chevron-right' : 'pi-chevron-down'"
              />
              <span class="text-xs font-bold uppercase tracking-wider text-emerald-800 dark:text-emerald-300">
                Income
              </span>
              <span class="text-xs text-surface-500">({{ visibleIncomeCount }})</span>
            </div>
            <div class="col-span-3 md:col-span-2 text-right text-xs font-semibold tabular-nums text-surface-700">
              {{ fmt(cashFlow.plannedIncome) }}
            </div>
            <div class="col-span-3 md:col-span-2 text-right text-xs font-bold tabular-nums text-emerald-700">
              {{ cashFlow.hasActualIncome ? fmt(cashFlow.actualIncome) : "—" }}
            </div>
            <div class="hidden md:block col-span-3 text-xs text-surface-500">
              <span v-if="cashFlow.hasCommissionData">
                Includes live commissions
              </span>
            </div>
            <div class="hidden md:flex col-span-1 justify-end" @click.stop>
              <Button
                icon="pi pi-plus"
                size="small"
                text
                severity="secondary"
                class="h-7! w-7!"
                aria-label="Add income category"
                v-tooltip.left="'Add income category'"
                @click="openCreate('income')"
              />
            </div>
          </div>

          <div v-if="!collapsedGroups['__income__']" class="divide-y divide-surface-100">
            <!-- Virtual Live Commission row (when no manual Commission budget row exists) -->
            <div
              v-if="showVirtualCommissionRow"
              class="grid grid-cols-12 items-center gap-x-3 gap-y-2 px-4 py-2.5 hover:bg-surface-50/60"
            >
              <div class="col-span-12 md:col-span-4 min-w-0">
                <div class="flex items-center gap-2">
                  <span class="text-sm font-semibold text-surface-900">Commission Earnings</span>
                  <Tag value="Live" severity="success" class="text-[10px]!" />
                </div>
                <p class="m-0 text-xs text-surface-500">
                  Synced automatically from policy-rewrite earnings
                </p>
              </div>
              <div class="col-span-6 md:col-span-2 text-left md:text-right text-sm text-surface-400 tabular-nums">
                <span class="md:hidden block text-[10px] font-semibold uppercase tracking-wider text-surface-400">
                  {{ periodMode === "ytd" ? "YTD Budget" : "Budget" }}
                </span>
                —
              </div>
              <div class="col-span-6 md:col-span-2 text-right text-sm font-semibold text-emerald-700 tabular-nums">
                <span class="md:hidden block text-[10px] font-semibold uppercase tracking-wider text-surface-400">
                  {{ periodMode === "ytd" ? "YTD Actual" : "Actual" }}
                </span>
                {{ fmt(liveCommission.total) }}
              </div>
              <div class="col-span-12 md:col-span-3 text-xs text-surface-500">
                Auto-tracked
              </div>
              <div class="hidden md:block col-span-1" />
            </div>

            <!-- User Income Rows -->
            <div
              v-for="row in visibleIncomeRows"
              :key="row.id"
              class="grid grid-cols-12 items-center gap-x-3 gap-y-2 px-4 py-2.5 hover:bg-surface-50/60"
            >
              <div class="col-span-12 md:col-span-4 min-w-0">
                <div class="flex flex-wrap items-center gap-1.5">
                  <span class="text-sm font-semibold text-surface-900 truncate">{{ row.category }}</span>
                  <Tag
                    v-if="isCommissionBudgetRow(row)"
                    value="Live"
                    severity="success"
                    class="text-[10px]!"
                  />
                </div>
                <p v-if="row.description" class="m-0 text-xs text-surface-500 truncate">
                  {{ row.description }}
                </p>
              </div>

              <!-- Planned Budget cell -->
              <div class="col-span-6 md:col-span-2 flex flex-col items-start md:items-end">
                <span class="md:hidden text-[10px] font-semibold uppercase tracking-wider text-surface-400">
                  {{ periodMode === "ytd" ? "YTD Budget" : "Budget" }}
                </span>
                <template v-if="isEditingCell(row.id, 'budget')">
                  <input
                    ref="inlineInputRef"
                    v-model="inlineDraft"
                    type="number"
                    step="0.01"
                    min="0"
                    class="w-24 rounded border border-primary bg-surface-0 px-2 py-1 text-right text-sm font-semibold tabular-nums text-surface-900 outline-none"
                    @keyup.enter="commitInlineEdit(row)"
                    @keyup.esc="cancelInlineEdit"
                    @blur="commitInlineEdit(row)"
                  />
                </template>
                <button
                  v-else
                  type="button"
                  class="rounded px-0 md:px-2 py-1 text-sm font-semibold tabular-nums text-surface-900 border-none bg-transparent transition-colors"
                  :class="
                    periodMode === 'month'
                      ? 'hover:bg-surface-100 cursor-pointer'
                      : 'cursor-default'
                  "
                  @click="periodMode === 'month' ? startInlineEdit(row, 'budget') : openSchedule(row)"
                >
                  {{ fmt(periodBudgetTotal(row, month, periodMode)) }}
                </button>
              </div>

              <!-- Actual cell -->
              <div class="col-span-6 md:col-span-2 flex flex-col items-end">
                <span class="md:hidden text-[10px] font-semibold uppercase tracking-wider text-surface-400">
                  {{ periodMode === "ytd" ? "YTD Actual" : "Actual" }}
                </span>
                <div class="flex items-center justify-end gap-1">
                  <template v-if="isCommissionBudgetRow(row) && liveCommission.hasData">
                    <span class="text-sm font-semibold text-emerald-700 tabular-nums px-0 md:px-2">
                      {{ fmt(liveCommission.total) }}
                    </span>
                  </template>
                  <template v-else-if="isEditingCell(row.id, 'actual')">
                    <input
                      ref="inlineInputRef"
                      v-model="inlineDraft"
                      type="number"
                      step="0.01"
                      min="0"
                      placeholder="0.00"
                      class="w-24 rounded border border-primary bg-surface-0 px-2 py-1 text-right text-sm font-semibold tabular-nums text-emerald-700 outline-none"
                      @keyup.enter="commitInlineEdit(row)"
                      @keyup.esc="cancelInlineEdit"
                      @blur="commitInlineEdit(row)"
                    />
                  </template>
                  <template v-else>
                    <button
                      type="button"
                      class="rounded px-0 md:px-2 py-1 text-sm font-semibold tabular-nums border-none bg-transparent hover:bg-surface-100 transition-colors cursor-pointer"
                      :class="
                        actualForRow(row).hasAny ? 'text-emerald-700' : 'text-surface-400 font-normal'
                      "
                      @click="
                        periodMode === 'month' ? startInlineEdit(row, 'actual') : openSchedule(row)
                      "
                    >
                      {{ actualForRow(row).hasAny ? fmt(actualForRow(row).total) : "+ Log" }}
                    </button>
                    <button
                      v-if="periodMode === 'month' && actualForRow(row).hasAny"
                      type="button"
                      class="border-none bg-transparent p-0.5 text-surface-300 hover:text-surface-600 cursor-pointer"
                      aria-label="Clear actual"
                      title="Clear logged actual"
                      @click="clearActual(row)"
                    >
                      <i class="pi pi-times text-[10px]" />
                    </button>
                  </template>
                </div>
              </div>

              <!-- Status / Variance -->
              <div class="col-span-7 md:col-span-3 text-xs tabular-nums">
                <template v-if="incomeActualValue(row) !== null">
                  <span
                    class="font-semibold"
                    :class="
                      incomeActualValue(row)! >= periodBudgetTotal(row, month, periodMode)
                        ? 'text-emerald-700'
                        : 'text-amber-700'
                    "
                  >
                    {{
                      incomeActualValue(row)! >= periodBudgetTotal(row, month, periodMode)
                        ? `+${fmt(incomeActualValue(row)! - periodBudgetTotal(row, month, periodMode))} vs plan`
                        : `${fmt(incomeActualValue(row)! - periodBudgetTotal(row, month, periodMode))} vs plan`
                    }}
                  </span>
                </template>
                <span v-else class="text-surface-400">Not logged</span>
              </div>

              <!-- Actions -->
              <div class="col-span-5 md:col-span-1 flex items-center justify-end gap-0.5">
                <Button
                  icon="pi pi-calendar"
                  size="small"
                  text
                  severity="secondary"
                  class="h-7! w-7!"
                  aria-label="12-month schedule"
                  v-tooltip.top="'12-month plan'"
                  @click="openSchedule(row)"
                />
                <Button
                  icon="pi pi-pencil"
                  size="small"
                  text
                  severity="secondary"
                  class="h-7! w-7!"
                  aria-label="Edit category"
                  v-tooltip.top="'Edit category'"
                  @click="openEdit(row)"
                />
                <Button
                  icon="pi pi-trash"
                  size="small"
                  text
                  severity="danger"
                  class="h-7! w-7!"
                  aria-label="Delete category"
                  v-tooltip.top="'Delete'"
                  @click="askDelete(row)"
                />
              </div>
            </div>
          </div>
        </section>

        <!-- ── EXPENSE GROUPS ────────────────────────────────────────────── -->
        <section v-for="group in visibleExpenseGroups" :key="group.name">
          <div
            class="grid grid-cols-12 items-center gap-3 bg-surface-50/90 px-4 py-2.5 cursor-pointer select-none hover:bg-surface-100/70 transition-colors"
            @click="toggleGroup(group.name)"
          >
            <div class="col-span-6 md:col-span-4 flex items-center gap-2 min-w-0">
              <i
                class="pi text-[11px] text-surface-400"
                :class="collapsedGroups[group.name] ? 'pi-chevron-right' : 'pi-chevron-down'"
              />
              <span class="text-xs font-bold uppercase tracking-wider text-surface-700 truncate">
                {{ group.name }}
              </span>
              <span class="text-xs text-surface-400">({{ group.rows.length }})</span>
            </div>
            <div class="col-span-3 md:col-span-2 text-right text-xs font-semibold tabular-nums text-surface-700">
              {{ fmt(group.planned) }}
            </div>
            <div
              class="col-span-3 md:col-span-2 text-right text-xs font-bold tabular-nums"
              :class="
                group.loggedCount > 0 && group.actual > group.planned
                  ? 'text-red-600'
                  : group.loggedCount > 0
                    ? 'text-surface-900'
                    : 'text-surface-400'
              "
            >
              {{ group.loggedCount > 0 ? fmt(group.actual) : "—" }}
            </div>
            <div class="hidden md:block col-span-3 text-xs tabular-nums">
              <span
                v-if="group.loggedCount > 0"
                class="font-semibold"
                :class="group.actual > group.planned ? 'text-red-600' : 'text-surface-600'"
              >
                {{
                  group.actual > group.planned
                    ? `${fmt(group.actual - group.planned)} over`
                    : `${fmt(group.planned - group.actual)} left`
                }}
              </span>
              <span v-else class="text-surface-400">
                0 of {{ group.rows.length }} logged
              </span>
            </div>
            <div class="hidden md:block col-span-1" />
          </div>

          <div v-if="!collapsedGroups[group.name]" class="divide-y divide-surface-100">
            <div
              v-for="row in group.rows"
              :key="row.id"
              class="grid grid-cols-12 items-center gap-x-3 gap-y-2 px-4 py-2.5 hover:bg-surface-50/60"
            >
              <!-- Category -->
              <div class="col-span-12 md:col-span-4 min-w-0">
                <div class="flex flex-wrap items-center gap-1.5">
                  <span class="text-sm font-semibold text-surface-900 truncate">{{
                    row.category
                  }}</span>
                  <Tag
                    v-if="row.is_deductible"
                    value="Tax Deductible"
                    severity="secondary"
                    class="text-[10px]!"
                  />
                </div>
                <p v-if="row.description" class="m-0 text-xs text-surface-500 truncate">
                  {{ row.description }}
                </p>
              </div>

              <!-- Budget cell -->
              <div class="col-span-6 md:col-span-2 flex flex-col items-start md:items-end">
                <span class="md:hidden text-[10px] font-semibold uppercase tracking-wider text-surface-400">
                  {{ periodMode === "ytd" ? "YTD Budget" : "Budget" }}
                </span>
                <template v-if="isEditingCell(row.id, 'budget')">
                  <input
                    ref="inlineInputRef"
                    v-model="inlineDraft"
                    type="number"
                    step="0.01"
                    min="0"
                    class="w-24 rounded border border-primary bg-surface-0 px-2 py-1 text-right text-sm font-semibold tabular-nums text-surface-900 outline-none"
                    @keyup.enter="commitInlineEdit(row)"
                    @keyup.esc="cancelInlineEdit"
                    @blur="commitInlineEdit(row)"
                  />
                </template>
                <button
                  v-else
                  type="button"
                  class="rounded px-0 md:px-2 py-1 text-sm font-semibold tabular-nums text-surface-900 border-none bg-transparent hover:bg-surface-100 transition-colors cursor-pointer"
                  @click="
                    periodMode === 'month' ? startInlineEdit(row, 'budget') : openSchedule(row)
                  "
                >
                  {{ fmt(periodBudgetTotal(row, month, periodMode)) }}
                </button>
              </div>

              <!-- Actual cell -->
              <div class="col-span-6 md:col-span-2 flex flex-col items-end">
                <span class="md:hidden text-[10px] font-semibold uppercase tracking-wider text-surface-400">
                  {{ periodMode === "ytd" ? "YTD Actual" : "Actual" }}
                </span>
                <div class="flex items-center justify-end gap-1">
                  <template v-if="isEditingCell(row.id, 'actual')">
                    <input
                      ref="inlineInputRef"
                      v-model="inlineDraft"
                      type="number"
                      step="0.01"
                      min="0"
                      placeholder="0.00"
                      class="w-24 rounded border border-primary bg-surface-0 px-2 py-1 text-right text-sm font-semibold tabular-nums text-surface-900 outline-none"
                      @keyup.enter="commitInlineEdit(row)"
                      @keyup.esc="cancelInlineEdit"
                      @blur="commitInlineEdit(row)"
                    />
                  </template>
                  <template v-else>
                    <button
                      type="button"
                      class="rounded px-0 md:px-2 py-1 text-sm font-semibold tabular-nums border-none bg-transparent hover:bg-surface-100 transition-colors cursor-pointer"
                      :class="
                        !actualForRow(row).hasAny
                          ? 'text-surface-400 font-normal'
                          : actualForRow(row).total > periodBudgetTotal(row, month, periodMode)
                            ? 'text-red-600'
                            : 'text-surface-900'
                      "
                      @click="
                        periodMode === 'month' ? startInlineEdit(row, 'actual') : openSchedule(row)
                      "
                    >
                      {{ actualForRow(row).hasAny ? fmt(actualForRow(row).total) : "+ Log" }}
                    </button>
                    <button
                      v-if="periodMode === 'month' && actualForRow(row).hasAny"
                      type="button"
                      class="border-none bg-transparent p-0.5 text-surface-300 hover:text-surface-600 cursor-pointer"
                      aria-label="Clear actual"
                      title="Clear logged actual"
                      @click="clearActual(row)"
                    >
                      <i class="pi pi-times text-[10px]" />
                    </button>
                  </template>
                </div>
              </div>

              <!-- Remaining / Progress -->
              <div class="col-span-7 md:col-span-3 space-y-1">
                <div class="flex items-center justify-between gap-2 text-xs tabular-nums">
                  <template v-if="actualForRow(row).hasAny">
                    <span
                      class="font-semibold"
                      :class="
                        actualForRow(row).total > periodBudgetTotal(row, month, periodMode)
                          ? 'text-red-600'
                          : 'text-emerald-700'
                      "
                    >
                      {{
                        actualForRow(row).total > periodBudgetTotal(row, month, periodMode)
                          ? `${fmt(actualForRow(row).total - periodBudgetTotal(row, month, periodMode))} over`
                          : `${fmt(periodBudgetTotal(row, month, periodMode) - actualForRow(row).total)} left`
                      }}
                    </span>
                    <span
                      v-if="periodMode === 'ytd'"
                      class="text-[11px] text-surface-400"
                    >
                      {{ actualForRow(row).enteredMonths }}/{{ actualForRow(row).totalMonths }} mo
                    </span>
                  </template>
                  <span v-else class="text-surface-400">Not logged</span>
                </div>
                <div class="h-1.5 w-full rounded-[2px] bg-surface-100 overflow-hidden">
                  <div
                    v-if="actualForRow(row).hasAny"
                    class="h-full transition-all"
                    :class="expenseBarClass(row)"
                    :style="{ width: expenseBarPct(row) + '%' }"
                  />
                </div>
              </div>

              <!-- Actions -->
              <div class="col-span-5 md:col-span-1 flex items-center justify-end gap-0.5">
                <Button
                  icon="pi pi-calendar"
                  size="small"
                  text
                  severity="secondary"
                  class="h-7! w-7!"
                  aria-label="12-month schedule"
                  v-tooltip.top="'12-month plan'"
                  @click="openSchedule(row)"
                />
                <Button
                  icon="pi pi-pencil"
                  size="small"
                  text
                  severity="secondary"
                  class="h-7! w-7!"
                  aria-label="Edit category"
                  v-tooltip.top="'Edit category'"
                  @click="openEdit(row)"
                />
                <Button
                  icon="pi pi-trash"
                  size="small"
                  text
                  severity="danger"
                  class="h-7! w-7!"
                  aria-label="Delete category"
                  v-tooltip.top="'Delete'"
                  @click="askDelete(row)"
                />
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>

    <!-- ── Dialogs ────────────────────────────────────────────────────────── -->
    <BudgetCategoryDialog
      v-model:visible="showCategoryDialog"
      :budget="editingCategory"
      :default-type="createDefaultType"
      :year="year"
      :year-options="yearOptions"
      :tax-category-options="taxCategoryOptions"
      @saved="emit('reload')"
    />

    <BudgetScheduleDialog
      v-model:visible="showScheduleDialog"
      :budget="scheduleBudget"
      :highlight-month="month"
      :earnings-monthly="earningsMonthly"
      @updated="onBudgetPatched"
    />

    <Dialog
      v-model:visible="showCopyDialog"
      header="Copy Budget Year"
      :style="{ width: '400px', maxWidth: '95vw' }"
      modal
    >
      <div class="space-y-4 pt-1">
        <p class="text-sm text-surface-600 m-0">
          Copy all categories and monthly budget targets from one year into another.
        </p>
        <div class="grid grid-cols-2 gap-3">
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
              From Year
            </label>
            <Select v-model="copyFromYear" :options="yearOptions" class="w-full" size="small" />
          </div>
          <div>
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block">
              To Year
            </label>
            <Select v-model="copyToYear" :options="yearOptions" class="w-full" size="small" />
          </div>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showCopyDialog = false" />
        <Button label="Copy" icon="pi pi-copy" :loading="copyingYear" @click="executeCopyYear" />
      </template>
    </Dialog>

    <Dialog
      v-model:visible="showDeleteDialog"
      header="Delete Category"
      :style="{ width: '380px', maxWidth: '95vw' }"
      modal
    >
      <p class="text-sm text-surface-700 m-0">
        Delete <strong>{{ deleteTarget?.category }}</strong> and all of its {{ year }} monthly
        entries?
      </p>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showDeleteDialog = false" />
        <Button
          label="Delete"
          severity="danger"
          :loading="deletingCategory"
          @click="executeDelete"
        />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, ref } from "vue";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Dialog from "primevue/dialog";
import IconField from "primevue/iconfield";
import InputIcon from "primevue/inputicon";
import InputNumber from "primevue/inputnumber";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import { budgetApi, type Budget, type TaxCategoryOption } from "@/services/budgetApi";
import type { RewriteEarningsMonthly } from "@/services/policyRewriteAnalyticsApi";
import {
  MONTH_FULL,
  MONTH_SHORT,
  commissionForPeriod,
  computeBudgetCashFlow,
  isCommissionBudgetRow,
  monthActualAmount,
  monthBudgetAmount,
  periodActualSummary,
  periodBudgetTotal,
  type BudgetPeriodMode,
  type PeriodActualSummary,
} from "../budgetMath";
import BudgetCategoryDialog from "./BudgetCategoryDialog.vue";
import BudgetScheduleDialog from "./BudgetScheduleDialog.vue";

type RowFilter = "all" | "income" | "expense" | "over" | "unlogged";

const props = defineProps<{
  budgets: Budget[];
  earningsMonthly: RewriteEarningsMonthly[];
  loading: boolean;
  year: number;
  month: number;
  periodMode: BudgetPeriodMode;
  yearOptions: number[];
  taxCategoryOptions: TaxCategoryOption[];
  taxSetAsideEnabled: boolean;
  taxSetAsidePct: number;
}>();

const emit = defineEmits<{
  "update:year": [year: number];
  "update:month": [month: number];
  "update:periodMode": [mode: BudgetPeriodMode];
  "update:taxSetAsideEnabled": [enabled: boolean];
  "update:taxSetAsidePct": [pct: number];
  reload: [];
  patched: [budget: Budget];
  "open-tax-estimator": [];
}>();

const toast = useToast();

const rowFilter = ref<RowFilter>("all");
const search = ref("");
const collapsedGroups = ref<Record<string, boolean>>({});

// Inline editing state
const editingCell = ref<{ id: number; field: "budget" | "actual" } | null>(null);
const inlineDraft = ref<string | number>("");
const inlineInputRef = ref<HTMLInputElement | HTMLInputElement[] | null>(null);
const committingInline = ref(false);

// Dialog state
const showCategoryDialog = ref(false);
const editingCategory = ref<Budget | null>(null);
const createDefaultType = ref<"income" | "expense">("expense");

const showScheduleDialog = ref(false);
const scheduleBudgetId = ref<number | null>(null);

const showCopyDialog = ref(false);
const copyingYear = ref(false);
const copyFromYear = ref(props.year - 1);
const copyToYear = ref(props.year);

const showDeleteDialog = ref(false);
const deletingCategory = ref(false);
const deleteTarget = ref<Budget | null>(null);

const yearBudgets = computed(() => props.budgets.filter((b) => b.year === props.year));
const incomeRows = computed(() =>
  yearBudgets.value
    .filter((b) => b.budget_type === "income")
    .sort((a, b) => a.category.localeCompare(b.category)),
);
const expenseRows = computed(() =>
  yearBudgets.value
    .filter((b) => b.budget_type !== "income")
    .sort((a, b) => a.category.localeCompare(b.category)),
);

const liveCommission = computed(() =>
  commissionForPeriod(props.earningsMonthly, props.year, props.month, props.periodMode),
);

const hasManualCommissionRow = computed(() => incomeRows.value.some(isCommissionBudgetRow));

const cashFlow = computed(() =>
  computeBudgetCashFlow({
    budgets: props.budgets,
    earningsMonthly: props.earningsMonthly,
    year: props.year,
    month: props.month,
    mode: props.periodMode,
    taxSetAsideEnabled: props.taxSetAsideEnabled,
    taxSetAsidePct: props.taxSetAsidePct,
  }),
);

const budgetedPctLabel = computed(() => {
  if (cashFlow.value.spendableIncome <= 0) return "—";
  const pct = Math.round((cashFlow.value.plannedExpenses / cashFlow.value.spendableIncome) * 100);
  return `${pct}% budgeted`;
});

const scheduleBudget = computed(
  () => props.budgets.find((b) => b.id === scheduleBudgetId.value) ?? null,
);

function actualForRow(row: Budget): PeriodActualSummary {
  return periodActualSummary(row, props.month, props.periodMode);
}

function incomeActualValue(row: Budget): number | null {
  if (isCommissionBudgetRow(row) && liveCommission.value.hasData) {
    return liveCommission.value.total;
  }
  const summary = actualForRow(row);
  return summary.hasAny ? summary.total : null;
}

function matchesSearch(row: Budget): boolean {
  const q = search.value.trim().toLowerCase();
  if (!q) return true;
  return [row.category, row.budget_group, row.description]
    .filter(Boolean)
    .join(" ")
    .toLowerCase()
    .includes(q);
}

const unloggedExpenseCount = computed(
  () => expenseRows.value.filter((row) => !actualForRow(row).hasAny).length,
);

const filterPills = computed<Array<{ value: RowFilter; label: string; count: number }>>(() => [
  {
    value: "all",
    label: "All",
    count:
      expenseRows.value.length +
      incomeRows.value.length +
      (!hasManualCommissionRow.value && liveCommission.value.hasData ? 1 : 0),
  },
  {
    value: "income",
    label: "Income",
    count:
      incomeRows.value.length +
      (!hasManualCommissionRow.value && liveCommission.value.hasData ? 1 : 0),
  },
  { value: "expense", label: "Expenses", count: expenseRows.value.length },
  { value: "over", label: "Over Budget", count: cashFlow.value.overBudgetCount },
  { value: "unlogged", label: "Unlogged", count: unloggedExpenseCount.value },
]);

const showVirtualCommissionRow = computed(() => {
  if (hasManualCommissionRow.value || !liveCommission.value.hasData) return false;
  if (rowFilter.value !== "all" && rowFilter.value !== "income") return false;
  const q = search.value.trim().toLowerCase();
  return !q || "commission earnings".includes(q);
});

const visibleIncomeRows = computed(() => {
  if (rowFilter.value !== "all" && rowFilter.value !== "income") return [];
  return incomeRows.value.filter(matchesSearch);
});

const visibleIncomeCount = computed(
  () => visibleIncomeRows.value.length + (showVirtualCommissionRow.value ? 1 : 0),
);

const showIncomeSection = computed(
  () =>
    (rowFilter.value === "all" || rowFilter.value === "income") &&
    (visibleIncomeRows.value.length > 0 || showVirtualCommissionRow.value),
);

const visibleExpenseGroups = computed(() => {
  if (rowFilter.value === "income") return [];
  const filtered = expenseRows.value.filter((row) => {
    if (!matchesSearch(row)) return false;
    const actual = actualForRow(row);
    const planned = periodBudgetTotal(row, props.month, props.periodMode);
    if (rowFilter.value === "over") return actual.hasAny && actual.total > planned;
    if (rowFilter.value === "unlogged") return !actual.hasAny;
    return true;
  });

  const byGroup = new Map<
    string,
    { name: string; planned: number; actual: number; loggedCount: number; rows: Budget[] }
  >();
  for (const row of filtered) {
    const name = row.budget_group?.trim() || "Other";
    if (!byGroup.has(name)) {
      byGroup.set(name, { name, planned: 0, actual: 0, loggedCount: 0, rows: [] });
    }
    const g = byGroup.get(name)!;
    const planned = periodBudgetTotal(row, props.month, props.periodMode);
    const actual = actualForRow(row);
    g.planned += planned;
    if (actual.hasAny) {
      g.actual += actual.total;
      g.loggedCount++;
    }
    g.rows.push(row);
  }
  return [...byGroup.values()].sort((a, b) => a.name.localeCompare(b.name));
});

const hasAnyVisibleRows = computed(
  () => showIncomeSection.value || visibleExpenseGroups.value.length > 0,
);

function toggleGroup(key: string) {
  collapsedGroups.value = {
    ...collapsedGroups.value,
    [key]: !collapsedGroups.value[key],
  };
}

function stepMonth(delta: -1 | 1) {
  if (props.month === 1 && delta === -1) {
    emit("update:month", 12);
    emit("update:year", props.year - 1);
  } else if (props.month === 12 && delta === 1) {
    emit("update:month", 1);
    emit("update:year", props.year + 1);
  } else {
    emit("update:month", props.month + delta);
  }
}

function expenseBarPct(row: Budget): number {
  const planned = periodBudgetTotal(row, props.month, props.periodMode);
  const actual = actualForRow(row).total;
  if (planned <= 0) return actual > 0 ? 100 : 0;
  return Math.min(100, Math.round((actual / planned) * 100));
}

function expenseBarClass(row: Budget): string {
  const planned = periodBudgetTotal(row, props.month, props.periodMode);
  const actual = actualForRow(row).total;
  if (actual > planned) return "bg-red-500";
  if (planned > 0 && actual / planned >= 0.85) return "bg-amber-400";
  return "bg-primary";
}

// ── Inline editing ───────────────────────────────────────────────────────────

function isEditingCell(id: number, field: "budget" | "actual"): boolean {
  return editingCell.value?.id === id && editingCell.value?.field === field;
}

async function startInlineEdit(row: Budget, field: "budget" | "actual") {
  editingCell.value = { id: row.id, field };
  if (field === "budget") {
    inlineDraft.value = String(monthBudgetAmount(row, props.month));
  } else {
    const existing = monthActualAmount(row, props.month);
    inlineDraft.value = existing !== null ? String(existing) : "";
  }
  await nextTick();
  const el = Array.isArray(inlineInputRef.value) ? inlineInputRef.value[0] : inlineInputRef.value;
  el?.focus();
  el?.select();
}

function cancelInlineEdit() {
  editingCell.value = null;
  inlineDraft.value = "";
}

function extractBudget(raw: unknown): Budget {
  const r = raw as { data?: Budget };
  return r?.data ?? (raw as Budget);
}

async function commitInlineEdit(row: Budget) {
  if (!editingCell.value || committingInline.value) return;
  const { field } = editingCell.value;
  const raw = String(inlineDraft.value ?? "").trim();
  editingCell.value = null;

  if (field === "budget") {
    const parsed = raw === "" ? 0 : Number(raw);
    if (!Number.isFinite(parsed) || parsed < 0) return;
    if (parsed === monthBudgetAmount(row, props.month)) return;
    committingInline.value = true;
    try {
      const res = await budgetApi.updateMonth(row.id, props.month, { amount: parsed }, false);
      emit("patched", extractBudget(res.data));
    } catch {
      toast.add({
        severity: "error",
        summary: "Save failed",
        detail: "Could not save monthly budget.",
        life: 3000,
      });
    } finally {
      committingInline.value = false;
    }
  } else {
    const parsed = raw === "" ? null : Number(raw);
    if (parsed !== null && (!Number.isFinite(parsed) || parsed < 0)) return;
    if (parsed === monthActualAmount(row, props.month)) return;
    committingInline.value = true;
    try {
      const res = await budgetApi.updateActual(row.id, props.month, parsed);
      emit("patched", extractBudget(res.data));
    } catch {
      toast.add({
        severity: "error",
        summary: "Save failed",
        detail: "Could not save actual amount.",
        life: 3000,
      });
    } finally {
      committingInline.value = false;
    }
  }
}

async function clearActual(row: Budget) {
  try {
    const res = await budgetApi.updateActual(row.id, props.month, null);
    emit("patched", extractBudget(res.data));
  } catch {
    toast.add({
      severity: "error",
      summary: "Clear failed",
      detail: "Could not clear logged actual.",
      life: 3000,
    });
  }
}

// ── Dialog triggers ──────────────────────────────────────────────────────────

function openCreate(type: "income" | "expense") {
  editingCategory.value = null;
  createDefaultType.value = type;
  showCategoryDialog.value = true;
}

function openEdit(row: Budget) {
  editingCategory.value = row;
  showCategoryDialog.value = true;
}

function openSchedule(row: Budget) {
  scheduleBudgetId.value = row.id;
  showScheduleDialog.value = true;
}

function onBudgetPatched(updated: Budget) {
  emit("patched", updated);
}

function openCopyYear() {
  copyFromYear.value = props.year - 1;
  copyToYear.value = props.year;
  showCopyDialog.value = true;
}

async function executeCopyYear() {
  copyingYear.value = true;
  try {
    const res = await budgetApi.copyYear(copyFromYear.value, copyToYear.value);
    toast.add({
      severity: "success",
      summary: "Copied",
      detail: res.data.message,
      life: 3500,
    });
    showCopyDialog.value = false;
    emit("update:year", copyToYear.value);
    emit("reload");
  } catch (err: unknown) {
    const msg =
      (err as { response?: { data?: { error?: string } } })?.response?.data?.error ??
      "Could not copy budget year.";
    toast.add({ severity: "error", summary: "Copy failed", detail: msg, life: 4000 });
  } finally {
    copyingYear.value = false;
  }
}

function askDelete(row: Budget) {
  deleteTarget.value = row;
  showDeleteDialog.value = true;
}

async function executeDelete() {
  if (!deleteTarget.value) return;
  deletingCategory.value = true;
  try {
    await budgetApi.delete(deleteTarget.value.id);
    toast.add({
      severity: "success",
      summary: "Deleted",
      detail: `${deleteTarget.value.category} removed.`,
      life: 2500,
    });
    showDeleteDialog.value = false;
    deleteTarget.value = null;
    emit("reload");
  } catch {
    toast.add({
      severity: "error",
      summary: "Delete failed",
      detail: "Could not delete budget category.",
      life: 3000,
    });
  } finally {
    deletingCategory.value = false;
  }
}

function fmt(value: number): string {
  return new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD" }).format(value);
}

function fmtCompact(value: number): string {
  if (value === 0) return "$0";
  if (Math.abs(value) >= 1000) return `$${(value / 1000).toFixed(1)}k`;
  return `$${value.toFixed(0)}`;
}
</script>
