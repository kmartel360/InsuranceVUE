<template>
  <div class="space-y-4">
    <!-- Header -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">Book of Business</h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          {{ data?.agent?.name ? `For ${data.agent.name} · ` : "" }}
          {{ activeOnly ? "In-force terms as of today" : "Terms ending within the past 12 months" }}
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <!-- Scope segmented control -->
        <div
          class="inline-flex items-center rounded border border-surface-200 bg-surface-100 p-0.5"
          role="group"
          aria-label="Term scope"
        >
          <button
            type="button"
            class="cursor-pointer rounded-[2px] border-none px-3 py-1.5 text-xs font-medium transition-colors"
            :class="
              activeOnly
                ? 'bg-surface-0 font-semibold text-surface-900'
                : 'bg-transparent text-surface-500 hover:text-surface-900'
            "
            :aria-pressed="activeOnly"
            @click="setActiveOnly(true)"
          >
            In-Force Today
          </button>
          <button
            type="button"
            class="cursor-pointer rounded-[2px] border-none px-3 py-1.5 text-xs font-medium transition-colors"
            :class="
              !activeOnly
                ? 'bg-surface-0 font-semibold text-surface-900'
                : 'bg-transparent text-surface-500 hover:text-surface-900'
            "
            :aria-pressed="!activeOnly"
            @click="setActiveOnly(false)"
          >
            Trailing 12 Months
          </button>
        </div>

        <!-- Segment filter pills -->
        <div
          class="inline-flex items-center rounded border border-surface-200 bg-surface-100 p-0.5"
          role="group"
          aria-label="Business segment filter"
        >
          <button
            v-for="opt in segmentOptions"
            :key="opt.value"
            type="button"
            class="cursor-pointer rounded-[2px] border-none px-3 py-1.5 text-xs font-medium transition-colors"
            :class="
              segmentFilter === opt.value
                ? 'bg-surface-0 font-semibold text-surface-900'
                : 'bg-transparent text-surface-500 hover:text-surface-900'
            "
            :aria-pressed="segmentFilter === opt.value"
            @click="setSegmentFilter(opt.value)"
          >
            {{ opt.label }}
          </button>
        </div>

        <Button
          label="PDF Report"
          icon="pi pi-file-pdf"
          severity="secondary"
          outlined
          size="small"
          :loading="downloadingPdf"
          :disabled="loading || !data || data.summary.total_policies === 0"
          @click="downloadPdfReport"
        />

        <Button
          icon="pi pi-refresh"
          severity="secondary"
          outlined
          size="small"
          aria-label="Refresh book of business"
          :loading="loading"
          @click="load"
        />
      </div>
    </header>

    <!-- Loading state -->
    <div v-if="loading && !data" class="space-y-4">
      <div class="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
        <Skeleton v-for="i in 5" :key="i" height="5.5rem" border-radius="2px" />
      </div>
      <div class="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <Skeleton class="xl:col-span-7" height="22rem" border-radius="2px" />
        <Skeleton class="xl:col-span-5" height="22rem" border-radius="2px" />
      </div>
      <Skeleton height="18rem" border-radius="2px" />
    </div>

    <!-- Error state -->
    <div
      v-else-if="error"
      class="im-panel flex flex-col items-center justify-center gap-3 py-14 text-surface-500"
    >
      <i class="pi pi-exclamation-circle text-3xl text-red-500" />
      <p class="m-0 text-sm">{{ error }}</p>
      <Button label="Retry" size="small" severity="secondary" outlined @click="load" />
    </div>

    <!-- Loaded content -->
    <template v-else-if="data">
      <!-- Empty state -->
      <div
        v-if="data.summary.total_policies === 0"
        class="im-panel flex flex-col items-center justify-center gap-2 py-16 text-center text-surface-500"
      >
        <i class="pi pi-briefcase text-3xl text-surface-300" />
        <p class="m-0 text-sm font-semibold text-surface-700">No policies in this window</p>
        <p class="m-0 text-xs text-surface-500">
          {{
            activeOnly
              ? "No in-force rewrite policies found as of today."
              : "No rewrite policy terms ended within the past 12 months."
          }}
        </p>
      </div>

      <template v-else>
        <!-- 1. Five-Cell Joined Hairline KPI Strip -->
        <section
          aria-label="Portfolio summary"
          class="im-kpi-strip grid-cols-2 md:grid-cols-3 xl:grid-cols-5"
        >
          <div class="bg-surface-0 px-4 py-3.5">
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Written Premium
            </div>
            <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-emerald-700">
              {{ fmt(filteredTotals.premium) }}
            </div>
            <div class="mt-1 truncate text-xs text-surface-500 tabular-nums">
              Avg {{ fmt(filteredTotals.avgPremium) }} / policy
            </div>
          </div>

          <div class="bg-surface-0 px-4 py-3.5">
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              {{ activeOnly ? "Active Policies" : "Reported Terms" }}
            </div>
            <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
              {{ filteredTotals.policies.toLocaleString() }}
            </div>
            <div class="mt-1 truncate text-xs text-surface-500 tabular-nums">
              <template v-if="segmentFilter === 'all'">
                {{ (data.summary.personal?.count ?? 0).toLocaleString() }} Personal ·
                {{ (data.summary.commercial?.count ?? 0).toLocaleString() }} Commercial
              </template>
              <template v-else>
                {{ segmentFilter === "personal" ? "Personal lines only" : "Commercial lines only" }}
              </template>
            </div>
          </div>

          <div class="bg-surface-0 px-4 py-3.5">
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Unique Accounts
            </div>
            <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
              {{
                filteredUniqueAccounts !== null
                  ? filteredUniqueAccounts.toLocaleString()
                  : "—"
              }}
            </div>
            <div class="mt-1 truncate text-xs text-surface-500 tabular-nums">
              {{
                filteredUniqueAccounts && filteredUniqueAccounts > 0
                  ? `${(filteredTotals.policies / filteredUniqueAccounts).toFixed(2)} policies / account`
                  : "Policies per account"
              }}
            </div>
          </div>

          <div class="bg-surface-0 px-4 py-3.5">
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Confirmed Commission
            </div>
            <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
              {{ fmt(filteredTotals.commission) }}
            </div>
            <div class="mt-1 truncate text-xs text-surface-500 tabular-nums">
              {{ filteredTotals.effectiveRate }} effective net rate
            </div>
          </div>

          <div class="bg-surface-0 px-4 py-3.5">
            <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
              Carrier Footprint
            </div>
            <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
              {{ scopedCompanies.length }}
            </div>
            <div class="mt-1 truncate text-xs text-surface-500 tabular-nums">
              Top 3 = {{ top3ConcentrationPct }} of book
            </div>
          </div>
        </section>

        <!-- 2. Height-Balanced 2-Column Portfolio Analytics Row -->
        <section class="grid grid-cols-1 gap-4 xl:grid-cols-12">
          <!-- Left (7 cols): Personal vs Commercial + Top 8 Insurers + Other -->
          <div class="im-panel flex flex-col overflow-hidden xl:col-span-7">
            <div class="im-panel-header flex-wrap">
              <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                Portfolio Split &amp; Carrier Concentration
              </h3>
              <div
                class="inline-flex items-center rounded border border-surface-200 bg-surface-100 p-0.5"
                role="group"
                aria-label="Carrier metric"
              >
                <button
                  v-for="m in metricOptions"
                  :key="m.value"
                  type="button"
                  class="cursor-pointer rounded-[2px] border-none px-2.5 py-0.5 text-xs font-medium transition-colors"
                  :class="
                    carrierMetric === m.value
                      ? 'bg-surface-0 font-semibold text-surface-900'
                      : 'bg-transparent text-surface-500 hover:text-surface-900'
                  "
                  :aria-pressed="carrierMetric === m.value"
                  @click="carrierMetric = m.value"
                >
                  {{ m.label }}
                </button>
              </div>
            </div>

            <div class="flex flex-1 flex-col p-4">
              <!-- Compact Personal vs Commercial Strip -->
              <div class="mb-4 rounded-[2px] border border-surface-200 bg-surface-50 px-3.5 py-3">
                <div class="mb-2 flex flex-wrap items-baseline justify-between gap-2">
                  <div class="flex items-center gap-2">
                    <span class="h-1.5 w-1.5 shrink-0 rounded-none bg-navy-700" />
                    <span class="text-xs font-semibold text-surface-900">Personal</span>
                    <span class="text-sm font-bold tabular-nums text-surface-900">
                      {{ fmt(segmentSummary.personal.premium) }}
                    </span>
                    <span
                      class="rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-surface-700"
                    >
                      {{ pct(segmentSummary.personal.premium, segmentSummary.totalPremium) }}
                    </span>
                  </div>
                  <div class="flex items-center gap-2">
                    <span
                      class="rounded-[2px] border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-300"
                    >
                      {{ pct(segmentSummary.commercial.premium, segmentSummary.totalPremium) }}
                    </span>
                    <span class="text-sm font-bold tabular-nums text-emerald-700">
                      {{ fmt(segmentSummary.commercial.premium) }}
                    </span>
                    <span class="text-xs font-semibold text-surface-900">Commercial</span>
                    <span class="h-1.5 w-1.5 shrink-0 rounded-none bg-emerald-600" />
                  </div>
                </div>

                <div class="mb-2.5 flex h-2 overflow-hidden rounded-[2px] bg-surface-200">
                  <div
                    class="h-full bg-navy-700 transition-all duration-200"
                    :style="{ width: `${segmentSummary.personalPct}%` }"
                  />
                  <div
                    class="h-full bg-emerald-600 transition-all duration-200"
                    :style="{ width: `${segmentSummary.commercialPct}%` }"
                  />
                </div>

                <div class="grid grid-cols-1 gap-2 text-xs text-surface-500 sm:grid-cols-2">
                  <div class="flex items-center justify-between gap-2">
                    <span class="tabular-nums">
                      <strong class="font-semibold text-surface-900">{{
                        segmentSummary.personal.count
                      }}</strong>
                      policies · Avg
                      <strong class="font-semibold text-surface-900">{{
                        fmt(segmentSummary.personalAvg)
                      }}</strong>
                    </span>
                    <span class="tabular-nums">
                      Comm
                      <strong class="font-semibold text-surface-900">{{
                        fmt(segmentSummary.personal.commission)
                      }}</strong>
                    </span>
                  </div>
                  <div class="flex items-center justify-between gap-2">
                    <span class="tabular-nums">
                      <strong class="font-semibold text-surface-900">{{
                        segmentSummary.commercial.count
                      }}</strong>
                      policies · Avg
                      <strong class="font-semibold text-surface-900">{{
                        fmt(segmentSummary.commercialAvg)
                      }}</strong>
                    </span>
                    <span class="tabular-nums">
                      Comm
                      <strong class="font-semibold text-surface-900">{{
                        fmt(segmentSummary.commercial.commission)
                      }}</strong>
                    </span>
                  </div>
                </div>
              </div>

              <!-- Top 8 Insurers + Other horizontal bar list -->
              <div class="flex-1 space-y-2">
                <button
                  v-for="item in topCarrierBars"
                  :key="item.key"
                  type="button"
                  class="grid w-full grid-cols-[minmax(110px,175px)_1fr_auto] items-center gap-2.5 rounded-[2px] border-none bg-transparent px-1.5 py-1 text-left transition-colors"
                  :class="[
                    item.isOther ? 'cursor-default' : 'cursor-pointer hover:bg-surface-50',
                    selectedCarrierKey === item.key ? 'bg-surface-100!' : '',
                  ]"
                  @click="!item.isOther && toggleCarrierFilter(item.key)"
                >
                  <span
                    class="truncate text-xs font-medium"
                    :class="item.isOther ? 'italic text-surface-500' : 'text-surface-700'"
                    :title="item.name"
                  >
                    {{ item.name }}
                  </span>
                  <div class="h-1.5 overflow-hidden rounded-[2px] bg-surface-100">
                    <div
                      class="h-full transition-all duration-200"
                      :class="item.isOther ? 'bg-surface-300' : 'bg-navy-400'"
                      :style="{ width: `${item.widthPct}%` }"
                    />
                  </div>
                  <span class="min-w-[110px] text-right text-xs font-semibold tabular-nums text-surface-900">
                    {{ item.formattedValue }}
                    <span class="ml-1 font-medium text-surface-400">{{ item.sharePct }}</span>
                  </span>
                </button>
              </div>

              <div
                class="mt-3 flex items-center justify-between border-t border-surface-100 pt-2.5 text-xs text-surface-500"
              >
                <span>Click any carrier bar to focus the breakdown table below.</span>
                <button
                  v-if="selectedCarrierKey"
                  type="button"
                  class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline"
                  @click="selectedCarrierKey = null"
                >
                  Clear carrier filter
                </button>
              </div>
            </div>
          </div>

          <!-- Right (5 cols): Cross-Carrier Line of Business Mix (Top 8 + Other) -->
          <div class="im-panel flex flex-col overflow-hidden xl:col-span-5">
            <div class="im-panel-header">
              <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                Line of Business Mix
              </h3>
              <span
                class="rounded-[2px] border border-surface-200 bg-surface-0 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-surface-600"
              >
                {{ lobRollup.length }} {{ lobRollup.length === 1 ? "line" : "lines" }}
              </span>
            </div>

            <div class="flex flex-1 flex-col p-4">
              <div class="flex-1 space-y-2.5">
                <button
                  v-for="item in topLobBars"
                  :key="item.name"
                  type="button"
                  class="grid w-full grid-cols-[minmax(110px,160px)_1fr_auto] items-center gap-2.5 rounded-[2px] border-none bg-transparent px-1.5 py-1 text-left transition-colors"
                  :class="item.isOther ? 'cursor-default' : 'cursor-pointer hover:bg-surface-50'"
                  @click="!item.isOther && focusLobRow(item.name)"
                >
                  <span
                    class="truncate text-xs font-medium"
                    :class="item.isOther ? 'italic text-surface-500' : 'text-surface-700'"
                    :title="item.name"
                  >
                    {{ item.name }}
                  </span>
                  <div class="h-1.5 overflow-hidden rounded-[2px] bg-surface-100">
                    <div
                      class="h-full transition-all duration-200"
                      :class="
                        item.isOther
                          ? 'bg-surface-300'
                          : item.segment === 'commercial'
                            ? 'bg-emerald-600'
                            : 'bg-navy-400'
                      "
                      :style="{ width: `${item.widthPct}%` }"
                    />
                  </div>
                  <span class="min-w-[106px] text-right text-xs font-semibold tabular-nums text-surface-900">
                    {{ fmt(item.premium) }}
                    <span class="ml-1 font-medium text-surface-400">{{ item.sharePct }}</span>
                  </span>
                </button>
              </div>

              <div
                class="mt-3 flex items-center justify-between border-t border-surface-100 pt-2.5 text-xs text-surface-500"
              >
                <span>Rolled up across all active insurers (Top 8 + Other)</span>
                <button
                  type="button"
                  class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline"
                  @click="switchToFullLobTable"
                >
                  View full LOB table &rarr;
                </button>
              </div>
            </div>
          </div>
        </section>

        <!-- 3. Compact Upcoming Renewal Exposure Strip -->
        <section
          v-if="activeOnly && renewalExposure"
          aria-label="Upcoming renewal exposure"
          class="im-panel flex flex-wrap items-center justify-between gap-3 px-4 py-3"
        >
          <div class="flex items-center gap-2">
            <i class="pi pi-calendar text-xs text-surface-500" />
            <span class="text-[11px] font-semibold uppercase tracking-wider text-surface-700">
              Upcoming Renewal Exposure
            </span>
          </div>

          <div class="flex flex-wrap items-center gap-2">
            <div
              class="inline-flex items-center gap-2 rounded-[2px] border px-3 py-1.5 text-xs"
              :class="
                renewalExposure.days_0_30.policy_count > 0
                  ? 'border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/50 dark:text-amber-300'
                  : 'border-surface-200 bg-surface-50 text-surface-700'
              "
            >
              <span class="font-semibold">Next 30d</span>
              <span class="tabular-nums">
                <strong>{{ renewalExposure.days_0_30.policy_count }}</strong> policies ·
                <strong>{{ fmt(renewalExposure.days_0_30.premium) }}</strong>
              </span>
            </div>
            <div
              class="inline-flex items-center gap-2 rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-1.5 text-xs text-surface-700"
            >
              <span class="font-semibold">31–60d</span>
              <span class="tabular-nums">
                <strong>{{ renewalExposure.days_31_60.policy_count }}</strong> policies ·
                <strong>{{ fmt(renewalExposure.days_31_60.premium) }}</strong>
              </span>
            </div>
            <div
              class="inline-flex items-center gap-2 rounded-[2px] border border-surface-200 bg-surface-50 px-3 py-1.5 text-xs text-surface-700"
            >
              <span class="font-semibold">61–90d</span>
              <span class="tabular-nums">
                <strong>{{ renewalExposure.days_61_90.policy_count }}</strong> policies ·
                <strong>{{ fmt(renewalExposure.days_61_90.premium) }}</strong>
              </span>
            </div>
            <Button
              label="Open Renewals Pipeline"
              icon="pi pi-arrow-right"
              icon-pos="right"
              size="small"
              severity="secondary"
              outlined
              @click="router.push('/rewrite-renewals')"
            />
          </div>
        </section>

        <!-- 4. Searchable / Sortable / Expandable Breakdown Workspace -->
        <section class="im-panel overflow-hidden">
          <div class="im-panel-header flex-wrap">
            <div class="flex flex-wrap items-center gap-2">
              <div
                class="inline-flex items-center rounded border border-surface-200 bg-surface-100 p-0.5"
                role="group"
                aria-label="Breakdown grouping"
              >
                <button
                  type="button"
                  class="cursor-pointer rounded-[2px] border-none px-3 py-1 text-xs font-medium transition-colors"
                  :class="
                    tableGroup === 'company'
                      ? 'bg-surface-0 font-semibold text-surface-900'
                      : 'bg-transparent text-surface-500 hover:text-surface-900'
                  "
                  :aria-pressed="tableGroup === 'company'"
                  @click="setTableGroup('company')"
                >
                  By Insurer ({{ scopedCompanies.length }})
                </button>
                <button
                  type="button"
                  class="cursor-pointer rounded-[2px] border-none px-3 py-1 text-xs font-medium transition-colors"
                  :class="
                    tableGroup === 'lob'
                      ? 'bg-surface-0 font-semibold text-surface-900'
                      : 'bg-transparent text-surface-500 hover:text-surface-900'
                  "
                  :aria-pressed="tableGroup === 'lob'"
                  @click="setTableGroup('lob')"
                >
                  By Line of Business ({{ lobRollup.length }})
                </button>
              </div>

              <span class="relative inline-flex items-center">
                <i
                  class="pi pi-search pointer-events-none absolute left-2.5 text-xs text-surface-400"
                />
                <InputText
                  v-model="searchQuery"
                  placeholder="Search insurer or line..."
                  size="small"
                  class="w-56 pl-8! text-xs!"
                  aria-label="Search insurer or line of business"
                />
              </span>
            </div>

            <div class="flex flex-wrap items-center gap-2">
              <Select
                v-model="sortBy"
                :options="sortOptions"
                option-label="label"
                option-value="value"
                size="small"
                class="w-52 text-xs!"
                aria-label="Sort breakdown"
              />
              <Button
                :label="expandedKeys.size > 0 ? 'Collapse All' : 'Expand All'"
                size="small"
                severity="secondary"
                outlined
                @click="toggleExpandAll"
              />
            </div>
          </div>

          <div class="overflow-x-auto">
            <table class="w-full border-collapse text-sm">
              <thead>
                <tr class="border-b border-surface-200 bg-surface-50">
                  <th
                    class="px-3 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    {{ tableGroup === "company" ? "Insurance Company" : "Line of Business" }}
                  </th>
                  <th
                    class="px-3 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    {{ tableGroup === "company" ? "Segments & Lines" : "Segment & Carriers" }}
                  </th>
                  <th
                    class="px-3 py-2.5 text-right text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Policies
                  </th>
                  <th
                    class="px-3 py-2.5 text-right text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Written Premium
                  </th>
                  <th
                    class="px-3 py-2.5 text-right text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Avg / Policy
                  </th>
                  <th
                    class="px-3 py-2.5 text-right text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Confirmed Comm.
                  </th>
                  <th
                    class="px-3 py-2.5 text-right text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Eff. Rate
                  </th>
                  <th
                    class="px-3 py-2.5 text-right text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Share of Book
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-if="tableRows.length === 0">
                  <td colspan="8" class="px-3 py-8 text-center text-sm text-surface-500">
                    No matching {{ tableGroup === "company" ? "insurers" : "lines of business" }}.
                  </td>
                </tr>

                <template v-for="row in tableRows" :key="row.key">
                  <tr
                    class="cursor-pointer border-b border-surface-100 transition-colors hover:bg-surface-50"
                    :class="expandedKeys.has(row.key) ? 'bg-surface-50/80' : ''"
                    @click="toggleRow(row.key)"
                  >
                    <td class="px-3 py-2.5 font-semibold text-surface-900">
                      <span class="inline-flex items-center gap-2">
                        <i
                          class="pi text-[10px] text-surface-400 transition-transform"
                          :class="
                            expandedKeys.has(row.key)
                              ? 'pi-chevron-down text-surface-700'
                              : 'pi-chevron-right'
                          "
                        />
                        <span>{{ row.name }}</span>
                      </span>
                    </td>
                    <td class="px-3 py-2.5">
                      <div class="flex flex-wrap items-center gap-1.5">
                        <span
                          v-if="row.hasPersonal"
                          class="rounded-[2px] border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-[11px] font-semibold text-surface-700"
                        >
                          Personal
                        </span>
                        <span
                          v-if="row.hasCommercial"
                          class="rounded-[2px] border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[11px] font-semibold text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-300"
                        >
                          Commercial
                        </span>
                        <span class="text-xs text-surface-400">{{ row.subCountLabel }}</span>
                      </div>
                    </td>
                    <td class="px-3 py-2.5 text-right tabular-nums text-surface-700">
                      {{ row.policies.toLocaleString() }}
                    </td>
                    <td class="px-3 py-2.5 text-right font-semibold tabular-nums text-surface-900">
                      {{ fmt(row.premium) }}
                    </td>
                    <td class="px-3 py-2.5 text-right tabular-nums text-surface-500">
                      {{ fmt(row.avgPremium) }}
                    </td>
                    <td class="px-3 py-2.5 text-right font-semibold tabular-nums text-surface-900">
                      {{ fmt(row.commission) }}
                    </td>
                    <td class="px-3 py-2.5 text-right tabular-nums text-surface-500">
                      {{ row.effRate }}
                    </td>
                    <td class="px-3 py-2.5 text-right tabular-nums">
                      <div class="inline-flex w-28 items-center justify-end gap-2">
                        <div class="h-1.5 w-14 shrink-0 overflow-hidden rounded-[2px] bg-surface-200">
                          <div
                            class="h-full bg-navy-400"
                            :style="{ width: `${Math.min(100, row.shareNum * 2.5)}%` }"
                          />
                        </div>
                        <span class="min-w-[2.5rem] text-right text-xs text-surface-600">
                          {{ row.sharePct }}
                        </span>
                      </div>
                    </td>
                  </tr>

                  <!-- Expanded sub-table -->
                  <tr v-if="expandedKeys.has(row.key)" class="border-b border-surface-200 bg-surface-50/60">
                    <td colspan="8" class="p-0">
                      <div class="overflow-x-auto">
                        <table class="w-full border-collapse text-xs">
                        <thead>
                          <tr class="border-b border-surface-200/80 bg-surface-100/70">
                            <th
                              class="py-2 pl-9 pr-3 text-left text-[10px] font-semibold uppercase tracking-wider text-surface-500"
                            >
                              {{ tableGroup === "company" ? "Line of Business" : "Insurance Company" }}
                            </th>
                            <th
                              class="px-3 py-2 text-right text-[10px] font-semibold uppercase tracking-wider text-surface-500"
                            >
                              Policies
                            </th>
                            <th
                              class="px-3 py-2 text-right text-[10px] font-semibold uppercase tracking-wider text-surface-500"
                            >
                              Premium
                            </th>
                            <th
                              class="px-3 py-2 text-right text-[10px] font-semibold uppercase tracking-wider text-surface-500"
                            >
                              Avg / Policy
                            </th>
                            <th
                              class="px-3 py-2 text-right text-[10px] font-semibold uppercase tracking-wider text-surface-500"
                            >
                              Confirmed Comm.
                            </th>
                            <th
                              class="px-3 py-2 text-right text-[10px] font-semibold uppercase tracking-wider text-surface-500"
                            >
                              {{ tableGroup === "company" ? "% of Insurer" : "% of Line" }}
                            </th>
                          </tr>
                        </thead>
                        <tbody>
                          <tr
                            v-for="sub in row.children"
                            :key="sub.name"
                            class="border-b border-surface-100 last:border-b-0 bg-surface-0/70"
                          >
                            <td class="py-2 pl-9 pr-3 font-medium text-surface-700">
                              {{ sub.name }}
                            </td>
                            <td class="px-3 py-2 text-right tabular-nums text-surface-600">
                              {{ sub.policies.toLocaleString() }}
                            </td>
                            <td class="px-3 py-2 text-right font-semibold tabular-nums text-surface-900">
                              {{ fmt(sub.premium) }}
                            </td>
                            <td class="px-3 py-2 text-right tabular-nums text-surface-500">
                              {{ fmt(sub.policies ? sub.premium / sub.policies : 0) }}
                            </td>
                            <td class="px-3 py-2 text-right font-semibold tabular-nums text-surface-900">
                              {{ fmt(sub.commission) }}
                            </td>
                            <td class="px-3 py-2 text-right tabular-nums">
                              <div class="inline-flex w-28 items-center justify-end gap-2">
                                <div
                                  class="h-1.5 w-14 shrink-0 overflow-hidden rounded-[2px] bg-surface-200"
                                >
                                  <div
                                    class="h-full bg-navy-400"
                                    :style="{ width: `${sub.parentShareNum}%` }"
                                  />
                                </div>
                                <span class="min-w-[2.5rem] text-right text-surface-500">
                                  {{ sub.parentSharePct }}
                                </span>
                              </div>
                            </td>
                          </tr>
                        </tbody>
                      </table>
                      </div>
                    </td>
                  </tr>
                </template>
              </tbody>
            </table>
          </div>

          <div class="border-t border-surface-100 bg-surface-50 px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-surface-500">
            <span class="tabular-nums">
              Showing {{ tableRows.length }} of
              {{ tableGroup === "company" ? scopedCompanies.length : lobRollup.length }}
              {{ tableGroup === "company" ? "insurers" : "lines of business" }}
            </span>
            <span>Click any row to inspect its breakdown</span>
          </div>
        </section>
      </template>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Select from "primevue/select";
