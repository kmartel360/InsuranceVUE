<template>
  <div class="space-y-4">
    <!-- ── Compact Page Header ───────────────────────────────────────── -->
    <header class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div class="min-w-0">
        <div class="flex flex-wrap items-center gap-2">
          <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">Earnings</h2>
          <Tag v-if="periodBadge" :value="periodBadge" severity="secondary" class="text-xs!" />
          <span
            v-tooltip.top="
              'Confirmed transactions plus manual payment-month adjustments. Pending transactions are excluded. Insurer and LOB breakdowns show transaction commission only.'
            "
            class="inline-flex items-center gap-1 rounded-full border border-surface-200 bg-surface-50 px-2 py-0.5 text-xs text-surface-500 cursor-help"
          >
            <i class="pi pi-info-circle text-xs" />
            Confirmed + Adj.
          </span>
        </div>
        <p v-if="data" class="m-0 mt-1 text-xs text-surface-500">
          Expected payments Jan–Dec {{ data.fiscal_year }} &middot; Statements Dec
          {{ data.fiscal_year - 1 }} – Nov {{ data.fiscal_year }}
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2 shrink-0">
        <Select
          v-model="selectedYear"
          :options="fiscalYears"
          option-label="label"
          option-value="value"
          size="small"
          class="w-52"
          aria-label="Fiscal year"
          @change="load"
        />
        <Button
          v-if="data && latestMonthRow"
          label="Statement PDF"
          icon="pi pi-file-pdf"
          severity="secondary"
          outlined
          size="small"
          class="h-9"
          v-tooltip.bottom="`Download ${fmtMonth(latestMonthRow.month)} commission statement PDF`"
          :loading="downloadingStatementMonth === latestMonthRow.month"
          :disabled="downloadingStatementMonth !== null"
          @click="downloadStatementPdf(latestMonthRow.month)"
        />
        <Button
          v-if="data && latestMonthRow"
          label="Adjustment"
          icon="pi pi-sliders-h"
          severity="secondary"
          outlined
          size="small"
          class="h-9"
          @click="openAdjDialog(latestMonthRow)"
        />
      </div>
    </header>

    <!-- ── Loading / Error States ────────────────────────────────────── -->
    <div v-if="loading" class="space-y-4">
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Skeleton v-for="i in 4" :key="i" height="7rem" border-radius="0.75rem" />
      </div>
      <Skeleton height="19rem" border-radius="0.75rem" />
      <div class="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <Skeleton class="xl:col-span-8" height="22rem" border-radius="0.75rem" />
        <Skeleton class="xl:col-span-4" height="22rem" border-radius="0.75rem" />
      </div>
    </div>

    <div
      v-else-if="error"
      class="flex flex-col items-center gap-3 rounded-xl border border-surface-200 bg-surface-0 py-16 text-surface-500"
    >
      <i class="pi pi-exclamation-circle text-4xl text-red-500" />
      <p class="m-0 text-sm">{{ error }}</p>
      <Button label="Retry" size="small" severity="secondary" @click="load" />
    </div>

    <template v-else-if="data">
      <!-- ── Executive 4-KPI Strip ──────────────────────────────────── -->
      <section
        aria-label="Earnings summary"
        class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4"
      >
        <!-- Total Earnings -->
        <div
          class="flex flex-col justify-between rounded-xl border border-surface-200 bg-surface-0 p-4"
        >
          <div>
            <div class="flex items-center justify-between gap-2">
              <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
                Total Earnings
              </span>
              <span
                v-if="kpiTotals.prevTotal > 0"
                class="rounded-full px-2 py-0.5 text-xs font-semibold tabular-nums"
                :class="deltaPillClass(kpiTotals.total, kpiTotals.prevTotal)"
              >
                {{ fmtPctDelta(kpiTotals.total, kpiTotals.prevTotal) }}
              </span>
            </div>
            <p class="m-0 mt-2 text-2xl font-bold tabular-nums text-surface-900">
              {{ fmt(kpiTotals.total) }}
            </p>
          </div>
          <div
            class="mt-3 flex items-center justify-between gap-2 border-t border-surface-100 pt-2.5 text-xs text-surface-500 tabular-nums"
          >
            <span>
              Prior: {{ fmt(kpiTotals.prevTotal) }}
              <span v-if="kpiTotals.prevTotal > 0" :class="deltaClass(kpiTotals.total, kpiTotals.prevTotal)">
                ({{ fmtSigned(kpiTotals.total - kpiTotals.prevTotal) }})
              </span>
            </span>
            <span class="font-medium text-surface-700">
              Adj: {{ fmtSigned(kpiTotals.adjustment) }}
            </span>
          </div>
        </div>

        <!-- Renewals -->
        <div
          class="flex flex-col justify-between rounded-xl border border-surface-200 bg-surface-0 p-4"
        >
          <div>
            <div class="flex items-center justify-between gap-2">
              <span
                class="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-surface-500"
              >
                <span class="h-2 w-2 rounded-full bg-navy-700" />
                Renewals
              </span>
              <span
                v-if="kpiTotals.prevRenewal > 0"
                class="rounded-full px-2 py-0.5 text-xs font-semibold tabular-nums"
                :class="deltaPillClass(kpiTotals.renewal, kpiTotals.prevRenewal)"
              >
                {{ fmtPctDelta(kpiTotals.renewal, kpiTotals.prevRenewal) }}
              </span>
            </div>
            <p class="m-0 mt-2 text-2xl font-bold tabular-nums text-surface-900">
              {{ fmt(kpiTotals.renewal) }}
            </p>
          </div>
          <div class="mt-3 space-y-1.5">
            <div class="h-1.5 w-full overflow-hidden rounded-full bg-surface-100">
              <div
                class="h-full rounded-full bg-navy-700 transition-all"
                :style="{ width: `${renewalSharePct}%` }"
              />
            </div>
            <div class="flex items-center justify-between text-xs text-surface-500 tabular-nums">
              <span>{{ renewalSharePct.toFixed(1) }}% of total</span>
              <span>Prior: {{ fmt(kpiTotals.prevRenewal) }}</span>
            </div>
          </div>
        </div>

        <!-- New Business -->
        <div
          class="flex flex-col justify-between rounded-xl border border-surface-200 bg-surface-0 p-4"
        >
          <div>
            <div class="flex items-center justify-between gap-2">
              <span
                class="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-surface-500"
              >
                <span class="h-2 w-2 rounded-full bg-emerald-600" />
                New Business
              </span>
              <span
                v-if="kpiTotals.prevNewBusiness > 0"
                class="rounded-full px-2 py-0.5 text-xs font-semibold tabular-nums"
                :class="deltaPillClass(kpiTotals.newBusiness, kpiTotals.prevNewBusiness)"
              >
                {{ fmtPctDelta(kpiTotals.newBusiness, kpiTotals.prevNewBusiness) }}
              </span>
            </div>
            <p class="m-0 mt-2 text-2xl font-bold tabular-nums text-surface-900">
              {{ fmt(kpiTotals.newBusiness) }}
            </p>
          </div>
          <div class="mt-3 space-y-1.5">
            <div class="h-1.5 w-full overflow-hidden rounded-full bg-surface-100">
              <div
                class="h-full rounded-full bg-emerald-600 transition-all"
                :style="{ width: `${newBusinessSharePct}%` }"
              />
            </div>
            <div class="flex items-center justify-between text-xs text-surface-500 tabular-nums">
              <span>{{ newBusinessSharePct.toFixed(1) }}% of total</span>
              <span>Prior: {{ fmt(kpiTotals.prevNewBusiness) }}</span>
            </div>
          </div>
        </div>

        <!-- Monthly Average & Pace -->
        <div
          class="flex flex-col justify-between rounded-xl border border-surface-200 bg-surface-0 p-4"
        >
          <div>
            <div class="flex items-center justify-between gap-2">
              <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
                Monthly Average
              </span>
              <span
                class="rounded-full border border-surface-200 bg-surface-50 px-2 py-0.5 text-xs font-medium tabular-nums text-surface-600"
              >
                {{ kpiTotals.txns }} txns
              </span>
            </div>
            <p class="m-0 mt-2 text-2xl font-bold tabular-nums text-surface-900">
              {{ fmt(monthlyAverage) }}
              <span class="text-xs font-normal text-surface-500">/ mo</span>
            </p>
          </div>
          <div
            class="mt-3 flex items-center justify-between gap-2 border-t border-surface-100 pt-2.5 text-xs text-surface-500 tabular-nums"
          >
            <span>{{ paceLabel }}</span>
            <span v-if="peakMonth" class="font-medium text-surface-700 truncate">
              Peak: {{ fmtMonthShort(peakMonth.month) }} ({{ fmt(peakMonth.total) }})
            </span>
          </div>
        </div>
      </section>

      <!-- ── Unified Monthly Performance Chart ──────────────────────── -->
      <section class="rounded-xl border border-surface-200 bg-surface-0 p-4">
        <div
          class="flex flex-wrap items-center justify-between gap-3 border-b border-surface-100 pb-3"
        >
          <div class="flex flex-wrap items-center gap-2">
            <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
              Monthly Performance
            </span>
            <span class="text-xs text-surface-400">
              {{
                chartMode === "stacked"
                  ? "Confirmed commission + manual adjustments (click a bar to view month)"
                  : `FY ${selectedYear} vs FY ${selectedYear - 1} expected payments`
              }}
            </span>
          </div>

          <div
            class="inline-flex rounded-lg border border-surface-200 bg-surface-50 p-0.5 text-xs"
            role="group"
            aria-label="Chart display mode"
          >
            <button
              type="button"
              class="rounded-md border-none px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer"
              :class="
                chartMode === 'stacked'
                  ? 'bg-surface-0 font-semibold text-surface-900 shadow-xs'
                  : 'bg-transparent text-surface-500 hover:text-surface-900'
              "
              :aria-pressed="chartMode === 'stacked'"
              @click="chartMode = 'stacked'"
            >
              Stacked Mix
            </button>
            <button
              type="button"
              class="rounded-md border-none px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer"
              :class="
                chartMode === 'yoy'
                  ? 'bg-surface-0 font-semibold text-surface-900 shadow-xs'
                  : 'bg-transparent text-surface-500 hover:text-surface-900'
              "
              :aria-pressed="chartMode === 'yoy'"
              :disabled="!yoyData"
              @click="chartMode = 'yoy'"
            >
              YoY Trend
            </button>
          </div>
        </div>

        <div class="mt-2">
          <ApexChart
            v-if="chartMode === 'stacked'"
            type="bar"
            height="265"
            :options="monthlyChartOptions"
            :series="monthlySeries"
          />
          <ApexChart
            v-else-if="yoyData"
            type="line"
            height="265"
            :options="yoyChartOptions"
            :series="yoySeries"
          />
          <p v-else class="py-12 text-center text-sm text-surface-400 m-0">
            No monthly comparison data for FY {{ selectedYear }}.
          </p>
        </div>
      </section>

      <!-- ── Analytical Split: Monthly Ledger (Left) + Revenue Mix (Right) ── -->
      <div class="grid grid-cols-1 gap-4 xl:grid-cols-12 items-start">
        <!-- LEFT: Monthly Ledger -->
        <section
          class="xl:col-span-8 rounded-xl border border-surface-200 bg-surface-0 overflow-hidden"
        >
          <div
            class="flex flex-wrap items-center justify-between gap-2 border-b border-surface-200 px-4 py-3"
          >
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
                Monthly Ledger
              </span>
              <span class="text-xs text-surface-400">(click a row to view transactions)</span>
            </div>
            <div class="flex items-center gap-1.5 text-xs">
              <span class="text-surface-500">Sort:</span>
              <button
                type="button"
                class="rounded-md border px-2 py-0.5 text-xs cursor-pointer transition-colors"
                :class="
                  monthlySortField === 'month'
                    ? 'border-primary bg-primary text-white font-semibold'
                    : 'border-surface-200 bg-surface-50 text-surface-600 hover:text-surface-900'
                "
                @click="setMonthlySort('month')"
              >
                Newest
              </button>
              <button
                type="button"
                class="rounded-md border px-2 py-0.5 text-xs cursor-pointer transition-colors"
                :class="
                  monthlySortField === 'total'
                    ? 'border-primary bg-primary text-white font-semibold'
                    : 'border-surface-200 bg-surface-50 text-surface-600 hover:text-surface-900'
                "
                @click="setMonthlySort('total')"
              >
                Highest $
              </button>
            </div>
          </div>

          <DataTable
            :value="monthlyLedgerRows"
            size="small"
            striped-rows
            :sort-field="monthlySortField"
            :sort-order="-1"
            row-hover
            class="cursor-pointer"
            @row-click="onMonthRowClick"
          >
            <template #empty>
              <div class="py-10 text-center text-sm text-surface-400">
                No confirmed earnings for FY {{ selectedYear }} yet.
              </div>
            </template>

            <Column field="month" header="Payment Month" sortable style="min-width: 155px">
              <template #body="{ data: row }">
                <div class="py-0.5">
                  <div class="text-sm font-semibold text-surface-900">
                    {{ fmtMonth(row.month) }}
                  </div>
                  <div class="text-xs text-surface-400">
                    {{ fmtStatementMonth(row.month) }} statement
                  </div>
                </div>
              </template>
              <template #footer>
                <span class="text-xs font-semibold uppercase tracking-wider text-surface-600">
                  Total ({{ monthlyLedgerRows.length }} mo)
                </span>
              </template>
            </Column>

            <Column field="new_business" header="New Biz" sortable style="width: 120px">
              <template #body="{ data: row }">
                <span class="text-sm font-semibold tabular-nums text-emerald-700">
                  {{ fmt(row.new_business) }}
                </span>
              </template>
              <template #footer>
                <span class="text-sm font-bold tabular-nums text-emerald-700">
                  {{ fmt(ledgerSums.new_business) }}
                </span>
              </template>
            </Column>

            <Column field="renewal" header="Renewals" sortable style="width: 120px">
              <template #body="{ data: row }">
                <span class="text-sm font-semibold tabular-nums text-surface-700">
                  {{ fmt(row.renewal) }}
                </span>
              </template>
              <template #footer>
                <span class="text-sm font-bold tabular-nums text-surface-700">
                  {{ fmt(ledgerSums.renewal) }}
                </span>
              </template>
            </Column>

            <Column field="adjustment" header="Adj." sortable style="width: 115px">
              <template #body="{ data: row }">
                <span
                  v-if="row.adjustment !== 0"
                  v-tooltip.top="adjMap[row.month]?.description || 'Manual payment-month adjustment'"
                  :class="[
                    'inline-flex items-center rounded-full px-2 py-0.5 text-xs font-semibold tabular-nums',
                    row.adjustment > 0
                      ? 'bg-amber-50 text-amber-800 border border-amber-200'
                      : 'bg-red-50 text-red-600 border border-red-200',
                  ]"
                >
                  {{ fmtSigned(row.adjustment) }}
                </span>
                <span v-else class="text-surface-300">&mdash;</span>
              </template>
              <template #footer>
                <span class="text-xs font-bold tabular-nums text-surface-700">
                  {{ ledgerSums.adjustment !== 0 ? fmtSigned(ledgerSums.adjustment) : "—" }}
                </span>
              </template>
            </Column>

            <Column field="total" header="Total" sortable style="width: 125px">
              <template #body="{ data: row }">
                <span class="text-sm font-bold tabular-nums text-surface-900">
                  {{ fmt(row.total) }}
                </span>
              </template>
              <template #footer>
                <span class="text-sm font-bold tabular-nums text-surface-900">
                  {{ fmt(ledgerSums.total) }}
                </span>
              </template>
            </Column>

            <Column header="vs Prior Yr" style="width: 105px">
              <template #body="{ data: row }">
                <span
                  v-if="row.prevTotal > 0"
                  class="text-xs font-semibold tabular-nums"
                  :class="deltaClass(row.total, row.prevTotal)"
                >
                  {{ fmtPctDelta(row.total, row.prevTotal) }}
                </span>
                <span v-else class="text-xs text-surface-300">&mdash;</span>
              </template>
              <template #footer>
                <span
                  v-if="ledgerSums.prevTotal > 0"
                  class="text-xs font-bold tabular-nums"
                  :class="deltaClass(ledgerSums.total, ledgerSums.prevTotal)"
                >
                  {{ fmtPctDelta(ledgerSums.total, ledgerSums.prevTotal) }}
                </span>
              </template>
            </Column>

            <Column field="policy_count" header="Txns" sortable style="width: 80px">
              <template #body="{ data: row }">
                <span class="text-sm tabular-nums text-surface-600">{{ row.policy_count }}</span>
              </template>
              <template #footer>
                <span class="text-xs font-bold tabular-nums text-surface-600">
                  {{ ledgerSums.txns }}
                </span>
              </template>
            </Column>

            <Column header="" style="width: 104px">
              <template #body="{ data: row }">
                <div class="flex items-center justify-end gap-1" @click.stop>
                  <Button
                    icon="pi pi-file-pdf"
                    text
                    rounded
                    size="small"
                    severity="secondary"
                    v-tooltip.top="'Download statement PDF'"
                    :aria-label="`Download statement PDF for ${fmtMonth(row.month)}`"
                    :loading="downloadingStatementMonth === row.month"
                    :disabled="downloadingStatementMonth !== null"
                    @click="downloadStatementPdf(row.month)"
                  />
                  <Button
                    icon="pi pi-sliders-h"
                    text
                    rounded
                    size="small"
                    severity="secondary"
                    v-tooltip.top="'Edit adjustment'"
                    :aria-label="`Edit adjustment for ${fmtMonth(row.month)}`"
                    @click="openAdjDialog(row)"
                  />
                  <i class="pi pi-chevron-right text-xs text-surface-400" />
                </div>
              </template>
            </Column>
          </DataTable>
        </section>

        <!-- RIGHT: Revenue Mix (By Insurer | By LOB) -->
        <aside
          class="xl:col-span-4 rounded-xl border border-surface-200 bg-surface-0 overflow-hidden"
        >
          <div
            class="flex flex-wrap items-center justify-between gap-2 border-b border-surface-200 px-4 py-3"
          >
            <span class="text-xs font-semibold uppercase tracking-wider text-surface-500">
              Revenue Mix
            </span>
            <div
              class="inline-flex rounded-lg border border-surface-200 bg-surface-50 p-0.5 text-xs"
              role="group"
              aria-label="Revenue mix dimension"
            >
              <button
                type="button"
                class="rounded-md border-none px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer"
                :class="
                  mixTab === 'company'
                    ? 'bg-surface-0 font-semibold text-surface-900 shadow-xs'
                    : 'bg-transparent text-surface-500 hover:text-surface-900'
                "
                :aria-pressed="mixTab === 'company'"
                @click="mixTab = 'company'"
              >
                By Insurer
              </button>
              <button
                type="button"
                class="rounded-md border-none px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer"
                :class="
                  mixTab === 'lob'
                    ? 'bg-surface-0 font-semibold text-surface-900 shadow-xs'
                    : 'bg-transparent text-surface-500 hover:text-surface-900'
                "
                :aria-pressed="mixTab === 'lob'"
                @click="mixTab = 'lob'"
              >
                By LOB
              </button>
            </div>
          </div>

          <div
            class="flex items-center justify-between border-b border-surface-100 bg-surface-50 px-4 py-2 text-xs text-surface-500"
          >
            <span>
              {{ mixItems.length }}
              {{ mixTab === "company" ? "insurers" : "lines" }} &middot; txn commission only
            </span>
            <span class="inline-flex items-center gap-2.5">
              <span class="inline-flex items-center gap-1">
                <span class="h-2 w-2 rounded-full bg-emerald-600" />NB
              </span>
              <span class="inline-flex items-center gap-1">
                <span class="h-2 w-2 rounded-full bg-navy-700" />Ren
              </span>
            </span>
          </div>

          <!-- Compact filter bar when there are many insurers/LOBs -->
          <div
            v-if="mixItems.length > MIX_TOP_COUNT"
            class="border-b border-surface-100 px-3.5 py-2"
          >
            <span class="relative block">
              <i
                class="pi pi-search pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-xs text-surface-400"
              />
              <input
                v-model="mixQuery"
                type="search"
                :placeholder="`Filter ${mixItems.length} ${mixTab === 'company' ? 'insurers' : 'lines'}...`"
                class="w-full rounded-lg border border-surface-200 bg-surface-50 py-1.5 pl-8 pr-3 text-xs text-surface-900 placeholder:text-surface-400 focus:border-primary focus:bg-surface-0 focus:outline-none"
              />
            </span>
          </div>

          <div
            v-if="displayedMixItems.length"
            class="divide-y divide-surface-100"
            :class="{ 'max-h-[34rem] overflow-y-auto': showAllMix || mixQuery.trim().length > 0 }"
          >
            <div
              v-for="item in displayedMixItems"
              :key="item.name"
              class="space-y-1.5 px-3.5 py-2.5"
            >
              <div class="flex items-baseline justify-between gap-2">
                <div class="min-w-0 truncate text-sm font-semibold text-surface-900">
                  {{ item.name }}
                </div>
                <div class="flex shrink-0 items-baseline gap-2 tabular-nums">
                  <span
                    v-if="item.prevTotal > 0"
                    class="text-xs font-semibold"
                    :class="deltaClass(item.total, item.prevTotal)"
                  >
                    {{ fmtPctDelta(item.total, item.prevTotal) }}
                  </span>
                  <span class="text-sm font-bold text-surface-900">{{ fmt(item.total) }}</span>
                </div>
              </div>

              <div class="flex h-1.5 w-full overflow-hidden rounded-full bg-surface-100">
                <div
                  class="h-full bg-emerald-600"
                  :style="{ width: `${item.nbBarPct}%` }"
                  :title="`New Business: ${fmt(item.new_business)}`"
                />
                <div
                  class="h-full bg-navy-700"
                  :style="{ width: `${item.renBarPct}%` }"
                  :title="`Renewals: ${fmt(item.renewal)}`"
                />
              </div>

              <div class="flex items-center justify-between gap-2 text-xs tabular-nums text-surface-500">
                <span>
                  {{ pct(item.total, mixGrandTotal) }} &middot; {{ item.count }} txn{{
                    item.count === 1 ? "" : "s"
                  }}
                </span>
                <span class="truncate">
                  NB {{ fmt(item.new_business) }} &middot; Ren {{ fmt(item.renewal) }}
                </span>
              </div>
            </div>

            <!-- Rolled-up "Other" row when truncated to top 8 -->
            <div
              v-if="otherMixSummary"
              class="space-y-1.5 bg-surface-50/70 px-3.5 py-2.5"
            >
              <div class="flex items-baseline justify-between gap-2">
                <div class="min-w-0 truncate text-sm font-medium text-surface-700">
                  Other ({{ otherMixSummary.groupCount }}
                  {{ mixTab === "company" ? "insurers" : "lines" }})
                </div>
                <span class="shrink-0 text-sm font-bold tabular-nums text-surface-700">
                  {{ fmt(otherMixSummary.total) }}
                </span>
              </div>
              <div class="flex h-1.5 w-full overflow-hidden rounded-full bg-surface-200/70">
                <div
                  class="h-full bg-emerald-600/70"
                  :style="{ width: `${otherMixSummary.nbBarPct}%` }"
                />
                <div
                  class="h-full bg-navy-700/70"
                  :style="{ width: `${otherMixSummary.renBarPct}%` }"
                />
              </div>
              <div class="flex items-center justify-between gap-2 text-xs tabular-nums text-surface-500">
                <span>
                  {{ pct(otherMixSummary.total, mixGrandTotal) }} &middot;
                  {{ otherMixSummary.count }} txns
                </span>
                <span>
                  NB {{ fmt(otherMixSummary.new_business) }} &middot; Ren
                  {{ fmt(otherMixSummary.renewal) }}
                </span>
              </div>
            </div>
          </div>

          <div
            v-else-if="mixItems.length && mixQuery.trim()"
            class="p-6 text-center text-xs text-surface-400"
          >
            No matches for &ldquo;{{ mixQuery.trim() }}&rdquo;.
          </div>

          <div v-else class="p-8 text-center text-sm text-surface-400">
            No {{ mixTab === "company" ? "insurer" : "line-of-business" }} commission data for FY
            {{ selectedYear }}.
          </div>

          <!-- Footer toggle to expand / collapse full list -->
          <div
            v-if="mixItems.length > MIX_TOP_COUNT && !mixQuery.trim()"
            class="border-t border-surface-200 bg-surface-50 px-4 py-2 text-center"
          >
            <button
              type="button"
              class="border-none bg-transparent p-0 text-xs font-semibold text-primary hover:underline cursor-pointer"
              @click="showAllMix = !showAllMix"
            >
              {{
                showAllMix
                  ? `Show top ${MIX_TOP_COUNT}`
                  : `Show all ${mixItems.length} ${mixTab === "company" ? "insurers" : "lines"}`
              }}
            </button>
          </div>
        </aside>
      </div>

      <!-- ── Adjustment Edit Dialog ─────────────────────────────────── -->
      <Dialog
        v-model:visible="adjDialog.visible"
        :header="`Adjustment — ${adjDialog.month ? fmtMonth(adjDialog.month) : ''}`"
        :style="{ width: '440px' }"
        modal
      >
        <div class="flex flex-col gap-4">
          <p class="m-0 text-sm text-surface-700">
            Enter a one-time dollar adjustment to reconcile this month's earnings with the
            accounting statement. Use a negative value to deduct.
          </p>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold uppercase tracking-wider text-surface-500">
              Amount ($)
            </label>
            <InputNumber
              v-model="adjDialog.amount"
              mode="decimal"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              class="w-full"
              placeholder="0.00"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold uppercase tracking-wider text-surface-500">
              Description / note
            </label>
            <Textarea
              v-model="adjDialog.description"
              rows="2"
              class="w-full"
              placeholder="e.g. Orphaned transactions from prior years processed by accounting"
              auto-resize
            />
          </div>
        </div>
        <template #footer>
          <div class="flex w-full justify-between">
            <Button
              v-if="adjDialog.existingId"
              label="Remove adjustment"
              icon="pi pi-trash"
              severity="danger"
              text
              :loading="adjDialog.saving"
              @click="deleteAdj"
            />
            <div v-else />
            <div class="flex gap-2">
              <Button label="Cancel" severity="secondary" @click="adjDialog.visible = false" />
              <Button
                label="Save"
                icon="pi pi-check"
                :loading="adjDialog.saving"
                @click="saveAdj"
              />
            </div>
          </div>
        </template>
      </Dialog>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, reactive, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import Button from "primevue/button";
