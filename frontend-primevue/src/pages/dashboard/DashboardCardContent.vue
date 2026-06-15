<template>
  <div :class="fixedHeight ? 'card-fill' : ''">
    <!-- ── KPI Stats ─────────────────────────────────────────────────────────────────────────── -->
    <template v-if="cardId === 'kpi-stats'">
      <Card class="!shadow-sm">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Key Metrics</span
          >
        </template>
        <template #content>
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
        </template>
      </Card>
    </template>

    <!-- ── Monthly Performance ──────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'monthly-perf'">
      <Card class="!shadow-sm">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >This Month's Performance</span
          >
          <span class="text-xs text-surface-400 font-normal ml-2"
            >{{ ctx.monthLabel }} statement month</span
          >
        </template>
        <template #content>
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
                  <template v-if="ctx.monthStats !== null">{{ ctx.fmt(perf.commission) }}</template>
                  <Skeleton v-else height="1.1rem" width="70px" />
                </span>
              </div>
            </div>
          </div>
        </template>
      </Card>
    </template>

    <!-- ── Upcoming Renewals ─────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'upcoming-renewals'">
      <Card class="!shadow-sm">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Upcoming Renewals</span
          >
          <span class="text-xs text-surface-400 font-normal ml-2">next 60 days</span>
        </template>
        <template #content>
          <div v-if="ctx.loadingUpcomingRenewals" class="flex justify-center py-6">
            <i class="pi pi-spin pi-spinner text-surface-400" />
          </div>
          <div
            v-else-if="ctx.upcomingRenewals.length === 0"
            class="text-sm text-surface-400 py-4 text-center"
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
                  :to="`/clients/${p.client_customer_code}`"
                  class="text-sm font-semibold text-primary hover:underline truncate block"
                >
                  {{ p.client_name || p.client_customer_code }}
                </RouterLink>
                <p v-else class="text-sm font-semibold text-surface-900 m-0 truncate">
                  {{ p.policy_number }}
                </p>
                <p class="text-xs text-surface-500 m-0">
                  {{ p.policy_number }} · {{ p.line_of_business || "—" }}
                </p>
              </div>
              <div class="text-right shrink-0">
                <p class="text-xs text-surface-500 m-0">{{ ctx.formatDate(p.expiry_date) }}</p>
              </div>
            </div>
          </div>
          <RouterLink
            to="/renewals?window=60"
            class="text-xs text-primary hover:underline mt-3 block"
          >
            View all renewals →
          </RouterLink>
        </template>
      </Card>
    </template>

    <!-- ── Recently Viewed Clients ──────────────────────────────────────────── -->
    <template v-else-if="cardId === 'recent-clients'">
      <Card class="!shadow-sm">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Recently Viewed</span
          >
        </template>
        <template #content>
          <div
            v-if="ctx.recentClients.length === 0"
            class="text-sm text-surface-400 py-4 text-center"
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
                :to="`/clients/${c.customer_code}`"
                class="text-sm font-semibold text-primary hover:underline truncate"
              >
                {{ c.name }}
              </RouterLink>
              <span class="text-xs text-surface-500 shrink-0">{{ c.city || "—" }}</span>
            </div>
          </div>
          <RouterLink to="/clients" class="text-xs text-primary hover:underline mt-3 block">
            View all clients →
          </RouterLink>
        </template>
      </Card>
    </template>

    <!-- ── New Clients ───────────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'new-clients'">
      <Card class="!shadow-sm">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >New Clients</span
          >
        </template>
        <template #content>
          <div v-if="ctx.loadingNewClients" class="flex justify-center py-6">
            <i class="pi pi-spin pi-spinner text-surface-400" />
          </div>
          <div
            v-else-if="ctx.newClients.length === 0"
            class="text-sm text-surface-400 py-4 text-center"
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
                :to="`/clients/${c.customer_code}`"
                class="text-sm font-semibold text-primary hover:underline truncate"
              >
                {{ c.name }}
              </RouterLink>
              <span class="text-xs text-surface-500 shrink-0">{{ c.city || "—" }}</span>
            </div>
          </div>
          <RouterLink to="/clients" class="text-xs text-primary hover:underline mt-3 block">
            View all clients →
          </RouterLink>
        </template>
      </Card>
    </template>

    <!-- ── Open Activities ───────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'open-activities'">
      <Card class="!shadow-sm">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Open Activities</span
          >
        </template>
        <template #content>
          <div v-if="ctx.loadingOpenActivities" class="flex justify-center py-6">
            <i class="pi pi-spin pi-spinner text-surface-400" />
          </div>
          <div
            v-else-if="ctx.openActivities.length === 0"
            class="text-sm text-surface-400 py-4 text-center"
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
                      :to="`/clients/${a.client_customer_code}`"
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
        </template>
      </Card>
    </template>

    <!-- ── Overdue Activities ─────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'overdue-activities'">
      <Card class="!shadow-sm">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Overdue Activities</span
          >
          <span v-if="ctx.overdueActivities.length" class="text-xs font-semibold text-red-500 ml-2">
            {{ ctx.overdueActivities.length }}
          </span>
        </template>
        <template #content>
          <div v-if="ctx.loadingOverdueActivities" class="flex justify-center py-6">
            <i class="pi pi-spin pi-spinner text-surface-400" />
          </div>
          <div
            v-else-if="ctx.overdueActivities.length === 0"
            class="text-sm text-surface-400 py-4 text-center"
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
                    :to="`/clients/${a.client_customer_code}`"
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
        </template>
      </Card>
    </template>

    <!-- ── LOB Breakdown ─────────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'lob-breakdown'">
      <Card class="!shadow-sm">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Line of Business</span
          >
        </template>
        <template #content>
          <div v-if="ctx.loadingPolicySummary" class="flex justify-center py-6">
            <i class="pi pi-spin pi-spinner text-surface-400" />
          </div>
          <div
            v-else-if="ctx.lobBreakdown.length === 0"
            class="text-sm text-surface-400 py-4 text-center"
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
              <span class="text-sm font-semibold text-surface-900 shrink-0">{{ item.count }}</span>
            </div>
          </div>
        </template>
      </Card>
    </template>

    <!-- ── Top Insurance Companies ───────────────────────────────────────────── -->
    <template v-else-if="cardId === 'top-companies'">
      <Card class="!shadow-sm">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Top Insurers</span
          >
        </template>
        <template #content>
          <div v-if="ctx.loadingPolicySummary" class="flex justify-center py-6">
            <i class="pi pi-spin pi-spinner text-surface-400" />
          </div>
          <div
            v-else-if="ctx.topCompanies.length === 0"
            class="text-sm text-surface-400 py-4 text-center"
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
              <span class="text-sm font-semibold text-surface-900 shrink-0">{{ item.count }}</span>
            </div>
          </div>
        </template>
      </Card>
    </template>

    <!-- ── YTD Earnings ──────────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'ytd-earnings'">
      <Card class="!shadow-sm">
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
          <div v-if="ctx.loadingYtd" class="flex justify-center py-6">
            <i class="pi pi-spin pi-spinner text-surface-400" />
          </div>
          <div v-else-if="ctx.ytdEarnings" class="space-y-2">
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
            <div class="h-px bg-surface-100" />
            <div class="grid grid-cols-4 gap-2 items-baseline">
              <span class="text-xs text-surface-400 uppercase tracking-wide">Total</span>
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
            <div v-if="ctx.commissionTrend.length" class="mt-3 pt-3 border-t border-surface-100">
              <p class="text-xs text-surface-400 uppercase tracking-wide mb-1">6-Month Trend</p>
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
          <div v-else class="text-sm text-surface-400 py-4 text-center">
            Unable to load YTD data
          </div>
        </template>
      </Card>
    </template>

    <!-- ── Book of Business ──────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'book-of-business'">
      <Card class="!shadow-sm">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Book of Business</span
          >
        </template>
        <template #content>
          <div v-if="ctx.loadingPolicySummary" class="flex justify-center py-6">
            <i class="pi pi-spin pi-spinner text-surface-400" />
          </div>
          <div v-else class="grid grid-cols-3 gap-4">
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
              <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Annual Commission</p>
              <p class="text-2xl font-bold text-primary m-0 mt-1">
                {{ ctx.fmtShort(ctx.bookOfBusiness.totalActiveCommission) }}
              </p>
            </div>
          </div>
          <RouterLink
            to="/book-of-business"
            class="text-xs text-primary hover:underline mt-3 block"
          >
            View full book →
          </RouterLink>
        </template>
      </Card>
    </template>

    <!-- ── Renewal Pipeline ──────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'renewal-pipeline'">
      <Card class="!shadow-sm">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Renewal Pipeline</span
          >
          <span v-if="ctx.renewalPipeline" class="text-xs text-surface-400 font-normal ml-2">{{
            ctx.renewalPipeline.month
          }}</span>
        </template>
        <template #content>
          <div v-if="ctx.loadingRenewalPipeline" class="flex justify-center py-6">
            <i class="pi pi-spin pi-spinner text-surface-400" />
          </div>
          <div
            v-else-if="ctx.renewalPipeline && ctx.renewalPipeline.total_count === 0"
            class="text-sm text-surface-400 py-4 text-center"
          >
            No renewals this month
          </div>
          <div v-else-if="ctx.renewalPipeline" class="space-y-1.5">
            <div
              v-for="s in ctx.renewalPipeline.statuses.filter((x: any) => x.count > 0)"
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
            <RouterLink to="/renewals" class="text-xs text-primary hover:underline block mt-1">
              View all renewals →
            </RouterLink>
          </div>
          <div v-else class="text-sm text-surface-400 py-4 text-center">Unable to load</div>
        </template>
      </Card>
    </template>

    <!-- ── Commercial Applications ───────────────────────────────────────────── -->
    <template v-else-if="cardId === 'commercial-apps'">
      <Card class="!shadow-sm">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Commercial Apps</span
          >
        </template>
        <template #content>
          <div v-if="ctx.loadingCommercialApps" class="flex justify-center py-6">
            <i class="pi pi-spin pi-spinner text-surface-400" />
          </div>
          <div
            v-else-if="ctx.commercialApps.length === 0"
            class="text-sm text-surface-400 py-4 text-center"
          >
            No applications
          </div>
          <div v-else class="space-y-2">
            <div
              v-for="app in ctx.commercialApps"
              :key="app.id"
              class="flex items-center justify-between gap-2 py-1.5 border-b border-surface-100 last:border-0"
            >
              <div class="min-w-0">
                <RouterLink
                  :to="`/clients/${app.client_customer_code}`"
                  class="text-sm font-semibold text-primary hover:underline truncate block"
                >
                  {{ app.client_name || app.client_customer_code }}
                </RouterLink>
                <p class="text-xs text-surface-500 m-0">{{ app.application_type }}</p>
              </div>
              <div class="text-right shrink-0">
                <Tag
                  :value="app.status"
                  :severity="ctx.appStatusSeverity(app.status)"
                  class="text-xs"
                />
                <p v-if="app.updated_at" class="text-xs text-surface-400 m-0 mt-0.5">
                  {{ ctx.formatDate(app.updated_at) }}
                </p>
              </div>
            </div>
          </div>
          <RouterLink
            to="/commercial-applications"
            class="text-xs text-primary hover:underline mt-3 block"
          >
            View all applications →
          </RouterLink>
        </template>
      </Card>
    </template>

    <!-- ── Quick Actions ─────────────────────────────────────────────────────── -->
    <template v-else-if="cardId === 'quick-actions'">
      <Card class="!shadow-sm">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider"
            >Quick Actions</span
          >
        </template>
        <template #content>
          <div class="grid grid-cols-2 gap-3">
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
              @click="router.push('/prospects/new')"
            />
          </div>
        </template>
      </Card>
    </template>
  </div>
</template>

<script setup lang="ts">
import { inject } from "vue";
import { useRouter } from "vue-router";
import Card from "primevue/card";
import Button from "primevue/button";
import Skeleton from "primevue/skeleton";
import Tag from "primevue/tag";
import ApexChart from "vue3-apexcharts";

defineProps<{ cardId: string; fixedHeight?: boolean }>();

// All dashboard data is provided by DashboardPage via provide('dashCtx', reactive({...}))
// reactive() auto-unwraps refs, so ctx.xyz gives the VALUE directly (no .value needed)
const ctx = inject("dashCtx") as any;

const router = useRouter();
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
</style>
