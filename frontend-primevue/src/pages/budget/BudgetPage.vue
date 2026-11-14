<template>
  <div class="p-4 sm:p-6 space-y-5">
    <!-- Header -->
    <div class="flex items-center justify-between flex-wrap gap-3">
      <div>
        <h2 class="text-xl font-semibold text-surface-900 m-0">Budget &amp; Tax</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">
          Track income, expenses, debt payoff, and tax documents
        </p>
      </div>
    </div>

    <Message v-if="earningsError" severity="warn" :closable="false">
      {{ earningsError }}
    </Message>
    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab value="overview">Overview</Tab>
        <Tab value="budget">Budget Plan</Tab>
        <Tab value="debt">Debt Payoff</Tab>
        <Tab value="tax-docs">Tax Documents</Tab>
      </TabList>
      <TabPanels>
        <!-- OVERVIEW TAB -->
        <TabPanel value="overview">
          <div class="space-y-5 pt-2">
            <div class="flex items-center justify-between flex-wrap gap-3">
              <div class="flex items-center gap-2">
                <Button
                  icon="pi pi-chevron-left"
                  text
                  rounded
                  size="small"
                  severity="secondary"
                  @click="prevMonth"
                />
                <span class="text-base font-semibold text-surface-900 w-32 text-center"
                  >{{ MONTH_NAMES[overviewMonth - 1] }} {{ overviewYear }}</span
                >
                <Button
                  icon="pi pi-chevron-right"
                  text
                  rounded
                  size="small"
                  severity="secondary"
                  @click="nextMonth"
                />
              </div>
              <Select
                v-model="selectedYear"
                :options="yearOptions"
                style="width: 110px"
                size="small"
                @change="loadBudgets"
              />
            </div>

            <!-- KPI row -->
            <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <Card>
                <template #content>
                  <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">
                    Income Budgeted
                  </p>
                  <p class="text-2xl font-bold text-emerald-600 m-0">
                    {{ fmt(overviewIncomeBudget) }}
                  </p>
                  <p class="text-xs text-surface-400 m-0 mt-1">
                    Actual:
                    <span class="font-semibold text-emerald-700">{{
                      fmt(overviewIncomeActual)
                    }}</span>
                    <span
                      v-if="commissionEarningsForMonth(overviewMonth, overviewYear) !== null"
                      class="ml-1 text-surface-400"
                      >(commission)</span
                    >
                  </p>
                </template>
              </Card>
              <Card>
                <template #content>
                  <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">
                    Expenses Budgeted
                  </p>
                  <p class="text-2xl font-bold text-primary m-0">
                    {{ fmt(overviewExpenseBudget) }}
                  </p>
                  <p class="text-xs text-surface-400 m-0 mt-1">
                    Actual:
                    <span
                      :class="
                        overviewExpenseActual > overviewExpenseBudget
                          ? 'font-semibold text-red-600'
                          : 'font-semibold text-surface-700'
                      "
                      >{{ fmt(overviewExpenseActual) }}</span
                    >
                  </p>
                </template>
              </Card>
              <Card>
                <template #content>
                  <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">
                    Net (Budget)
                  </p>
                  <p
                    class="text-2xl font-bold m-0"
                    :class="overviewNetBudget >= 0 ? 'text-emerald-600' : 'text-red-600'"
                  >
                    {{ fmt(overviewNetBudget) }}
                  </p>
                  <p class="text-xs text-surface-400 m-0 mt-1">
                    Net actual:
                    <span
                      :class="
                        overviewNetActual >= 0
                          ? 'font-semibold text-emerald-700'
                          : 'font-semibold text-red-600'
                      "
                      >{{ fmt(overviewNetActual) }}</span
                    >
                  </p>
                </template>
              </Card>
              <Card>
                <template #content>
                  <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">
                    Categories Over Budget
                  </p>
                  <p
                    class="text-2xl font-bold m-0"
                    :class="overBudgetCount > 0 ? 'text-red-600' : 'text-emerald-600'"
                  >
                    {{ overBudgetCount }}
                  </p>
                  <p class="text-xs text-surface-400 m-0 mt-1">
                    of {{ overviewExpenseRows.length }} expense categories
                  </p>
                </template>
              </Card>
            </div>

            <!-- Group progress bars -->
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Card v-for="group in overviewGroups" :key="group.name">
                <template #title>
                  <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">{{
                    group.name
                  }}</span>
                  <span class="text-xs text-surface-400 font-normal ml-2"
                    >{{ fmt(group.actual) }} / {{ fmt(group.budget) }}</span
                  >
                </template>
                <template #content>
                  <div class="space-y-2">
                    <div v-for="row in group.rows" :key="row.id" class="flex items-center gap-3">
                      <span class="text-xs text-surface-600 w-32 truncate shrink-0">{{
                        row.category
                      }}</span>
                      <div class="flex-1 h-2 bg-surface-100 rounded-full overflow-hidden">
                        <div
                          class="h-2 rounded-full transition-all"
                          :class="progressColor(row)"
                          :style="{ width: progressPct(row) + '%' }"
                        />
                      </div>
                      <span
                        class="text-xs w-14 text-right shrink-0"
                        :class="
                          rowActual(row) > rowBudget(row)
                            ? 'text-red-600 font-semibold'
                            : 'text-surface-500'
                        "
                        >{{ fmtCompact(rowActual(row)) }}</span
                      >
                    </div>
                  </div>
                </template>
              </Card>
              <Card v-if="overviewIncomeRows.length > 0 || earningsMonthly.length > 0">
                <template #title>
                  <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                    >Income</span
                  >
                  <span class="text-xs text-surface-400 font-normal ml-2"
                    >{{ fmt(overviewIncomeActual) }} / {{ fmt(overviewIncomeBudget) }}</span
                  >
                </template>
                <template #content>
                  <div class="space-y-2">
                    <!-- Commission earnings row -->
                    <div
                      v-if="commissionEarningsForMonth(overviewMonth, overviewYear) !== null"
                      class="flex items-center gap-3"
                    >
                      <span class="text-xs text-surface-600 w-32 truncate shrink-0"
                        >Commission Earnings</span
                      >
                      <div class="flex-1 h-2 bg-surface-100 rounded-full overflow-hidden">
                        <div
                          class="h-2 rounded-full bg-emerald-500 transition-all"
                          :style="{
                            width:
                              Math.min(
                                (commissionEarningsForMonth(overviewMonth, overviewYear)! /
                                  Math.max(overviewIncomeBudget, 1)) *
                                  100,
                                100,
                              ) + '%',
                          }"
                        />
                      </div>
                      <span
                        class="text-xs text-emerald-700 font-semibold w-14 text-right shrink-0"
                        >{{
                          fmtCompact(commissionEarningsForMonth(overviewMonth, overviewYear)!)
                        }}</span
                      >
                    </div>
                    <div
                      v-for="row in overviewIncomeRows"
                      :key="row.id"
                      class="flex items-center gap-3"
                    >
                      <span class="text-xs text-surface-600 w-32 truncate shrink-0">{{
                        row.category
                      }}</span>
                      <div class="flex-1 h-2 bg-surface-100 rounded-full overflow-hidden">
                        <div
                          class="h-2 rounded-full bg-emerald-500 transition-all"
                          :style="{
                            width:
                              Math.min((rowActual(row) / Math.max(rowBudget(row), 1)) * 100, 100) +
                              '%',
                          }"
                        />
                      </div>
                      <span class="text-xs text-surface-500 w-14 text-right shrink-0">{{
                        fmtCompact(rowActual(row))
                      }}</span>
                    </div>
                  </div>
                </template>
              </Card>
            </div>
          </div>
        </TabPanel>

        <!-- BUDGET PLAN TAB -->
        <TabPanel value="budget">
          <div class="space-y-4 pt-2">
            <div class="flex items-start justify-between gap-3 flex-wrap">
              <div class="flex items-center gap-2 flex-wrap">
                <Select
                  v-model="selectedYear"
                  :options="yearOptions"
                  style="width: 110px"
                  size="small"
                  @change="loadBudgets"
                />
                <div class="flex gap-0 border border-surface-200 rounded-lg overflow-hidden">
                  <button
                    v-for="v in ['all', 'income', 'expense'] as const"
                    :key="v"
                    class="px-3 py-1 text-xs font-semibold transition-colors"
                    :class="
                      typeFilter === v
                        ? 'bg-primary text-white'
                        : 'text-surface-500 hover:bg-surface-100'
                    "
                    @click="typeFilter = v"
                  >
                    {{ v === "all" ? "All" : v === "income" ? "Income" : "Expenses" }}
                  </button>
                </div>
                <div class="flex items-center gap-2">
                  <Select
                    v-model="planMonth"
                    :options="monthOptions"
                    option-label="label"
                    option-value="value"
                    style="width: 110px"
                    size="small"
                  />
                  <div class="flex gap-0 border border-surface-200 rounded-lg overflow-hidden">
                    <button
                      class="px-2.5 py-1 text-xs font-semibold transition-colors"
                      :class="
                        viewMode === 'month'
                          ? 'bg-primary text-white'
                          : 'text-surface-500 hover:bg-surface-100'
                      "
                      @click="viewMode = 'month'"
                    >
                      Month
                    </button>
                    <button
                      class="px-2.5 py-1 text-xs font-semibold transition-colors"
                      :class="
                        viewMode === 'ytd'
                          ? 'bg-primary text-white'
                          : 'text-surface-500 hover:bg-surface-100'
                      "
                      @click="viewMode = 'ytd'"
                    >
                      YTD
                    </button>
                  </div>
                </div>
              </div>
              <div class="flex gap-2">
                <Button
                  label="Copy Year"
                  icon="pi pi-copy"
                  severity="secondary"
                  outlined
                  size="small"
                  @click="openCopyYearDialog"
                />
                <Button
                  label="Add Income"
                  icon="pi pi-plus"
                  severity="secondary"
                  outlined
                  size="small"
                  @click="openCreateDialog('income')"
                />
                <Button
                  label="Add Expense"
                  icon="pi pi-plus"
                  size="small"
                  @click="openCreateDialog('expense')"
                />
              </div>
            </div>

            <div v-if="loadingBudgets" class="flex justify-center py-16">
              <i class="pi pi-spin pi-spinner text-3xl text-surface-400" />
            </div>

            <!-- Leftover income summary -->
            <div
              v-if="!loadingBudgets && (planIncomeTotal > 0 || planExpenseTotal > 0)"
              class="flex flex-col sm:flex-row items-stretch sm:items-center gap-0 rounded-xl border border-surface-200 bg-surface-50 overflow-hidden"
            >
              <div class="flex-1 text-center px-4 py-3">
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0">
                  {{ planPeriodLabel }} Commission Income
                </p>
                <p class="text-lg font-bold text-emerald-600 m-0">{{ fmt(planIncomeTotal) }}</p>
              </div>
              <div class="hidden sm:block text-surface-300 text-lg font-light px-2">−</div>
              <div
                class="flex sm:hidden items-center justify-center gap-2 text-xs text-surface-400 border-t border-surface-200 py-1 px-4"
              >
                <span class="text-surface-300">−</span>
              </div>
              <div class="flex-1 text-center px-4 py-3">
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0">
                  {{ planPeriodLabel }} Expenses (budget)
                </p>
                <p class="text-lg font-bold text-primary m-0">{{ fmt(planExpenseTotal) }}</p>
              </div>
              <div class="hidden sm:block text-surface-300 text-lg font-light px-2">=</div>
              <div
                class="flex-1 text-center px-4 py-3 border-t sm:border-t-0 sm:border-l-2"
                :class="
                  planLeftover >= 0
                    ? 'border-emerald-300 bg-emerald-50'
                    : 'border-red-300 bg-red-50'
                "
              >
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Left Over</p>
                <p
                  class="text-lg font-bold m-0"
                  :class="planLeftover >= 0 ? 'text-emerald-600' : 'text-red-600'"
                >
                  {{ fmt(planLeftover) }}
                </p>
              </div>
            </div>

            <!-- Income section -->
            <template v-if="!loadingBudgets && (typeFilter === 'all' || typeFilter === 'income')">
              <div class="flex items-center gap-2 mb-1">
                <span class="text-xs font-semibold text-emerald-600 uppercase tracking-wider"
                  >Income</span
                >
                <span class="text-xs text-surface-400">{{ fmt(incomeAnnualTotal) }} / yr</span>
              </div>
              <DataTable
                :value="incomeRows"
                size="small"
                row-hover
                striped-rows
                v-model:expandedRows="expandedRows"
                data-key="id"
                class="mb-4"
              >
                <Column expander style="width: 3rem" />
                <Column header="Category" sortable sort-field="category">
                  <template #body="{ data }"
                    ><span class="text-sm font-semibold text-surface-900">{{ data.category }}</span
                    ><span
                      v-if="data.description"
                      class="hidden sm:inline text-xs text-surface-400 ml-1.5"
                      >{{ data.description }}</span
                    ></template
                  >
                </Column>
                <Column
                  header="Group"
                  header-class="hidden sm:table-cell"
                  body-class="hidden sm:table-cell"
                  ><template #body="{ data }"
                    ><span class="text-sm text-surface-500">{{
                      data.budget_group || "—"
                    }}</span></template
                  ></Column
                >
                <Column :header="`${planPeriodLabel} Budget`"
                  ><template #body="{ data }"
                    ><span class="text-sm font-semibold text-surface-900">{{
                      fmt(planBudget(data))
                    }}</span></template
                  ></Column
                >
                <Column :header="`${planPeriodLabel} Actual`">
                  <template #body="{ data }">
                    <div class="flex items-center gap-1.5">
                      <span
                        v-if="isCommissionRow(data)"
                        class="text-sm font-semibold text-emerald-700"
                        v-tooltip.top="'Auto-synced from commission earnings'"
                        >{{
                          planActualExpense(data) !== null
                            ? fmt(planActualExpense(data)!)
                            : planCommissionIncome() > 0
                              ? fmt(planCommissionIncome())
                              : fmt(planBudget(data))
                        }}</span
                      >
                      <button
                        v-else
                        class="text-sm font-semibold text-left px-1 py-0.5 rounded hover:bg-surface-100 transition-colors"
                        :class="
                          planActualExpense(data) !== null ? 'text-emerald-700' : 'text-surface-300'
                        "
                        @click="openActualDialog(data, planMonth)"
                      >
                        {{
                          planActualExpense(data) !== null
                            ? fmt(planActualExpense(data)!)
                            : "+ actual"
                        }}
                      </button>
                      <Tag
                        v-if="isCommissionRow(data)"
                        value="auto"
                        severity="success"
                        class="text-xs scale-90"
                      />
                    </div>
                  </template>
                </Column>
                <Column
                  header="Annual Budget"
                  sortable
                  sort-field="annual_total"
                  header-class="hidden md:table-cell"
                  body-class="hidden md:table-cell"
                  ><template #body="{ data }"
                    ><span class="text-sm font-semibold text-emerald-700">{{
                      fmt(annualTotal(data))
                    }}</span></template
                  ></Column
                >
                <Column header="" style="width: 5rem">
                  <template #body="{ data }"
                    ><div class="flex gap-1">
                      <Button
                        icon="pi pi-pencil"
                        size="small"
                        text
                        rounded
                        severity="secondary"
                        @click="openEditDialog(data)"
                      /><Button
                        icon="pi pi-trash"
                        size="small"
                        text
                        rounded
                        severity="danger"
                        @click="openDeleteDialog(data)"
                      /></div
                  ></template>
                </Column>
                <template #expansion="{ data }">
                  <div class="p-3 bg-surface-50">
                    <p
                      class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-3 m-0"
                    >
                      Monthly — {{ data.category }}
                    </p>
                    <div
                      class="grid grid-cols-4 sm:grid-cols-6 md:grid-cols-6 lg:grid-cols-12 gap-1.5"
                    >
                      <button
                        v-for="m in 12"
                        :key="m"
                        class="rounded-lg border text-center p-2 hover:border-primary hover:bg-primary/5 transition-colors cursor-pointer bg-surface-0"
                        :class="
                          monthActual(data, m) !== null
                            ? 'border-emerald-300'
                            : 'border-surface-200'
                        "
                        @click="openMonthDialog(data, m)"
                      >
                        <p class="text-xs text-surface-500 m-0">
                          {{ MONTH_NAMES[m - 1].slice(0, 3) }}
                        </p>
                        <p class="text-xs font-semibold text-surface-900 m-0">
                          {{ fmtCompact(monthAmount(data, m)) }}
                        </p>
                        <p
                          v-if="monthActual(data, m) !== null"
                          class="text-xs text-emerald-600 m-0"
                        >
                          {{ fmtCompact(monthActual(data, m)!) }}
                        </p>
                      </button>
                    </div>
                  </div>
                </template>
                <template #empty
                  ><div class="text-center py-6 text-sm text-surface-400">
                    No income categories for {{ selectedYear }}
                  </div></template
                >
              </DataTable>
            </template>

            <!-- Expense sections by group -->
            <template v-if="!loadingBudgets && (typeFilter === 'all' || typeFilter === 'expense')">
              <template v-for="group in expenseGroups" :key="group">
                <div class="flex items-center gap-2 mb-1">
                  <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider">{{
                    group || "Other"
                  }}</span>
                  <span class="text-xs text-surface-400"
                    >{{ fmt(groupAnnualTotal(group)) }} / yr</span
                  >
                </div>
                <DataTable
                  :value="expenseRowsByGroup(group)"
                  size="small"
                  row-hover
                  striped-rows
                  v-model:expandedRows="expandedRows"
                  data-key="id"
                  class="mb-4"
                >
                  <Column expander style="width: 3rem" />
                  <Column header="Category" sortable sort-field="category">
                    <template #body="{ data }"
                      ><span class="text-sm font-semibold text-surface-900">{{
                        data.category
                      }}</span
                      ><span
                        v-if="data.description"
                        class="hidden sm:inline text-xs text-surface-400 ml-1.5"
                        >{{ data.description }}</span
                      ></template
                    >
                  </Column>
                  <Column :header="`${planPeriodLabel} Budget`"
                    ><template #body="{ data }"
                      ><span class="text-sm font-semibold text-surface-900">{{
                        fmt(planBudget(data))
                      }}</span></template
                    ></Column
                  >
                  <Column :header="`${planPeriodLabel} Actual`">
                    <template #body="{ data }">
                      <div class="flex items-center gap-1.5">
                        <button
                          class="text-sm font-semibold text-left px-1 py-0.5 rounded hover:bg-surface-100 transition-colors"
                          :class="
                            planActualExpense(data) !== null
                              ? planActualExpense(data)! > planBudget(data)
                                ? 'text-red-600'
                                : 'text-primary'
                              : 'text-surface-300'
                          "
                          @click="openActualDialog(data, planMonth)"
                        >
                          {{
                            planActualExpense(data) !== null
                              ? fmt(planActualExpense(data)!)
                              : "+ actual"
                          }}
                        </button>
                        <span
                          v-if="planActualExpense(data) !== null"
                          class="text-xs"
                          :class="
                            planActualExpense(data)! > planBudget(data)
                              ? 'text-red-500'
                              : 'text-emerald-600'
                          "
                        >
                          {{
                            planActualExpense(data)! > planBudget(data)
                              ? `+${fmtCompact(planActualExpense(data)! - planBudget(data))}`
                              : `-${fmtCompact(planBudget(data) - planActualExpense(data)!)}`
                          }}
                        </span>
                      </div>
                    </template>
                  </Column>
                  <Column
                    header="Annual"
                    sortable
                    sort-field="annual_total"
                    header-class="hidden md:table-cell"
                    body-class="hidden md:table-cell"
                    ><template #body="{ data }"
                      ><span class="text-sm font-semibold text-primary">{{
                        fmt(annualTotal(data))
                      }}</span></template
                    ></Column
                  >
                  <Column
                    header="Tax"
                    header-class="hidden sm:table-cell"
                    body-class="hidden sm:table-cell"
                  >
                    <template #body="{ data }"
                      ><Tag v-if="data.is_deductible" value="Yes" severity="success" /><span
                        v-else
                        class="text-surface-300 text-sm"
                        >—</span
                      ></template
                    >
                  </Column>
                  <Column header="" style="width: 5rem">
                    <template #body="{ data }"
                      ><div class="flex gap-1">
                        <Button
                          icon="pi pi-pencil"
                          size="small"
                          text
                          rounded
                          severity="secondary"
                          @click="openEditDialog(data)"
                        /><Button
                          icon="pi pi-trash"
                          size="small"
                          text
                          rounded
                          severity="danger"
                          @click="openDeleteDialog(data)"
                        /></div
                    ></template>
                  </Column>
                  <template #expansion="{ data }">
                    <div class="p-3 bg-surface-50">
                      <p
                        class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-3 m-0"
                      >
                        Monthly — {{ data.category }}
                      </p>
                      <div
                        class="grid grid-cols-4 sm:grid-cols-6 md:grid-cols-6 lg:grid-cols-12 gap-1.5"
                      >
                        <button
                          v-for="m in 12"
                          :key="m"
                          class="rounded-lg border text-center p-2 hover:border-primary hover:bg-primary/5 transition-colors cursor-pointer bg-surface-0"
                          :class="
                            monthActual(data, m) !== null &&
                            monthActual(data, m)! > monthAmount(data, m)
                              ? 'border-red-300'
                              : monthActual(data, m) !== null
                                ? 'border-primary/40'
                                : 'border-surface-200'
                          "
                          @click="openMonthDialog(data, m)"
                        >
                          <p class="text-xs text-surface-500 m-0">
                            {{ MONTH_NAMES[m - 1].slice(0, 3) }}
                          </p>
                          <p class="text-xs font-semibold text-surface-900 m-0">
                            {{ fmtCompact(monthAmount(data, m)) }}
                          </p>
                          <p
                            v-if="monthActual(data, m) !== null"
                            class="text-xs m-0"
                            :class="
                              monthActual(data, m)! > monthAmount(data, m)
                                ? 'text-red-600'
                                : 'text-primary'
                            "
                          >
                            {{ fmtCompact(monthActual(data, m)!) }}
                          </p>
                        </button>
                      </div>
                    </div>
                  </template>
                  <template #empty
                    ><div class="text-center py-4 text-sm text-surface-400">
                      No items in this group
                    </div></template
                  >
                </DataTable>
              </template>
            </template>
          </div>
        </TabPanel>

        <!-- DEBT PAYOFF TAB -->
        <TabPanel value="debt">
          <div class="space-y-5 pt-2">
            <div class="flex items-center justify-between flex-wrap gap-3">
              <span class="text-sm text-surface-500"
                ><span class="font-semibold text-surface-900">{{ debts.length }}</span> active
                debts</span
              >
              <Button
                label="Add Debt"
                icon="pi pi-plus"
                size="small"
                @click="openDebtDialog(null)"
              />
            </div>

            <div v-if="debts.length > 0" class="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <Card>
                <template #content>
                  <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">
                    Total Debt
                  </p>
                  <p class="text-2xl font-bold text-red-600 m-0">{{ fmt(totalDebt) }}</p>
                </template>
              </Card>
              <Card>
                <template #content>
                  <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">
                    Min. Payments / Mo
                  </p>
                  <p class="text-2xl font-bold text-surface-700 m-0">{{ fmt(totalMinPayment) }}</p>
                </template>
              </Card>
              <Card>
                <template #content>
                  <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">
                    Monthly Extra Payment
                  </p>
                  <InputNumber
                    v-model="extraPayment"
                    prefix="$"
                    :min-fraction-digits="0"
                    :max-fraction-digits="0"
                    class="w-full"
                    size="small"
                    @update:model-value="recalcPayoff"
                  />
                </template>
              </Card>
              <Card>
                <template #content>
                  <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Strategy</p>
                  <div class="flex gap-1 flex-wrap mt-1">
                    <button
                      v-for="s in strategies"
                      :key="s.value"
                      class="px-2 py-1 text-xs font-semibold rounded transition-colors border"
                      :class="
                        payoffStrategy === s.value
                          ? 'bg-primary text-white border-primary'
                          : 'border-surface-200 text-surface-500 hover:bg-surface-100'
                      "
                      @click="
                        payoffStrategy = s.value as 'snowball' | 'avalanche' | 'rate';
                        recalcPayoff();
                      "
                    >
                      {{ s.label }}
                    </button>
                  </div>
                </template>
              </Card>
            </div>

            <DataTable
              v-if="debts.length > 0"
              :value="debtsInOrder"
              size="small"
              row-hover
              striped-rows
              data-key="id"
              scroll-height="flex"
            >
              <Column header="#" style="width: 2.5rem"
                ><template #body="{ index }"
                  ><span class="text-sm font-semibold text-surface-500">{{
                    index + 1
                  }}</span></template
                ></Column
              >
              <Column header="Debt">
                <template #body="{ data }">
                  <span class="text-sm font-semibold text-surface-900">{{ data.name }}</span>
                  <Tag
                    :value="debtTypeLabel(data.debt_type)"
                    severity="secondary"
                    class="ml-2 text-xs hidden sm:inline-flex"
                  />
                </template>
              </Column>
              <Column header="Balance">
                <template #body="{ data }">
                  <span class="text-sm font-semibold text-red-600">{{ fmt(data.balance) }}</span>
                  <span
                    v-if="data.credit_limit"
                    class="hidden sm:inline text-xs text-surface-400 ml-1"
                    >/ {{ fmt(data.credit_limit) }}</span
                  >
                </template>
              </Column>
              <Column
                header="Rate"
                header-class="hidden sm:table-cell"
                body-class="hidden sm:table-cell"
                ><template #body="{ data }"
                  ><span class="text-sm text-surface-700"
                    >{{ (data.interest_rate * 100).toFixed(2) }}%</span
                  ></template
                ></Column
              >
              <Column
                header="Min. Pmt"
                header-class="hidden sm:table-cell"
                body-class="hidden sm:table-cell"
                ><template #body="{ data }"
                  ><span class="text-sm text-surface-700">{{
                    fmt(data.minimum_payment)
                  }}</span></template
                ></Column
              >
              <Column header="Payoff">
                <template #body="{ data }">
                  <span
                    v-if="payoffMonths(data.id) !== null"
                    class="text-sm font-semibold text-surface-900"
                    >{{ payoffMonths(data.id) }} mo</span
                  >
                  <span v-else class="text-surface-300 text-sm">—</span>
                </template>
              </Column>
              <Column
                header="Interest"
                header-class="hidden md:table-cell"
                body-class="hidden md:table-cell"
              >
                <template #body="{ data }">
                  <span
                    v-if="payoffInterest(data.id) !== null"
                    class="text-sm font-semibold text-red-600"
                    >{{ fmt(payoffInterest(data.id)!) }}</span
                  >
                  <span v-else class="text-surface-300 text-sm">—</span>
                </template>
              </Column>
              <Column header="" style="width: 5rem">
                <template #body="{ data }"
                  ><div class="flex gap-1">
                    <Button
                      icon="pi pi-pencil"
                      size="small"
                      text
                      rounded
                      severity="secondary"
                      @click="openDebtDialog(data)"
                    /><Button
                      icon="pi pi-trash"
                      size="small"
                      text
                      rounded
                      severity="danger"
                      @click="confirmDeleteDebt(data)"
                    /></div
                ></template>
              </Column>
            </DataTable>

            <!-- Payoff summary -->
            <div v-if="payoffPlan.length > 0" class="grid grid-cols-2 md:grid-cols-4 gap-4">
              <Card>
                <template #content>
                  <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">
                    Debt-Free In
                  </p>
                  <p class="text-2xl font-bold text-primary m-0">{{ overallPayoffMonths }} mo</p>
                  <p class="text-xs text-surface-400 m-0">
                    ≈
                    {{ overallPayoffMonths !== null ? Math.ceil(overallPayoffMonths / 12) : "?" }}
                    years
                  </p>
                </template>
              </Card>
              <Card>
                <template #content>
                  <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">
                    Total Interest
                  </p>
                  <p class="text-2xl font-bold text-red-600 m-0">{{ fmt(overallInterest) }}</p>
                </template>
              </Card>
              <Card>
                <template #content>
                  <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">
                    Interest Saved
                  </p>
                  <p class="text-2xl font-bold text-emerald-600 m-0">{{ fmt(interestSaved) }}</p>
                  <p class="text-xs text-surface-400 m-0">vs. min-only</p>
                </template>
              </Card>
              <Card>
                <template #content>
                  <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">
                    Months Saved
                  </p>
                  <p class="text-2xl font-bold text-emerald-600 m-0">{{ monthsSaved }}</p>
                </template>
              </Card>
            </div>

            <!-- Payoff schedule -->
            <Card v-if="payoffSchedule.length > 0">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                  >Payoff Schedule</span
                >
                <span class="text-xs text-surface-400 font-normal ml-2"
                  >{{ payoffStrategyLabel }} · ${{
                    (totalMinPayment + (extraPayment ?? 0)).toFixed(0)
                  }}/mo</span
                >
              </template>
              <template #content>
                <DataTable :value="payoffSchedule.slice(0, 24)" size="small" class="text-xs">
                  <Column field="month" header="Mo." style="width: 2.5rem"
                    ><template #body="{ data }"
                      ><span class="font-semibold text-surface-700">{{
                        data.month
                      }}</span></template
                    ></Column
                  >
                  <Column
                    field="label"
                    header="Date"
                    header-class="hidden sm:table-cell"
                    body-class="hidden sm:table-cell"
                    ><template #body="{ data }"
                      ><span class="text-surface-600">{{ data.label }}</span></template
                    ></Column
                  >
                  <Column header="Payment"
                    ><template #body="{ data }"
                      ><span class="font-semibold text-surface-900">{{
                        fmt(data.payment)
                      }}</span></template
                    ></Column
                  >
                  <Column
                    header="Principal"
                    header-class="hidden sm:table-cell"
                    body-class="hidden sm:table-cell"
                    ><template #body="{ data }"
                      ><span class="text-primary font-semibold">{{
                        fmt(data.principal)
                      }}</span></template
                    ></Column
                  >
                  <Column header="Interest"
                    ><template #body="{ data }"
                      ><span class="text-red-600">{{ fmt(data.interest) }}</span></template
                    ></Column
                  >
                  <Column header="Remaining"
                    ><template #body="{ data }"
                      ><span class="text-surface-700">{{ fmt(data.remaining) }}</span></template
                    ></Column
                  >
                  <Column
                    header="Focus Debt"
                    header-class="hidden md:table-cell"
                    body-class="hidden md:table-cell"
                    ><template #body="{ data }"
                      ><span class="text-surface-500">{{ data.focusDebt }}</span></template
                    ></Column
                  >
                </DataTable>
              </template>
            </Card>

            <div v-if="debts.length === 0" class="text-center py-16 text-sm text-surface-400">
              <i class="pi pi-credit-card text-3xl mb-3 block text-surface-300" />
              No debts added yet. Click "Add Debt" to get started.
            </div>
          </div>
        </TabPanel>

        <!-- TAX DOCUMENTS TAB -->
        <TabPanel value="tax-docs">
          <div class="space-y-5 pt-2">
            <div class="flex items-center justify-between flex-wrap gap-3">
              <div class="flex items-center gap-3">
                <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
                  >Year</label
                >
                <Select
                  v-model="taxYear"
                  :options="yearOptions"
                  style="width: 120px"
                  size="small"
                  @change="loadTaxDocuments"
                />
              </div>
              <div class="flex gap-2">
                <Button
                  label="Export CSV"
                  icon="pi pi-file-export"
                  severity="secondary"
                  outlined
                  size="small"
                  @click="exportTaxCSV"
                />
                <Button
                  label="Upload Receipt"
                  icon="pi pi-upload"
                  size="small"
                  @click="showUploadDialog = true"
                />
              </div>
            </div>
            <div v-if="taxSummary" class="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <Card
                ><template #content
                  ><p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">
                    Total Expenses
                  </p>
                  <p class="text-2xl font-bold text-primary m-0">
                    {{ fmt(taxSummary.grand_total) }}
                  </p>
                  <p class="text-xs text-surface-400 m-0 mt-1">{{ taxYear }}</p></template
                ></Card
              >
              <Card
                ><template #content
                  ><p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">
                    Total Receipts
                  </p>
                  <p class="text-2xl font-bold text-surface-700 m-0">
                    {{ taxSummary.total_receipts }}
                  </p></template
                ></Card
              >
              <Card
                ><template #content
                  ><p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">
                    Categories Used
                  </p>
                  <p class="text-2xl font-bold text-surface-700 m-0">
                    {{ taxSummary.categories?.length ?? 0 }}
                  </p></template
                ></Card
              >
            </div>
            <Card>
              <template #title
                ><span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                  >Receipts &amp; Documents</span
                ></template
              >
              <template #content>
                <div v-if="loadingDocs" class="flex justify-center py-10">
                  <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
                </div>
                <DataTable v-else :value="taxDocuments" size="small" row-hover striped-rows>
                  <Column header="Filename"
                    ><template #body="{ data }"
                      ><span class="text-sm font-semibold text-surface-900">{{
                        data.filename
                      }}</span></template
                    ></Column
                  >
                  <Column header="Tax Category"
                    ><template #body="{ data }"
                      ><span class="text-sm text-surface-700">{{
                        data.tax_category_label || "—"
                      }}</span></template
                    ></Column
                  >
                  <Column header="Expense Date"
                    ><template #body="{ data }"
                      ><span class="text-sm text-surface-700">{{
                        formatDate(data.expense_date)
                      }}</span></template
                    ></Column
                  >
                  <Column header="Amount"
                    ><template #body="{ data }"
                      ><span
                        v-if="data.expense_amount"
                        class="text-sm font-semibold text-primary"
                        >{{ fmt(data.expense_amount) }}</span
                      ><span v-else class="text-surface-300">—</span></template
                    ></Column
                  >
                  <Column header="Notes"
                    ><template #body="{ data }"
                      ><span class="text-sm text-surface-500">{{
                        data.notes || "—"
                      }}</span></template
                    ></Column
                  >
                  <Column header="" style="width: 7rem">
                    <template #body="{ data }"
                      ><div class="flex gap-1">
                        <Button
                          icon="pi pi-download"
                          size="small"
                          text
                          rounded
                          severity="secondary"
                          v-tooltip.top="'Download'"
                          @click="downloadDoc(data)"
                        /><Button
                          icon="pi pi-trash"
                          size="small"
                          text
                          rounded
                          severity="danger"
                          v-tooltip.top="'Delete'"
                          @click="confirmDeleteDoc(data)"
                        /></div
                    ></template>
                  </Column>
                  <template #empty
                    ><div class="text-center py-10 text-sm text-surface-400">
                      No receipts for {{ taxYear }}
                    </div></template
                  >
                </DataTable>
              </template>
            </Card>
          </div>
        </TabPanel>
      </TabPanels>
    </Tabs>

    <!-- DIALOGS -->

    <!-- Budget Create/Edit -->
    <Dialog
      v-model:visible="showBudgetDialog"
      :header="editingBudget.id ? 'Edit Budget Item' : 'New Budget Item'"
      :style="{ width: '560px' }"
      modal
    >
      <div class="space-y-4 pt-2">
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Type</label
            >
            <div class="flex gap-2">
              <div
                v-for="t in ['income', 'expense'] as const"
                :key="t"
                class="flex-1 border rounded-lg p-2 cursor-pointer text-center transition-colors"
                :class="
                  editingBudget.budget_type === t
                    ? 'border-primary bg-primary/5 text-primary'
                    : 'border-surface-200 text-surface-500 hover:border-surface-300'
                "
                @click="editingBudget.budget_type = t"
              >
                <span class="capitalize text-sm font-semibold">{{ t }}</span>
              </div>
            </div>
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Category *</label
            >
            <InputText
              v-model="editingBudget.category"
              class="w-full"
              size="small"
              placeholder="e.g. Salary, Rent"
            />
          </div>
        </div>
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Group</label
            >
            <Select
              v-model="editingBudget.budget_group"
              :options="
                editingBudget.budget_type === 'income' ? incomeGroupOptions : expenseGroupOptions
              "
              show-clear
              placeholder="Select group"
              class="w-full"
              size="small"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >{{ editingBudget.id ? "Year" : "Monthly Amount ($)" }}</label
            >
            <InputNumber
              v-if="!editingBudget.id"
              v-model="editingBudget.initial_amount"
              class="w-full"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              prefix="$"
              size="small"
            />
            <Select
              v-else
              v-model="editingBudget.year"
              :options="yearOptions"
              class="w-full"
              size="small"
            />
          </div>
        </div>
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Description</label
            >
            <InputText
              v-model="editingBudget.description"
              class="w-full"
              size="small"
              placeholder="Optional"
            />
          </div>
          <div v-if="!editingBudget.id">
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Year</label
            >
            <Select
              v-model="editingBudget.year"
              :options="yearOptions"
              class="w-full"
              size="small"
            />
          </div>
        </div>
        <div v-if="editingBudget.budget_type === 'expense'" class="grid grid-cols-2 gap-4">
          <div class="flex items-center gap-3 pt-1">
            <ToggleSwitch v-model="editingBudget.is_deductible" input-id="is-deductible" />
            <label for="is-deductible" class="text-sm text-surface-700 cursor-pointer"
              >Tax Deductible</label
            >
          </div>
          <div v-if="editingBudget.is_deductible">
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Tax Category</label
            >
            <Select
              v-model="editingBudget.tax_category_id"
              :options="taxCategoryOptions"
              option-label="title"
              option-value="value"
              show-clear
              class="w-full"
              size="small"
              placeholder="Select category"
            />
          </div>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showBudgetDialog = false" />
        <Button label="Save" :loading="savingBudget" @click="saveBudget" />
      </template>
    </Dialog>

    <!-- Month Budget Edit -->
    <Dialog
      v-model:visible="showMonthDialog"
      :header="`${MONTH_NAMES[(editingMonth.month ?? 1) - 1]} — ${editingMonth.budget_category}`"
      :style="{ width: '420px' }"
      modal
    >
      <div class="space-y-4 pt-2">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Budgeted ($)</label
          >
          <InputNumber
            v-model="editingMonth.amount"
            class="w-full"
            :min-fraction-digits="2"
            :max-fraction-digits="2"
            prefix="$"
            size="small"
            autofocus
          />
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Notes</label
          >
          <Textarea
            v-model="editingMonth.notes"
            class="w-full"
            rows="2"
            size="small"
            placeholder="Optional"
          />
        </div>
        <div class="flex items-start gap-3 p-3 bg-surface-50 rounded-lg">
          <Checkbox v-model="editingMonth.rollover" input-id="rollover" binary />
          <div>
            <label for="rollover" class="text-sm font-semibold text-surface-700 cursor-pointer"
              >Apply to remaining months</label
            >
            <p class="text-xs text-surface-500 m-0 mt-0.5">
              Sets {{ MONTH_NAMES[(editingMonth.month ?? 1) - 1] }}–Dec to ${{
                (editingMonth.amount ?? 0).toFixed(2)
              }}
            </p>
          </div>
        </div>
      </div>
      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          text
          @click="showMonthDialog = false"
          :disabled="savingMonth"
        />
        <Button label="Save" :loading="savingMonth" @click="saveMonth" />
      </template>
    </Dialog>

    <!-- Actual Amount Edit -->
    <Dialog
      v-model:visible="showActualDialog"
      :header="`Actual — ${editingActual.budget_category} ${MONTH_NAMES[(editingActual.month ?? 1) - 1]}`"
      :style="{ width: '380px' }"
      modal
    >
      <div class="space-y-4 pt-2">
        <p class="text-xs text-surface-500 m-0">
          Budgeted:
          <span class="font-semibold text-surface-900">{{ fmt(editingActual.budgeted ?? 0) }}</span>
        </p>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Actual Amount ($)</label
          >
          <InputNumber
            v-model="editingActual.actual_amount"
            class="w-full"
            :min-fraction-digits="2"
            :max-fraction-digits="2"
            prefix="$"
            size="small"
            autofocus
          />
        </div>
        <Button
          label="Clear Actual"
          icon="pi pi-times"
          severity="secondary"
          text
          size="small"
          @click="editingActual.actual_amount = null"
        />
      </div>
      <template #footer>
        <Button
          label="Cancel"
          severity="secondary"
          text
          @click="showActualDialog = false"
          :disabled="savingActual"
        />
        <Button label="Save" :loading="savingActual" @click="saveActual" />
      </template>
    </Dialog>

    <!-- Delete Budget -->
    <Dialog
      v-model:visible="showDeleteDialog"
      header="Delete Budget Item"
      :style="{ width: '380px' }"
      modal
    >
      <p class="text-sm text-surface-700 m-0">
        Delete <strong>{{ budgetToDelete?.category }}</strong
        >? All monthly records will be removed.
      </p>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showDeleteDialog = false" />
        <Button
          label="Delete"
          severity="danger"
          :loading="deletingBudget"
          @click="confirmDeleteBudget"
        />
      </template>
    </Dialog>

    <!-- Copy Year -->
    <Dialog
      v-model:visible="showCopyYearDialog"
      header="Copy Budget Year"
      :style="{ width: '400px' }"
      modal
    >
      <div class="space-y-4 pt-2">
        <p class="text-sm text-surface-700 m-0">
          Copy all budget categories and amounts from one year to another.
        </p>
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >From Year</label
            ><Select v-model="copyFrom" :options="yearOptions" class="w-full" size="small" />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >To Year</label
            ><Select v-model="copyTo" :options="yearOptions" class="w-full" size="small" />
          </div>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showCopyYearDialog = false" />
        <Button label="Copy" :loading="copyingYear" @click="executeCopyYear" />
      </template>
    </Dialog>

    <!-- Debt Create/Edit -->
    <Dialog
      v-model:visible="showDebtDialog"
      :header="editingDebt.id ? 'Edit Debt' : 'Add Debt'"
      :style="{ width: '520px' }"
      modal
    >
      <div class="space-y-4 pt-2">
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Name *</label
            >
            <InputText
              v-model="editingDebt.name"
              class="w-full"
              size="small"
              placeholder="e.g. Visa Card"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Type</label
            >
            <Select
              v-model="editingDebt.debt_type"
              :options="debtTypeOptions"
              option-label="label"
              option-value="value"
              class="w-full"
              size="small"
            />
          </div>
        </div>
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Current Balance ($) *</label
            >
            <InputNumber
              v-model="editingDebt.balance"
              class="w-full"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              prefix="$"
              size="small"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Annual Interest Rate (%) *</label
            >
            <InputNumber
              v-model="editingDebt.interest_rate_pct"
              class="w-full"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              suffix="%"
              size="small"
              placeholder="19.99"
            />
          </div>
        </div>
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Minimum Payment ($) *</label
            >
            <InputNumber
              v-model="editingDebt.minimum_payment"
              class="w-full"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              prefix="$"
              size="small"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Credit Limit ($)</label
            >
            <InputNumber
              v-model="editingDebt.credit_limit"
              class="w-full"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              prefix="$"
              size="small"
              placeholder="Optional"
            />
          </div>
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Notes</label
          >
          <Textarea
            v-model="editingDebt.notes"
            class="w-full"
            rows="2"
            size="small"
            placeholder="Optional"
          />
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showDebtDialog = false" />
        <Button label="Save" :loading="savingDebt" @click="saveDebt" />
      </template>
    </Dialog>

    <!-- Delete Debt -->
    <Dialog
      v-model:visible="showDeleteDebtDialog"
      header="Delete Debt"
      :style="{ width: '360px' }"
      modal
    >
      <p class="text-sm text-surface-700 m-0">
        Delete <strong>{{ debtToDelete?.name }}</strong
        >?
      </p>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showDeleteDebtDialog = false" />
        <Button
          label="Delete"
          severity="danger"
          :loading="deletingDebt"
          @click="executeDeleteDebt"
        />
      </template>
    </Dialog>

    <!-- Upload Receipt -->
    <Dialog
      v-model:visible="showUploadDialog"
      header="Upload Business Receipt"
      :style="{ width: '540px' }"
      modal
    >
      <div class="space-y-4 pt-2">
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >File *</label
          >
          <input
            type="file"
            accept=".pdf,.jpg,.jpeg,.png,.gif"
            class="block w-full text-sm text-surface-700 file:mr-3 file:py-1.5 file:px-3 file:rounded file:border-0 file:text-xs file:font-semibold file:bg-primary/10 file:text-primary hover:file:bg-primary/20 cursor-pointer"
            @change="onFileSelected"
          />
          <p v-if="uploadErrors.file" class="text-xs text-red-500 mt-1 m-0">
            {{ uploadErrors.file }}
          </p>
        </div>
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Document Type *</label
            >
            <Select
              v-model="uploadForm.document_category_id"
              :options="docCategories"
              option-label="name"
              option-value="id"
              class="w-full"
              size="small"
              placeholder="Select type"
            />
            <p v-if="uploadErrors.document_category_id" class="text-xs text-red-500 mt-1 m-0">
              {{ uploadErrors.document_category_id }}
            </p>
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Tax Category *</label
            >
            <Select
              v-model="uploadForm.tax_category_id"
              :options="taxCategoryOptions"
              option-label="title"
              option-value="value"
              class="w-full"
              size="small"
              placeholder="Select category"
            />
            <p v-if="uploadErrors.tax_category_id" class="text-xs text-red-500 mt-1 m-0">
              {{ uploadErrors.tax_category_id }}
            </p>
          </div>
        </div>
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Expense Date *</label
            >
            <InputText v-model="uploadForm.expense_date" type="date" class="w-full" size="small" />
            <p v-if="uploadErrors.expense_date" class="text-xs text-red-500 mt-1 m-0">
              {{ uploadErrors.expense_date }}
            </p>
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Amount ($) *</label
            >
            <InputNumber
              v-model="uploadForm.expense_amount"
              class="w-full"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              prefix="$"
              size="small"
            />
            <p v-if="uploadErrors.expense_amount" class="text-xs text-red-500 mt-1 m-0">
              {{ uploadErrors.expense_amount }}
            </p>
          </div>
        </div>
        <div>
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
            >Notes</label
          >
          <Textarea
            v-model="uploadForm.notes"
            class="w-full"
            rows="2"
            size="small"
            placeholder="Optional"
          />
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text @click="showUploadDialog = false" />
        <Button label="Upload" icon="pi pi-upload" :loading="uploadingDoc" @click="uploadReceipt" />
      </template>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { useToast } from "primevue/usetoast";