import Select from "primevue/select";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import Skeleton from "primevue/skeleton";
import Dialog from "primevue/dialog";
import InputNumber from "primevue/inputnumber";
import Tag from "primevue/tag";
import Textarea from "primevue/textarea";
import { useToast } from "primevue/usetoast";
import type { DataTableRowClickEvent } from "primevue/datatable";
import ApexChart from "vue3-apexcharts";
import type { ApexOptions } from "apexcharts";
import {
  policyRewriteAnalyticsApi,
  type RewriteEarningsResponse as EarningsResponse,
  type RewriteEarningsMonthly as EarningsMonthly,
  type RewriteEarningsBreakdown as EarningsBreakdown,
  type RewriteEarningsAdjustment as EarningsAdjustment,
} from "@/services/policyRewriteAnalyticsApi";
import { downloadNative } from "@/utils/native";

const router = useRouter();
const route = useRoute();
const toast = useToast();
const downloadingStatementMonth = ref<string | null>(null);

async function downloadStatementPdf(paymentMonth: string) {
  if (downloadingStatementMonth.value) return;
  downloadingStatementMonth.value = paymentMonth;
  try {
    const { blob, filename } =
      await policyRewriteAnalyticsApi.downloadEarningsStatementPdf(paymentMonth);
    const savedMsg = await downloadNative(filename, blob);
    if (savedMsg) {
      toast.add({
        severity: "success",
        summary: "Statement Saved",
        detail: savedMsg,
        life: 4000,
      });
    }
  } catch {
    toast.add({
      severity: "error",
      summary: "Statement Failed",
      detail: `Could not generate the ${fmtMonth(paymentMonth)} commission statement PDF.`,
      life: 4000,
    });
  } finally {
    downloadingStatementMonth.value = null;
  }
}