import Skeleton from "primevue/skeleton";
import { useToast } from "primevue/usetoast";
import {
  policyRewriteAnalyticsApi,
  type RewriteBookOfBusinessResponse,
} from "@/services/policyRewriteAnalyticsApi";
import { downloadNative } from "@/utils/native";

type SegmentFilter = "all" | "personal" | "commercial";
type CarrierMetric = "premium" | "commission" | "policies";
type TableGroup = "company" | "lob";
type SortOption = "premium" | "commission" | "policies" | "avg" | "name";

interface NormalizedLob {
  name: string;
  segment: string | null;
  policies: number;
  premium: number;
  commission: number;
}

interface ScopedCompany {
  key: string;
  id: number | null;
  name: string;
  policies: number;
  premium: number;
  commission: number;
  lobs: NormalizedLob[];
}

interface LobRollupEntry {
  key: string;
  name: string;
  segment: string | null;
  policies: number;
  premium: number;
  commission: number;
  carriers: Array<{ name: string; policies: number; premium: number; commission: number }>;
}

const router = useRouter();
const toast = useToast();

const segmentOptions: Array<{ label: string; value: SegmentFilter }> = [
  { label: "All Lines", value: "all" },
  { label: "Personal", value: "personal" },
  { label: "Commercial", value: "commercial" },
];

