<template>
  <div :class="fixedHeight ? 'card-fill' : ''">
    <!-- ── KPI Stats ─────────────────────────────────────────────────────────────────────────── -->
    <template v-if="cardId === 'kpi-stats'">
      <Card class="dashboard-card">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Key Metrics</span
          >
        </template>
        <template #content>
          <PageLoadState :loading="false" :error="ctx.cardStatsError" :on-retry="ctx.loadCoreStats">
            <div class="grid grid-cols-2 xl:grid-cols-4 gap-3">
              <div
                v-for="kpi in ctx.kpiCards"
                :key="kpi.label"
                class="flex items-center gap-3 p-3 rounded-lg bg-surface-50"
              >
                <div
                  :class="[
                    'shrink-0 w-9 h-9 rounded-lg flex items-center justify-center',
                    kpi.bgClass,
                  ]"
                >
                  <i :class="['pi text-base', kpi.icon, kpi.textClass]" />
                </div>
                <div class="min-w-0">
                  <p class="text-xs uppercase tracking-wide text-surface-400 m-0 leading-tight">
                    {{ kpi.label }}
                  </p>
                  <p class="text-xl font-bold text-surface-900 m-0 leading-tight">
                    <template v-if="ctx.cardStats !== null">{{ kpi.value }}</template>
                    <Skeleton v-else height="1.5rem" width="2.5rem" />
                  </p>
                  <p
                    v-if="kpi.sub && ctx.cardStats !== null"
                    class="text-xs m-0 leading-tight"
                    :class="kpi.subClass"
                  >
                    {{ kpi.sub }}
                  </p>
                </div>
              </div>
            </div>
          </PageLoadState>
        </template>
      </Card>
    </template>

    <!-- ── Action Queue (Unified To-Do) ────────────────────────────────────── -->
    <template v-else-if="cardId === 'action-queue'">
      <Card class="dashboard-card">
        <template #title>
          <div class="flex items-center justify-between gap-2 flex-wrap">
            <div class="flex items-center gap-2">
              <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
                >Action Queue</span
              >
              <span
                v-if="(ctx.workQueue?.counts.overdue ?? 0) > 0"
                class="rounded-full bg-red-50 px-2 py-0.5 text-[11px] font-semibold text-red-600"
              >
                {{ ctx.workQueue?.counts.overdue }} need attention
              </span>
            </div>
            <RouterLink
              to="/activities?view=queue"
              class="text-xs font-medium text-primary hover:underline"
            >
              Open full queue →
            </RouterLink>
          </div>
        </template>
        <template #content>
          <PageLoadState
            :loading="ctx.loadingWorkQueue && !ctx.workQueue"
            :error="ctx.workQueueError"
            :on-retry="ctx.loadWorkQueue"
          >
            <!-- Category count pills -->
            <div v-if="ctx.workQueue" class="flex flex-wrap gap-1.5 mb-3">
              <RouterLink
                v-for="pill in workQueuePills"
                :key="pill.kind"
                :to="`/activities?view=queue&kind=${pill.kind}`"
                class="inline-flex items-center gap-1.5 rounded-full border border-surface-200 bg-surface-50 px-2.5 py-1 text-xs font-medium text-surface-700 hover:border-primary hover:text-primary transition-colors"
              >
                <i :class="['pi text-[11px]', pill.icon]" />
                <span>{{ pill.label }}</span>
                <span class="rounded-full bg-surface-200/80 px-1.5 py-0.5 text-[10px] font-bold text-surface-800 leading-none">
                  {{ ctx.workQueue.counts.by_kind[pill.kind] }}
                </span>
              </RouterLink>
            </div>

            <div
              v-if="!ctx.workQueue || ctx.workQueue.items.length === 0"
              class="text-sm text-surface-500 py-6 text-center"
            >
              <i class="pi pi-check-circle text-emerald-500 mr-1" />
              All caught up! No pending financials, activities, renewals, or X-dates need attention.
            </div>
            <div v-else class="space-y-1.5">
              <div
                v-for="item in ctx.workQueue.items"
                :key="item.id"
                class="flex items-start justify-between gap-2 py-1.5 border-b border-surface-100 last:border-0"
              >
                <div class="flex items-start gap-2 min-w-0">
                  <Tag
                    :value="workQueueKindMeta[item.kind].shortLabel"
                    :severity="workQueueKindMeta[item.kind].severity"
                    class="shrink-0 mt-0.5 text-[11px]"
                  />
                  <div class="min-w-0">
                    <RouterLink
                      :to="resolveWorkQueueTargetRoute(item)"
                      class="text-sm font-semibold text-surface-900 hover:text-primary hover:underline truncate block"
                    >
                      {{ item.title }}
                    </RouterLink>
                    <p class="text-xs text-surface-500 m-0 truncate">
                      <RouterLink
                        v-if="item.customer_code"
                        :to="`/accounts/${item.customer_code}`"
                        class="text-primary hover:underline font-medium"
                      >
                        {{ item.client_name || item.customer_code }}
                      </RouterLink>
                      <span v-else class="font-medium text-surface-600">General task</span>
                      <span v-if="item.subtitle"> · {{ item.subtitle }}</span>
                    </p>
                  </div>
                </div>
                <div class="flex items-center gap-1.5 shrink-0">
                  <span
                    class="text-xs font-medium"
                    :class="
                      item.urgency === 'overdue'
                        ? 'text-red-600 font-semibold'
                        : item.urgency === 'due_soon'
                          ? 'text-amber-700'
                          : 'text-surface-500'
                    "
                  >
                    {{ formatWorkQueueTiming(item) }}
                  </span>
                  <Button
                    v-if="item.kind === 'activity'"
                    icon="pi pi-check"
                    text
                    rounded
                    size="small"
                    severity="secondary"
                    v-tooltip.left="'Close activity'"
                    @click="
                      ctx.openCloseActivityDialog({
                        id: item.meta.activity_id,
                        title: item.title,
                        client_name: item.client_name ?? undefined,
                      })
                    "
                  />
                  <template v-else-if="item.kind === 'x_date'">
                    <Button
                      icon="pi pi-calendar-plus"
                      text
                      rounded
                      size="small"
                      severity="secondary"
                      v-tooltip.left="'Set for next year (+1 yr)'"
                      @click="
                        ctx.handleDashXDateAction(
                          item.meta.quote_id,
                          item.meta.version,
                          'next_year',
                        )
                      "
                    />
                    <Button
                      icon="pi pi-eye-slash"
                      text
                      rounded
                      size="small"
                      severity="secondary"
                      v-tooltip.left="'Ignore X-Date (keep quote)'"
                      @click="
                        ctx.handleDashXDateAction(item.meta.quote_id, item.meta.version, 'ignore')
                      "
                    />
                  </template>
                </div>
              </div>
            </div>
          </PageLoadState>
        </template>
      </Card>
    </template>

    <!-- ── Monthly Performance ──────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'monthly-perf'">
      <Card class="dashboard-card">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >This Month's Performance</span
          >
          <span class="text-xs text-surface-400 font-normal ml-2"
            >{{ ctx.monthLabel }} statement month</span
          >
        </template>
        <template #content>
          <PageLoadState
            :loading="false"
            :error="ctx.monthStatsError"
            :on-retry="ctx.loadCoreStats"
          >
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div v-for="perf in ctx.perfCards" :key="perf.label" class="space-y-3">
                <div class="flex items-center gap-2">
                  <span :class="['w-2.5 h-2.5 rounded-full shrink-0', perf.dotClass]" />
                  <span class="text-sm font-semibold text-surface-900">{{ perf.label }}</span>
                </div>
                <div class="flex justify-between items-baseline">
                  <span class="text-xs text-surface-400 uppercase tracking-wide">Premium</span>
                  <span class="font-semibold text-surface-900">
                    <template v-if="ctx.monthStats !== null">{{ ctx.fmt(perf.premium) }}</template>
                    <Skeleton v-else height="1.1rem" width="70px" />
                  </span>
                </div>
                <div class="flex justify-between items-baseline">
                  <span class="text-xs text-surface-400 uppercase tracking-wide">Commission</span>
                  <span :class="['font-semibold', perf.commClass]">
                    <template v-if="ctx.monthStats !== null">{{
                      ctx.fmt(perf.commission)
                    }}</template>
                    <Skeleton v-else height="1.1rem" width="70px" />
                  </span>
                </div>
              </div>
            </div>
          </PageLoadState>
        </template>
      </Card>
    </template>

    <!-- ── Upcoming Renewals ─────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'upcoming-renewals'">
      <Card class="dashboard-card">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Upcoming Renewals</span
          >
          <span class="text-xs text-surface-400 font-normal ml-2">next 60 days</span>
        </template>
        <template #content>
          <PageLoadState
            :loading="ctx.loadingUpcomingRenewals"
            :error="ctx.upcomingRenewalsError"
            :on-retry="ctx.loadUpcomingRenewals"
          >
            <div
              v-if="ctx.upcomingRenewals.length === 0"
              class="text-sm text-surface-500 py-4 text-center"
            >
              No renewals in the next 60 days
            </div>
            <div v-else class="space-y-2">
              <div
                v-for="p in ctx.upcomingRenewals"
                :key="p.id"
                class="flex items-center justify-between gap-2 py-1.5 border-b border-surface-100 last:border-0"
              >
                <div class="min-w-0">
                  <RouterLink
                    v-if="p.client_customer_code"
                    :to="`/accounts/${p.client_customer_code}`"
                    class="text-sm font-semibold text-primary hover:underline truncate block"
                  >
                    {{ p.client_name || p.client_customer_code }}
                  </RouterLink>
                  <p v-else class="text-sm font-semibold text-surface-900 m-0 truncate">
                    {{ p.policy_number }}
                  </p>
                  <p class="text-xs text-surface-500 m-0">
                    {{ p.policy_number || "—" }} · {{ p.line_of_business || "—" }}
                  </p>
                </div>
                <div class="text-right shrink-0">
                  <p class="text-xs text-surface-500 m-0">{{ ctx.formatDate(p.expiry_date) }}</p>
                </div>
              </div>
            </div>
            <RouterLink
              to="/rewrite-renewals?window=60"
              class="text-xs text-primary hover:underline mt-3 block"
            >
              View all renewals →
            </RouterLink>
          </PageLoadState>
        </template>
      </Card>
    </template>

    <!-- ── Upcoming X-Dates ──────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'upcoming-xdates'">
      <Card class="dashboard-card">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Upcoming X-Dates</span
          >
          <span class="text-xs text-surface-400 font-normal ml-2">next 45 days</span>
        </template>
        <template #content>
          <PageLoadState
            :loading="ctx.loadingUpcomingXDates"
            :error="ctx.upcomingXDatesError"
            :on-retry="ctx.loadUpcomingXDates"
          >
            <div
              v-if="ctx.upcomingXDates.length === 0"
              class="text-sm text-surface-500 py-4 text-center"
            >
              No x-dates in the next 45 days
            </div>
            <div v-else class="space-y-2">
              <div
                v-for="p in ctx.upcomingXDates"
                :key="p.id"
                class="flex items-center justify-between gap-2 py-1.5 border-b border-surface-100 last:border-0"
              >
                <div class="min-w-0">
                  <RouterLink
                    :to="`/accounts/${p.prospect.id}`"
                    class="text-sm font-semibold text-primary hover:underline truncate block"
                  >
                    {{ p.prospect.display_name }}
                  </RouterLink>
                  <p class="text-xs text-surface-500 m-0">
                    {{ p.line_of_business_name }}
                  </p>
                </div>
                <div class="text-right shrink-0">
                  <p
                    class="text-xs m-0"
                    :class="p.overdue ? 'text-red-600 font-semibold' : 'text-surface-500'"
                  >
                    {{ ctx.formatDate(p.x_date || p.start_date) }}
                  </p>
                  <p class="text-[10px] text-surface-400 m-0">
                    {{ p.days_remaining != null ? `${p.days_remaining}d` : "—" }}
                  </p>
                </div>
              </div>
            </div>
            <RouterLink
              to="/prospects?tab=x-dates"
              class="text-xs text-primary hover:underline mt-3 block"
            >
              View all x-dates →
            </RouterLink>
          </PageLoadState>
        </template>
      </Card>
    </template>

    <!-- ── Recently Viewed Clients ──────────────────────────────────────────── -->
    <template v-else-if="cardId === 'recent-clients'">
      <Card class="dashboard-card">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Recently Viewed</span
          >
        </template>
        <template #content>
          <div
            v-if="ctx.recentClients.length === 0"
            class="text-sm text-surface-500 py-4 text-center"
          >
            No recently viewed clients
          </div>
          <div v-else class="space-y-2">
            <div
              v-for="c in ctx.recentClients"
              :key="c.customer_code"
              class="flex items-center justify-between gap-2 py-1.5 border-b border-surface-100 last:border-0"
            >
              <RouterLink
                :to="`/accounts/${c.customer_code}`"
                class="text-sm font-semibold text-primary hover:underline truncate"
              >
                {{ c.name }}
              </RouterLink>
              <span class="text-xs text-surface-500 shrink-0">{{ c.city || "—" }}</span>
            </div>
          </div>
          <RouterLink to="/accounts" class="text-xs text-primary hover:underline mt-3 block">
            View all clients →
          </RouterLink>
        </template>
      </Card>
    </template>

    <!-- ── New Clients ───────────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'new-clients'">
      <Card class="dashboard-card">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >New Clients</span
          >
        </template>
        <template #content>
          <PageLoadState
            :loading="ctx.loadingNewClients"
            :error="ctx.newClientsError"
            :on-retry="ctx.loadNewClients"
          >
            <div
              v-if="ctx.newClients.length === 0"
              class="text-sm text-surface-500 py-4 text-center"
            >
              No clients yet
            </div>
            <div v-else class="space-y-2">
              <div
                v-for="c in ctx.newClients"
                :key="c.customer_code"
                class="flex items-center justify-between gap-2 py-1.5 border-b border-surface-100 last:border-0"
              >
                <RouterLink
                  :to="`/accounts/${c.customer_code}`"
                  class="text-sm font-semibold text-primary hover:underline truncate"
                >
                  {{ c.name }}
                </RouterLink>
                <span class="text-xs text-surface-500 shrink-0">{{ c.city || "—" }}</span>
              </div>
            </div>
            <RouterLink to="/accounts" class="text-xs text-primary hover:underline mt-3 block">
              View all clients →
            </RouterLink>
          </PageLoadState>
        </template>
      </Card>
    </template>

    <!-- ── Open Activities ───────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'open-activities'">
      <Card class="dashboard-card">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Open Activities</span
          >
        </template>
        <template #content>
          <PageLoadState
            :loading="ctx.loadingOpenActivities"
            :error="ctx.openActivitiesError"
            :on-retry="ctx.loadOpenActivities"
          >
            <div
              v-if="ctx.openActivities.length === 0"
              class="text-sm text-surface-500 py-4 text-center"
            >
              No open activities
            </div>
            <div v-else class="space-y-2">
              <div
                v-for="a in ctx.openActivities"
                :key="a.id"
                class="flex items-start justify-between gap-2 py-1.5 border-b border-surface-100 last:border-0"
              >
                <div class="min-w-0">
                  <p class="text-sm font-semibold text-surface-900 m-0 truncate">{{ a.title }}</p>
                  <p class="text-xs text-surface-500 m-0">
                    {{ a.activity_type || "—" }}
                    <span v-if="a.client_customer_code">
                      ·
                      <RouterLink
                        :to="`/accounts/${a.client_customer_code}`"
                        class="text-primary hover:underline"
                        >{{ a.client_name || a.client_customer_code }}</RouterLink
                      ></span
                    >
                  </p>
                </div>
                <div class="flex items-center gap-1.5 shrink-0">
                  <span
                    v-if="a.follow_up_date"
                    class="text-xs mt-0.5"
                    :class="
                      ctx.isOverdue(a.follow_up_date)
                        ? 'text-red-500 font-semibold'
                        : 'text-surface-500'
                    "
                    >{{ ctx.formatDate(a.follow_up_date) }}</span
                  >
                  <Button
                    icon="pi pi-check"
                    text
                    rounded
                    size="small"
                    severity="secondary"
                    v-tooltip.left="'Close activity'"
                    @click="
                      ctx.openCloseActivityDialog({
                        id: a.id,
                        title: a.title,
                        client_name: a.client_name,
                      })
                    "
                  />
                </div>
              </div>
            </div>
          </PageLoadState>
        </template>
      </Card>
    </template>

    <!-- ── Overdue Activities ─────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'overdue-activities'">
      <Card class="dashboard-card">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Overdue Activities</span
          >
          <span v-if="ctx.overdueActivities.length" class="text-xs font-semibold text-red-500 ml-2">
            {{ ctx.overdueActivities.length }}
          </span>
        </template>
        <template #content>
          <PageLoadState
            :loading="ctx.loadingOverdueActivities"
            :error="ctx.overdueActivitiesError"
            :on-retry="ctx.loadOverdueActivities"
          >
            <div
              v-if="ctx.overdueActivities.length === 0"
              class="text-sm text-surface-500 py-4 text-center"
            >
              <i class="pi pi-check-circle text-emerald-500 mr-1" />
              All caught up!
            </div>
            <div v-else class="space-y-2">
              <div
                v-for="a in ctx.overdueActivities"
                :key="a.id"
                class="flex items-start justify-between gap-2 py-1.5 border-b border-surface-100 last:border-0"
              >
                <div class="min-w-0">
                  <p class="text-sm font-semibold text-surface-900 m-0 truncate">{{ a.title }}</p>
                  <p v-if="a.client_customer_code" class="text-xs text-surface-500 m-0">
                    <RouterLink
                      :to="`/accounts/${a.client_customer_code}`"
                      class="text-primary hover:underline"
                    >
                      {{ a.client_name || a.client_customer_code }}
                    </RouterLink>
                  </p>
                </div>
                <div class="flex items-center gap-1.5 shrink-0">
                  <span class="text-xs text-red-500 font-semibold mt-0.5">
                    {{ ctx.formatDate(a.follow_up_date) }}
                  </span>
                  <Button
                    icon="pi pi-check"
                    text
                    rounded
                    size="small"
                    severity="secondary"
                    v-tooltip.left="'Close activity'"
                    @click="
                      ctx.openCloseActivityDialog({
                        id: a.id,
                        title: a.title,
                        client_name: a.client_name,
                      })
                    "
                  />
                </div>
              </div>
            </div>
          </PageLoadState>
        </template>
      </Card>
    </template>

    <!-- ── LOB Breakdown ─────────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'lob-breakdown'">
      <Card class="dashboard-card">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Line of Business</span
          >
        </template>
        <template #content>
          <PageLoadState
            :loading="ctx.loadingPolicySummary"
            :error="ctx.policySummaryError"
            :on-retry="ctx.loadPolicySummary"
          >
            <div
              v-if="ctx.lobBreakdown.length === 0"
              class="text-sm text-surface-500 py-4 text-center"
            >
              No active policies
            </div>
            <div v-else class="space-y-2">
              <div
                v-for="item in ctx.lobBreakdown"
                :key="item.lob"
                class="flex items-center justify-between gap-2 py-1 border-b border-surface-100 last:border-0"
              >
                <span class="text-sm text-surface-700 truncate">{{ item.lob }}</span>
                <span class="text-sm font-semibold text-surface-900 shrink-0">{{
                  item.count
                }}</span>
              </div>
            </div>
          </PageLoadState>
        </template>
      </Card>
    </template>

    <!-- ── Top Insurance Companies ───────────────────────────────────────────── -->
    <template v-else-if="cardId === 'top-companies'">
      <Card class="dashboard-card">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Top Insurers</span
          >
        </template>
        <template #content>
          <PageLoadState
            :loading="ctx.loadingPolicySummary"
            :error="ctx.policySummaryError"
            :on-retry="ctx.loadPolicySummary"
          >
            <div
              v-if="ctx.topCompanies.length === 0"
              class="text-sm text-surface-500 py-4 text-center"
            >
              No active policies
            </div>
            <div v-else class="space-y-2">
              <div
                v-for="(item, i) in ctx.topCompanies"
                :key="item.name"
                class="flex items-center gap-3 py-1 border-b border-surface-100 last:border-0"
              >
                <span class="text-xs font-semibold text-surface-400 w-4 shrink-0">{{
                  Number(i) + 1
                }}</span>
                <span class="text-sm text-surface-700 truncate flex-1">{{ item.name }}</span>
                <span class="text-sm font-semibold text-surface-900 shrink-0">{{
                  item.count
                }}</span>
              </div>
            </div>
          </PageLoadState>
        </template>
      </Card>
    </template>

    <!-- ── YTD Earnings ──────────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'ytd-earnings'">
      <Card class="dashboard-card">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >YTD Earnings</span
          >
          <span class="text-xs text-surface-400 font-normal ml-2">
            {{ ctx.ytdEarnings?.months_label ?? "" }} {{ ctx.currentYear }} vs
            {{ ctx.currentYear - 1 }}
          </span>
        </template>
        <template #content>
          <PageLoadState
            :loading="ctx.loadingYtd"
            :error="ctx.ytdError"
            :on-retry="ctx.loadYtdEarnings"
          >
            <div v-if="ctx.ytdEarnings" class="space-y-2">
              <p class="text-sm text-surface-500 m-0">
                Expected payments through the current month, including adjustments.
              </p>
              <div class="grid grid-cols-4 gap-2 pb-1 border-b border-surface-100">
                <span class="text-xs text-surface-400 uppercase tracking-wide"></span>
                <span class="text-xs font-semibold text-surface-700 text-right">{{
                  ctx.currentYear
                }}</span>
                <span class="text-xs font-semibold text-surface-400 text-right">{{
                  ctx.currentYear - 1
                }}</span>
                <span class="text-xs font-semibold text-surface-400 text-right">Δ</span>
              </div>
              <div class="grid grid-cols-4 gap-2 items-baseline">
                <span class="text-xs text-surface-400 uppercase tracking-wide">New Biz</span>
                <span class="text-sm font-semibold text-emerald-700 text-right">{{
                  ctx.fmtDash(ctx.ytdEarnings.newbusinesscommission)
                }}</span>
                <span class="text-sm text-surface-400 text-right">{{
                  ctx.fmtDash(ctx.ytdEarnings.prev_newbusinesscommission)
                }}</span>
                <span
                  class="text-xs text-right"
                  :class="
                    ctx.ytdDeltaClass(
                      ctx.ytdEarnings.newbusinesscommission,
                      ctx.ytdEarnings.prev_newbusinesscommission,
                    )
                  "
                >
                  {{
                    ctx.ytdDelta(
                      ctx.ytdEarnings.newbusinesscommission,
                      ctx.ytdEarnings.prev_newbusinesscommission,
                    )
                  }}
                </span>
              </div>
              <div class="grid grid-cols-4 gap-2 items-baseline">
                <span class="text-xs text-surface-400 uppercase tracking-wide">Renewals</span>
                <span class="text-sm font-semibold text-sky-700 text-right">{{
                  ctx.fmtDash(ctx.ytdEarnings.renewalcommission)
                }}</span>
                <span class="text-sm text-surface-400 text-right">{{
                  ctx.fmtDash(ctx.ytdEarnings.prev_renewalcommission)
                }}</span>
                <span
                  class="text-xs text-right"
                  :class="
                    ctx.ytdDeltaClass(
                      ctx.ytdEarnings.renewalcommission,
                      ctx.ytdEarnings.prev_renewalcommission,
                    )
                  "
                >
                  {{
                    ctx.ytdDelta(
                      ctx.ytdEarnings.renewalcommission,
                      ctx.ytdEarnings.prev_renewalcommission,
                    )
                  }}
                </span>
              </div>
              <div class="grid grid-cols-4 gap-2 items-baseline">
                <span class="text-xs text-surface-500 uppercase tracking-wide">Adjustments</span>
                <span class="text-sm font-semibold text-surface-700 text-right">{{
                  ctx.fmtDash(ctx.ytdEarnings.adjustment)
                }}</span>
                <span class="text-sm text-surface-500 text-right">{{
                  ctx.fmtDash(ctx.ytdEarnings.prev_adjustment)
                }}</span>
                <span class="text-xs text-surface-500 text-right">—</span>
              </div>
              <div class="h-px bg-surface-100" />
              <div class="grid grid-cols-4 gap-2 items-baseline">
                <span class="text-xs text-surface-400 uppercase tracking-wide">Adjusted Total</span>
                <span class="text-xl font-bold text-primary text-right">{{
                  ctx.fmtDash(ctx.ytdEarnings.totalcommission)
                }}</span>
                <span class="text-sm font-semibold text-surface-500 text-right">{{
                  ctx.fmtDash(ctx.ytdEarnings.prev_totalcommission)
                }}</span>
                <span
                  class="text-sm font-semibold text-right"
                  :class="
                    ctx.ytdDeltaClass(
                      ctx.ytdEarnings.totalcommission,
                      ctx.ytdEarnings.prev_totalcommission,
                    )
                  "
                >
                  {{
                    ctx.ytdDelta(
                      ctx.ytdEarnings.totalcommission,
                      ctx.ytdEarnings.prev_totalcommission,
                    )
                  }}
                </span>
              </div>
              <div class="mt-3 pt-3 border-t border-surface-100">
                <div class="flex flex-wrap justify-between items-baseline gap-2">
                  <span class="text-sm text-surface-700">
                    Next expected payment · {{ ctx.ytdEarnings.next_payment_label }}
                  </span>
                  <span class="text-sm font-semibold text-primary">
                    {{ ctx.fmtDash(ctx.ytdEarnings.next_payment_commission) }}
                  </span>
                </div>
                <p class="text-sm text-surface-500 m-0 mt-1">
                  Excluded from YTD. Includes
                  {{ ctx.fmtDash(ctx.ytdEarnings.next_payment_adjustment) }} in adjustments.
                  Expected amounts are not confirmed receipts.
                </p>
              </div>
              <div v-if="ctx.commissionTrend.length" class="mt-3 pt-3 border-t border-surface-100">
                <p class="text-xs text-surface-400 uppercase tracking-wide mb-1">
                  6-Month Commission Trend (Statement Month)
                </p>
                <ApexChart
                  type="line"
                  height="50"
                  :options="ctx.sparklineOptions"
                  :series="ctx.sparklineSeries"
                />
                <div class="flex justify-between mt-0.5">
                  <span
                    v-for="p in ctx.commissionTrend"
                    :key="p.month"
                    class="text-xs text-surface-300"
                    >{{ p.label }}</span
                  >
                </div>
              </div>
            </div>
          </PageLoadState>
        </template>
      </Card>
    </template>

    <!-- ── Book of Business ──────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'book-of-business'">
      <Card class="dashboard-card">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >My Book of Business</span
          >
        </template>
        <template #content>
          <PageLoadState
            :loading="ctx.loadingPolicySummary"
            :error="ctx.policySummaryError"
            :on-retry="ctx.loadPolicySummary"
          >
            <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div class="text-center">
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Active Policies</p>
                <p class="text-2xl font-bold text-surface-700 m-0 mt-1">
                  {{ ctx.bookOfBusiness.activePolicyCount }}
                </p>
              </div>
              <div class="text-center">
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Total Premium</p>
                <p class="text-2xl font-bold text-surface-900 m-0 mt-1">
                  {{ ctx.fmtShort(ctx.bookOfBusiness.totalActivePremium) }}
                </p>
              </div>
              <div class="text-center">
                <p class="text-xs uppercase tracking-wide text-surface-400 m-0">
                  Net Agent Commission
                </p>
                <p class="text-2xl font-bold text-primary m-0 mt-1">
                  {{ ctx.fmtShort(ctx.bookOfBusiness.totalActiveCommission) }}
                </p>
              </div>
            </div>
            <p class="text-sm text-surface-500 mt-3 mb-0">
              Issued policies in force today. Commission is recorded net earnings on these terms,
              not an annual forecast.
            </p>
            <RouterLink
              to="/rewrite-book-of-business"
              class="text-xs text-primary hover:underline mt-3 block"
            >
              View full book →
            </RouterLink>
          </PageLoadState>
        </template>
      </Card>
    </template>

    <!-- ── Renewal Pipeline ──────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'renewal-pipeline'">
      <Card class="dashboard-card">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Renewal Pipeline</span
          >
          <span v-if="ctx.renewalPipeline" class="text-xs text-surface-400 font-normal ml-2">{{
            ctx.renewalPipeline.month
          }}</span>
        </template>
        <template #content>
          <PageLoadState
            :loading="ctx.loadingRenewalPipeline"
            :error="ctx.renewalPipelineError"
            :on-retry="ctx.loadRenewalPipeline"
          >
            <div
              v-if="ctx.renewalPipeline && ctx.renewalPipeline.total_count === 0"
              class="text-sm text-surface-500 py-4 text-center"
            >
              No renewals this month
            </div>
            <div v-else-if="ctx.renewalPipeline" class="space-y-1.5">
              <div
                v-for="s in ctx.renewalPipeline.statuses.filter(
                  (x: RenewalPipelineStatus) => x.count > 0,
                )"
                :key="s.status"
                class="flex items-center justify-between gap-2"
              >
                <Tag
                  :severity="ctx.renewalStatusSeverity(s.status)"
                  :value="ctx.renewalStatusLabel[s.status] ?? s.status"
                  class="text-xs shrink-0"
                />
                <div class="flex items-center gap-3 min-w-0">
                  <span class="text-sm font-semibold text-surface-900">{{ s.count }}</span>
                  <span class="text-xs text-surface-400">{{ ctx.fmtShort(s.total_premium) }}</span>
                </div>
              </div>
              <div class="pt-2 border-t border-surface-100 flex items-center justify-between">
                <span class="text-xs text-surface-400">Total at risk</span>
                <span class="text-sm font-semibold text-surface-700">{{
                  ctx.fmtShort(ctx.renewalPipeline.total_premium)
                }}</span>
              </div>
              <RouterLink
                to="/rewrite-renewals"
                class="text-xs text-primary hover:underline block mt-1"
              >
                View all renewals →
              </RouterLink>
            </div>
          </PageLoadState>
        </template>
      </Card>
    </template>

    <!-- ── Quick Actions ─────────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'quick-actions'">
      <Card class="dashboard-card">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Quick Actions</span
          >
        </template>
        <template #content>
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <Button
              label="Add Client"
              icon="pi pi-user-plus"
              class="w-full justify-start"
              outlined
              @click="ctx.showAddClientDialog = true"
            />
            <Button
              label="Add Contact"
              icon="pi pi-address-book"
              class="w-full justify-start"
              outlined
              @click="ctx.showAddContactDialog = true"
            />
            <Button
              label="Add Activity"
              icon="pi pi-calendar-plus"
              class="w-full justify-start"
              outlined
              @click="ctx.showAddActivityDialog = true"
            />
            <Button
              label="Add Prospect"
              icon="pi pi-star"
              class="w-full justify-start"
              outlined
              @click="ctx.showAddProspectDialog = true"
            />
          </div>
        </template>
      </Card>
    </template>
  </div>