// ─── Fiscal year selector (dynamically includes upcoming FY like 2027 when commissions exist) ──

const currentYear = new Date().getFullYear();
const defaultLatestYear = new Date().getMonth() === 11 ? currentYear + 1 : currentYear;

const queryYearRaw = Number(route.query.fiscal_year);
const initialYear =
  Number.isInteger(queryYearRaw) && queryYearRaw >= 2000 && queryYearRaw <= 2100
    ? queryYearRaw
    : currentYear;

const selectedYear = ref(initialYear);
const discoveredYears = ref<number[]>([]);

const fiscalYears = computed(() => {
  const yearSet = new Set<number>();
  for (let i = 0; i < 8; i++) yearSet.add(defaultLatestYear - i);
  yearSet.add(selectedYear.value);
  for (const y of discoveredYears.value) yearSet.add(y);
  return [...yearSet]
    .sort((a, b) => b - a)
    .map((y) => ({ label: `FY ${y} (Dec ${y - 1}–Nov ${y})`, value: y }));
});

// ─── UI view controls ────────────────────────────────────────────────────────

const chartMode = ref<"stacked" | "yoy">("stacked");
const mixTab = ref<"company" | "lob">("company");
const MIX_TOP_COUNT = 8;
const showAllMix = ref(false);
const mixQuery = ref("");
const monthlySortField = ref<"month" | "total">("month");

