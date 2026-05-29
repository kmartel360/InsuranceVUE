<template>
  <div class="p-4 space-y-4">
    <!-- ── Header ───────────────────────────────────────────────────────────── -->
    <div class="flex items-start justify-between gap-4 flex-wrap">
      <div>
        <h2 class="text-2xl font-bold text-surface-900 m-0">Dashboard</h2>
        <p class="text-sm text-surface-500 m-0 mt-0.5">{{ monthLabel }}</p>
      </div>
      <div class="flex gap-2">
        <Button
          v-if="editMode"
          label="Add Card"
          icon="pi pi-plus"
          size="small"
          severity="secondary"
          outlined
          @click="showCardPicker = true"
        />
        <Button
          :label="editMode ? 'Done' : 'Customize'"
          :icon="editMode ? 'pi pi-check' : 'pi pi-sliders-h'"
          size="small"
          :severity="editMode ? 'success' : 'secondary'"
          :outlined="!editMode"
          @click="toggleEditMode"
        />
      </div>
    </div>

    <!-- ── Draggable card grid ───────────────────────────────────────────────── -->
    <VueDraggable
      v-model="activeCardIds"
      :disabled="!editMode"
      :animation="180"
      :force-fallback="true"
      handle=".drag-handle"
      tag="div"
      class="grid grid-cols-12 gap-4 items-start"
      @end="persistLayout"
    >
      <div v-for="cardId in activeCardIds" :key="cardId" :class="['min-w-0', colClass(cardId)]">
        <!-- Card wrapper with edit controls -->
        <div class="relative group">
          <!-- Drag handle + remove overlay (edit mode) -->
          <div
            v-if="editMode"
            class="absolute inset-0 z-10 pointer-events-none rounded-lg ring-2 ring-primary/40"
          />
          <button
            v-if="editMode"
            class="drag-handle absolute top-2 left-2 z-20 w-7 h-7 rounded bg-surface-100 hover:bg-surface-200 flex items-center justify-center cursor-grab active:cursor-grabbing shadow-sm"
            title="Drag to reorder"
            @click.stop
          >
            <i class="pi pi-bars text-surface-500 text-xs" />
          </button>
          <button
            v-if="editMode"
            class="absolute top-2 right-2 z-20 w-7 h-7 rounded bg-red-50 hover:bg-red-100 flex items-center justify-center shadow-sm"
            title="Remove card"
            @click="removeCard(cardId)"
          >
            <i class="pi pi-times text-red-500 text-xs" />
          </button>
          <!-- Width picker (edit mode) -->
          <div
            v-if="editMode"
            class="absolute bottom-2 left-1/2 -translate-x-1/2 z-20 flex gap-1 bg-white/90 backdrop-blur-sm border border-surface-200 rounded-lg px-1.5 py-1 shadow-sm"
            @click.stop
          >
            <button
              v-for="w in widthOptions"
              :key="w.cols"
              :title="w.label"
              :class="[
                'px-2 py-0.5 rounded text-xs font-semibold transition-colors border',
                activeWidth(cardId) === w.cols
                  ? 'bg-primary text-white border-primary'
                  : 'bg-transparent text-surface-600 border-surface-200 hover:bg-surface-100',
              ]"
              @click="setWidth(cardId, w.cols)"
            >
              {{ w.label }}
            </button>
          </div>

          <!-- ── KPI Stats ─────────────────────────────────────────────── -->
          <template v-if="cardId === 'kpi-stats'">
            <div class="grid grid-cols-2 xl:grid-cols-4 gap-4">
              <Card v-for="card in kpiCards" :key="card.label" class="!shadow-sm">
                <template #content>
                  <div class="flex items-start justify-between gap-3">
                    <div class="min-w-0 flex-1">
                      <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-2">{{ card.label }}</p>
                      <p class="text-2xl font-bold text-surface-900 m-0 leading-none">
                        <template v-if="cardStats !== null">{{ card.value }}</template>
                        <Skeleton v-else height="2.25rem" width="3.5rem" />
                      </p>
                      <p v-if="card.sub && cardStats !== null" class="text-xs mt-2 mb-0" :class="card.subClass">
                        {{ card.sub }}
                      </p>
                    </div>
                    <div :class="['shrink-0 w-11 h-11 rounded-xl flex items-center justify-center', card.bgClass]">
                      <i :class="['pi text-lg', card.icon, card.textClass]" />
                    </div>
                  </div>
                </template>
              </Card>
            </div>
          </template>

          <!-- ── Monthly Performance ──────────────────────────────────── -->
          <template v-else-if="cardId === 'monthly-perf'">
            <Card class="!shadow-sm">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">This Month's Performance</span>
                <span class="text-xs text-surface-400 font-normal ml-2">{{ monthLabel }} statement month</span>
              </template>
              <template #content>
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div v-for="perf in perfCards" :key="perf.label" class="space-y-3">
                    <div class="flex items-center gap-2">
                      <span :class="['w-2.5 h-2.5 rounded-full shrink-0', perf.dotClass]" />
                      <span class="text-sm font-semibold text-surface-900">{{ perf.label }}</span>
                    </div>
                    <div class="flex justify-between items-baseline">
                      <span class="text-xs text-surface-400 uppercase tracking-wide">Premium</span>
                      <span class="font-semibold text-surface-900">
                        <template v-if="monthStats !== null">{{ fmt(perf.premium) }}</template>
                        <Skeleton v-else height="1.1rem" width="70px" />
                      </span>
                    </div>
                    <div class="flex justify-between items-baseline">
                      <span class="text-xs text-surface-400 uppercase tracking-wide">Commission</span>
                      <span :class="['font-semibold', perf.commClass]">
                        <template v-if="monthStats !== null">{{ fmt(perf.commission) }}</template>
                        <Skeleton v-else height="1.1rem" width="70px" />
                      </span>
                    </div>
                  </div>
                </div>
              </template>
            </Card>
          </template>

          <!-- ── Upcoming Renewals ─────────────────────────────────────── -->
          <template v-else-if="cardId === 'upcoming-renewals'">
            <Card class="!shadow-sm">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Upcoming Renewals</span>
                <span class="text-xs text-surface-400 font-normal ml-2">next 60 days</span>
              </template>
              <template #content>
                <div v-if="loadingUpcomingRenewals" class="flex justify-center py-6">
                  <i class="pi pi-spin pi-spinner text-surface-400" />
                </div>
                <div v-else-if="upcomingRenewals.length === 0" class="text-sm text-surface-400 py-4 text-center">
                  No renewals in the next 60 days
                </div>
                <div v-else class="space-y-2">
                  <div
                    v-for="p in upcomingRenewals"
                    :key="p.id"
                    class="flex items-center justify-between gap-2 py-1.5 border-b border-surface-100 last:border-0"
                  >
                    <div class="min-w-0">
                      <p class="text-sm font-semibold text-surface-900 m-0">{{ p.policy_number }}</p>
                      <p class="text-xs text-surface-500 m-0">{{ p.line_of_business || '—' }}</p>
                    </div>
                    <div class="text-right shrink-0">
                      <p class="text-xs text-surface-500 m-0">{{ formatDate(p.expiry_date) }}</p>
                      <RouterLink
                        v-if="p.client_customer_code"
                        :to="`/clients/${p.client_customer_code}`"
                        class="text-xs text-primary hover:underline"
                      >
                        {{ p.client_name || p.client_customer_code }}
                      </RouterLink>
                    </div>
                  </div>
                </div>
                <RouterLink to="/renewals?window=60" class="text-xs text-primary hover:underline mt-3 block">
                  View all renewals →
                </RouterLink>
              </template>
            </Card>
          </template>

          <!-- ── Recent Clients ──────────────────────────────────────────── -->
          <template v-else-if="cardId === 'recent-clients'">
            <Card class="!shadow-sm">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Recent Clients</span>
              </template>
              <template #content>
                <div v-if="loadingRecentClients" class="flex justify-center py-6">
                  <i class="pi pi-spin pi-spinner text-surface-400" />
                </div>
                <div v-else-if="recentClients.length === 0" class="text-sm text-surface-400 py-4 text-center">
                  No clients yet
                </div>
                <div v-else class="space-y-2">
                  <div
                    v-for="c in recentClients"
                    :key="c.customer_code"
                    class="flex items-center justify-between gap-2 py-1.5 border-b border-surface-100 last:border-0"
                  >
                    <RouterLink
                      :to="`/clients/${c.customer_code}`"
                      class="text-sm font-semibold text-primary hover:underline truncate"
                    >
                      {{ c.name }}
                    </RouterLink>
                    <span class="text-xs text-surface-500 shrink-0">{{ c.city || '—' }}</span>
                  </div>
                </div>
                <RouterLink to="/clients" class="text-xs text-primary hover:underline mt-3 block">
                  View all clients →
                </RouterLink>
              </template>
            </Card>
          </template>

          <!-- ── Open Activities ─────────────────────────────────────────── -->
          <template v-else-if="cardId === 'open-activities'">
            <Card class="!shadow-sm">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Open Activities</span>
              </template>
              <template #content>
                <div v-if="loadingOpenActivities" class="flex justify-center py-6">
                  <i class="pi pi-spin pi-spinner text-surface-400" />
                </div>
                <div v-else-if="openActivities.length === 0" class="text-sm text-surface-400 py-4 text-center">
                  No open activities
                </div>
                <div v-else class="space-y-2">
                  <div
                    v-for="a in openActivities"
                    :key="a.id"
                    class="flex items-start justify-between gap-2 py-1.5 border-b border-surface-100 last:border-0"
                  >
                    <div class="min-w-0">
                      <p class="text-sm font-semibold text-surface-900 m-0 truncate">{{ a.title }}</p>
                      <p class="text-xs text-surface-500 m-0">
                        {{ a.activity_type || '—' }}
                        <span v-if="a.client_customer_code"> · <RouterLink :to="`/clients/${a.client_customer_code}`" class="text-primary hover:underline">{{ a.client_name || a.client_customer_code }}</RouterLink></span>
                      </p>
                    </div>
                    <span
                      v-if="a.follow_up_date"
                      class="text-xs shrink-0 mt-0.5"
                      :class="isOverdue(a.follow_up_date) ? 'text-red-500 font-semibold' : 'text-surface-500'"
                    >{{ formatDate(a.follow_up_date) }}</span>
                  </div>
                </div>
              </template>
            </Card>
          </template>

          <!-- ── Overdue Activities ──────────────────────────────────────── -->
          <template v-else-if="cardId === 'overdue-activities'">
            <Card class="!shadow-sm">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Overdue Activities</span>
                <span v-if="overdueActivities.length" class="text-xs font-semibold text-red-500 ml-2">
                  {{ overdueActivities.length }}
                </span>
              </template>
              <template #content>
                <div v-if="loadingOverdueActivities" class="flex justify-center py-6">
                  <i class="pi pi-spin pi-spinner text-surface-400" />
                </div>
                <div v-else-if="overdueActivities.length === 0" class="text-sm text-surface-400 py-4 text-center">
                  <i class="pi pi-check-circle text-emerald-500 mr-1" />
                  All caught up!
                </div>
                <div v-else class="space-y-2">
                  <div
                    v-for="a in overdueActivities"
                    :key="a.id"
                    class="flex items-start justify-between gap-2 py-1.5 border-b border-surface-100 last:border-0"
                  >
                    <div class="min-w-0">
                      <p class="text-sm font-semibold text-surface-900 m-0 truncate">{{ a.title }}</p>
                      <p v-if="a.client_customer_code" class="text-xs text-surface-500 m-0">
                        <RouterLink :to="`/clients/${a.client_customer_code}`" class="text-primary hover:underline">
                          {{ a.client_name || a.client_customer_code }}
                        </RouterLink>
                      </p>
                    </div>
                    <span class="text-xs text-red-500 font-semibold shrink-0 mt-0.5">
                      {{ formatDate(a.follow_up_date) }}
                    </span>
                  </div>
                </div>
              </template>
            </Card>
          </template>

          <!-- ── LOB Breakdown ───────────────────────────────────────────── -->
          <template v-else-if="cardId === 'lob-breakdown'">
            <Card class="!shadow-sm">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Line of Business</span>
              </template>
              <template #content>
                <div v-if="loadingPolicySummary" class="flex justify-center py-6">
                  <i class="pi pi-spin pi-spinner text-surface-400" />
                </div>
                <div v-else-if="lobBreakdown.length === 0" class="text-sm text-surface-400 py-4 text-center">
                  No active policies
                </div>
                <div v-else class="space-y-2">
                  <div
                    v-for="item in lobBreakdown"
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

          <!-- ── Top Insurance Companies ─────────────────────────────────── -->
          <template v-else-if="cardId === 'top-companies'">
            <Card class="!shadow-sm">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Top Insurers</span>
              </template>
              <template #content>
                <div v-if="loadingPolicySummary" class="flex justify-center py-6">
                  <i class="pi pi-spin pi-spinner text-surface-400" />
                </div>
                <div v-else-if="topCompanies.length === 0" class="text-sm text-surface-400 py-4 text-center">
                  No active policies
                </div>
                <div v-else class="space-y-2">
                  <div
                    v-for="(item, i) in topCompanies"
                    :key="item.name"
                    class="flex items-center gap-3 py-1 border-b border-surface-100 last:border-0"
                  >
                    <span class="text-xs font-semibold text-surface-400 w-4 shrink-0">{{ i + 1 }}</span>
                    <span class="text-sm text-surface-700 truncate flex-1">{{ item.name }}</span>
                    <span class="text-sm font-semibold text-surface-900 shrink-0">{{ item.count }}</span>
                  </div>
                </div>
              </template>
            </Card>
          </template>

          <!-- ── YTD Earnings ────────────────────────────────────────────── -->
          <template v-else-if="cardId === 'ytd-earnings'">
            <Card class="!shadow-sm">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">YTD Earnings</span>
                <span class="text-xs text-surface-400 font-normal ml-2">
                  {{ ytdEarnings?.months_label ?? '' }} {{ currentYear }} vs {{ currentYear - 1 }}
                </span>
              </template>
              <template #content>
                <div v-if="loadingYtd" class="flex justify-center py-6">
                  <i class="pi pi-spin pi-spinner text-surface-400" />
                </div>
                <div v-else-if="ytdEarnings" class="space-y-2">
                  <!-- Header row -->
                  <div class="grid grid-cols-4 gap-2 pb-1 border-b border-surface-100">
                    <span class="text-xs text-surface-400 uppercase tracking-wide"></span>
                    <span class="text-xs font-semibold text-surface-700 text-right">{{ currentYear }}</span>
                    <span class="text-xs font-semibold text-surface-400 text-right">{{ currentYear - 1 }}</span>
                    <span class="text-xs font-semibold text-surface-400 text-right">Δ</span>
                  </div>
                  <!-- New Business -->
                  <div class="grid grid-cols-4 gap-2 items-baseline">
                    <span class="text-xs text-surface-400 uppercase tracking-wide">New Biz</span>
                    <span class="text-sm font-semibold text-emerald-700 text-right">{{ fmtDash(ytdEarnings.newbusinesscommission) }}</span>
                    <span class="text-sm text-surface-400 text-right">{{ fmtDash(ytdEarnings.prev_newbusinesscommission) }}</span>
                    <span class="text-xs text-right" :class="ytdDeltaClass(ytdEarnings.newbusinesscommission, ytdEarnings.prev_newbusinesscommission)">
                      {{ ytdDelta(ytdEarnings.newbusinesscommission, ytdEarnings.prev_newbusinesscommission) }}
                    </span>
                  </div>
                  <!-- Renewals -->
                  <div class="grid grid-cols-4 gap-2 items-baseline">
                    <span class="text-xs text-surface-400 uppercase tracking-wide">Renewals</span>
                    <span class="text-sm font-semibold text-sky-700 text-right">{{ fmtDash(ytdEarnings.renewalcommission) }}</span>
                    <span class="text-sm text-surface-400 text-right">{{ fmtDash(ytdEarnings.prev_renewalcommission) }}</span>
                    <span class="text-xs text-right" :class="ytdDeltaClass(ytdEarnings.renewalcommission, ytdEarnings.prev_renewalcommission)">
                      {{ ytdDelta(ytdEarnings.renewalcommission, ytdEarnings.prev_renewalcommission) }}
                    </span>
                  </div>
                  <div class="h-px bg-surface-100" />
                  <!-- Total Commission -->
                  <div class="grid grid-cols-4 gap-2 items-baseline">
                    <span class="text-xs text-surface-400 uppercase tracking-wide">Total</span>
                    <span class="text-xl font-bold text-primary text-right">{{ fmtDash(ytdEarnings.totalcommission) }}</span>
                    <span class="text-sm font-semibold text-surface-500 text-right">{{ fmtDash(ytdEarnings.prev_totalcommission) }}</span>
                    <span class="text-sm font-semibold text-right" :class="ytdDeltaClass(ytdEarnings.totalcommission, ytdEarnings.prev_totalcommission)">
                      {{ ytdDelta(ytdEarnings.totalcommission, ytdEarnings.prev_totalcommission) }}
                    </span>
                  </div>
                  <!-- 6-month sparkline -->
                  <div v-if="commissionTrend.length" class="mt-3 pt-3 border-t border-surface-100">
                    <p class="text-xs text-surface-400 uppercase tracking-wide mb-1">6-Month Trend</p>
                    <ApexChart
                      type="line"
                      height="50"
                      :options="sparklineOptions"
                      :series="sparklineSeries"
                    />
                    <div class="flex justify-between mt-0.5">
                      <span v-for="p in commissionTrend" :key="p.month" class="text-xs text-surface-300">{{ p.label }}</span>
                    </div>
                  </div>
                </div>
                <div v-else class="text-sm text-surface-400 py-4 text-center">Unable to load YTD data</div>
              </template>
            </Card>
          </template>

          <!-- ── Book of Business ───────────────────────────────────────── -->
          <template v-else-if="cardId === 'book-of-business'">
            <Card class="!shadow-sm">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Book of Business</span>
              </template>
              <template #content>
                <div v-if="loadingPolicySummary" class="flex justify-center py-6">
                  <i class="pi pi-spin pi-spinner text-surface-400" />
                </div>
                <div v-else class="grid grid-cols-3 gap-4">
                  <div class="text-center">
                    <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Active Policies</p>
                    <p class="text-2xl font-bold text-surface-700 m-0 mt-1">{{ bookOfBusiness.activePolicyCount }}</p>
                  </div>
                  <div class="text-center">
                    <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Total Premium</p>
                    <p class="text-2xl font-bold text-surface-900 m-0 mt-1">{{ fmtShort(bookOfBusiness.totalActivePremium) }}</p>
                  </div>
                  <div class="text-center">
                    <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Annual Commission</p>
                    <p class="text-2xl font-bold text-primary m-0 mt-1">{{ fmtShort(bookOfBusiness.totalActiveCommission) }}</p>
                  </div>
                </div>
                <RouterLink to="/book-of-business" class="text-xs text-primary hover:underline mt-3 block">
                  View full book →
                </RouterLink>
              </template>
            </Card>
          </template>

          <!-- ── Renewal Pipeline ───────────────────────────────────── -->
          <template v-else-if="cardId === 'renewal-pipeline'">
            <Card class="!shadow-sm">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Renewal Pipeline</span>
                <span v-if="renewalPipeline" class="text-xs text-surface-400 font-normal ml-2">{{ renewalPipeline.month }}</span>
              </template>
              <template #content>
                <div v-if="loadingRenewalPipeline" class="flex justify-center py-6">
                  <i class="pi pi-spin pi-spinner text-surface-400" />
                </div>
                <div v-else-if="renewalPipeline && renewalPipeline.total_count === 0" class="text-sm text-surface-400 py-4 text-center">
                  No renewals this month
                </div>
                <div v-else-if="renewalPipeline" class="space-y-1.5">
                  <div
                    v-for="s in renewalPipeline.statuses.filter(x => x.count > 0)"
                    :key="s.status"
                    class="flex items-center justify-between gap-2"
                  >
                    <Tag
                      :severity="renewalStatusSeverity(s.status)"
                      :value="renewalStatusLabel[s.status] ?? s.status"
                      class="text-xs shrink-0"
                    />
                    <div class="flex items-center gap-3 min-w-0">
                      <span class="text-sm font-semibold text-surface-900">{{ s.count }}</span>
                      <span class="text-xs text-surface-400">{{ fmtShort(s.total_premium) }}</span>
                    </div>
                  </div>
                  <div class="pt-2 border-t border-surface-100 flex items-center justify-between">
                    <span class="text-xs text-surface-400">Total at risk</span>
                    <span class="text-sm font-semibold text-surface-700">{{ fmtShort(renewalPipeline.total_premium) }}</span>
                  </div>
                  <RouterLink to="/renewals" class="text-xs text-primary hover:underline block mt-1">
                    View all renewals →
                  </RouterLink>
                </div>
                <div v-else class="text-sm text-surface-400 py-4 text-center">Unable to load</div>
              </template>
            </Card>
          </template>

          <!-- ── Statements Pending ─────────────────────────────────── -->
          <template v-else-if="cardId === 'statements-pending'">
            <Card class="!shadow-sm">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Statements Pending</span>
              </template>
              <template #content>
                <div v-if="loadingStatementsPending" class="flex justify-center py-6">
                  <i class="pi pi-spin pi-spinner text-surface-400" />
                </div>
                <div v-else-if="statementsPending !== null" class="space-y-3">
                  <div class="flex items-end gap-4">
                    <div>
                      <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Unmatched Items</p>
                      <p class="text-2xl font-bold m-0 mt-1" :class="statementsPending.unmatched_count > 0 ? 'text-amber-600' : 'text-emerald-600'">
                        {{ statementsPending.unmatched_count }}
                      </p>
                    </div>
                    <div>
                      <p class="text-xs uppercase tracking-wide text-surface-400 m-0">Commission Value</p>
                      <p class="text-2xl font-bold text-primary m-0 mt-1">
                        {{ fmtShort(statementsPending.total_commission) }}
                      </p>
                    </div>
                  </div>
                  <p v-if="statementsPending.unmatched_count === 0" class="text-sm text-emerald-600 m-0">
                    <i class="pi pi-check-circle mr-1" />All items reconciled
                  </p>
                  <p v-else class="text-sm text-surface-500 m-0">
                    {{ statementsPending.unmatched_count }} item{{ statementsPending.unmatched_count === 1 ? '' : 's' }} awaiting reconciliation
                  </p>
                  <RouterLink to="/statements" class="text-xs text-primary hover:underline block">
                    Go to Statements →
                  </RouterLink>
                </div>
                <div v-else class="text-sm text-surface-400 py-4 text-center">Unable to load</div>
              </template>
            </Card>
          </template>

          <!-- ── Commercial Applications ───────────────────────────────── -->
          <template v-else-if="cardId === 'commercial-apps'">
            <Card class="!shadow-sm">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Commercial Apps</span>
              </template>
              <template #content>
                <div v-if="loadingCommercialApps" class="flex justify-center py-6">
                  <i class="pi pi-spin pi-spinner text-surface-400" />
                </div>
                <div v-else-if="commercialApps.length === 0" class="text-sm text-surface-400 py-4 text-center">
                  No applications
                </div>
                <div v-else class="space-y-2">
                  <div
                    v-for="app in commercialApps"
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
                    <Tag
                      :value="app.status"
                      :severity="appStatusSeverity(app.status)"
                      class="text-xs shrink-0"
                    />
                  </div>
                </div>
              </template>
            </Card>
          </template>

          <!-- ── Quick Actions ──────────────────────────────────────────── -->
          <template v-else-if="cardId === 'quick-actions'">
            <Card class="!shadow-sm">
              <template #title>
                <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Quick Actions</span>
              </template>
              <template #content>
                <div class="flex flex-wrap gap-3">
                  <Button label="Add Client" icon="pi pi-user-plus" outlined @click="showAddClientDialog = true" />
                  <Button label="Renewals" icon="pi pi-refresh" outlined severity="secondary" @click="router.push('/renewals')" />
                  <Button label="Commissions" icon="pi pi-dollar" outlined severity="secondary" @click="router.push('/earnings')" />
                  <Button label="Book of Business" icon="pi pi-book" outlined severity="secondary" @click="router.push('/book-of-business')" />
                  <Button label="Add Contact" icon="pi pi-address-book" outlined severity="secondary" @click="showAddContactDialog = true" />
                </div>
              </template>
            </Card>
          </template>
        </div>
      </div>
    </VueDraggable>

    <!-- ── Quick Action Dialogs ─────────────────────────────────────────────── -->
    <ClientFormDialog
      v-model="showAddClientDialog"
      :initial-data="null"
    />
    <ContactFormDialog
      :visible="showAddContactDialog"
      @update:visible="showAddContactDialog = $event"
    />

    <!-- ── Card Picker Dialog ─────────────────────────────────────────────── -->
    <Dialog
      v-model:visible="showCardPicker"
      header="Add Dashboard Cards"
      modal
      :style="{ width: '28rem' }"
    >
      <div class="space-y-2">
        <div
          v-for="card in allCardDefs"
          :key="card.id"
          class="flex items-center justify-between gap-3 py-2 border-b border-surface-100 last:border-0"
        >
          <div>
            <p class="text-sm font-semibold text-surface-900 m-0">{{ card.title }}</p>
            <p class="text-xs text-surface-500 m-0">{{ card.description }}</p>
          </div>
          <button
            v-if="activeCardIds.includes(card.id)"
            class="w-7 h-7 rounded bg-red-50 hover:bg-red-100 flex items-center justify-center shrink-0"
            title="Remove"
            @click="removeCard(card.id)"
          >
            <i class="pi pi-minus text-red-500 text-xs" />
          </button>
          <button
            v-else
            class="w-7 h-7 rounded bg-emerald-50 hover:bg-emerald-100 flex items-center justify-center shrink-0"
            title="Add"
            @click="addCard(card.id)"
          >
            <i class="pi pi-plus text-emerald-600 text-xs" />
          </button>
        </div>
      </div>
    </Dialog>
  </div>