const metricOptions: Array<{ label: string; value: CarrierMetric }> = [
  { label: "Premium", value: "premium" },
  { label: "Commission", value: "commission" },
  { label: "Policies", value: "policies" },
];

const sortOptions: Array<{ label: string; value: SortOption }> = [
  { label: "Sort: Premium (High → Low)", value: "premium" },
  { label: "Sort: Commission (High → Low)", value: "commission" },
  { label: "Sort: Policies (High → Low)", value: "policies" },
  { label: "Sort: Avg Premium (High → Low)", value: "avg" },
  { label: "Sort: Name (A → Z)", value: "name" },
];

// State
const activeOnly = ref(true);
const segmentFilter = ref<SegmentFilter>("all");
const carrierMetric = ref<CarrierMetric>("premium");
const tableGroup = ref<TableGroup>("company");
const searchQuery = ref("");
const sortBy = ref<SortOption>("premium");
const selectedCarrierKey = ref<string | null>(null);
const expandedKeys = ref<Set<string>>(new Set());

const data = ref<RewriteBookOfBusinessResponse | null>(null);
const loading = ref(false);
const downloadingPdf = ref(false);
const error = ref<string | null>(null);

async function downloadPdfReport() {
  if (downloadingPdf.value) return;
  downloadingPdf.value = true;
  try {
    const { blob, filename } = await policyRewriteAnalyticsApi.downloadBookOfBusinessPdf({
      active_only: activeOnly.value,
      segment: segmentFilter.value,
    });
    const savedMsg = await downloadNative(filename, blob);
    if (savedMsg) {
      toast.add({ severity: "success", summary: "PDF Report Saved", detail: savedMsg, life: 4000 });
    }
  } catch {
    toast.add({
      severity: "error",
      summary: "Report Failed",
      detail: "Could not generate the Book of Business PDF report.",
      life: 4000,
    });
  } finally {
    downloadingPdf.value = false;
  }
}