watch([mixTab, selectedYear], () => {
  showAllMix.value = false;
  mixQuery.value = "";
});

function setMonthlySort(field: "month" | "total") {
  monthlySortField.value = field;
}

// ─── Data loading ────────────────────────────────────────────────────────────

const data = ref<EarningsResponse | null>(null);
const dataPrevYear = ref<EarningsResponse | null>(null);
const loading = ref(false);
const error = ref<string | null>(null);

async function load() {
  loading.value = true;
  error.value = null;
  try {
    const [curr, prev] = await Promise.all([
      policyRewriteAnalyticsApi.getEarnings(selectedYear.value),
      policyRewriteAnalyticsApi.getEarnings(selectedYear.value - 1),
    ]);
    data.value = curr;
    dataPrevYear.value = prev;
    if (Array.isArray(curr.available_fiscal_years) && curr.available_fiscal_years.length) {
      discoveredYears.value = curr.available_fiscal_years;
    }
    await loadAdjustments();
  } catch {
    error.value = "Failed to load earnings data.";
  } finally {
    loading.value = false;
  }
}

onMounted(load);

// ─── Adjustment dialog ───────────────────────────────────────────────────────

const adjMap = ref<Record<string, EarningsAdjustment>>({});

async function loadAdjustments() {
  try {
    const adjs = await policyRewriteAnalyticsApi.getAdjustments(selectedYear.value);
    const m: Record<string, EarningsAdjustment> = {};
    for (const a of adjs) m[a.payment_month] = a;
    adjMap.value = m;
  } catch {
    // non-fatal
  }
}