</template>

<script setup lang="ts">
import ApexChart from 'vue3-apexcharts'
import type { ApexOptions } from 'apexcharts'
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { VueDraggable } from 'vue-draggable-plus'
import Card from 'primevue/card'
import Button from 'primevue/button'
import Skeleton from 'primevue/skeleton'
import Tag from 'primevue/tag'
import Dialog from 'primevue/dialog'
import ClientFormDialog from '@/components/clients/ClientFormDialog.vue'
import ContactFormDialog from '@/components/contacts/ContactFormDialog.vue'
import {
  dashboardApi,
  type CardStats,
  type MonthStats,
  type DashClient,
  type DashPolicy,
  type DashActivity,
  type LobBreakdownItem,
  type TopCompanyItem,
  type YtdEarnings,
  type CommercialApp,
  type RenewalPipelineSummary,
  type StatementsPending,
  type CommissionTrendPoint,
} from '@/services/dashboardApi'

// ─── Router ──────────────────────────────────────────────────────────────────
const router = useRouter()

// ─── Card definitions ─────────────────────────────────────────────────────────
interface CardDef {
  id: string
  title: string
  description: string
  colSpan: string
}

// Width options available in the picker
const widthOptions = [
  { cols: 4,  label: '⅓'    },
  { cols: 6,  label: '½'    },
  { cols: 8,  label: '⅔'    },
  { cols: 12, label: 'Full' },
]