async function load() {
  loading.value = true;
  error.value = null;
  try {
    data.value = await policyRewriteAnalyticsApi.getBookOfBusiness({
      active_only: activeOnly.value,
    });
  } catch {
    error.value = "Failed to load book of business data.";
  } finally {
    loading.value = false;
  }
}

onMounted(load);

function setActiveOnly(next: boolean) {
  if (activeOnly.value === next) return;
  activeOnly.value = next;
  selectedCarrierKey.value = null;
  expandedKeys.value = new Set();
  void load();
}

function setSegmentFilter(next: SegmentFilter) {
  segmentFilter.value = next;
  selectedCarrierKey.value = null;
  expandedKeys.value = new Set();
}

function setTableGroup(next: TableGroup) {
  tableGroup.value = next;
  selectedCarrierKey.value = null;
  expandedKeys.value = new Set();
}

function toggleCarrierFilter(key: string) {
  tableGroup.value = "company";
  selectedCarrierKey.value = selectedCarrierKey.value === key ? null : key;
}

function focusLobRow(lobName: string) {
  tableGroup.value = "lob";
  selectedCarrierKey.value = null;
  searchQuery.value = lobName;
  expandedKeys.value = new Set([`lob:${lobName}`]);
}

function switchToFullLobTable() {
  tableGroup.value = "lob";
  selectedCarrierKey.value = null;
  searchQuery.value = "";
  expandedKeys.value = new Set();
}