const adjDialog = reactive({
  visible: false,
  month: "" as string,
  amount: null as number | null,
  description: "" as string,
  existingId: null as number | null,
  saving: false,
});

function openAdjDialog(row: EarningsMonthly) {
  const existing = adjMap.value[row.month];
  adjDialog.month = row.month;
  adjDialog.amount = existing ? existing.amount : row.adjustment !== 0 ? row.adjustment : null;
  adjDialog.description = existing?.description ?? "";
  adjDialog.existingId = existing?.id ?? null;
  adjDialog.saving = false;
  adjDialog.visible = true;
}

async function saveAdj() {
  if (adjDialog.amount === null) {
    toast.add({ severity: "warn", summary: "Amount required", life: 3000 });
    return;
  }
  adjDialog.saving = true;
  try {
    await policyRewriteAnalyticsApi.saveAdjustment(
      adjDialog.month,
      adjDialog.amount,
      adjDialog.description,
      adjDialog.existingId ?? undefined,
    );
    adjDialog.visible = false;
    toast.add({ severity: "success", summary: "Adjustment saved", life: 3000 });
    await load();
  } catch {
    toast.add({ severity: "error", summary: "Failed to save adjustment", life: 4000 });
  } finally {
    adjDialog.saving = false;
  }
}

async function deleteAdj() {
  if (!adjDialog.existingId) return;
  adjDialog.saving = true;
  try {
    await policyRewriteAnalyticsApi.deleteAdjustment(adjDialog.existingId);
    adjDialog.visible = false;
    toast.add({ severity: "success", summary: "Adjustment removed", life: 3000 });
    await load();
  } catch {
    toast.add({ severity: "error", summary: "Failed to remove adjustment", life: 4000 });
  } finally {
    adjDialog.saving = false;
  }
}