const allCardDefs: CardDef[] = [
  { id: 'kpi-stats',          title: 'KPI Stats',               description: 'Total clients, policies, activities, overdue counts', colSpan: 'col-span-12' },
  { id: 'monthly-perf',       title: 'Monthly Performance',     description: "This month's premium and commission breakdown",       colSpan: 'col-span-12 md:col-span-6' },
  { id: 'upcoming-renewals',  title: 'Upcoming Renewals',       description: 'Policies expiring in the next 60 days',              colSpan: 'col-span-12 md:col-span-6' },
  { id: 'recent-clients',     title: 'Recent Clients',          description: 'Most recently added clients',                        colSpan: 'col-span-12 md:col-span-6' },
  { id: 'open-activities',    title: 'Open Activities',         description: 'Current open activity items',                        colSpan: 'col-span-12 md:col-span-6' },
  { id: 'overdue-activities', title: 'Overdue Activities',      description: 'Activities past their follow-up date',               colSpan: 'col-span-12 md:col-span-4' },
  { id: 'lob-breakdown',      title: 'Line of Business',        description: 'Active policy count per LOB',                        colSpan: 'col-span-12 md:col-span-4' },
  { id: 'top-companies',      title: 'Top Insurers',            description: 'Most-used insurers by policy count',                 colSpan: 'col-span-12 md:col-span-4' },
  { id: 'ytd-earnings',       title: 'YTD Earnings',            description: 'Year-to-date commission and premium totals',         colSpan: 'col-span-12 md:col-span-6' },
  { id: 'book-of-business',   title: 'Book of Business',        description: 'Total active premium and commission',               colSpan: 'col-span-12 md:col-span-6' },
  { id: 'renewal-pipeline',   title: 'Renewal Pipeline',        description: 'This month\'s renewal status breakdown',             colSpan: 'col-span-12 md:col-span-4' },
  { id: 'statements-pending', title: 'Statements Pending',      description: 'Unreconciled statement items awaiting matching',     colSpan: 'col-span-12 md:col-span-4' },
  { id: 'commercial-apps',    title: 'Commercial Applications', description: 'Recent commercial insurance applications',           colSpan: 'col-span-12 md:col-span-4' },
  { id: 'quick-actions',      title: 'Quick Actions',           description: 'Common navigation shortcuts',                        colSpan: 'col-span-12' },
]