function toggleRow(key: string) {
  const next = new Set(expandedKeys.value);
  if (next.has(key)) next.delete(key);
  else next.add(key);
  expandedKeys.value = next;
}

function toggleExpandAll() {
  if (expandedKeys.value.size > 0) {
    expandedKeys.value = new Set();
  } else {
    expandedKeys.value = new Set(tableRows.value.map((row) => row.key));
  }
}

// Derived scoped companies (honoring Personal / Commercial filter)
const scopedCompanies = computed<ScopedCompany[]>(() => {
  const companies = data.value?.companies ?? [];
  const seg = segmentFilter.value;
  return companies
    .map((company) => {
      const lobs = (company.lines_of_business ?? [])
        .filter((lob) => {
          if (seg === "all") return true;
          return lob.business_segment === seg;
        })
        .map((lob) => ({
          name: lob.name,
          segment: lob.business_segment ?? null,
          policies: lob.policy_count,
          premium: lob.total_premium,
          commission: lob.total_commission,
        }));
      const policies =
        seg === "all" ? company.policy_count : lobs.reduce((sum, l) => sum + l.policies, 0);
      const premium =
        seg === "all" ? company.total_premium : lobs.reduce((sum, l) => sum + l.premium, 0);
      const commission =
        seg === "all" ? company.total_commission : lobs.reduce((sum, l) => sum + l.commission, 0);
      return {
        key: company.id != null ? `company:${company.id}` : `company:${company.name}`,
        id: company.id,
        name: company.name,
        policies,
        premium,
        commission,
        lobs,
      };
    })
    .filter((company) => company.policies > 0);
});