// ─── Comparison window (handles Past FY, Current YTD, AND Upcoming FY like 2027) ──

const comparisonMonths = computed(() => {
  if (!data.value || !dataPrevYear.value) return [];
  const today = new Date();
  const maxDataMonth = data.value.monthly.reduce((max, row) => {
    const m = Number(row.month.split("-")[1] ?? 0);
    return Number.isFinite(m) ? Math.max(max, m) : max;
  }, 0);

  let monthCount = 0;
  if (selectedYear.value < today.getFullYear()) {
    monthCount = 12;
  } else if (selectedYear.value === today.getFullYear()) {
    monthCount = Math.max(today.getMonth() + 1, maxDataMonth);
  } else {
    // Upcoming fiscal year (e.g., FY 2027 when Dec 2026 renewals are already confirmed)
    monthCount = maxDataMonth;
  }

  const currMap = new Map(data.value.monthly.map((m) => [m.month, m]));
  const prevMap = new Map(dataPrevYear.value.monthly.map((m) => [m.month, m]));
  return Array.from({ length: monthCount }, (_, i) => {
    const month = `${selectedYear.value}-${String(i + 1).padStart(2, "0")}`;
    const prevMonth = `${selectedYear.value - 1}-${String(i + 1).padStart(2, "0")}`;
    return { month, curr: currMap.get(month), prev: prevMap.get(prevMonth) };
  });
});

const periodBadge = computed(() => {
  if (!data.value) return "";
  const months = comparisonMonths.value;
  if (selectedYear.value < currentYear) return `Full Year · FY ${selectedYear.value}`;
  if (!months.length) return `FY ${selectedYear.value}`;
  const last = months[months.length - 1]!;
  const span =
    months.length === 1 ? fmtMonthShort(last.month) : `Jan–${fmtMonthShort(last.month)}`;
  if (selectedYear.value > currentYear) return `Upcoming · ${span} ${selectedYear.value}`;
  return `YTD · ${span} ${selectedYear.value}`;
});

const kpiTotals = computed(() => {
  const months = comparisonMonths.value;
  const sumSide = (side: "curr" | "prev") =>
    months.reduce(
      (acc, entry) => ({
        newBusiness: acc.newBusiness + (entry[side]?.new_business ?? 0),
        renewal: acc.renewal + (entry[side]?.renewal ?? 0),
        adjustment: acc.adjustment + (entry[side]?.adjustment ?? 0),
        total: acc.total + (entry[side]?.total ?? 0),
        txns: acc.txns + (entry[side]?.policy_count ?? 0),
      }),
      { newBusiness: 0, renewal: 0, adjustment: 0, total: 0, txns: 0 },
    );

  if (months.length) {
    const c = sumSide("curr");
    const p = sumSide("prev");
    return {
      total: c.total,
      newBusiness: c.newBusiness,
      renewal: c.renewal,
      adjustment: c.adjustment,
      txns: c.txns,
      prevTotal: p.total,
      prevNewBusiness: p.newBusiness,
      prevRenewal: p.renewal,
      monthCount: months.length,
    };
  }
  const s = data.value?.summary;
  return {
    total: s?.total ?? 0,
    newBusiness: s?.new_business ?? 0,
    renewal: s?.renewal ?? 0,
    adjustment: s?.adjustment ?? 0,
    txns: s?.policy_count ?? 0,
    prevTotal: 0,
    prevNewBusiness: 0,
    prevRenewal: 0,
    monthCount: Math.max(data.value?.monthly.length ?? 0, 1),
  };
});

const renewalSharePct = computed(() => {
  if (kpiTotals.value.total <= 0) return 0;
  return Math.max(0, Math.min(100, (kpiTotals.value.renewal / kpiTotals.value.total) * 100));
});

const newBusinessSharePct = computed(() => {
  if (kpiTotals.value.total <= 0) return 0;
  return Math.max(0, Math.min(100, (kpiTotals.value.newBusiness / kpiTotals.value.total) * 100));
});

const activeMonthDivisor = computed(() => {
  const n = data.value?.monthly.length ?? 0;
  if (selectedYear.value > currentYear) return Math.max(n, 1);
  return Math.max(kpiTotals.value.monthCount, 1);
});

const monthlyAverage = computed(() => kpiTotals.value.total / activeMonthDivisor.value);

const paceLabel = computed(() => {
  if (selectedYear.value === currentYear) {
    return `Pace: ${fmt(monthlyAverage.value * 12)} / yr`;
  }
  if (selectedYear.value > currentYear) {
    const n = data.value?.monthly.length ?? 0;
    return `${n} month${n === 1 ? "" : "s"} confirmed`;
  }
  return `12-month total: ${fmt(kpiTotals.value.total)}`;
});