import {
  shareContent,
  hapticSuccess,
  hapticError,
  hapticWarning,
  isNative,
} from "@/composables/useCapacitor";
import Card from "primevue/card";
import Button from "primevue/button";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import InputNumber from "primevue/inputnumber";
import Textarea from "primevue/textarea";
import Select from "primevue/select";
import Tag from "primevue/tag";
import Tabs from "primevue/tabs";
import TabList from "primevue/tablist";
import Tab from "primevue/tab";
import TabPanels from "primevue/tabpanels";
import TabPanel from "primevue/tabpanel";
import ToggleSwitch from "primevue/toggleswitch";
import Checkbox from "primevue/checkbox";
import {
  budgetApi,
  debtApi,
  type Budget,
  type TaxDocument,
  type TaxSummary,
  type TaxCategoryOption,
  type DocCategory,
  type Debt,
} from "@/services/budgetApi";
import {
  policyRewriteAnalyticsApi,
  type RewriteEarningsMonthly as EarningsMonthly,
} from "@/services/policyRewriteAnalyticsApi";
import { fmtDate } from "@/utils/datetime";

const MONTH_NAMES = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
];
const CURRENT_YEAR = new Date().getFullYear();
const yearOptions = Array.from({ length: 6 }, (_, i) => CURRENT_YEAR - 2 + i);
const monthOptions = MONTH_NAMES.map((l, i) => ({ label: l, value: i + 1 }));
const expenseGroupOptions = [
  "Housing",
  "Transport",
  "Food",
  "Personal",
  "Business",
  "Savings",
  "Debt",
  "Insurance",
  "Other",
];
const incomeGroupOptions = ["Commission", "Employment", "Business", "Investment", "Other"];
const debtTypeOptions = [
  { label: "Credit Card", value: "credit_card" },
  { label: "Line of Credit", value: "loc" },
  { label: "Other", value: "other" },
];
const strategies = [
  { label: "Snowball", value: "snowball" },
  { label: "Avalanche", value: "avalanche" },
  { label: "Highest Rate", value: "rate" },
];