</template>

<script setup lang="ts">
import { inject } from "vue";
import Card from "primevue/card";
import Button from "primevue/button";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import ApexChart from "vue3-apexcharts";
import PageLoadState from "@/components/ui/PageLoadState.vue";
import type {
  CardStats,
  MonthStats,
  DashClient,
  DashPolicy,
  DashActivity,
  LobBreakdownItem,
  TopCompanyItem,
  YtdEarnings,
  RenewalPipelineSummary,
  RenewalPipelineStatus,
  CommissionTrendPoint,
} from "@/services/dashboardApi";
import type { ApexOptions } from "apexcharts";
import type { RecentClientRecord } from "@/utils/recentClients";
import type { XDateAction, XDateRecord } from "@/services/prospectsApi";
import {
  WORK_QUEUE_KIND_META,
  formatWorkQueueTiming,
  resolveWorkQueueTargetRoute,
  type WorkQueueKind,
  type WorkQueueResponse,
} from "@/services/workQueueApi";

defineProps<{ cardId: string; fixedHeight?: boolean }>();

const workQueueKindMeta = WORK_QUEUE_KIND_META;
const workQueuePills: Array<{ kind: WorkQueueKind; label: string; icon: string }> = [
  { kind: "pending_financial", label: "Pending Financials", icon: WORK_QUEUE_KIND_META.pending_financial.icon },
  { kind: "activity", label: "Activities", icon: WORK_QUEUE_KIND_META.activity.icon },
  { kind: "renewal", label: "Renewals (20d)", icon: WORK_QUEUE_KIND_META.renewal.icon },
  { kind: "x_date", label: "X-Dates", icon: WORK_QUEUE_KIND_META.x_date.icon },
];