const cardDefMap = Object.fromEntries(allCardDefs.map(c => [c.id, c]))

const DEFAULT_CARD_ORDER = [
  'kpi-stats', 'monthly-perf', 'upcoming-renewals', 'recent-clients',
  'open-activities', 'overdue-activities', 'lob-breakdown', 'top-companies',
  'ytd-earnings', 'book-of-business', 'commercial-apps', 'quick-actions',
]

const STORAGE_KEY = 'dashboardConfig'

// ─── Layout state ─────────────────────────────────────────────────────────────
const activeCardIds = ref<string[]>(loadLayout())
const cardWidths = ref<Record<string, number>>(loadWidths())
const editMode = ref(false)
const showCardPicker = ref(false)
// ─── Quick action dialogs ─────────────────────────────────────────
const showAddClientDialog = ref(false)
const showAddContactDialog = ref(false)
function loadLayout(): string[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) {
      const parsed = JSON.parse(raw) as string[]
      const valid = parsed.filter(id => cardDefMap[id])
      if (valid.length > 0) return valid
    }
  } catch {
    // ignore
  }
  return [...DEFAULT_CARD_ORDER]
}

function loadWidths(): Record<string, number> {
  try {
    const raw = localStorage.getItem(STORAGE_KEY + ':widths')
    if (raw) return JSON.parse(raw) as Record<string, number>
  } catch {
    // ignore
  }
  return {}
}