const toast = useToast();
const activeTab = ref("overview");
const selectedYear = ref(CURRENT_YEAR);
const overviewYear = ref(CURRENT_YEAR);
const overviewMonth = ref(new Date().getMonth() + 1);
const planMonth = ref(new Date().getMonth() + 1);
const typeFilter = ref<"all" | "income" | "expense">("all");
const viewMode = ref<"month" | "ytd">("month");

const budgets = ref<Budget[]>([]);
const loadingBudgets = ref(false);
const earningsMonthly = ref<EarningsMonthly[]>([]);
const earningsError = ref("");
const expandedRows = ref<Record<string, boolean>>({});
const taxCategoryOptions = ref<TaxCategoryOption[]>([]);
const taxDocuments = ref<TaxDocument[]>([]);
const taxSummary = ref<TaxSummary | null>(null);
const loadingDocs = ref(false);
const taxYear = ref(CURRENT_YEAR);
const docCategories = ref<DocCategory[]>([]);
const debts = ref<Debt[]>([]);
const extraPayment = ref<number | null>(null);
const payoffStrategy = ref<"snowball" | "avalanche" | "rate">("snowball");

interface PayoffEntry {
  debtId: number;
  months: number;
  interest: number;
}
const payoffResults = ref<PayoffEntry[]>([]);