interface DashboardContext {
  cardStats: CardStats | null;
  monthStats: MonthStats | null;
  recentClients: RecentClientRecord[];
  newClients: DashClient[];
  upcomingRenewals: DashPolicy[];
  upcomingXDates: XDateRecord[];
  openActivities: DashActivity[];
  overdueActivities: DashActivity[];
  lobBreakdown: LobBreakdownItem[];
  topCompanies: TopCompanyItem[];
  ytdEarnings: YtdEarnings | null;
  bookOfBusiness: {
    totalActivePremium: number;
    totalActiveCommission: number;
    activePolicyCount: number;
  };
  renewalPipeline: RenewalPipelineSummary | null;
  commissionTrend: CommissionTrendPoint[];
  workQueue: WorkQueueResponse | null;
  cardStatsError: string | null;
  monthStatsError: string | null;
  upcomingRenewalsError: string | null;
  upcomingXDatesError: string | null;
  newClientsError: string | null;
  openActivitiesError: string | null;
  overdueActivitiesError: string | null;
  policySummaryError: string | null;
  ytdError: string | null;
  renewalPipelineError: string | null;
  workQueueError: string | null;
  kpiCards: Array<{
    label: string;
    value: number;
    sub: string | null;
    subClass: string;
    icon: string;
    bgClass: string;
    textClass: string;
  }>;
  perfCards: Array<{
    label: string;
    premium: number;
    commission: number;
    dotClass: string;
    commClass: string;
  }>;
  monthLabel: string;
  sparklineOptions: ApexOptions;
  sparklineSeries: Array<{ name: string; data: number[] }>;
  loadingUpcomingRenewals: boolean;
  loadingUpcomingXDates: boolean;
  loadingNewClients: boolean;
  loadingOpenActivities: boolean;
  loadingOverdueActivities: boolean;
  loadingPolicySummary: boolean;
  loadingYtd: boolean;
  loadingRenewalPipeline: boolean;
  loadingCommissionTrend: boolean;
  loadingWorkQueue: boolean;
  showAddClientDialog: boolean;
  showAddProspectDialog: boolean;
  showAddContactDialog: boolean;
  showAddActivityDialog: boolean;
  openCloseActivityDialog: (activity: {
    id: number;
    title: string;
    client_name?: string | undefined;
  }) => void;
  handleDashXDateAction: (
    quoteId: number,
    version: number,
    action: XDateAction,
  ) => Promise<void>;
  loadCoreStats: () => Promise<void>;
  loadNewClients: () => Promise<void>;
  loadUpcomingRenewals: () => Promise<void>;
  loadUpcomingXDates: () => Promise<void>;
  loadOpenActivities: () => Promise<void>;
  loadOverdueActivities: () => Promise<void>;
  loadPolicySummary: () => Promise<void>;
  loadYtdEarnings: () => Promise<void>;
  loadRenewalPipeline: () => Promise<void>;
  loadWorkQueue: () => Promise<void>;
  fmt: (value: number | null | undefined) => string;
  fmtDash: (value: number | null | undefined) => string;
  fmtShort: (value: number | null | undefined) => string;
  formatDate: (value: string | null | undefined) => string;
  isOverdue: (value: string | null | undefined) => boolean;
  ytdDelta: (curr: number, prev: number) => string;
  ytdDeltaClass: (curr: number, prev: number) => string;
  renewalStatusSeverity: (status: string) => "secondary" | "info" | "warn" | "success" | "danger";
  currentYear: number;
  renewalStatusLabel: Record<string, string>;
}

const ctx = inject<DashboardContext>("dashCtx");

if (!ctx) {
  throw new Error("Dashboard context was not provided.");
}
</script>

<style scoped>
/**
 * .card-fill is applied to the wrapper div when :fixed-height="true" is passed.
 * It makes the PrimeVue Card fill its fixed-height container and scroll
 * the content area, keeping the card title always visible.
 * sm=220px  |  lg=456px  (lg = 2×sm + gap-4)
 */
.card-fill {
  height: 100%;
  display: flex;
  flex-direction: column;
}
.card-fill :deep(.p-card) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.card-fill :deep(.p-card-body) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.card-fill :deep(.p-card-content) {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}

.dashboard-card :deep(.p-card) {
  border: 1px solid var(--p-surface-200);
  box-shadow: none;
}
</style>