const lobRollup = computed<LobRollupEntry[]>(() => {
  const map = new Map<string, LobRollupEntry>();
  for (const company of scopedCompanies.value) {
    for (const lob of company.lobs) {
      const existing = map.get(lob.name);
      if (existing) {
        existing.policies += lob.policies;
        existing.premium += lob.premium;
        existing.commission += lob.commission;
        existing.carriers.push({
          name: company.name,
          policies: lob.policies,
          premium: lob.premium,
          commission: lob.commission,
        });
      } else {
        map.set(lob.name, {
          key: `lob:${lob.name}`,
          name: lob.name,
          segment: lob.segment,
          policies: lob.policies,
          premium: lob.premium,
          commission: lob.commission,
          carriers: [
            {
              name: company.name,
              policies: lob.policies,
              premium: lob.premium,
              commission: lob.commission,
            },
          ],
        });
      }
    }
  }
  return Array.from(map.values()).map((entry) => ({
    ...entry,
    carriers: entry.carriers.sort((a, b) => b.premium - a.premium),
  }));
});

const filteredTotals = computed(() => {
  if (segmentFilter.value === "all" && data.value) {
    const policies = data.value.summary.total_policies ?? 0;
    const premium = data.value.summary.total_premium ?? 0;
    const commission = data.value.summary.total_commission ?? 0;
    return {
      policies,
      premium,
      commission,
      avgPremium: policies > 0 ? premium / policies : 0,
      effectiveRate: premium > 0 ? `${((commission / premium) * 100).toFixed(1)}%` : "0.0%",
    };
  }
  const policies = scopedCompanies.value.reduce((sum, c) => sum + c.policies, 0);
  const premium = scopedCompanies.value.reduce((sum, c) => sum + c.premium, 0);
  const commission = scopedCompanies.value.reduce((sum, c) => sum + c.commission, 0);
  return {
    policies,
    premium,
    commission,
    avgPremium: policies > 0 ? premium / policies : 0,
    effectiveRate: premium > 0 ? `${((commission / premium) * 100).toFixed(1)}%` : "0.0%",
  };
});