interface ScheduleRow {
  month: number;
  label: string;
  payment: number;
  principal: number;
  interest: number;
  remaining: number;
  focusDebt: string;
}
const payoffSchedule = ref<ScheduleRow[]>([]);

const showBudgetDialog = ref(false);
const savingBudget = ref(false);
const editingBudget = ref({
  id: null as number | null,
  category: "",
  budget_type: "expense" as "income" | "expense",
  budget_group: null as string | null,
  description: "",
  initial_amount: 0,
  is_deductible: false,
  tax_category_id: null as number | null,
  year: CURRENT_YEAR,
});

const showMonthDialog = ref(false);
const savingMonth = ref(false);
const editingMonth = ref({
  budget_id: null as number | null,
  budget_category: "",
  month: 1,
  amount: 0,
  notes: "",
  rollover: false,
});

const showActualDialog = ref(false);
const savingActual = ref(false);
const editingActual = ref({
  budget_id: null as number | null,
  budget_category: "",
  month: 1,
  actual_amount: null as number | null,
  budgeted: 0,
});

const showDeleteDialog = ref(false);
const deletingBudget = ref(false);
const budgetToDelete = ref<Budget | null>(null);
const showCopyYearDialog = ref(false);
const copyingYear = ref(false);
const copyFrom = ref(CURRENT_YEAR - 1);
const copyTo = ref(CURRENT_YEAR);