const peakMonth = computed(() => {
  const list = data.value?.monthly ?? [];
  if (!list.length) return null;
  return [...list].sort((a, b) => b.total - a.total)[0] ?? null;
});

const latestMonthRow = computed(() => {
  const list = data.value?.monthly ?? [];
  if (!list.length) return null;
  return [...list].sort((a, b) => b.month.localeCompare(a.month))[0] ?? null;
});

// ─── Monthly Ledger rows (enriched with prior-year total) ────────────────────

const prevMonthMap = computed(() => {
  const map = new Map<string, number>();
  for (const row of dataPrevYear.value?.monthly ?? []) {
    const mm = row.month.split("-")[1];
    if (mm) map.set(mm, row.total);
  }
  return map;
});

const monthlyLedgerRows = computed(() =>
  (data.value?.monthly ?? []).map((row) => {
    const mm = row.month.split("-")[1] ?? "";
    return {
      ...row,
      prevTotal: prevMonthMap.value.get(mm) ?? 0,
    };
  }),
);

const ledgerSums = computed(() =>
  monthlyLedgerRows.value.reduce(
    (acc, r) => ({
      new_business: acc.new_business + r.new_business,
      renewal: acc.renewal + r.renewal,
      adjustment: acc.adjustment + r.adjustment,
      total: acc.total + r.total,
      prevTotal: acc.prevTotal + r.prevTotal,
      txns: acc.txns + r.policy_count,
    }),
    { new_business: 0, renewal: 0, adjustment: 0, total: 0, prevTotal: 0, txns: 0 },
  ),
);

// ─── Revenue Mix (By Insurer | By LOB) ───────────────────────────────────────

const mixItems = computed(() => {
  const currList: EarningsBreakdown[] =
    mixTab.value === "company"
      ? (data.value?.by_company ?? [])
      : (data.value?.by_line_of_business ?? []);
  const prevList: EarningsBreakdown[] =
    mixTab.value === "company"
      ? (dataPrevYear.value?.by_company ?? [])
      : (dataPrevYear.value?.by_line_of_business ?? []);
  const prevByName = new Map(prevList.map((r) => [r.name, r.total]));
  const sorted = [...currList].sort((a, b) => b.total - a.total);
  const maxVal = Math.max(...sorted.map((r) => Math.max(r.total, 0)), 1);

  return sorted.map((row) => {
    const scale = Math.max(row.total, 0) / maxVal;
    const positiveSum = Math.max(row.new_business, 0) + Math.max(row.renewal, 0);
    const nbBarPct = positiveSum > 0 ? (Math.max(row.new_business, 0) / positiveSum) * scale * 100 : 0;
    const renBarPct = positiveSum > 0 ? (Math.max(row.renewal, 0) / positiveSum) * scale * 100 : 0;
    return {
      ...row,
      prevTotal: prevByName.get(row.name) ?? 0,
      nbBarPct,
      renBarPct,
    };
  });
});

const mixGrandTotal = computed(() =>
  mixItems.value.reduce((sum, item) => sum + item.total, 0),
);

const displayedMixItems = computed(() => {
  const q = mixQuery.value.trim().toLowerCase();
  if (q) {
    return mixItems.value.filter((item) => item.name.toLowerCase().includes(q));
  }
  return showAllMix.value ? mixItems.value : mixItems.value.slice(0, MIX_TOP_COUNT);
});

const otherMixSummary = computed(() => {
  if (showAllMix.value || mixQuery.value.trim() || mixItems.value.length <= MIX_TOP_COUNT) {
    return null;
  }
  const rest = mixItems.value.slice(MIX_TOP_COUNT);
  const new_business = rest.reduce((s, r) => s + r.new_business, 0);
  const renewal = rest.reduce((s, r) => s + r.renewal, 0);
  const total = rest.reduce((s, r) => s + r.total, 0);
  const count = rest.reduce((s, r) => s + r.count, 0);
  const maxVal = Math.max(...mixItems.value.map((r) => Math.max(r.total, 0)), 1);
  const scale = Math.min(1, Math.max(total, 0) / maxVal);
  const positiveSum = Math.max(new_business, 0) + Math.max(renewal, 0);
  return {
    groupCount: rest.length,
    new_business,
    renewal,
    total,
    count,
    nbBarPct: positiveSum > 0 ? (Math.max(new_business, 0) / positiveSum) * scale * 100 : 0,
    renBarPct: positiveSum > 0 ? (Math.max(renewal, 0) / positiveSum) * scale * 100 : 0,
  };
});

// ─── Charts (Unified Stacked Mix / YoY Trend) ────────────────────────────────

const sortedMonthly = computed(() =>
  data.value?.monthly ? [...data.value.monthly].sort((a, b) => a.month.localeCompare(b.month)) : [],
);

const monthlySeries = computed(() => {
  if (!sortedMonthly.value.length) return [];
  return [
    { name: "Renewals", data: sortedMonthly.value.map((m) => +m.renewal.toFixed(2)) },
    { name: "New Business", data: sortedMonthly.value.map((m) => +m.new_business.toFixed(2)) },
    { name: "Adjustments", data: sortedMonthly.value.map((m) => +m.adjustment.toFixed(2)) },
  ];
});