function persistLayout() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(activeCardIds.value))
  localStorage.setItem(STORAGE_KEY + ':widths', JSON.stringify(cardWidths.value))
}

function colClass(cardId: string): string {
  const override = cardWidths.value[cardId]
  if (override) {
    return override === 12 ? 'col-span-12' : `col-span-12 md:col-span-${override}`
  }
  return cardDefMap[cardId]?.colSpan ?? 'col-span-12'
}

function activeWidth(cardId: string): number {
  if (cardWidths.value[cardId]) return cardWidths.value[cardId]
  // Parse the default colSpan to find the md: value
  const cls = cardDefMap[cardId]?.colSpan ?? 'col-span-12'
  const match = cls.match(/md:col-span-(\d+)/)
  return match ? parseInt(match[1]) : 12
}

function setWidth(cardId: string, cols: number) {
  cardWidths.value[cardId] = cols
  persistLayout()
}

function toggleEditMode() {
  editMode.value = !editMode.value
  if (!editMode.value) {
    showCardPicker.value = false
    persistLayout()
  }
}

function removeCard(cardId: string) {
  activeCardIds.value = activeCardIds.value.filter(id => id !== cardId)
  persistLayout()
}

function addCard(cardId: string) {
  if (!activeCardIds.value.includes(cardId)) {
    activeCardIds.value = [...activeCardIds.value, cardId]
    persistLayout()
  }
}