const showDebtDialog = ref(false);
const savingDebt = ref(false);
const showDeleteDebtDialog = ref(false);
const deletingDebt = ref(false);
const debtToDelete = ref<Debt | null>(null);
const editingDebt = ref({
  id: null as number | null,
  name: "",
  debt_type: "credit_card" as "credit_card" | "loc" | "other",
  balance: null as number | null,
  interest_rate_pct: null as number | null,
  minimum_payment: null as number | null,
  credit_limit: null as number | null,
  notes: "",
  is_active: true,
});

const showUploadDialog = ref(false);
const uploadingDoc = ref(false);
const uploadForm = ref({
  file: null as File | null,
  document_category_id: null as number | null,
  tax_category_id: null as number | null,
  expense_date: new Date().toISOString().split("T")[0] ?? "",
  expense_amount: null as number | null,
  notes: "",
});
const uploadErrors = ref<Record<string, string>>({});

// ── Computed: budget ──────────────────────────────────────────────────────────
const filteredBudgets = computed(() => budgets.value.filter((b) => b.year === selectedYear.value));
const incomeRows = computed(() =>
  filteredBudgets.value
    .filter((b) => b.budget_type === "income")
    .sort((a, b) => a.category.localeCompare(b.category)),
);
const expenseRows = computed(() =>
  filteredBudgets.value
    .filter((b) => b.budget_type !== "income")
    .sort((a, b) => a.category.localeCompare(b.category)),
);
const expenseGroups = computed(() => {
  const seen = new Set<string>();
  return expenseRows.value
    .map((b) => b.budget_group ?? "")
    .filter((g) => !seen.has(g) && seen.add(g))
    .sort((a, b) => (a || "zzz").localeCompare(b || "zzz"));
});
const incomeAnnualTotal = computed(() => incomeRows.value.reduce((s, b) => s + annualTotal(b), 0));