const filteredUniqueAccounts = computed<number | null>(() => {
  const summary = data.value?.summary;
  if (!summary) return null;
  if (segmentFilter.value === "personal") {
    return typeof summary.personal?.unique_accounts === "number"
      ? summary.personal.unique_accounts
      : null;
  }
  if (segmentFilter.value === "commercial") {
    return typeof summary.commercial?.unique_accounts === "number"
      ? summary.commercial.unique_accounts
      : null;
  }
  return typeof summary.unique_accounts === "number" ? summary.unique_accounts : null;
});

const top3ConcentrationPct = computed(() => {
  const sorted = [...scopedCompanies.value].sort((a, b) => b.premium - a.premium);
  const top3 = sorted.slice(0, 3).reduce((sum, c) => sum + c.premium, 0);
  return pct(top3, filteredTotals.value.premium);
});

const segmentSummary = computed(() => {
  const personal = data.value?.summary?.personal ?? { count: 0, premium: 0, commission: 0 };
  const commercial = data.value?.summary?.commercial ?? { count: 0, premium: 0, commission: 0 };
  const totalPremium = personal.premium + commercial.premium;
  return {
    personal,
    commercial,
    totalPremium,
    personalPct: totalPremium > 0 ? (personal.premium / totalPremium) * 100 : 0,
    commercialPct: totalPremium > 0 ? (commercial.premium / totalPremium) * 100 : 0,
    personalAvg: personal.count > 0 ? personal.premium / personal.count : 0,
    commercialAvg: commercial.count > 0 ? commercial.premium / commercial.count : 0,
  };
});

const topCarrierBars = computed(() => {
  const metric = carrierMetric.value;
  const sorted = [...scopedCompanies.value].sort((a, b) => b[metric] - a[metric]);
  const total = sorted.reduce((sum, c) => sum + c[metric], 0);
  const top8 = sorted.slice(0, 8);
  const rest = sorted.slice(8);
  const maxVal = Math.max(
    top8[0]?.[metric] ?? 0,
    rest.reduce((sum, c) => sum + c[metric], 0),
    1,
  );
  const items = top8.map((company) => ({
    key: company.key,
    name: company.name,
    value: company[metric],
    formattedValue: metric === "policies" ? `${company.policies} pol` : fmt(company[metric]),
    widthPct: Math.max(2, (company[metric] / maxVal) * 100),
    sharePct: pct(company[metric], total),
    isOther: false,
  }));
  if (rest.length > 0) {
    const restVal = rest.reduce((sum, c) => sum + c[metric], 0);
    items.push({
      key: "other",
      name: `Other (${rest.length} ${rest.length === 1 ? "insurer" : "insurers"})`,
      value: restVal,
      formattedValue: metric === "policies" ? `${restVal} pol` : fmt(restVal),
      widthPct: Math.max(2, (restVal / maxVal) * 100),
      sharePct: pct(restVal, total),
      isOther: true,
    });
  }
  return items;
});