// ─── Formatters ───────────────────────────────────────────────────────────────
const currentYear = new Date().getFullYear()

const monthLabel = computed(() =>
  new Date().toLocaleDateString('en-US', { month: 'long', year: 'numeric' }),
)

function fmt(value: number | null | undefined): string {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(value ?? 0)
}

function fmtDash(value: number | null | undefined): string {
  if (value == null) return '—'
  return fmt(value)
}

function ytdDelta(curr: number, prev: number): string {
  if (!prev) return curr > 0 ? '+∞' : '—'
  const diff = curr - prev
  const sign = diff >= 0 ? '+' : ''
  const pct = ((diff / prev) * 100).toFixed(0)
  return `${sign}${pct}%`
}

function ytdDeltaClass(curr: number, prev: number): string {
  if (!prev) return 'text-surface-400'
  return curr >= prev ? 'text-emerald-600 font-semibold' : 'text-red-500 font-semibold'
}

function fmtShort(value: number | null | undefined): string {
  const v = value ?? 0
  if (v >= 1_000_000) return `$${(v / 1_000_000).toFixed(1)}M`
  if (v >= 1_000) return `$${(v / 1_000).toFixed(0)}K`
  return fmt(v)
}

function formatDate(d: string | null | undefined): string {
  if (!d) return '—'
  return new Date(d + 'T00:00:00').toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

function isOverdue(date: string | null | undefined): boolean {
  if (!date) return false
  return new Date(date) < new Date()
}

function appStatusSeverity(status: string): 'success' | 'warn' | 'danger' | 'info' | 'secondary' {
  switch (status) {
    case 'bound': return 'success'
    case 'submitted': return 'info'
    case 'completed': return 'warn'
    case 'draft': return 'secondary'
    default: return 'secondary'
  }
}

// ─── Data ─────────────────────────────────────────────────────────────────────
const cardStats = ref<CardStats | null>(null)
const monthStats = ref<MonthStats | null>(null)
const recentClients = ref<DashClient[]>([])
const upcomingRenewals = ref<DashPolicy[]>([])
const openActivities = ref<DashActivity[]>([])
const overdueActivities = ref<DashActivity[]>([])
const lobBreakdown = ref<LobBreakdownItem[]>([])
const topCompanies = ref<TopCompanyItem[]>([])
const ytdEarnings = ref<YtdEarnings | null>(null)
const bookOfBusiness = ref({ totalActivePremium: 0, totalActiveCommission: 0, activePolicyCount: 0 })
const commercialApps = ref<CommercialApp[]>([])
const renewalPipeline = ref<RenewalPipelineSummary | null>(null)
const statementsPending = ref<StatementsPending | null>(null)
const commissionTrend = ref<CommissionTrendPoint[]>([])

const loadingUpcomingRenewals = ref(false)
const loadingRecentClients = ref(false)
const loadingOpenActivities = ref(false)
const loadingOverdueActivities = ref(false)
const loadingPolicySummary = ref(false)
const loadingYtd = ref(false)
const loadingCommercialApps = ref(false)
const loadingRenewalPipeline = ref(false)
const loadingStatementsPending = ref(false)
const loadingCommissionTrend = ref(false)

// ─── KPI computed ─────────────────────────────────────────────────────────────
const kpiCards = computed(() => {
  const s = cardStats.value
  const overdue = s?.overdueFollowups ?? 0
  return [
    {
      label: 'Total Clients',
      value: s?.totalClients ?? 0,
      sub: s ? `${s.activeClients} active` : null as string | null,
      subClass: 'text-surface-400',
      icon: 'pi-users',
      bgClass: 'bg-sky-50',
      textClass: 'text-sky-600',
    },
    {
      label: 'Active Policies',
      value: s?.activePolicies ?? 0,
      sub: s ? `${s.totalPolicies} total` : null as string | null,
      subClass: 'text-surface-400',
      icon: 'pi-file',
      bgClass: 'bg-emerald-50',
      textClass: 'text-emerald-600',
    },
    {
      label: 'Open Activities',
      value: s?.openActivities ?? 0,
      sub: null as string | null,
      subClass: '',
      icon: 'pi-clock',
      bgClass: 'bg-surface-100',
      textClass: 'text-surface-500',
    },
    {
      label: 'Overdue',
      value: overdue,
      sub: overdue ? 'Requires attention' : 'All caught up',
      subClass: overdue ? 'text-red-500 font-medium' : 'text-emerald-600',
      icon: 'pi-exclamation-triangle',
      bgClass: overdue ? 'bg-red-50' : 'bg-emerald-50',
      textClass: overdue ? 'text-red-500' : 'text-emerald-600',
    },
  ]
})

const perfCards = computed(() => {
  const s = monthStats.value
  return [
    {
      label: 'New Business',
      premium: s?.newbusinesspremium ?? 0,
      commission: s?.newbusinesscommission ?? 0,
      dotClass: 'bg-primary',
      commClass: 'text-emerald-700',
    },
    {
      label: 'Renewals',
      premium: s?.renewalpremium ?? 0,
      commission: s?.renewalcommission ?? 0,
      dotClass: 'bg-sky-500',
      commClass: 'text-sky-700',
    },
    {
      label: 'Total',
      premium: s?.totalpremium ?? 0,
      commission: s?.totalcommission ?? 0,
      dotClass: 'bg-surface-300',
      commClass: 'text-primary',
    },
  ]
})

// ─── Load logic ───────────────────────────────────────────────────────────────
async function loadPolicySummary() {
  loadingPolicySummary.value = true
  try {
    const policies = await dashboardApi.getActivePoliciesSummary()
    bookOfBusiness.value = {
      activePolicyCount: policies.length,
      totalActivePremium: policies.reduce((sum, p) => {
        const v = parseFloat(p.latest_premium ?? p.premium ?? '0')
        return sum + (isNaN(v) ? 0 : v)
      }, 0),
      totalActiveCommission: 0,
    }
    const lobMap = new Map<string, number>()
    for (const p of policies) {
      const key = p.line_of_business || 'Unknown'
      lobMap.set(key, (lobMap.get(key) ?? 0) + 1)
    }
    lobBreakdown.value = [...lobMap.entries()]
      .map(([lob, count]) => ({ lob, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 10)

    const coMap = new Map<string, number>()
    for (const p of policies) {
      const key = p.insurance_company || 'Unknown'
      coMap.set(key, (coMap.get(key) ?? 0) + 1)
    }
    topCompanies.value = [...coMap.entries()]
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 8)
  } catch (e) {
    console.error('Policy summary failed:', e)
  } finally {
    loadingPolicySummary.value = false
  }
}

// ─── Renewal pipeline helpers ─────────────────────────────────────────────────
const renewalStatusLabel: Record<string, string> = {
  pending: 'Pending',
  contacted: 'Contacted',
  quoted: 'Quoted',
  renewed: 'Renewed',
  lost: 'Lost',
  non_renewed: 'Non-Renewed',
}

function renewalStatusSeverity(status: string): 'secondary' | 'info' | 'warn' | 'success' | 'danger' {
  switch (status) {
    case 'pending':     return 'secondary'
    case 'contacted':   return 'info'
    case 'quoted':      return 'warn'
    case 'renewed':     return 'success'
    case 'lost':        return 'danger'
    case 'non_renewed': return 'danger'
    default:            return 'secondary'
  }
}

// ─── Commission trend sparkline ───────────────────────────────────────────────
const sparklineOptions = computed<ApexOptions>(() => ({
  chart: {
    type: 'line',
    sparkline: { enabled: true },
    animations: { enabled: false },
  },
  stroke: { curve: 'smooth', width: 2 },
  colors: ['#6366f1'],
  tooltip: {
    fixed: { enabled: false },
    x: { show: false },
    y: {
      formatter: (val: number) =>
        val >= 1000 ? `$${(val / 1000).toFixed(1)}k` : `$${val.toFixed(0)}`,
    },
    marker: { show: false },
  },
}))

const sparklineSeries = computed(() => [
  { name: 'Commission', data: commissionTrend.value.map(p => Math.round(p.commission)) },
])

onMounted(async () => {
  // Core stats (fast, always load)
  try {
    const [cards, month] = await Promise.all([
      dashboardApi.getCardStats(),
      dashboardApi.getMonthStats(),
    ])
    cardStats.value = cards
    monthStats.value = month
  } catch (e) {
    console.error('Dashboard stats failed:', e)
  }

  // Lazy-load remaining cards in parallel (fire-and-forget)
  loadingRecentClients.value = true
  dashboardApi.getRecentClients(6)
    .then(d => { recentClients.value = d })
    .catch(e => console.error('Recent clients failed:', e))
    .finally(() => { loadingRecentClients.value = false })

  loadingUpcomingRenewals.value = true
  dashboardApi.getUpcomingRenewals(60, 10)
    .then(d => { upcomingRenewals.value = d })
    .catch(e => console.error('Upcoming renewals failed:', e))
    .finally(() => { loadingUpcomingRenewals.value = false })

  loadingOpenActivities.value = true
  dashboardApi.getOpenActivities(8)
    .then(d => { openActivities.value = d })
    .catch(e => console.error('Open activities failed:', e))
    .finally(() => { loadingOpenActivities.value = false })

  loadingOverdueActivities.value = true
  dashboardApi.getOverdueActivities(8)
    .then(d => { overdueActivities.value = d })
    .catch(e => console.error('Overdue activities failed:', e))
    .finally(() => { loadingOverdueActivities.value = false })

  loadPolicySummary()

  loadingYtd.value = true
  dashboardApi.getYtdEarnings()
    .then(d => { ytdEarnings.value = d })
    .catch(e => console.error('YTD earnings failed:', e))
    .finally(() => { loadingYtd.value = false })

  loadingCommercialApps.value = true
  dashboardApi.getCommercialApps(5)
    .then(d => { commercialApps.value = d })
    .catch(e => console.error('Commercial apps failed:', e))
    .finally(() => { loadingCommercialApps.value = false })

  loadingRenewalPipeline.value = true
  dashboardApi.getRenewalPipelineSummary()
    .then(d => { renewalPipeline.value = d })
    .catch(e => console.error('Renewal pipeline failed:', e))
    .finally(() => { loadingRenewalPipeline.value = false })

  loadingStatementsPending.value = true
  dashboardApi.getStatementsPending()
    .then(d => { statementsPending.value = d })
    .catch(e => console.error('Statements pending failed:', e))
    .finally(() => { loadingStatementsPending.value = false })

  loadingCommissionTrend.value = true
  dashboardApi.getCommissionTrend(6)
    .then(d => { commissionTrend.value = d })
    .catch(e => console.error('Commission trend failed:', e))
    .finally(() => { loadingCommissionTrend.value = false })
})
</script>