function expenseRowsByGroup(group: string) {
  return expenseRows.value.filter((b) => (b.budget_group ?? "") === group);
}
function groupAnnualTotal(group: string) {
  return expenseRowsByGroup(group).reduce((s, b) => s + annualTotal(b), 0);
}

// ── Computed: overview ────────────────────────────────────────────────────────
const overviewBudgets = computed(() => budgets.value.filter((b) => b.year === overviewYear.value));
const overviewExpenseRows = computed(() =>
  overviewBudgets.value.filter((b) => b.budget_type !== "income"),
);
const overviewIncomeRows = computed(() =>
  overviewBudgets.value.filter((b) => b.budget_type === "income"),
);
const overviewIncomeBudget = computed(() =>
  overviewIncomeRows.value.reduce((s, b) => s + monthAmount(b, overviewMonth.value), 0),
);
const overviewIncomeActual = computed(() => {
  // Prefer commission earnings as income actual; fall back to manual actual or budget amount
  const commEarnings = commissionEarningsForMonth(overviewMonth.value, overviewYear.value);
  if (commEarnings !== null) return commEarnings;
  return overviewIncomeRows.value.reduce(
    (s, b) => s + (monthActual(b, overviewMonth.value) ?? monthAmount(b, overviewMonth.value)),
    0,
  );
});
const overviewExpenseBudget = computed(() =>
  overviewExpenseRows.value.reduce((s, b) => s + monthAmount(b, overviewMonth.value), 0),
);
const overviewExpenseActual = computed(() =>
  overviewExpenseRows.value.reduce(
    (s, b) => s + (monthActual(b, overviewMonth.value) ?? monthAmount(b, overviewMonth.value)),
    0,
  ),
);
const overviewNetBudget = computed(() => overviewIncomeBudget.value - overviewExpenseBudget.value);
const overviewNetActual = computed(() => overviewIncomeActual.value - overviewExpenseActual.value);
const overBudgetCount = computed(
  () =>
    overviewExpenseRows.value.filter((b) => {
      const a = monthActual(b, overviewMonth.value);
      return a !== null && a > monthAmount(b, overviewMonth.value);
    }).length,
);
const overviewGroups = computed(() => {
  const m = new Map<string, { name: string; budget: number; actual: number; rows: Budget[] }>();
  for (const b of overviewExpenseRows.value) {
    const g = b.budget_group ?? "Other";
    if (!m.has(g)) m.set(g, { name: g, budget: 0, actual: 0, rows: [] });
    const e = m.get(g)!;
    e.budget += monthAmount(b, overviewMonth.value);
    e.actual += monthActual(b, overviewMonth.value) ?? monthAmount(b, overviewMonth.value);
    e.rows.push(b);
  }
  return [...m.values()].sort((a, b) => a.name.localeCompare(b.name));
});

// ── Computed: debt ────────────────────────────────────────────────────────────
const totalDebt = computed(() => debts.value.reduce((s, d) => s + d.balance, 0));
const totalMinPayment = computed(() => debts.value.reduce((s, d) => s + d.minimum_payment, 0));
const debtsInOrder = computed(() => {
  const l = [...debts.value];
  return payoffStrategy.value === "snowball"
    ? l.sort((a, b) => a.balance - b.balance)
    : l.sort((a, b) => b.interest_rate - a.interest_rate);
});
const payoffStrategyLabel = computed(
  () => strategies.find((s) => s.value === payoffStrategy.value)?.label ?? "",
);
const overallPayoffMonths = computed(() =>
  payoffResults.value.length ? Math.max(...payoffResults.value.map((r) => r.months)) : null,
);
const overallInterest = computed(() => payoffResults.value.reduce((s, r) => s + r.interest, 0));
const minOnlyResults = computed(() => calcPayoff([...debtsInOrder.value], 0));
const interestSaved = computed(
  () => minOnlyResults.value.reduce((s, r) => s + r.interest, 0) - overallInterest.value,
);
const monthsSaved = computed(() => {
  const mo = Math.max(...minOnlyResults.value.map((r) => r.months), 0);
  return overallPayoffMonths.value !== null ? mo - overallPayoffMonths.value : 0;
});
const payoffPlan = computed(() => payoffResults.value);

function payoffMonths(id: number) {
  return payoffResults.value.find((r) => r.debtId === id)?.months ?? null;
}
function payoffInterest(id: number) {
  return payoffResults.value.find((r) => r.debtId === id)?.interest ?? null;
}

// ── Helpers ───────────────────────────────────────────────────────────────────
// ── Commission earnings helpers ─────────────────────────────────────────────
function commissionEarningsForMonth(month: number, year: number): number | null {
  const key = `${year}-${String(month).padStart(2, "0")}`;
  const row = earningsMonthly.value.find((r) => r.month === key);
  return row ? row.total : null;
}
function ytdBudget(b: Budget, upTo: number): number {
  return Array.from({ length: upTo }, (_, i) => i + 1).reduce((s, m) => s + monthAmount(b, m), 0);
}
function ytdActual(b: Budget, upTo: number): number | null {
  const months = Array.from({ length: upTo }, (_, i) => i + 1);
  const any = months.some((m) => monthActual(b, m) !== null);
  if (!any) return null;
  return months.reduce((s, m) => s + (monthActual(b, m) ?? monthAmount(b, m)), 0);
}
function ytdCommissionEarnings(upTo: number, year: number): number {
  return Array.from({ length: upTo }, (_, i) => i + 1).reduce(
    (s, m) => s + (commissionEarningsForMonth(m, year) ?? 0),
    0,
  );
}
function planBudget(b: Budget): number {
  return viewMode.value === "ytd" ? ytdBudget(b, planMonth.value) : monthAmount(b, planMonth.value);
}
function planActualExpense(b: Budget): number | null {
  return viewMode.value === "ytd" ? ytdActual(b, planMonth.value) : monthActual(b, planMonth.value);
}
function planCommissionIncome(): number {
  return viewMode.value === "ytd"
    ? ytdCommissionEarnings(planMonth.value, selectedYear.value)
    : (commissionEarningsForMonth(planMonth.value, selectedYear.value) ?? 0);
}
function isCommissionRow(b: Budget): boolean {
  return (
    b.budget_type === "income" &&
    (b.category.toLowerCase().includes("commission") ||
      (b.budget_group?.toLowerCase() ?? "") === "commission")
  );
}
const planPeriodLabel = computed(() =>
  viewMode.value === "ytd"
    ? `Jan–${MONTH_NAMES[planMonth.value - 1]}`
    : MONTH_NAMES[planMonth.value - 1],
);
const planExpenseTotal = computed(() => expenseRows.value.reduce((s, b) => s + planBudget(b), 0));
const planIncomeTotal = computed(() => {
  if (incomeRows.value.length === 0) return planCommissionIncome();
  return incomeRows.value.reduce((s, b) => {
    const actual = planActualExpense(b);
    return s + (actual !== null ? actual : planBudget(b));
  }, 0);
});
const planLeftover = computed(() => planIncomeTotal.value - planExpenseTotal.value);

async function loadEarnings() {
  earningsError.value = "";
  try {
    const res = await policyRewriteAnalyticsApi.getEarnings(selectedYear.value);
    earningsMonthly.value = res.monthly;
    await syncCommissionActuals();
  } catch {
    earningsError.value =
      "Commission income could not be refreshed. Budget actuals may be out of date.";
  }
}
async function syncCommissionActuals() {
  if (!earningsMonthly.value.length) return;
  const commRows = incomeRows.value.filter(isCommissionRow);
  if (!commRows.length) return;
  for (const row of commRows) {
    for (const earning of earningsMonthly.value) {
      const parts = earning.month.split("-");
      const y = Number(parts[0]);
      const m = Number(parts[1]);
      if (y !== selectedYear.value) continue;
      try {
        const updated = await budgetApi.updateActual(row.id, m, earning.total);
        const updatedBudget: Budget = (updated.data as any).data ?? updated.data;
        const idx = budgets.value.findIndex((b) => b.id === row.id);
        if (idx !== -1 && updatedBudget?.monthly_amounts) {
          budgets.value[idx].monthly_amounts = updatedBudget.monthly_amounts;
        }
      } catch {
        /* non-blocking */
      }
    }
  }
}