const topLobBars = computed(() => {
  const sorted = [...lobRollup.value].sort((a, b) => b.premium - a.premium);
  const total = sorted.reduce((sum, l) => sum + l.premium, 0);
  const top8 = sorted.slice(0, 8);
  const rest = sorted.slice(8);
  const maxVal = Math.max(
    top8[0]?.premium ?? 0,
    rest.reduce((sum, l) => sum + l.premium, 0),
    1,
  );
  const items = top8.map((lob) => ({
    name: lob.name,
    segment: lob.segment,
    premium: lob.premium,
    widthPct: Math.max(2, (lob.premium / maxVal) * 100),
    sharePct: pct(lob.premium, total),
    isOther: false,
  }));
  if (rest.length > 0) {
    const restPrem = rest.reduce((sum, l) => sum + l.premium, 0);
    items.push({
      name: `Other (${rest.length} ${rest.length === 1 ? "line" : "lines"})`,
      segment: null,
      premium: restPrem,
      widthPct: Math.max(2, (restPrem / maxVal) * 100),
      sharePct: pct(restPrem, total),
      isOther: true,
    });
  }
  return items;
});

const renewalExposure = computed(() => data.value?.renewal_exposure ?? null);

interface BreakdownTableRow {
  key: string;
  name: string;
  hasPersonal: boolean;
  hasCommercial: boolean;
  subCountLabel: string;
  policies: number;
  premium: number;
  avgPremium: number;
  commission: number;
  effRate: string;
  shareNum: number;
  sharePct: string;
  children: Array<{
    name: string;
    policies: number;
    premium: number;
    commission: number;
    parentShareNum: number;
    parentSharePct: string;
  }>;
}

const tableRows = computed<BreakdownTableRow[]>(() => {
  const q = searchQuery.value.trim().toLowerCase();
  const totalPremium = filteredTotals.value.premium;

  let rows: BreakdownTableRow[];
  if (tableGroup.value === "company") {
    rows = scopedCompanies.value
      .filter((company) => {
        if (selectedCarrierKey.value && company.key !== selectedCarrierKey.value) return false;
        if (!q) return true;
        return (
          company.name.toLowerCase().includes(q) ||
          company.lobs.some((l) => l.name.toLowerCase().includes(q))
        );
      })
      .map((company) => {
        const shareNum = totalPremium > 0 ? (company.premium / totalPremium) * 100 : 0;
        const sortedChildren = [...company.lobs].sort((a, b) => b.premium - a.premium);
        return {
          key: company.key,
          name: company.name,
          hasPersonal: company.lobs.some((l) => l.segment === "personal"),
          hasCommercial: company.lobs.some((l) => l.segment === "commercial"),
          subCountLabel: `${company.lobs.length} ${company.lobs.length === 1 ? "LOB" : "LOBs"}`,
          policies: company.policies,
          premium: company.premium,
          avgPremium: company.policies > 0 ? company.premium / company.policies : 0,
          commission: company.commission,
          effRate:
            company.premium > 0 ? `${((company.commission / company.premium) * 100).toFixed(1)}%` : "—",
          shareNum,
          sharePct: `${shareNum.toFixed(1)}%`,
          children: sortedChildren.map((lob) => {
            const pShare = company.premium > 0 ? (lob.premium / company.premium) * 100 : 0;
            return {
              name: lob.name,
              policies: lob.policies,
              premium: lob.premium,
              commission: lob.commission,
              parentShareNum: pShare,
              parentSharePct: `${pShare.toFixed(1)}%`,
            };
          }),
        };
      });
  } else {
    rows = lobRollup.value
      .filter((lob) => {
        if (!q) return true;
        return (
          lob.name.toLowerCase().includes(q) ||
          lob.carriers.some((c) => c.name.toLowerCase().includes(q))
        );
      })
      .map((lob) => {
        const shareNum = totalPremium > 0 ? (lob.premium / totalPremium) * 100 : 0;
        return {
          key: lob.key,
          name: lob.name,
          hasPersonal: lob.segment === "personal",
          hasCommercial: lob.segment === "commercial",
          subCountLabel: `${lob.carriers.length} ${lob.carriers.length === 1 ? "insurer" : "insurers"}`,
          policies: lob.policies,
          premium: lob.premium,
          avgPremium: lob.policies > 0 ? lob.premium / lob.policies : 0,
          commission: lob.commission,
          effRate: lob.premium > 0 ? `${((lob.commission / lob.premium) * 100).toFixed(1)}%` : "—",
          shareNum,
          sharePct: `${shareNum.toFixed(1)}%`,
          children: lob.carriers.map((carrier) => {
            const pShare = lob.premium > 0 ? (carrier.premium / lob.premium) * 100 : 0;
            return {
              name: carrier.name,
              policies: carrier.policies,
              premium: carrier.premium,
              commission: carrier.commission,
              parentShareNum: pShare,
              parentSharePct: `${pShare.toFixed(1)}%`,
            };
          }),
        };
      });
  }

  return rows.sort((a, b) => {
    if (sortBy.value === "name") return a.name.localeCompare(b.name);
    if (sortBy.value === "avg") return b.avgPremium - a.avgPremium;
    return b[sortBy.value] - a[sortBy.value];
  });
});

// Formatters
function fmt(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return "—";
  return new Intl.NumberFormat("en-CA", {
    style: "currency",
    currency: "CAD",
    maximumFractionDigits: 0,
  }).format(v);
}

function pct(part: number, total: number): string {
  if (!total) return "0.0%";
  return `${((part / total) * 100).toFixed(1)}%`;
}
</script>