const monthlyChartOptions = computed<ApexOptions>(() => {
  const rows = sortedMonthly.value;
  return {
    chart: {
      type: "bar",
      stacked: true,
      toolbar: { show: false },
      fontFamily: "Inter, sans-serif",
      events: {
        dataPointSelection: (_e: unknown, _ctx: unknown, config?: { dataPointIndex?: number }) => {
          const idx = config?.dataPointIndex ?? -1;
          const target = rows[idx];
          if (target) navigateToMonth(target.month);
        },
      },
    },
    plotOptions: { bar: { columnWidth: "56%", borderRadius: 3 } },
    colors: ["#273f57", "#059669", "#d97706"],
    xaxis: {
      categories: rows.map((m) => fmtMonthShort(m.month)),
      labels: { style: { fontSize: "11px" } },
    },
    yaxis: {
      labels: {
        formatter: (v: number) => `$${(v / 1000).toFixed(0)}k`,
        style: { fontSize: "11px" },
      },
    },
    tooltip: {
      shared: true,
      intersect: false,
      custom: ({
        series,
        dataPointIndex,
      }: {
        series: number[][];
        dataPointIndex: number;
      }) => {
        const row = rows[dataPointIndex];
        const ren = series[0]?.[dataPointIndex] ?? 0;
        const nb = series[1]?.[dataPointIndex] ?? 0;
        const adj = series[2]?.[dataPointIndex] ?? 0;
        const total = ren + nb + adj;
        const mm = row?.month.split("-")[1] ?? "";
        const prev = prevMonthMap.value.get(mm) ?? 0;
        const label = row ? fmtMonth(row.month) : "";
        const priorRow =
          prev > 0
            ? `<div style="display:flex;justify-content:space-between;gap:16px;margin-top:4px;color:#6b7280">
                 <span>FY ${selectedYear.value - 1}</span>
                 <span style="font-weight:600">${fmt(prev)} (${fmtPctDelta(total, prev)})</span>
               </div>`
            : "";
        return `<div style="padding:8px 12px;font-size:12px;font-family:Inter,system-ui,sans-serif;min-width:195px">
          <div style="font-weight:600;margin-bottom:6px;color:#374151">${label}</div>
          <div style="display:flex;justify-content:space-between;gap:16px;color:#273f57">
            <span>Renewals</span><span style="font-weight:600">${fmt(ren)}</span>
          </div>
          <div style="display:flex;justify-content:space-between;gap:16px;color:#059669;margin-top:4px">
            <span>New Business</span><span style="font-weight:600">${fmt(nb)}</span>
          </div>
          <div style="display:flex;justify-content:space-between;gap:16px;color:#b45309;margin-top:4px">
            <span>Adjustments</span><span style="font-weight:600">${fmt(adj)}</span>
          </div>
          <div style="display:flex;justify-content:space-between;gap:16px;border-top:1px solid #e5e7eb;margin-top:6px;padding-top:5px;font-weight:700;color:#111827">
            <span>Total</span><span>${fmt(total)}</span>
          </div>
          ${priorRow}
        </div>`;
      },
    },
    legend: { position: "top", fontSize: "12px" },
    grid: { borderColor: "#e5e7eb" },
    dataLabels: { enabled: false },
  };
});

const yoyData = computed(() => {
  if (!comparisonMonths.value.length) return null;
  return {
    labels: comparisonMonths.value.map((m) => fmtMonthShort(m.month)),
    months: comparisonMonths.value.map((m) => m.month),
    currData: comparisonMonths.value.map((m) => +(m.curr?.total ?? 0).toFixed(2)),
    prevData: comparisonMonths.value.map((m) => +(m.prev?.total ?? 0).toFixed(2)),
  };
});

const yoySeries = computed(() => {
  if (!yoyData.value) return [];
  return [
    { name: `FY ${selectedYear.value}`, data: yoyData.value.currData },
    { name: `FY ${selectedYear.value - 1}`, data: yoyData.value.prevData },
  ];
});

const yoyChartOptions = computed<ApexOptions>(() => ({
  chart: {
    type: "line",
    toolbar: { show: false },
    fontFamily: "Inter, sans-serif",
    events: {
      dataPointSelection: (_e: unknown, _ctx: unknown, config?: { dataPointIndex?: number }) => {
        const idx = config?.dataPointIndex ?? -1;
        const ym = yoyData.value?.months[idx];
        if (ym) navigateToMonth(ym);
      },
    },
  },
  stroke: { width: [3, 2], curve: "smooth", dashArray: [0, 6] },
  colors: ["#687A8F", "#909EAE"],
  markers: { size: [4, 3] },
  xaxis: {
    categories: yoyData.value?.labels ?? [],
    labels: { style: { fontSize: "11px" } },
  },
  yaxis: {
    labels: {
      formatter: (v: number) => `$${(v / 1000).toFixed(0)}k`,
      style: { fontSize: "11px" },
    },
  },
  tooltip: {
    shared: true,
    intersect: false,
    y: { formatter: (v: number) => fmt(v) },
  },
  legend: { position: "top", fontSize: "12px" },
  grid: { borderColor: "#e5e7eb" },
}));

// ─── Navigation ──────────────────────────────────────────────────────────────

function navigateToMonth(month: string) {
  void router.push({
    name: "rewrite-earnings-month-detail",
    params: { month },
    query: { fiscal_year: selectedYear.value },
  });
}

function onMonthRowClick(e: DataTableRowClickEvent) {
  const row = e.data as EarningsMonthly;
  navigateToMonth(row.month);
}

// ─── Formatters ──────────────────────────────────────────────────────────────

function fmt(v: number | null | undefined): string {
  if (v == null) return "—";
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    maximumFractionDigits: 0,
  }).format(v);
}

function fmtSigned(v: number): string {
  if (v === 0) return "$0";
  return `${v > 0 ? "+" : ""}${fmt(v)}`;
}

function fmtPctDelta(curr: number, prev: number): string {
  if (!prev) return curr > 0 ? "New" : "—";
  const pctVal = (((curr - prev) / prev) * 100).toFixed(1);
  return `${curr >= prev ? "+" : ""}${pctVal}%`;
}

function deltaClass(curr: number, prev: number): string {
  if (!prev) return "text-surface-400";
  return curr >= prev ? "text-emerald-700" : "text-red-600";
}

function deltaPillClass(curr: number, prev: number): string {
  if (!prev) return "bg-surface-100 text-surface-500";
  return curr >= prev
    ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
    : "bg-red-50 text-red-600 border border-red-200";
}

function pct(part: number, total: number): string {
  if (!total) return "0%";
  return `${((part / total) * 100).toFixed(1)}%`;
}

function fmtMonth(ym: string): string {
  if (!ym) return "—";
  const [year, month] = ym.split("-").map(Number);
  return new Date(year!, month! - 1, 1).toLocaleDateString("en-CA", {
    year: "numeric",
    month: "long",
  });
}

function fmtMonthShort(ym: string): string {
  if (!ym) return "";
  const [year, month] = ym.split("-").map(Number);
  return new Date(year!, month! - 1, 1).toLocaleDateString("en-CA", { month: "short" });
}

function fmtStatementMonth(paymentMonth: string): string {
  if (!paymentMonth) return "";
  const [year, month] = paymentMonth.split("-").map(Number);
  const stmtYear = month === 1 ? year! - 1 : year!;
  const stmtMonth = month === 1 ? 12 : month! - 1;
  return new Date(stmtYear, stmtMonth - 1, 1).toLocaleDateString("en-CA", {
    year: "numeric",
    month: "short",
  });
}
</script>