function fmt(v: number) {
  return new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD" }).format(v);
}
function fmtCompact(v: number) {
  return v === 0 ? "$0" : v >= 1000 ? `$${(v / 1000).toFixed(1)}k` : `$${v.toFixed(0)}`;
}
function formatDate(d?: string) {
  return fmtDate(d);
}
function annualTotal(b: Budget) {
  return (b.monthly_amounts ?? []).reduce((s, m) => s + Number(m.amount ?? 0), 0);
}
function monthAmount(b: Budget, month: number) {
  const m = (b.monthly_amounts ?? []).find((x) => x.month === month);
  return Number(m?.amount ?? 0);
}
function monthActual(b: Budget, month: number): number | null {
  const m = (b.monthly_amounts ?? []).find((x) => x.month === month);
  return m?.actual_amount !== undefined && m.actual_amount !== null
    ? Number(m.actual_amount)
    : null;
}
function rowBudget(row: Budget) {
  return monthAmount(row, overviewMonth.value);
}
function rowActual(row: Budget) {
  return monthActual(row, overviewMonth.value) ?? monthAmount(row, overviewMonth.value);
}
function progressPct(row: Budget) {
  const b = rowBudget(row);
  if (b === 0) return rowActual(row) > 0 ? 100 : 0;
  return Math.min((rowActual(row) / b) * 100, 100);
}
function progressColor(row: Budget) {
  const p = rowBudget(row) > 0 ? rowActual(row) / rowBudget(row) : 0;
  return p > 1 ? "bg-red-500" : p > 0.85 ? "bg-yellow-400" : "bg-primary";
}
function debtTypeLabel(t: string) {
  return (
    (
      { credit_card: "Credit Card", loc: "Line of Credit", other: "Other" } as Record<
        string,
        string
      >
    )[t] ?? t
  );
}

function prevMonth() {
  if (overviewMonth.value === 1) {
    overviewMonth.value = 12;
    overviewYear.value--;
  } else overviewMonth.value--;
  if (overviewYear.value !== selectedYear.value) {
    selectedYear.value = overviewYear.value;
    loadBudgets();
  }
}
function nextMonth() {
  if (overviewMonth.value === 12) {
    overviewMonth.value = 1;
    overviewYear.value++;
  } else overviewMonth.value++;
  if (overviewYear.value !== selectedYear.value) {
    selectedYear.value = overviewYear.value;
    loadBudgets();
  }
}

// ── Budget CRUD ───────────────────────────────────────────────────────────────
async function loadBudgets() {
  loadingBudgets.value = true;
  try {
    const res = await budgetApi.getAll({ include_monthly: true });
    const raw = (res.data as any).data ?? res.data ?? [];
    budgets.value = raw.map((b: any) => ({
      ...b,
      budget_type: b.budget_type ?? "expense",
      monthly_amounts: b.monthly_amounts ?? b.monthly ?? [],
    }));
    await loadEarnings();
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load budgets",
      life: 3000,
    });
  } finally {
    loadingBudgets.value = false;
  }
}
async function loadTaxCategories() {
  try {
    const r = await budgetApi.getTaxCategories();
    taxCategoryOptions.value = r.data ?? [];
  } catch {}
}

function openCreateDialog(type: "income" | "expense") {
  editingBudget.value = {
    id: null,
    category: "",
    budget_type: type,
    budget_group: null,
    description: "",
    initial_amount: 0,
    is_deductible: false,
    tax_category_id: null,
    year: selectedYear.value,
  };
  showBudgetDialog.value = true;
}
function openEditDialog(b: Budget) {
  editingBudget.value = {
    id: b.id,
    category: b.category,
    budget_type: b.budget_type ?? "expense",
    budget_group: b.budget_group ?? null,
    description: b.description ?? "",
    initial_amount: 0,
    is_deductible: b.is_deductible,
    tax_category_id: b.tax_category_id ?? null,
    year: b.year,
  };
  showBudgetDialog.value = true;
}
async function saveBudget() {
  if (!editingBudget.value.category.trim()) {
    toast.add({
      severity: "warn",
      summary: "Validation",
      detail: "Category is required",
      life: 3000,
    });
    return;
  }
  savingBudget.value = true;
  try {
    const tx = editingBudget.value.is_deductible
      ? (editingBudget.value.tax_category_id ?? null)
      : null;
    const desc = editingBudget.value.description || undefined;
    const grp = editingBudget.value.budget_group;
    if (editingBudget.value.id) {
      const upd: import("@/services/budgetApi").UpdateBudgetRequest = {
        category: editingBudget.value.category,
        budget_type: editingBudget.value.budget_type,
        is_deductible: editingBudget.value.is_deductible,
        tax_category_id: tx,
      };
      if (desc !== undefined) upd.description = desc;
      if (grp !== undefined) upd.budget_group = grp;
      await budgetApi.update(editingBudget.value.id, upd);
    } else {
      const cre: import("@/services/budgetApi").CreateBudgetRequest = {
        category: editingBudget.value.category,
        budget_type: editingBudget.value.budget_type,
        initial_amount: editingBudget.value.initial_amount ?? 0,
        is_deductible: editingBudget.value.is_deductible,
        tax_category_id: tx,
        year: editingBudget.value.year,
      };
      if (desc !== undefined) cre.description = desc;
      if (grp !== undefined) cre.budget_group = grp;
      await budgetApi.create(cre);
    }
    toast.add({ severity: "success", summary: "Saved", detail: "Budget item saved", life: 3000 });
    hapticSuccess();
    showBudgetDialog.value = false;
    await loadBudgets();
  } catch (err: any) {
    hapticError();
    toast.add({
      severity: "error",
      summary: "Error",
      detail: err?.response?.data?.error ?? "Failed to save",
      life: 4000,
    });
  } finally {
    savingBudget.value = false;
  }
}
function openDeleteDialog(b: Budget) {
  budgetToDelete.value = b;
  showDeleteDialog.value = true;
}
async function confirmDeleteBudget() {
  if (!budgetToDelete.value) return;
  deletingBudget.value = true;
  try {
    await budgetApi.delete(budgetToDelete.value.id);
    hapticWarning();
    toast.add({
      severity: "success",
      summary: "Deleted",
      detail: "Budget item removed",
      life: 3000,
    });
    showDeleteDialog.value = false;
    await loadBudgets();
  } catch {
    hapticError();
    toast.add({ severity: "error", summary: "Error", detail: "Failed to delete", life: 3000 });
  } finally {
    deletingBudget.value = false;
  }
}

function openMonthDialog(b: Budget, month: number) {
  editingMonth.value = {
    budget_id: b.id,
    budget_category: b.category,
    month,
    amount: monthAmount(b, month),
    notes: (b.monthly_amounts ?? []).find((m) => m.month === month)?.notes ?? "",
    rollover: false,
  };
  showMonthDialog.value = true;
}
async function saveMonth() {
  if (!editingMonth.value.budget_id) return;
  savingMonth.value = true;
  try {
    await budgetApi.updateMonth(
      editingMonth.value.budget_id,
      editingMonth.value.month,
      { amount: editingMonth.value.amount ?? 0, notes: editingMonth.value.notes },
      editingMonth.value.rollover,
    );
    showMonthDialog.value = false;
    await loadBudgets();
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to save month", life: 3000 });
  } finally {
    savingMonth.value = false;
  }
}

function openActualDialog(b: Budget, month: number) {
  editingActual.value = {
    budget_id: b.id,
    budget_category: b.category,
    month,
    actual_amount: monthActual(b, month),
    budgeted: monthAmount(b, month),
  };
  showActualDialog.value = true;
}
async function saveActual() {
  if (!editingActual.value.budget_id) return;
  savingActual.value = true;
  try {
    await budgetApi.updateActual(
      editingActual.value.budget_id,
      editingActual.value.month,
      editingActual.value.actual_amount,
    );
    showActualDialog.value = false;
    await loadBudgets();
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to save actual", life: 3000 });
  } finally {
    savingActual.value = false;
  }
}

function openCopyYearDialog() {
  copyFrom.value = selectedYear.value - 1;
  copyTo.value = selectedYear.value;
  showCopyYearDialog.value = true;
}
async function executeCopyYear() {
  copyingYear.value = true;
  try {
    const r = await budgetApi.copyYear(copyFrom.value, copyTo.value);
    toast.add({ severity: "success", summary: "Copied", detail: r.data.message, life: 4000 });
    showCopyYearDialog.value = false;
    selectedYear.value = copyTo.value;
    await loadBudgets();
  } catch (err: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: err?.response?.data?.error ?? "Failed to copy year",
      life: 4000,
    });
  } finally {
    copyingYear.value = false;
  }
}

async function loadTaxDocuments() {
  loadingDocs.value = true;
  try {
    const [d, s] = await Promise.all([
      budgetApi.getDocuments({ tax_year: taxYear.value, per_page: 500 }),
      budgetApi.getTaxSummary(taxYear.value),
    ]);
    taxDocuments.value = d.data.data ?? (d.data as any) ?? [];
    taxSummary.value = s.data;
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to load tax documents",
      life: 3000,
    });
  } finally {
    loadingDocs.value = false;
  }
}
async function loadDocCategories() {
  try {
    const r = await budgetApi.getDocumentCategories("tax_document");
    docCategories.value = r.data.data ?? [];
  } catch {}
}
function onFileSelected(e: Event) {
  uploadForm.value.file = (e.target as HTMLInputElement).files?.[0] ?? null;
}
function validateUploadForm() {
  const errs: Record<string, string> = {};
  if (!uploadForm.value.file) errs.file = "Please select a file";
  if (!uploadForm.value.document_category_id) errs.document_category_id = "Required";
  if (!uploadForm.value.tax_category_id) errs.tax_category_id = "Required";
  if (!uploadForm.value.expense_date) errs.expense_date = "Required";
  if (!uploadForm.value.expense_amount || uploadForm.value.expense_amount <= 0)
    errs.expense_amount = "Enter a valid amount";
  uploadErrors.value = errs;
  return !Object.keys(errs).length;
}
async function uploadReceipt() {
  if (!validateUploadForm()) return;
  uploadingDoc.value = true;
  try {
    const fd = new FormData();
    fd.append("file", uploadForm.value.file!);
    fd.append("document_category_id", String(uploadForm.value.document_category_id));
    fd.append("tax_category_id", String(uploadForm.value.tax_category_id));
    fd.append("expense_date", uploadForm.value.expense_date);
    fd.append("expense_amount", String(uploadForm.value.expense_amount));
    if (uploadForm.value.notes) fd.append("notes", uploadForm.value.notes);
    await budgetApi.uploadDocument(fd);
    toast.add({ severity: "success", summary: "Uploaded", detail: "Receipt uploaded", life: 3000 });
    showUploadDialog.value = false;
    await loadTaxDocuments();
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to upload", life: 3000 });
  } finally {
    uploadingDoc.value = false;
  }
}
async function downloadDoc(doc: TaxDocument) {
  try {
    const r = await budgetApi.downloadDocument(doc.id);
    const url = URL.createObjectURL(r.data as Blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = doc.filename;
    a.click();
    URL.revokeObjectURL(url);
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Download failed", life: 3000 });
  }
}
async function confirmDeleteDoc(doc: TaxDocument) {
  try {
    await budgetApi.deleteDocument(doc.id);
    toast.add({ severity: "success", summary: "Deleted", detail: "Document removed", life: 3000 });
    await loadTaxDocuments();
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to delete", life: 3000 });
  }
}
function exportTaxCSV() {
  if (!taxDocuments.value.length) return;
  const rows = [
    ["Filename", "Tax Category", "Expense Date", "Amount", "Notes"],
    ...taxDocuments.value.map((d) => [
      d.filename,
      d.tax_category_label ?? "",
      d.expense_date ?? "",
      String(d.expense_amount ?? ""),
      d.notes ?? "",
    ]),
  ];
  const csv = rows
    .map((r) => r.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(","))
    .join("\n");
  if (isNative) {
    shareContent({
      title: `Tax Receipts ${taxYear.value}`,
      text: csv,
      dialogTitle: "Export Tax CSV",
    });
  } else {
    const a = document.createElement("a");
    a.href = "data:text/csv;charset=utf-8," + encodeURIComponent(csv);
    a.download = `tax-receipts-${taxYear.value}.csv`;
    a.click();
  }
}

// ── Debt CRUD ─────────────────────────────────────────────────────────────────
async function loadDebts() {
  try {
    const r = await debtApi.list();
    // Marshmallow Numeric fields can serialize as strings — cast to number for JS math
    debts.value = (r.data ?? []).map((d) => ({
      ...d,
      balance: Number(d.balance),
      interest_rate: Number(d.interest_rate),
      minimum_payment: Number(d.minimum_payment),
      credit_limit:
        d.credit_limit !== null && d.credit_limit !== undefined ? Number(d.credit_limit) : null,
    }));
    recalcPayoff();
  } catch {}
}
function openDebtDialog(d: Debt | null) {
  editingDebt.value = d
    ? {
        id: d.id,
        name: d.name,
        debt_type: d.debt_type,
        balance: d.balance,
        interest_rate_pct: +(d.interest_rate * 100).toFixed(4),
        minimum_payment: d.minimum_payment,
        credit_limit: d.credit_limit,
        notes: d.notes ?? "",
        is_active: d.is_active,
      }
    : {
        id: null,
        name: "",
        debt_type: "credit_card",
        balance: null,
        interest_rate_pct: null,
        minimum_payment: null,
        credit_limit: null,
        notes: "",
        is_active: true,
      };
  showDebtDialog.value = true;
}
async function saveDebt() {
  if (!editingDebt.value.name.trim()) {
    toast.add({ severity: "warn", summary: "Validation", detail: "Name is required", life: 3000 });
    return;
  }
  if (
    !editingDebt.value.balance ||
    !editingDebt.value.interest_rate_pct ||
    !editingDebt.value.minimum_payment
  ) {
    toast.add({
      severity: "warn",
      summary: "Validation",
      detail: "Balance, rate, and minimum payment are required",
      life: 3000,
    });
    return;
  }
  savingDebt.value = true;
  try {
    const p = {
      name: editingDebt.value.name.trim(),
      debt_type: editingDebt.value.debt_type,
      balance: editingDebt.value.balance!,
      interest_rate: editingDebt.value.interest_rate_pct! / 100,
      minimum_payment: editingDebt.value.minimum_payment!,
      credit_limit: editingDebt.value.credit_limit,
      notes: editingDebt.value.notes || null,
      is_active: editingDebt.value.is_active,
    };
    if (editingDebt.value.id) {
      await debtApi.update(editingDebt.value.id, p);
    } else {
      await debtApi.create(p);
    }
    toast.add({ severity: "success", summary: "Saved", detail: "Debt saved", life: 3000 });
    showDebtDialog.value = false;
    await loadDebts();
  } catch (err: any) {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: err?.response?.data?.error ?? "Failed to save",
      life: 4000,
    });
  } finally {
    savingDebt.value = false;
  }
}
function confirmDeleteDebt(d: Debt) {
  debtToDelete.value = d;
  showDeleteDebtDialog.value = true;
}
async function executeDeleteDebt() {
  if (!debtToDelete.value) return;
  deletingDebt.value = true;
  try {
    await debtApi.delete(debtToDelete.value.id);
    toast.add({ severity: "success", summary: "Deleted", detail: "Debt removed", life: 3000 });
    showDeleteDebtDialog.value = false;
    await loadDebts();
  } catch {
    toast.add({ severity: "error", summary: "Error", detail: "Failed to delete", life: 3000 });
  } finally {
    deletingDebt.value = false;
  }
}

// ── Payoff calculator (client-side) ──────────────────────────────────────────
function calcPayoff(ordered: Debt[], extra: number): PayoffEntry[] {
  if (!ordered.length) return [];
  const state = ordered.map((d) => ({
    id: d.id,
    rate: d.interest_rate,
    minPmt: d.minimum_payment,
    remaining: d.balance,
    paid: false,
  }));
  const results = new Map(state.map((d) => [d.id, { months: 0, interest: 0 }]));
  let month = 0;
  while (state.some((d) => !d.paid) && month < 600) {
    month++;
    let extraLeft = extra;
    for (const d of state) {
      if (d.paid) continue;
      const interest = d.remaining * (d.rate / 12);
      results.get(d.id)!.interest += interest;
      d.remaining += interest;
      const pmt = Math.min(d.minPmt, d.remaining);
      d.remaining -= pmt;
      if (d.remaining <= 0.01) {
        d.remaining = 0;
        d.paid = true;
        results.get(d.id)!.months = month;
      }
    }
    const focus = state.find((d) => !d.paid);
    if (focus && extraLeft > 0) {
      const ea = Math.min(extraLeft, focus.remaining);
      focus.remaining -= ea;
      if (focus.remaining <= 0.01) {
        focus.remaining = 0;
        focus.paid = true;
        results.get(focus.id)!.months = month;
      }
    }
    for (const d of state) {
      if (!d.paid && d.remaining <= 0.01) {
        d.paid = true;
        if (!results.get(d.id)!.months) results.get(d.id)!.months = month;
      }
    }
  }
  for (const d of state) {
    if (!d.paid) results.get(d.id)!.months = 600;
  }
  return state.map((d) => ({
    debtId: d.id,
    months: results.get(d.id)!.months,
    interest: results.get(d.id)!.interest,
  }));
}

function buildSchedule(ordered: Debt[], extra: number): ScheduleRow[] {
  if (!ordered.length) return [];
  const state = ordered.map((d) => ({
    id: d.id,
    name: d.name,
    rate: d.interest_rate,
    minPmt: d.minimum_payment,
    remaining: d.balance,
    paid: false,
  }));
  const rows: ScheduleRow[] = [];
  const now = new Date();
  for (let month = 1; month <= 600 && state.some((d) => !d.paid); month++) {
    const d = new Date(now.getFullYear(), now.getMonth() + month - 1, 1);
    const label = d.toLocaleDateString("en-CA", { month: "short", year: "numeric" });
    let tInterest = 0;
    let tPrincipal = 0;
    let tPayment = 0;
    let tRemaining = 0;
    const focus = state.find((d) => !d.paid);
    const focusName = focus?.name ?? "";
    let extraLeft = extra;
    for (const debt of state) {
      if (debt.paid) continue;
      const interest = debt.remaining * (debt.rate / 12);
      debt.remaining += interest;
      tInterest += interest;
      const pmt = Math.min(debt.minPmt, debt.remaining);
      debt.remaining -= pmt;
      tPayment += pmt;
      tPrincipal += pmt - interest;
      if (debt === focus && extraLeft > 0) {
        const ea = Math.min(extraLeft, debt.remaining);
        debt.remaining -= ea;
        extraLeft -= ea;
        tPayment += ea;
        tPrincipal += ea;
      }
      if (debt.remaining <= 0.01) {
        debt.remaining = 0;
        debt.paid = true;
      }
      tRemaining += debt.remaining;
    }
    rows.push({
      month,
      label,
      payment: tPayment,
      principal: tPrincipal,
      interest: tInterest,
      remaining: tRemaining,
      focusDebt: focusName,
    });
    if (tRemaining <= 0) break;
  }
  return rows;
}

function recalcPayoff() {
  if (!debts.value.length) {
    payoffResults.value = [];
    payoffSchedule.value = [];
    return;
  }
  const extra = extraPayment.value ?? 0;
  payoffResults.value = calcPayoff([...debtsInOrder.value], extra);
  payoffSchedule.value = buildSchedule([...debtsInOrder.value], extra);
}

onMounted(async () => {
  await Promise.all([
    loadBudgets(),
    loadTaxCategories(),
    loadTaxDocuments(),
    loadDocCategories(),
    loadDebts(),
  ]);
  // loadEarnings is called inside loadBudgets; also reload earnings for prev year data if needed
});
</script>
