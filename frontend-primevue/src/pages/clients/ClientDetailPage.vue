<template>
  <!-- Loading skeleton -->
  <div v-if="loading" class="space-y-4">
    <Skeleton height="2rem" width="16rem" />
    <Skeleton height="12rem" />
  </div>

  <!-- Error state -->
  <div v-else-if="error" class="flex flex-col items-center justify-center h-64 gap-3 text-surface-500">
    <i class="pi pi-exclamation-circle text-4xl text-red-400" />
    <p class="m-0 text-sm">{{ error }}</p>
    <Button label="Retry" size="small" severity="secondary" @click="load" />
  </div>

  <!-- Content -->
  <div v-else-if="client" class="space-y-5">

    <!-- ── Page header ──────────────────────────────────────────── -->
    <div class="flex flex-col sm:flex-row sm:items-center gap-3">
      <div class="flex-1 min-w-0">
        <div class="flex items-center gap-2 flex-wrap">
          <h2 class="text-2xl font-bold text-surface-900 m-0 truncate">{{ client.name }}</h2>
          <Tag
            :value="client.active ? 'Active' : 'Inactive'"
            :severity="client.active ? 'success' : 'danger'"
            class="text-xs"
          />
          <Tag
            :value="client.customer_type === 'commercial' ? 'Commercial' : 'Personal'"
            :severity="client.customer_type === 'commercial' ? 'warn' : 'info'"
            class="text-xs"
          />
        </div>
       
      </div>
      <div class="flex gap-2 shrink-0">
        <Button
          label="Actions"
          icon="pi pi-chevron-down"
          icon-pos="right"
          size="small"
          @click="actionsMenu.toggle($event)"
        />
        <Menu ref="actionsMenu" :model="actionItems" popup />
      </div>
    </div>

    <!-- ── Info card ────────────────────────────────────────────── -->
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">

      <!-- Contact info -->
      <Card class="!shadow-sm lg:col-span-2">
        <template #title>
          <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
            Contact Information
          </span>
        </template>
        <template #content>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-x-8 gap-y-5">
             <!-- Customer Code -->
            <InfoField label="Customer Code" :value="client.customer_code" mono />
            <!-- Status -->
            <div>
              <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0 mb-1">Status</p>
              <Tag
                :value="client.active ? 'Active' : 'Inactive'"
                :severity="client.active ? 'success' : 'danger'"
                class="text-xs"
              />
            </div>
            <!-- Name split (personal) -->
            <template v-if="client.customer_type !== 'commercial'">
            </template>

            <!-- Company (commercial) — canonical name from entity member -->
            <template v-else>
              <InfoField label="Company" :value="entityMember?.company_name ?? client.company_name" class="sm:col-span-2" />
            </template>

           
            

            <!-- Phones -->
            <div>
              <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0 mb-2">
                Phone
              </p>
              <template v-if="phones.length">
                <div v-for="(p, i) in phones" :key="i" class="flex items-center gap-1.5 mb-1">
                  <a :href="`tel:${p.number}`" class="text-sm text-surface-800 hover:text-primary transition-colors no-underline">
                    {{ p.number }}
                  </a>
                  <span class="text-[10px] text-surface-400 uppercase">{{ p.type }}</span>
                </div>
              </template>
              <p v-else class="text-sm text-surface-300 m-0">—</p>
            </div>

            <!-- Emails -->
            <div>
              <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0 mb-2">
                Email
              </p>
              <template v-if="emails.length">
                <div v-for="(e, i) in emails" :key="i" class="flex items-center gap-1.5 mb-1">
                  <a :href="`mailto:${e.email}`" class="text-sm text-primary hover:underline truncate">
                    {{ e.email }}
                  </a>
                  <span class="text-[10px] text-surface-400 uppercase">{{ e.type }}</span>
                </div>
              </template>
              <p v-else class="text-sm text-surface-300 m-0">—</p>
            </div>

          </div>

          <!-- ── Members / Contacts section ────────────────────────── -->
          <div class="mt-5 pt-4 border-t border-surface-100">
            <div class="flex items-center justify-between mb-3">
              <span class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
                <i class="pi pi-users mr-1.5" />
                {{ client.customer_type === 'commercial' ? 'Contacts' : 'Members' }}
                <span v-if="nonEntityMembers.length" class="text-xs text-surface-400 font-normal ml-1">
                  ({{ nonEntityMembers.length }})
                </span>
              </span>
              <Button
                icon="pi pi-plus"
                text
                rounded
                size="small"
                v-tooltip.top="client.customer_type === 'commercial' ? 'Add contact' : 'Add member'"
                @click="openMemberForm(null)"
              />
            </div>

            <div v-if="membersLoading" class="flex justify-center py-3">
              <i class="pi pi-spin pi-spinner text-surface-400" />
            </div>

            <div v-else-if="accountMembers.length" class="grid grid-cols-1 sm:grid-cols-2 gap-3 mt-1">
              <div
                v-for="m in accountMembers"
                :key="m.id"
                class="rounded-lg border border-surface-200 p-3 flex flex-col gap-2"
              >
                <!-- Card header -->
                <div class="flex items-start justify-between gap-2">
                  <div class="min-w-0">
                    <div class="flex items-center gap-1.5 flex-wrap">
                      <p class="text-sm font-semibold text-surface-900 m-0">
                        <template v-if="m.member_type === 'entity'">
                          <i class="pi pi-building text-surface-400 mr-1" />{{ m.company_name ?? '—' }}
                        </template>
                        <template v-else>{{ m.first_name ?? '' }}{{ m.last_name ? ' ' + m.last_name : '' }}</template>
                      </p>
                      <Tag v-if="m.is_primary && m.member_type !== 'entity'" value="Primary" severity="info" class="!text-xs !py-0" />
                      <Tag v-if="m.member_type === 'entity'" value="Entity" severity="warn" class="!text-xs !py-0" />
                    </div>
                    <p v-if="m.relationship && m.member_type !== 'entity'" class="text-xs text-surface-500 m-0 mt-0.5 capitalize">{{ m.relationship }}</p>
                    <p v-if="m.dob" class="text-xs text-surface-400 m-0 mt-0.5">DOB: {{ m.dob }}</p>
                  </div>
                  <div class="flex shrink-0 -mr-1 -mt-1">
                    <Button
                      icon="pi pi-pencil"
                      text rounded size="small"
                      v-tooltip.top="'Edit'"
                      @click="openMemberForm(m)"
                    />
                    <Button
                      icon="pi pi-trash"
                      text rounded size="small" severity="danger"
                      v-tooltip.top="'Delete'"
                      @click="deleteMember(m)"
                    />
                  </div>
                </div>

                <!-- Phones -->
                <div v-if="m.phones?.length" class="flex flex-col gap-0.5">
                  <div v-for="ph in m.phones" :key="ph.number" class="flex items-center gap-1.5">
                    <i class="pi pi-phone text-[10px] text-surface-400" />
                    <a :href="'tel:' + ph.number" class="text-xs text-primary hover:underline">{{ ph.number }}</a>
                    <span class="text-[10px] text-surface-300 uppercase">{{ ph.type }}</span>
                  </div>
                </div>

                <!-- Emails -->
                <div v-if="m.emails?.length" class="flex flex-col gap-0.5">
                  <div v-for="em in m.emails" :key="em.email" class="flex items-center gap-1.5 min-w-0">
                    <i class="pi pi-envelope text-[10px] text-surface-400 shrink-0" />
                    <a :href="'mailto:' + em.email" class="text-xs text-primary hover:underline truncate">{{ em.email }}</a>
                    <span class="text-[10px] text-surface-300 uppercase shrink-0">{{ em.type }}</span>
                  </div>
                </div>

                <!-- Addresses -->
                <div v-if="m.addresses?.length" class="flex flex-col gap-0.5">
                  <div
                    v-for="addr in m.addresses"
                    :key="addr.type + addr.address1"
                    class="flex items-start gap-1.5"
                  >
                    <i class="pi pi-map-marker text-[10px] text-surface-400 mt-0.5 shrink-0" />
                    <div class="min-w-0">
                      <span class="text-xs text-surface-700">{{ addr.address1 }}</span>
                      <span v-if="addr.address2" class="text-xs text-surface-700">, {{ addr.address2 }}</span>
                      <span class="text-xs text-surface-700">, {{ addr.city }} {{ addr.province }} {{ addr.postal_code }}</span>
                    </div>
                    <span class="text-[10px] text-surface-300 uppercase shrink-0 mt-0.5">
                      {{ addr.is_primary ? 'Primary' : 'Secondary' }}
                    </span>
                  </div>
                </div>

                <!-- Google Contact footer — not shown for entity members -->
                <div v-if="m.member_type !== 'entity'" class="mt-auto pt-2 border-t border-surface-100 flex items-center gap-1.5">
                  <template v-if="memberGcMap.get(m.id)">
                    <i class="pi pi-google text-[11px] text-blue-500" />
                    <span class="text-xs text-surface-500 flex-1 truncate">
                      {{ memberGcMap.get(m.id)?.display_name ?? 'Google Contact' }}
                    </span>
                    <Button
                      icon="pi pi-sync"
                      text rounded size="small"
                      v-tooltip.top="'Sync with Google Contact'"
                      @click="openGcSync(memberGcMap.get(m.id))"
                    />
                  </template>
                  <template v-else>
                    <i class="pi pi-google text-[11px] text-surface-300" />
                    <span class="text-xs text-surface-400 flex-1">Not linked</span>
                    <Button
                      label="Link"
                      icon="pi pi-link"
                      text size="small"
                      class="!text-xs"
                      v-tooltip.top="'Link to a Google Contact'"
                      @click="openGcLinkForMember(m)"
                    />
                  </template>
                </div>
              </div>
            </div>

            <div v-else class="flex items-center gap-2 py-1">
              <p class="text-sm text-surface-400 m-0 flex-1">
                No {{ client.customer_type === 'commercial' ? 'contacts' : 'members' }} added
              </p>
              <Button
                :label="client.customer_type === 'commercial' ? 'Add Contact' : 'Add Member'"
                icon="pi pi-plus"
                size="small"
                severity="secondary"
                outlined
                @click="openMemberForm(null)"
              />
            </div>
          </div>

        </template>
      </Card>

      <!-- Address + meta -->
      <div class="space-y-4">
        <Card class="!shadow-sm">
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
              Address
            </span>
          </template>
          <template #content>
            <div class="space-y-3">
              <InfoField label="Street" :value="addressStreet" />
              <div class="grid grid-cols-2 gap-3">
                <InfoField label="City" :value="clientAddress?.city ?? client.city" />
                <InfoField label="Province" :value="clientAddress?.province ?? client.province" />
              </div>
              <InfoField label="Postal Code" :value="clientAddress?.postal_code ?? client.postal_code" />
            </div>
          </template>
        </Card>

        <Card class="!shadow-sm">
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
              Financial
            </span>
          </template>
          <template #content>
            <div class="space-y-3">
              <div>
                <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5">Total Premium</p>
                <p class="text-lg font-bold text-surface-900 m-0">
                  {{ client.total_premium_formatted ?? formatCurrency(client.total_premium) }}
                </p>
              </div>
              <div>
                <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5">Total Commission</p>
                <p class="text-lg font-bold text-primary m-0">
                  {{ client.total_commission_formatted ?? formatCurrency(client.total_commission) }}
                </p>
              </div>
              <p class="text-xs text-surface-400 m-0 mt-1">Active policies only</p>
            </div>
          </template>
        </Card>

        <Card v-if="clientNotes" class="!shadow-sm">
          <template #title>
            <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">Notes</span>
          </template>
          <template #content>
            <p class="text-sm text-surface-700 m-0 whitespace-pre-wrap">{{ clientNotes }}</p>
          </template>
        </Card>

        <!-- ── Google Contact card ─────────────────────────────── -->
        <Card class="!shadow-sm">
          <template #title>
            <div class="flex items-center justify-between">
              <span class="text-sm font-semibold text-surface-500 uppercase tracking-wider">
                <i class="pi pi-google mr-1.5 text-blue-500" />Google Contacts
                <span v-if="linkedGoogleContacts.length" class="text-xs text-surface-400 font-normal ml-1">
                  ({{ linkedGoogleContacts.length }})
                </span>
              </span>
              <Button
                icon="pi pi-plus"
                text
                rounded
                size="small"
                v-tooltip.top="'Link another Google contact'"
                @click="openGcLink"
              />
            </div>
          </template>
          <template #content>
            <div v-if="gcLoading" class="flex justify-center py-4">
              <i class="pi pi-spin pi-spinner text-surface-400" />
            </div>

            <!-- Linked contacts list -->
            <div v-else-if="linkedGoogleContacts.length" class="flex flex-col gap-2.5">
              <div
                v-for="gc in linkedGoogleContacts"
                :key="gc.id"
                class="flex items-center gap-2.5 p-2 rounded-lg border border-surface-200"
              >
                <Avatar
                  :image="gc.photo_url || undefined"
                  :label="gc.photo_url ? undefined : gcInitials(gc)"
                  shape="circle"
                  size="normal"
                  class="!bg-primary/10 !text-primary font-bold shrink-0"
                />
                <div class="min-w-0 flex-1">
                  <p class="text-sm font-semibold text-surface-900 m-0 truncate">{{ gc.display_name }}</p>
                  <div class="flex items-center gap-1.5">
                    <Tag v-if="gc.linked_member_name" :value="gc.linked_member_name" severity="secondary" class="!text-xs !py-0" />
                    <p v-if="gc.synced_at" class="text-xs text-surface-400 m-0">
                      Synced {{ new Date(gc.synced_at).toLocaleDateString() }}
                    </p>
                    <p v-else class="text-xs text-surface-400 m-0">Not synced</p>
                  </div>
                </div>
                <Button
                  icon="pi pi-sync"
                  text
                  rounded
                  size="small"
                  v-tooltip.top="'Sync ' + gc.display_name"
                  @click="openGcSync(gc)"
                />
                <Button
                  icon="pi pi-times"
                  text
                  rounded
                  size="small"
                  severity="danger"
                  v-tooltip.top="'Unlink from this client'"
                  @click="unlinkGc(gc)"
                />
              </div>

              <Button
                label="Link Another"
                icon="pi pi-plus"
                size="small"
                severity="secondary"
                text
                class="self-start"
                @click="openGcLink"
              />
            </div>

            <!-- No contacts linked -->
            <div v-else class="text-center py-2">
              <p class="text-sm text-surface-500 m-0 mb-3">No Google contacts linked</p>
              <Button
                label="Find &amp; Link"
                icon="pi pi-search"
                size="small"
                severity="secondary"
                outlined
                @click="openGcLink"
              />
            </div>
          </template>
        </Card>
      </div>

    </div>

    <!-- ── Tabbed content ───────────────────────────────────────── -->
    <Card class="!shadow-sm">
      <template #content>
        <Tabs v-model:value="activeTab">
          <TabList>
            <Tab value="policies">
              <i class="pi pi-file-edit mr-1.5" />
              Policies
              <span class="ml-1.5 text-xs bg-surface-100 text-surface-500 rounded-full px-2 py-0.5">
                {{ issuedPolicies.length }}
              </span>
            </Tab>
            <Tab value="quotes">
              <i class="pi pi-clock mr-1.5" />
              Quotes
              <span v-if="quotePolicies.length" class="ml-1.5 text-xs bg-surface-100 text-surface-500 rounded-full px-2 py-0.5">
                {{ quotePolicies.length }}
              </span>
            </Tab>
            <Tab value="activities">
              <i class="pi pi-list-check mr-1.5" />
              Activities
              <span v-if="activities.length" class="ml-1.5 text-xs bg-surface-100 text-surface-500 rounded-full px-2 py-0.5">
                {{ activities.length }}
              </span>
            </Tab>
            <Tab value="documents">
              <i class="pi pi-folder mr-1.5" />
              Documents
              <span v-if="documents.length" class="ml-1.5 text-xs bg-surface-100 text-surface-500 rounded-full px-2 py-0.5">
                {{ documents.length }}
              </span>
            </Tab>
            <Tab value="financials">
              <i class="pi pi-chart-bar mr-1.5" />
              Financials
            </Tab>
            <Tab v-if="client?.customer_type === 'commercial'" value="commercial-apps">
              <i class="pi pi-briefcase mr-1.5" />
              Commercial Applications
              <span v-if="commercialApps.length" class="ml-1.5 text-xs bg-surface-100 text-surface-500 rounded-full px-2 py-0.5">
                {{ commercialApps.length }}
              </span>
            </Tab>
          </TabList>

          <TabPanels>

            <!-- ─── Policies ──────────────────────────────────────────── -->
            <TabPanel value="policies">
              <DataTable
                :value="issuedPolicies"
                v-model:expandedRows="expandedPolicies"
                data-key="id"
                size="small"
                striped-rows
              >
                <template #empty>
                  <div class="text-center py-8 text-surface-400 text-sm">No policies found.</div>
                </template>

                <Column expander style="width: 3rem" />

                <Column field="policy_number" header="Policy #" style="min-width: 130px">
                  <template #body="{ data: p }">
                    <span class="text-sm font-semibold text-surface-900">{{ p.policy_number }}</span>
                  </template>
                </Column>

                <Column header="Type" style="width: 110px">
                  <template #body="{ data: p }">
                    <span class="text-sm text-surface-500">{{ policyLabel(p) }}</span>
                  </template>
                </Column>

                <Column field="line_of_business" header="LOB" style="min-width: 120px">
                  <template #body="{ data: p }">
                    <span class="text-sm text-surface-700">{{ p.line_of_business ?? '—' }}</span>
                  </template>
                </Column>
                <Column field="insurance_company" header="Insurer" style="min-width: 140px">
                  <template #body="{ data: p }">
                    <span class="text-sm text-surface-700">{{ p.insurance_company ?? '—' }}</span>
                  </template>
                </Column>

                <Column header="Status" style="width: 110px">
                  <template #body="{ data: p }">
                    <Tag
                      :value="p.policy_status"
                      :severity="statusSeverity(p.policy_status)"
                      class="capitalize text-xs"
                    />
                  </template>
                </Column>

                <Column header="Term" style="min-width: 210px">
                  <template #body="{ data: p }">
                    <span class="text-sm text-surface-700">
                      {{ formatDate(p.start_date) }} &ndash; {{ formatDate(p.expiry_date) }}
                    </span>
                  </template>
                </Column>

                <Column header="Premium" style="width: 120px; text-align: right">
                  <template #body="{ data: p }">
                    <span class="text-sm font-semibold text-surface-900">{{ formatCurrency(p.latest_premium ?? p.premium) }}</span>
                  </template>
                </Column>

                <Column header="Actions" style="width: 220px">
                  <template #body="{ data: p }">
                    <div class="flex items-center gap-0.5">
                      <Button icon="pi pi-shield" size="small" text severity="secondary" v-tooltip.top="'Coverage'" @click.stop="onCoverage(p, $event)" />
                      <Button icon="pi pi-calendar-plus" size="small" text severity="secondary" v-tooltip.top="'Renew Policy'" :disabled="p.policy_status !== 'active' || !isRenewable(p.expiry_date)" @click.stop="onRenew(p)" />
                      <Button icon="pi pi-pencil" size="small" text severity="secondary" v-tooltip.top="'Policy Change'" @click.stop="onPolicyChange(p)" />
                      <Button icon="pi pi-calculator" size="small" text severity="secondary" v-tooltip.top="'Short Rate Calculator'" @click.stop="onShortRateCalc(p)" />
                      <span class="inline-block w-px h-5 bg-surface-200 mx-1" />
                      <Button icon="pi pi-times-circle" size="small" text severity="danger" v-tooltip.top="'Cancel'" :disabled="p.policy_status !== 'active'" @click.stop="onCancel(p)" />
                      <Button icon="pi pi-ban" size="small" text severity="danger" v-tooltip.top="'Non-Renew'" :disabled="p.policy_status !== 'active'" @click.stop="onNonRenew(p)" />
                      <Button icon="pi pi-clock" size="small" text severity="warn" v-tooltip.top="'Mark Lapsed'" :disabled="p.policy_status !== 'active'" @click.stop="onLapsed(p)" />
                      <Button v-if="p.policy_status !== 'active' && p.policy_status !== 'renewed'" icon="pi pi-undo" size="small" text severity="info" v-tooltip.top="'Reinstate'" @click.stop="onReinstate(p)" />
                    </div>
                  </template>
                </Column>

                <template #expansion="{ data: p }">
                  <div class="px-6 py-4 bg-surface-50">
                    <p class="text-xs font-semibold text-surface-400 uppercase tracking-wider mb-3 m-0">Transactions</p>
                    <DataTable :value="sortEvents((p as Policy).events ?? [])" size="small" class="text-xs">
                      <template #empty>
                        <div class="py-4 text-center text-surface-400 text-xs">No transactions recorded.</div>
                      </template>
                      <Column header="Type" style="width: 160px">
                        <template #body="{ data: ev }">
                          <span class="font-semibold text-surface-900">{{ txLabel(ev.transaction_type) }}</span>
                          <span v-if="ev.transaction_type" class="ml-1 text-surface-400">({{ ev.transaction_type }})</span>
                        </template>
                      </Column>
                      <Column header="Tx Date" style="width: 120px">
                        <template #body="{ data: ev }"><span class="text-surface-700">{{ formatDate(ev.transaction_date ?? ev.start_date) }}</span></template>
                      </Column>
                      <Column header="Period" style="min-width: 200px">
                        <template #body="{ data: ev }"><span class="text-surface-700">{{ formatDate(ev.start_date) }} &ndash; {{ formatDate(ev.expiry_date) }}</span></template>
                      </Column>
                      <Column header="Premium" style="width: 120px; text-align: right">
                        <template #body="{ data: ev }"><span class="font-semibold text-surface-900">{{ formatCurrency(ev.premium) }}</span></template>
                      </Column>
                      <Column header="Comm. Rate" style="width: 100px">
                        <template #body="{ data: ev }">
                          <span class="text-surface-700">{{ ev.commission_rate ? (Number(ev.commission_rate) * 100).toFixed(2) + '%' : '—' }}</span>
                        </template>
                      </Column>
                      <Column header="Commission" style="width: 120px">
                        <template #body="{ data: ev }"><span class="font-semibold text-surface-900">{{ formatCurrency(ev.actual_commission) }}</span></template>
                      </Column>
                      <Column header="Statement" style="width: 110px">
                        <template #body="{ data: ev }"><span class="text-surface-700">{{ ev.statement_month ?? '—' }}</span></template>
                      </Column>
                      <Column field="notes" header="Notes">
                        <template #body="{ data: ev }">
                          <span class="text-surface-500">{{ ev.notes ?? '—' }}</span>
                        </template>
                      </Column>
                      <Column header="" style="width: 80px">
                        <template #body="{ data: ev }">
                          <div class="flex items-center gap-0.5">
                            <Button icon="pi pi-pencil" size="small" text severity="secondary" v-tooltip.top="'Edit Event'" @click.stop="onEditEvent(ev as PolicyEvent)" />
                            <Button icon="pi pi-trash" size="small" text severity="danger" v-tooltip.top="'Delete Event'" @click.stop="onDeleteEvent(ev as PolicyEvent)" />
                          </div>
                        </template>
                      </Column>
                    </DataTable>
                  </div>
                </template>
              </DataTable>
            </TabPanel>

            <!-- ─── Quotes ────────────────────────────────────────────── -->
            <TabPanel value="quotes">
              <DataTable :value="quotePolicies" data-key="id" size="small" striped-rows>
                <template #empty>
                  <div class="text-center py-8 text-surface-400 text-sm">
                    No quotes found. Use Actions → New Policy to create one.
                  </div>
                </template>

                <Column field="policy_number" header="Policy #" style="min-width: 130px">
                  <template #body="{ data: q }">
                    <span class="text-sm font-semibold text-surface-900">{{ q.policy_number }}</span>
                  </template>
                </Column>

                <Column field="insurance_company" header="Insurer" style="min-width: 140px">
                  <template #body="{ data: q }">
                    <span class="text-sm text-surface-700">{{ q.insurance_company ?? '—' }}</span>
                  </template>
                </Column>

                <Column field="line_of_business" header="LOB" style="min-width: 120px">
                  <template #body="{ data: q }">
                    <span class="text-sm text-surface-700">{{ q.line_of_business ?? '—' }}</span>
                  </template>
                </Column>

                <Column header="Term" style="min-width: 210px">
                  <template #body="{ data: q }">
                    <span class="text-sm text-surface-700">
                      {{ formatDate(q.start_date) }} &ndash; {{ formatDate(q.expiry_date) }}
                    </span>
                  </template>
                </Column>

                <Column header="Premium" style="width: 120px">
                  <template #body="{ data: q }">
                    <span class="text-sm font-semibold text-surface-900">{{ formatCurrency(q.premium) }}</span>
                  </template>
                </Column>

                <Column header="Actions" style="width: 160px">
                  <template #body="{ data: q }">
                    <div class="flex items-center gap-0.5">
                      <Button icon="pi pi-pencil" size="small" text severity="secondary" v-tooltip.top="'Edit Quote'" @click.stop="onEditQuote(q)" />
                      <Button icon="pi pi-check-circle" size="small" text severity="success" v-tooltip.top="'Issue Policy'" @click.stop="onOpenIssueDialog(q)" />
                      <Button icon="pi pi-trash" size="small" text severity="danger" v-tooltip.top="'Delete Quote'" @click.stop="onOpenDeleteConfirm(q)" />
                    </div>
                  </template>
                </Column>
              </DataTable>
            </TabPanel>

            <!-- ─── Commercial Applications ───────────────────────────── -->
            <TabPanel v-if="client?.customer_type === 'commercial'" value="commercial-apps">
              <div class="flex items-center justify-between mb-4">
                <p class="m-0 text-sm text-surface-500">Commercial insurance applications for this client.</p>
                <Button
                  icon="pi pi-plus"
                  label="New Application"
                  size="small"
                  @click="router.push({ name: 'commercial-application-wizard', params: { clientCode: customerCode, id: 'new' } })"
                />
              </div>
              <div v-if="loadingCommercialApps" class="flex justify-center py-10">
                <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
              </div>
              <DataTable v-else :value="commercialApps" size="small" striped-rows>
                <template #empty>
                  <div class="text-center py-10 text-surface-400 text-sm">
                    <i class="pi pi-briefcase text-3xl mb-3 block opacity-40" />
                    No commercial applications yet.
                  </div>
                </template>
                <Column header="Type" style="min-width: 220px">
                  <template #body="{ data: a }">
                    <span class="text-sm text-surface-700">{{ appTypeLabel(a.application_type) }}</span>
                  </template>
                </Column>
                <Column header="Status" style="width: 110px">
                  <template #body="{ data: a }">
                    <Tag :value="a.status" :severity="appStatusSeverity(a.status)" class="capitalize text-xs" />
                  </template>
                </Column>
                <Column header="Created" style="width: 150px">
                  <template #body="{ data: a }"><span class="text-sm text-surface-700">{{ formatDate(a.created_at) }}</span></template>
                </Column>
                <Column header="Last Updated" style="width: 150px">
                  <template #body="{ data: a }"><span class="text-sm text-surface-700">{{ formatDate(a.updated_at) }}</span></template>
                </Column>
                <Column header="Document" style="width: 120px">
                  <template #body="{ data: a }">
                    <Tag v-if="a.generated_document_id" value="Generated" severity="success" class="text-xs" />
                    <span v-else class="text-surface-300 text-sm">—</span>
                  </template>
                </Column>
                <Column header="" style="width: 120px" body-class="text-right">
                  <template #body="{ data: a }">
                    <div class="flex items-center justify-end gap-0.5">
                      <Button
                        icon="pi pi-arrow-right"
                        text rounded size="small" severity="secondary"
                        v-tooltip="'Open Application'"
                        @click="router.push({ name: 'commercial-application-wizard', params: { clientCode: customerCode, id: String(a.id) } })"
                      />
                      <Button
                        icon="pi pi-download"
                        text rounded size="small" severity="info"
                        v-tooltip="'Download Document'"
                        :disabled="!a.generated_document_id"
                        @click="downloadCommercialApp(a)"
                      />
                      <Button
                        icon="pi pi-copy"
                        text rounded size="small" severity="secondary"
                        v-tooltip="'Duplicate'"
                        @click="duplicateCommercialApp(a)"
                      />
                    </div>
                  </template>
                </Column>
              </DataTable>
            </TabPanel>

            <!-- ─── Activities ─────────────────────────────────────────── -->
            <TabPanel value="activities">
              <div class="flex items-center justify-between mb-4">
                <Select
                  v-model="activityFilter"
                  :options="activityFilterOptions"
                  option-label="label"
                  option-value="value"
                  size="small"
                  class="w-44"
                />
                <Button
                  icon="pi pi-plus"
                  label="New Activity"
                  size="small"
                  @click="showActivityDialog = true"
                />
              </div>
              <div v-if="loadingActivities" class="flex justify-center py-10">
                <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
              </div>
              <DataTable v-else :value="filteredActivities" size="small" striped-rows>
                <template #empty>
                  <div class="text-center py-10 text-surface-400 text-sm">
                    <i class="pi pi-list-check text-3xl mb-3 block opacity-40" />
                    No activities recorded.
                  </div>
                </template>
                <Column header="Date" style="width: 130px">
                  <template #body="{ data: a }"><span class="text-sm text-surface-700">{{ formatDate(a.created_at) }}</span></template>
                </Column>
                <Column header="Title" style="min-width: 180px">
                  <template #body="{ data: a }">
                    <span class="text-sm font-semibold text-surface-900">{{ a.title }}</span>
                  </template>
                </Column>
                <Column header="Type" style="width: 160px">
                  <template #body="{ data: a }">
                    <span class="text-sm text-surface-500 capitalize">{{ a.activity_type?.replace(/_/g, ' ') }}</span>
                  </template>
                </Column>
                <Column header="Status" style="width: 100px">
                  <template #body="{ data: a }">
                    <Tag :value="a.status" :severity="a.status === 'open' ? 'warn' : 'secondary'" class="capitalize text-xs" />
                  </template>
                </Column>
                <Column header="Priority" style="width: 100px">
                  <template #body="{ data: a }">
                    <Tag :value="a.priority" :severity="activityPrioritySeverity(a.priority)" class="capitalize text-xs" />
                  </template>
                </Column>
                <Column header="Description" style="min-width: 200px">
                  <template #body="{ data: a }">
                    <span class="text-xs text-surface-500 line-clamp-2">{{ a.description ?? '—' }}</span>
                  </template>
                </Column>
                <Column style="width: 90px">
                  <template #body="{ data: a }">
                    <Button
                      v-if="a.status === 'open'"
                      label="Close"
                      size="small"
                      severity="secondary"
                      text
                      :loading="closingActivityId === a.id"
                      @click="toggleActivityStatus(a)"
                    />
                    <Button
                      v-else
                      label="Reopen"
                      size="small"
                      severity="secondary"
                      text
                      :loading="closingActivityId === a.id"
                      @click="toggleActivityStatus(a)"
                    />
                  </template>
                </Column>
              </DataTable>
            </TabPanel>

            <!-- ─── Documents ──────────────────────────────────────────── -->
            <TabPanel value="documents">
              <!-- Actions bar -->
              <div class="flex items-center justify-between mb-4">
                <p class="m-0 text-sm text-surface-500">
                  {{ documents.length }} document{{ documents.length !== 1 ? 's' : '' }} on file
                </p>
                <div class="flex gap-2">
                  <Button
                    label="Upload"
                    icon="pi pi-upload"
                    size="small"
                    severity="secondary"
                    outlined
                    @click="showUploadDialog = true"
                  />
                  <Button
                    label="Import"
                    icon="pi pi-folder-open"
                    size="small"
                    severity="secondary"
                    outlined
                    @click="showImportDialog = true"
                  />
                  <Button
                    label="Merge"
                    icon="pi pi-clone"
                    size="small"
                    severity="secondary"
                    outlined
                    @click="showMergeDialog = true"
                  />
                  <Button
                    label="Generate"
                    icon="pi pi-file-export"
                    size="small"
                    @click="showGenerateDialog = true"
                  />
                </div>
              </div>

              <div v-if="loadingDocuments" class="flex justify-center py-10">
                <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
              </div>
              <DataTable v-else :value="documents" size="small" striped-rows>
                <template #empty>
                  <div class="text-center py-10 text-surface-500 text-sm">
                    <i class="pi pi-folder-open text-4xl mb-3 block opacity-30" />
                    <p class="m-0 font-medium">No documents on file</p>
                    <p class="m-0 text-xs text-surface-400 mt-1">Upload a file or generate one from a template.</p>
                  </div>
                </template>
                <Column header="Filename" style="min-width: 220px">
                  <template #body="{ data: d }">
                    <div class="flex items-center gap-2">
                      <i :class="fileIcon(d.filename)" class="text-base text-surface-400 shrink-0" />
                      <span class="text-sm font-semibold text-surface-900">{{ d.filename }}</span>
                    </div>
                  </template>
                </Column>
                <Column header="Category" style="width: 160px">
                  <template #body="{ data: d }">
                    <span class="text-sm text-surface-500">{{ d.category?.name ?? d.document_category?.name ?? '—' }}</span>
                  </template>
                </Column>
                <Column header="Policy" style="width: 140px">
                  <template #body="{ data: d }">
                    <span class="text-sm text-surface-700">{{ d.policy?.policy_number ?? (d.policy_id ? String(d.policy_id) : '—') }}</span>
                  </template>
                </Column>
                <Column header="Date" style="width: 120px">
                  <template #body="{ data: d }"><span class="text-sm text-surface-700">{{ formatDate(d.uploaded_at ?? d.created_at) }}</span></template>
                </Column>
                <Column header="Notes" style="min-width: 160px">
                  <template #body="{ data: d }">
                    <span class="text-xs text-surface-500">{{ d.notes ?? '—' }}</span>
                  </template>
                </Column>
                <Column header="" style="width: 90px" body-class="text-right">
                  <template #body="{ data: d }">
                    <div class="flex items-center justify-end gap-0.5">
                      <Button
                        icon="pi pi-eye"
                        text rounded size="small" severity="secondary"
                        v-tooltip.left="'View'"
                        @click="viewDocument(d)"
                      />
                      <Button
                        icon="pi pi-download"
                        text rounded size="small" severity="secondary"
                        v-tooltip.left="'Download'"
                        @click="downloadDocument(d)"
                      />
                    </div>
                  </template>
                </Column>
              </DataTable>
            </TabPanel>

            <!-- ─── Financials ──────────────────────────────────────── -->
            <TabPanel value="financials">
              <div v-if="loadingFinancials" class="flex justify-center py-10">
                <i class="pi pi-spin pi-spinner text-2xl text-surface-400" />
              </div>

              <template v-else-if="financials">
                <!-- KPI row -->
                <div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
                  <div class="bg-surface-50 rounded-lg p-4">
                    <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Lifetime Commission</p>
                    <p class="text-2xl font-bold text-primary m-0">{{ formatCurrency(financials.lifetime_commission) }}</p>
                  </div>
                  <div class="bg-surface-50 rounded-lg p-4">
                    <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Lifetime Premium</p>
                    <p class="text-2xl font-bold text-surface-700 m-0">{{ formatCurrency(financials.lifetime_premium) }}</p>
                  </div>
                  <div class="bg-surface-50 rounded-lg p-4">
                    <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Policies</p>
                    <p class="text-2xl font-bold text-surface-700 m-0">{{ financials.policy_summary.length }}</p>
                  </div>
                  <div class="bg-surface-50 rounded-lg p-4">
                    <p class="text-xs uppercase tracking-wide text-surface-400 m-0 mb-1">Transactions</p>
                    <p class="text-2xl font-bold text-surface-700 m-0">{{ financials.transactions.length }}</p>
                  </div>
                </div>

                <!-- Year-by-year summary -->
                <div class="mb-6">
                  <h3 class="text-sm font-semibold text-surface-500 uppercase tracking-wider m-0 mb-3">Annual Summary</h3>
                  <DataTable :value="financials.yearly_summary" size="small" striped-rows>
                    <template #empty><div class="text-center py-6 text-sm text-surface-400">No data.</div></template>
                    <Column header="Year" style="width: 80px">
                      <template #body="{ data: d }">
                        <span class="text-sm font-semibold text-surface-900">{{ d.year }}</span>
                      </template>
                    </Column>
                    <Column header="New Business">
                      <template #body="{ data: d }">
                        <span class="text-sm font-semibold text-emerald-700">{{ formatCurrency(d.new_biz_commission) }}</span>
                      </template>
                    </Column>
                    <Column header="Renewals">
                      <template #body="{ data: d }">
                        <span class="text-sm font-semibold text-blue-700">{{ formatCurrency(d.renewal_commission) }}</span>
                      </template>
                    </Column>
                    <Column header="Total Commission">
                      <template #body="{ data: d }">
                        <span class="text-sm font-semibold text-primary">{{ formatCurrency(d.total_commission) }}</span>
                      </template>
                    </Column>
                    <Column header="Total Premium">
                      <template #body="{ data: d }">
                        <span class="text-sm font-semibold text-surface-900">{{ formatCurrency(d.total_premium) }}</span>
                      </template>
                    </Column>
                  </DataTable>
                </div>

                <!-- Per-policy lifetime summary -->
                <div class="mb-6">
                  <h3 class="text-sm font-semibold text-surface-500 uppercase tracking-wider m-0 mb-3">By Policy</h3>
                  <DataTable :value="financials.policy_summary" size="small" striped-rows>
                    <template #empty><div class="text-center py-6 text-sm text-surface-400">No data.</div></template>
                    <Column header="Policy #" style="min-width: 130px">
                      <template #body="{ data: d }">
                        <span class="text-sm font-semibold text-surface-900">{{ d.policy_number || '—' }}</span>
                      </template>
                    </Column>
                    <Column header="LOB">
                      <template #body="{ data: d }">
                        <span class="text-sm text-surface-700">{{ d.line_of_business ?? '—' }}</span>
                      </template>
                    </Column>
                    <Column header="Insurer">
                      <template #body="{ data: d }">
                        <span class="text-sm text-surface-700">{{ d.insurance_company ?? '—' }}</span>
                      </template>
                    </Column>
                    <Column header="Premium">
                      <template #body="{ data: d }">
                        <span class="text-sm font-semibold text-surface-900">{{ formatCurrency(d.total_premium) }}</span>
                      </template>
                    </Column>
                    <Column header="Commission">
                      <template #body="{ data: d }">
                        <span class="text-sm font-semibold text-primary">{{ formatCurrency(d.total_commission) }}</span>
                      </template>
                    </Column>
                    <Column header="First Txn" style="width: 110px">
                      <template #body="{ data: d }">
                        <span class="text-sm text-surface-500">{{ d.first_date ? formatDate(d.first_date) : '—' }}</span>
                      </template>
                    </Column>
                    <Column header="Last Txn" style="width: 110px">
                      <template #body="{ data: d }">
                        <span class="text-sm text-surface-500">{{ d.last_date ? formatDate(d.last_date) : '—' }}</span>
                      </template>
                    </Column>
                  </DataTable>
                </div>

                <!-- Full transaction list -->
                <div>
                  <h3 class="text-sm font-semibold text-surface-500 uppercase tracking-wider m-0 mb-3">Transaction History</h3>
                  <DataTable
                    :value="financials.transactions"
                    size="small"
                    striped-rows
                    paginator
                    :rows="50"
                    :rows-per-page-options="[25, 50, 100]"
                  >
                    <template #empty><div class="text-center py-6 text-sm text-surface-400">No transactions.</div></template>
                    <Column header="Date" style="width: 110px">
                      <template #body="{ data: d }">
                        <span class="text-sm text-surface-700">{{ d.date ? formatDate(d.date) : '—' }}</span>
                      </template>
                    </Column>
                    <Column header="Policy #" style="min-width: 130px">
                      <template #body="{ data: d }">
                        <span class="text-sm font-semibold text-surface-900">{{ d.policy_number ?? '—' }}</span>
                      </template>
                    </Column>
                    <Column header="Type" style="width: 70px">
                      <template #body="{ data: d }">
                        <span class="text-sm text-surface-500">{{ d.type ?? '—' }}</span>
                      </template>
                    </Column>
                    <Column header="LOB">
                      <template #body="{ data: d }">
                        <span class="text-sm text-surface-700">{{ d.lob ?? '—' }}</span>
                      </template>
                    </Column>
                    <Column header="Insurer">
                      <template #body="{ data: d }">
                        <span class="text-sm text-surface-700">{{ d.insurer ?? '—' }}</span>
                      </template>
                    </Column>
                    <Column header="Statement" style="width: 100px">
                      <template #body="{ data: d }">
                        <span class="text-sm text-surface-500">{{ d.statement_month ?? '—' }}</span>
                      </template>
                    </Column>
                    <Column header="Premium" style="width: 110px" class="text-right">
                      <template #body="{ data: d }">
                        <span class="text-sm font-semibold text-surface-900">{{ formatCurrency(d.premium) }}</span>
                      </template>
                    </Column>
                    <Column header="Commission" style="width: 120px" class="text-right">
                      <template #body="{ data: d }">
                        <span class="text-sm font-semibold text-primary">{{ formatCurrency(d.commission) }}</span>
                      </template>
                    </Column>
                  </DataTable>
                </div>
              </template>

              <div v-else class="text-center py-10 text-surface-400 text-sm">
                <i class="pi pi-chart-bar text-4xl mb-3 block opacity-30" />
                <p class="m-0">No financial data available.</p>
              </div>
            </TabPanel>

          </TabPanels>
        </Tabs>
      </template>
    </Card>

    <!-- ── New Activity dialog ───────────────────────────────── -->
    <ActivityDialog
      v-model:visible="showActivityDialog"
      :prefilled-client-code="customerCode"
      @saved="onActivitySaved"
    />

    <!-- ── Close Activity dialog ─────────────────────────────── -->
    <CloseActivityDialog
      :visible="showCloseDialog"
      :activity="activityToClose"
      @update:visible="showCloseDialog = $event"
      @closed="loadActivities"
    />

    <!-- ── Edit Client dialog ─────────────────────────────────── -->
    <ClientFormDialog
      v-model="showEditDialog"
      :initial-data="client"
      :entity-member="entityMember"
      @saved="onClientSaved"
    />

    <!-- ── Generate Document dialog ──────────────────────────── -->
    <GenerateDocumentDialog
      v-model="showGenerateDialog"
      :client-code="customerCode"
      :policies="client?.policies ?? []"
      @generated="onDocumentGenerated"
    />

    <!-- ── Upload Document dialog ────────────────────────────── -->
    <UploadDocumentDialog
      v-model="showUploadDialog"
      :client-code="customerCode"
      :policies="client?.policies ?? []"
      @uploaded="onDocumentUploaded"
    />

    <!-- ── Import Documents dialog ──────────────────────────── -->
    <ImportDocumentsDialog
      v-model="showImportDialog"
      :client-code="customerCode"
      :policies="client?.policies ?? []"
      @imported="loadDocuments"
    />

    <!-- ── Merge Documents dialog ──────────────────────────── -->
    <MergeDocumentsDialog
      v-model="showMergeDialog"
      :client-code="customerCode"
      :policies="client?.policies ?? []"
      @merged="loadDocuments"
    />

    <!-- ── Change Customer Code dialog ───────────────────────── -->
    <Dialog
      v-model:visible="showChangeCodeDialog"
      header="Change Customer Code"
      :style="{ width: '420px' }"
      :modal="true"
    >
      <div class="space-y-4 pt-1">
        <p class="text-sm text-surface-700 m-0">
          This will update the customer code and all related records
          (policies, documents, activities, etc.).
        </p>
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            Current Code
          </label>
          <p class="text-sm font-semibold text-surface-900 m-0">{{ client?.customer_code }}</p>
        </div>
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
            New Code <span class="text-red-500">*</span>
            <span class="ml-1 font-normal normal-case text-surface-400">(6 digits)</span>
          </label>
          <InputText
            v-model="newCode"
            placeholder="123456"
            class="w-full"
            size="small"
            maxlength="6"
            autofocus
          />
          <p v-if="changeCodeError" class="text-xs text-red-500 mt-1 m-0">{{ changeCodeError }}</p>
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" size="small" @click="showChangeCodeDialog = false" />
        <Button
          label="Change Code"
          icon="pi pi-check"
          severity="warning"
          size="small"
          :loading="changeCodeLoading"
          @click="submitChangeCode"
        />
      </template>
    </Dialog>

    <!-- ── New Policy Dialog ────────────────────────────────────────────────── -->
    <NewPolicyDialog
      v-if="client"
      v-model="showNewPolicyDialog"
      :client="client"
      :members="accountMembers"
      @success="onNewPolicySuccess"
      @error="onNewPolicyError"
    />

    <!-- ── Edit Quote Dialog ─────────────────────────────────────────────── -->
    <EditQuoteDialog
      v-if="editingQuote"
      v-model="showEditQuoteDialog"
      :quote="editingQuote"
      @success="onEditQuoteSuccess"
      @error="onEditQuoteError"
    />

    <!-- ── Issue Quote Dialog ────────────────────────────────────────────── -->
    <IssueQuoteDialog
      v-if="issuingQuote"
      v-model="showIssueDialog"
      :quote="issuingQuote"
      :client-customer-code="customerCode"
      @success="onIssueSuccess"
      @error="onIssueError"
    />

    <!-- ── Delete Quote Confirm ───────────────────────────────────────────── -->
    <Dialog
      v-model:visible="showDeleteConfirm"
      header="Delete Quote"
      :style="{ width: '420px' }"
      modal
      :closable="!deleteLoading"
    >
      <p class="text-sm text-surface-700 m-0 pt-1">
        Delete quote <strong>{{ deletingQuote?.policy_number }}</strong>? This cannot be undone.
      </p>
      <template #footer>
        <Button label="Cancel" severity="secondary" size="small" :disabled="deleteLoading" @click="showDeleteConfirm = false" />
        <Button label="Delete" icon="pi pi-trash" severity="danger" size="small" :loading="deleteLoading" @click="onDeleteQuote" />
      </template>
    </Dialog>

    <!-- ── Policy Action Dialog ──────────────────────────────────────────── -->
    <PolicyActionDialog
      v-model="showActionDialog"
      :policy="actionPolicy"
      :action="actionType"
      :client-customer-code="customerCode"
      @success="onActionSuccess"
      @error="onActionError"
    />

    <!-- ── Short Rate Calculator Dialog ─────────────────────────────────── -->
    <ShortRateCalculatorDialog
      v-model="showShortRateCalcDialog"
      :initialCompanyId="shortRateCalcPolicy?.insurance_company_id ?? null"
      :initialLobId="shortRateCalcPolicy?.line_of_business_id ?? null"
      :policies="shortRateCalcPolicy ? [] : issuedPolicies"
    />

    <!-- ── Edit Event Dialog ─────────────────────────────────────────────── -->
    <EditEventDialog
      v-model="showEditEventDialog"
      :event="editingEvent"
      :members="accountMembers"
      @success="onEditEventSuccess"
      @error="onEditEventError"
    />

    <!-- ── Coverage type menu (non-auto policies) ────────────────────────── -->
    <Menu ref="coverageMenuRef" :model="coverageMenuItems" popup />

    <!-- ── Member / Contact form dialog ──────────────────── -->
    <Dialog
      v-model:visible="memberFormVisible"
      :header="memberFormMember ? (memberFormMember.member_type === 'entity' ? 'Edit Entity' : 'Edit Member') : (memberForm.member_type === 'entity' ? 'Add Entity' : (client.customer_type === 'commercial' ? 'Add Contact' : 'Add Member'))"
      :style="{ width: '560px' }"
      modal
    >
      <div class="flex flex-col gap-4 pt-1">
        <!-- member_type — only show for commercial where choice is meaningful -->
        <div v-if="client.customer_type === 'commercial'" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Type</label>
          <Select
            v-model="memberForm.member_type"
            :options="[
              { label: 'Entity (Company)', value: 'entity'  },
              { label: 'Contact (Person)', value: 'contact' },
              { label: 'Insured',          value: 'insured' },
            ]"
            optionLabel="label"
            optionValue="value"
            class="w-full"
          />
        </div>

        <!-- Entity: company name -->
        <div v-if="memberForm.member_type === 'entity'" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Company Name <span class="text-red-400">*</span></label>
          <InputText v-model="memberForm.company_name" class="w-full" />
        </div>
        <!-- Insured / Contact: person name -->
        <div v-else class="grid grid-cols-2 gap-3">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">First Name <span class="text-red-400">*</span></label>
            <InputText v-model="memberForm.first_name" class="w-full" />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Last Name</label>
            <InputText v-model="memberForm.last_name" class="w-full" />
          </div>
        </div>

        <div v-if="memberForm.member_type !== 'entity'" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Relationship</label>
          <Select
            v-model="memberForm.relationship"
            :options="relationshipTypeOptions"
            optionLabel="label"
            optionValue="value"
            placeholder="Select…"
            class="w-full"
            showClear
          />
        </div>

        <div v-if="memberForm.member_type === 'insured'" class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Date of Birth</label>
          <DatePicker v-model="memberForm.dob" dateFormat="yy-mm-dd" class="w-full" showButtonBar />
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Phone</label>
          <InputText v-model="memberFormPhone" placeholder="e.g. 416-555-1234" class="w-full" />
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Email</label>
          <InputText v-model="memberFormEmail" placeholder="e.g. name@example.com" class="w-full" />
        </div>

        <div class="flex items-center gap-2">
          <Checkbox v-model="memberForm.is_primary" binary inputId="memberPrimary" />
          <label for="memberPrimary" class="text-sm text-surface-700">Primary member</label>
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Notes</label>
          <Textarea v-model="memberForm.notes" rows="2" class="w-full" />
        </div>

        <!-- Addresses -->
        <div class="flex flex-col gap-2">
          <div class="flex items-center justify-between">
            <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Addresses</label>
            <div class="flex items-center gap-1.5">
              <!-- Copy from first member banner (new member only) -->
              <Button
                v-if="!memberFormMember && memberFormCopyFrom && memberFormCopyFrom.addresses?.length"
                :label="'Copy from ' + (memberFormCopyFrom.company_name ?? memberFormCopyFrom.first_name ?? 'previous')"
                icon="pi pi-copy"
                text size="small"
                class="!text-xs"
                @click="copyAddressesFrom(memberFormCopyFrom)"
              />
              <Button
                label="Add Address"
                icon="pi pi-plus"
                text size="small"
                class="!text-xs"
                @click="addAddress"
              />
            </div>
          </div>

          <div
            v-for="(addr, idx) in memberFormAddresses"
            :key="idx"
            class="flex flex-col gap-2 rounded-lg border p-3"
            :class="addr.is_primary ? 'border-primary/40 bg-primary/5' : 'border-surface-200'"
          >
            <!-- Address type + primary toggle + delete -->
            <div class="flex items-center gap-2">
              <Select
                v-model="addr.type"
                :options="addressTypeOptions"
                optionLabel="label"
                optionValue="value"
                class="flex-1 !text-sm"
              />
              <Button
                v-if="!addr.is_primary"
                label="Set Primary"
                text size="small"
                class="!text-xs shrink-0"
                @click="setPrimaryAddress(idx)"
              />
              <Tag v-else value="Primary" severity="info" class="!text-xs !py-0 shrink-0" />
              <Button
                icon="pi pi-trash"
                text rounded size="small" severity="danger"
                @click="removeAddress(idx)"
              />
            </div>
            <!-- Street -->
            <InputText v-model="addr.address1" placeholder="Street address" class="w-full" />
            <InputText v-model="addr.address2" placeholder="Unit / Suite (optional)" class="w-full" />
            <!-- City / Province / Postal -->
            <div class="grid grid-cols-3 gap-2">
              <InputText v-model="addr.city" placeholder="City" class="w-full" />
              <InputText v-model="addr.province" placeholder="Province" class="w-full" />
              <InputText v-model="addr.postal_code" placeholder="Postal" class="w-full" />
            </div>
          </div>

          <!-- Empty state hint -->
          <p v-if="!memberFormAddresses.length" class="text-xs text-surface-400 m-0">
            No addresses — click Add Address to add one.
          </p>
        </div>
      </div>

      <template #footer>
        <Button label="Cancel" severity="secondary" @click="memberFormVisible = false" />
        <Button
          label="Save"
          icon="pi pi-check"
          :loading="memberFormSaving"
          :disabled="memberForm.member_type === 'entity' ? !memberForm.company_name?.trim() : !memberForm.first_name.trim()"
          @click="saveMember"
        />
      </template>
    </Dialog>

    <!-- ── Send Email dialog ──────────────────────────────────────────────── -->
    <SendEmailDialog
      v-if="client"
      v-model:visible="showEmailDialog"
      :customer-code="customerCode"
      :client-name="client.name"
      :client-email="clientPrimaryEmail"
    />

    <!-- ── Google Contact Sync dialog ───────────────────────────────────── -->
    <GoogleContactSyncDialog
      v-model="gcSyncVisible"
      :contact="gcSyncContact"
      :customer-code="customerCode"
      @synced="onGcSynced"
    />

    <!-- ── Google Contact Find & Link dialog ─────────────────────────────── -->
    <Dialog
      v-model:visible="gcFindVisible"
      header="Find &amp; Link Google Contact"
      :style="{ width: '560px' }"
      modal
    >
      <div class="flex flex-col gap-4">
        <div>
          <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">Search by name or email</label>
          <div class="flex gap-2">
            <InputText v-model="gcFindQuery" class="flex-1" size="small" placeholder="Type to search…" @keyup.enter="searchGcContacts" />
            <Button icon="pi pi-search" size="small" :loading="gcFindLoading" @click="searchGcContacts" />
          </div>
        </div>
        <div v-if="gcFindResults.length" class="flex flex-col gap-1">
          <div
            v-for="gc in gcFindResults"
            :key="gc.id"
            class="flex items-center gap-3 p-2.5 rounded-lg border border-surface-200 hover:border-primary hover:bg-primary/5 cursor-pointer transition-colors"
            :class="gcFindSelected?.id === gc.id ? 'border-primary bg-primary/5' : ''"
            @click="gcFindSelected = gc"
          >
            <Avatar
              :image="gc.photo_url || undefined"
              :label="gc.photo_url ? undefined : (gc.display_name?.slice(0,2)?.toUpperCase() || 'G')"
              shape="circle"
              class="!bg-primary/10 !text-primary font-bold shrink-0"
            />
            <div class="min-w-0 flex-1">
              <p class="text-sm font-semibold text-surface-900 m-0 truncate">{{ gc.display_name }}</p>
              <p v-if="gc.organization" class="text-xs text-surface-500 m-0">{{ gc.organization }}</p>
              <p v-if="gc.emails?.length" class="text-xs text-surface-400 m-0">{{ gc.emails[0].value }}</p>
            </div>
            <i v-if="gcFindSelected?.id === gc.id" class="pi pi-check-circle text-primary" />
          </div>
        </div>
        <p v-else-if="gcFindSearched && !gcFindLoading" class="text-sm text-surface-400 text-center py-3 m-0">No contacts found</p>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" outlined @click="gcFindVisible = false" />
        <Button
          label="Link Contact"
          icon="pi pi-link"
          :disabled="!gcFindSelected"
          :loading="gcLinkLoading"
          @click="confirmGcLink"
        />
      </template>
    </Dialog>

  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch, defineComponent, h } from 'vue'
import { type PropType } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useTabStore } from '@/stores/tabs'
import Tag from 'primevue/tag'
import SendEmailDialog from '@/components/client/SendEmailDialog.vue'
import Skeleton from 'primevue/skeleton'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Button from 'primevue/button'
import Card from 'primevue/card'
import Menu from 'primevue/menu'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import { useToast } from 'primevue/usetoast'
import Tabs from 'primevue/tabs'
import TabList from 'primevue/tablist'
import Tab from 'primevue/tab'
import TabPanels from 'primevue/tabpanels'
import TabPanel from 'primevue/tabpanel'
import Select from 'primevue/select'
import { clientsApi, type Client, type Policy, type PolicyEvent, type AccountMember, type AddressEntry, type AccountMemberPayload, type MemberRelationshipType } from '@/services/clientsApi'
import Textarea from 'primevue/textarea'
import { api } from '@/services/api'
import { listCoverageSchemas, type CoverageSchemaRecord } from '@/services/coverageSchemaApi'
import { commercialApplicationsApi } from '@/services/commercialApplicationsApi'
import { useConfirm } from 'primevue/useconfirm'
import EditEventDialog from '@/components/policies/EditEventDialog.vue'
import ClientFormDialog from '@/components/clients/ClientFormDialog.vue'
import GenerateDocumentDialog from '@/components/documents/GenerateDocumentDialog.vue'
import UploadDocumentDialog from '@/components/documents/UploadDocumentDialog.vue'
import ImportDocumentsDialog from '@/components/documents/ImportDocumentsDialog.vue'
import MergeDocumentsDialog from '@/components/documents/MergeDocumentsDialog.vue'
import GoogleContactSyncDialog from '@/components/contacts/GoogleContactSyncDialog.vue'
import { googleContactsApi, type GoogleContact } from '@/services/googleContactsApi'
import Avatar from 'primevue/avatar'
import PolicyActionDialog from '@/components/policies/PolicyActionDialog.vue'
import NewPolicyDialog from '@/components/policies/NewPolicyDialog.vue'
import EditQuoteDialog from '@/components/policies/EditQuoteDialog.vue'
import IssueQuoteDialog from '@/components/policies/IssueQuoteDialog.vue'
import ActivityDialog from '@/components/ActivityDialog.vue'
import CloseActivityDialog from '@/components/CloseActivityDialog.vue'
import ShortRateCalculatorDialog from '@/components/insurance/ShortRateCalculatorDialog.vue'
import { activitiesApi } from '@/services/activitiesApi'
import { saveRecentClient } from '@/utils/recentClients'
import { usePageTab } from '@/composables/usePageTab'

// ── Coverage schemas (dynamic) ─────────────────────────────────────────────
const coverageSchemas = ref<CoverageSchemaRecord[]>([])
const coverageMenuRef = ref<InstanceType<typeof Menu> | null>(null)
const coverageMenuPolicyId = ref<number>(0)
const coverageMenuItems = ref<Array<{ label?: string; icon?: string; command?: () => void; separator?: boolean }>>([])
const { setTabTitle } = usePageTab() 

// ── Internal sub-component: labelled field ─────────────────────────────────
const InfoField = defineComponent({
  props: {
    label: { type: String, required: true },
    value: { type: String as PropType<string | null | undefined>, default: null },
    mono: { type: Boolean, default: false },
  },
  setup(props) {
    return () => h('div', [
      h('p', { class: 'text-xs font-semibold text-surface-400 uppercase tracking-wider m-0 mb-0.5' }, props.label),
      h('p', { class: ['text-sm m-0', props.mono ? 'font-semibold text-surface-900' : 'text-surface-900'] }, props.value ?? '—'),
    ])
  },
})

// ── Page state ─────────────────────────────────────────────────────────────
const route = useRoute()
const router = useRouter()
const tabStore = useTabStore()
const toast = useToast()
const client = ref<Client | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)
const expandedPolicies = ref<Record<string, boolean>>({})

// ── Tabs ────────────────────────────────────────────────────────────
const activeTab = ref('policies')

// Commercial Applications
interface CommercialApp {
  id: number
  application_type: string
  status: string
  created_at: string
  updated_at: string
  generated_document_id: number | null
}
const commercialApps = ref<CommercialApp[]>([])
const loadingCommercialApps = ref(false)

// Activities
interface Activity {
  id: number
  activity_type: string
  title: string
  description: string | null
  status: string
  priority: string
  created_at: string
  follow_up_date: string | null
}
const activities = ref<Activity[]>([])
const loadingActivities = ref(false)
const activityFilter = ref('all')
const activityFilterOptions = [
  { label: 'All Activities', value: 'all' },
  { label: 'Open Only', value: 'open' },
  { label: 'Policy Changes', value: 'policy_change' },
  { label: 'Documents', value: 'documents' },
  { label: 'Manual', value: 'manual' },
]
const filteredActivities = computed(() => {
  const f = activityFilter.value
  if (f === 'all') return activities.value
  if (f === 'open') return activities.value.filter(a => a.status === 'open')
  if (f === 'documents') return activities.value.filter(a =>
    a.activity_type === 'document_generated' || a.activity_type === 'document_uploaded'
  )
  return activities.value.filter(a => a.activity_type === f)
})

// Documents
interface ClientDocument {
  id: number
  filename: string
  file_path: string | null
  uploaded_at: string | null
  created_at: string | null
  notes: string | null
  policy_id: number | null
  category?: { name: string } | null
  document_category?: { name: string } | null
  policy?: { policy_number: string } | null
}
const documents = ref<ClientDocument[]>([])
const loadingDocuments = ref(false)

// Financials
const financials = ref<import('@/services/clientsApi').ClientFinancials | null>(null)
const loadingFinancials = ref(false)
const financialsLoaded = ref(false)

async function loadFinancials() {
  if (financialsLoaded.value) return
  loadingFinancials.value = true
  try {
    financials.value = await clientsApi.getFinancials(customerCode.value)
    financialsLoaded.value = true
  } catch {
    financials.value = null
  } finally {
    loadingFinancials.value = false
  }
}

// ── Actions menu ────────────────────────────────────────────────────────────
const actionsMenu = ref()

const actionItems = computed(() => [
  {
    label: 'Client',
    items: [
      {
        label: 'Edit Client',
        icon: 'pi pi-pencil',
        command: () => openEditDialog(),
      },
      {
        label: 'Send Email',
        icon: 'pi pi-envelope',
        command: () => sendEmail(),
      },
    ],
  },
  {
    label: 'Policies',
    items: [
      {
        label: 'New Policy',
        icon: 'pi pi-file-plus',
        command: () => { showNewPolicyDialog.value = true },
      },
      {
        label: 'Calculate Short Rate',
        icon: 'pi pi-calculator',
        command: () => { shortRateCalcPolicy.value = null; showShortRateCalcDialog.value = true },
      },
    ],
  },
  {
    label: 'Documents',
    items: [
      {
        label: 'Commercial Application',
        icon: 'pi pi-folder-open',
        command: () => router.push({ name: 'commercial-application-wizard', params: { clientCode: customerCode.value, id: 'new' } }),
      },
      {
        label: 'Generate Document',
        icon: 'pi pi-file-export',
        command: () => { showGenerateDialog.value = true },
      },
      {
        label: 'Upload Document',
        icon: 'pi pi-upload',
        command: () => { showUploadDialog.value = true },
      },
    ],
  },
  {
    separator: true,
  },
  {
    label: 'Advanced',
    items: [
      {
        label: 'Change Customer Code',
        icon: 'pi pi-hashtag',
        command: () => openChangeCodeDialog(),
      },
      {
        label: 'Merge Client',
        icon: 'pi pi-sitemap',
        command: () => toast.add({ severity: 'info', summary: 'Coming Soon', detail: 'Merge Client is not yet implemented.', life: 3000 }),
      },
          {
            label: client.value?.active ? 'Deactivate Client' : 'Activate Client',
            icon: client.value?.active ? 'pi pi-user-minus' : 'pi pi-user-plus',
            command: () => toggleClientActive(),
          },
        ],
      },
    ])

// ── Activity dialog ────────────────────────────────────────────────────────
const showActivityDialog = ref(false)
const showEmailDialog = ref(false)

function onActivitySaved() {
  showActivityDialog.value = false
  loadActivities()
}

// ── Document dialogs ────────────────────────────────────────────────────────
const showGenerateDialog = ref(false)
const showUploadDialog = ref(false)
const showImportDialog = ref(false)
const showMergeDialog = ref(false)

// ── New Policy dialog ──────────────────────────────────────────────────────
const showNewPolicyDialog = ref(false)

// ── Edit Quote dialog ───────────────────────────────────────────────────────
const showEditQuoteDialog = ref(false)
const editingQuote = ref<Policy | null>(null)

// ── Issue Quote dialog ───────────────────────────────────────────────────────
const showIssueDialog = ref(false)
const issuingQuote = ref<Policy | null>(null)

// ── Delete Quote confirm ─────────────────────────────────────────────────────
const showDeleteConfirm = ref(false)
const deletingQuote = ref<Policy | null>(null)
const deleteLoading = ref(false)

async function onNewPolicySuccess() {
  showNewPolicyDialog.value = false
  toast.add({ severity: 'success', summary: 'Quote Saved', detail: 'New policy quote created. Issue it when ready.', life: 4000 })
  activeTab.value = 'quotes'
  await load()
}

function onNewPolicyError(msg: string) {
  toast.add({ severity: 'error', summary: 'Error', detail: msg, life: 5000 })
}

// ── Quote handlers ───────────────────────────────────────────────────────────
function onEditQuote(q: Policy) {
  editingQuote.value = q
  showEditQuoteDialog.value = true
}

async function onEditQuoteSuccess() {
  showEditQuoteDialog.value = false
  toast.add({ severity: 'success', summary: 'Quote Updated', detail: 'Quote details saved.', life: 3000 })
  await load()
}

function onEditQuoteError(msg: string) {
  toast.add({ severity: 'error', summary: 'Update Failed', detail: msg, life: 5000 })
}

function onOpenIssueDialog(q: Policy) {
  issuingQuote.value = q
  showIssueDialog.value = true
}

async function onIssueSuccess() {
  showIssueDialog.value = false
  toast.add({ severity: 'success', summary: 'Policy Issued', detail: 'Policy has been issued and New Business transaction recorded.', life: 4000 })
  activeTab.value = 'policies'
  await load()
}

function onIssueError(msg: string) {
  toast.add({ severity: 'error', summary: 'Issue Failed', detail: msg, life: 5000 })
}

function onOpenDeleteConfirm(q: Policy) {
  deletingQuote.value = q
  showDeleteConfirm.value = true
}

async function onDeleteQuote() {
  if (!deletingQuote.value) return
  deleteLoading.value = true
  try {
    await api.delete(`/policies/${deletingQuote.value.id}`)
    showDeleteConfirm.value = false
    toast.add({ severity: 'success', summary: 'Deleted', detail: 'Quote deleted.', life: 3000 })
    await load()
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response?.data
    toast.add({ severity: 'error', summary: 'Delete Failed', detail: resp?.error ?? resp?.message ?? 'Failed to delete quote.', life: 5000 })
  } finally {
    deleteLoading.value = false
  }
}

// ── Edit Event dialog ────────────────────────────────────────────────────────
const showEditEventDialog = ref(false)
const editingEvent = ref<PolicyEvent | null>(null)

function onEditEvent(ev: PolicyEvent) {
  editingEvent.value = ev
  showEditEventDialog.value = true
}

async function onEditEventSuccess() {
  showEditEventDialog.value = false
  toast.add({ severity: 'success', summary: 'Event Updated', detail: 'Transaction details saved.', life: 3000 })
  await load()
}

function onEditEventError(msg: string) {
  toast.add({ severity: 'error', summary: 'Update Failed', detail: msg, life: 5000 })
}

// ── Delete Event ─────────────────────────────────────────────────────────────
const confirm = useConfirm()

function onDeleteEvent(ev: PolicyEvent) {
  const label = txLabel(ev.transaction_type)
  const isRoot = ev.transaction_type === 'NBS' || ev.transaction_type === 'RWL'
  const extra = isRoot ? '\n\nIf this is the only event, the entire policy will also be deleted.' : ''
  confirm.require({
    message: `Delete this ${label} event?${extra}`,
    header: 'Delete Event',
    icon: 'pi pi-exclamation-triangle',
    acceptProps: { severity: 'danger' },
    acceptLabel: 'Delete',
    rejectLabel: 'Cancel',
    accept: () => doDeleteEvent(ev),
  })
}

async function doDeleteEvent(ev: PolicyEvent) {
  try {
    const { data } = await api.delete(`/policy-events/${ev.id}`)
    if (data?.policy_deleted) {
      toast.add({ severity: 'success', summary: 'Deleted', detail: `${ev.transaction_type} event and policy deleted.`, life: 4000 })
    } else {
      toast.add({ severity: 'success', summary: 'Deleted', detail: 'Event deleted successfully.', life: 3000 })
    }
    await load()
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string; message?: string } } })?.response?.data
    const errorMsg = resp?.error ?? 'Failed to delete event'
    const detail = resp?.message ? `${errorMsg}: ${resp.message}` : errorMsg
    toast.add({ severity: 'error', summary: 'Delete Failed', detail, life: 6000 })
  }
}

// ── Policy action dialog ────────────────────────────────────────────────────
type PolicyAction = 'renewal' | 'policy_change' | 'cancel' | 'reinstate' | 'non_renew' | 'lapse'
const showActionDialog = ref(false)
const actionPolicy = ref<Policy | null>(null)
const actionType = ref<PolicyAction>('renewal')

// Short Rate Calculator
const showShortRateCalcDialog = ref(false)
const shortRateCalcPolicy = ref<Policy | null>(null)

function onShortRateCalc(p: Policy) {
  shortRateCalcPolicy.value = p
  showShortRateCalcDialog.value = true
}

function openAction(p: Policy, action: PolicyAction) {
  actionPolicy.value = p
  actionType.value = action
  showActionDialog.value = true
}

async function onActionSuccess() {
  showActionDialog.value = false
  toast.add({ severity: 'success', summary: 'Done', detail: 'Policy action completed.', life: 3000 })
  await load()
}

function onActionError(msg: string) {
  toast.add({ severity: 'error', summary: 'Action Failed', detail: msg, life: 5000 })
}

// ── Edit Client dialog ──────────────────────────────────────────────────────
const showEditDialog = ref(false)

function openEditDialog() {
  showEditDialog.value = true
}

function onClientSaved(updated: Client) {
  if (client.value) client.value = { ...client.value, ...updated }
}

// ── Change Customer Code dialog ─────────────────────────────────────────────
const showChangeCodeDialog = ref(false)
const changeCodeLoading = ref(false)
const newCode = ref('')
const changeCodeError = ref('')

function openChangeCodeDialog() {
  newCode.value = ''
  changeCodeError.value = ''
  showChangeCodeDialog.value = true
}

async function toggleClientActive() {
  if (!client.value) return
  const willBeActive = !client.value.active
  try {
    await clientsApi.update(client.value.customer_code, {
      active: willBeActive,
      version: client.value.version,
    })
    client.value.active = willBeActive
    toast.add({
      severity: willBeActive ? 'success' : 'warn',
      summary: willBeActive ? 'Client Activated' : 'Client Deactivated',
      detail: `${client.value.name} has been ${willBeActive ? 'activated' : 'deactivated'}.`,
      life: 3000,
    })
  } catch (err) {
    const e = err as { response?: { data?: { message?: string } }; message?: string }
    toast.add({ severity: 'error', summary: 'Update failed', detail: e.response?.data?.message ?? e.message ?? 'Unknown error', life: 5000 })
  }
}

async function submitChangeCode() {
  changeCodeError.value = ''
  if (!/^\d{6}$/.test(newCode.value)) {
    changeCodeError.value = 'Must be exactly 6 digits.'
    return
  }
  if (!client.value) return
  changeCodeLoading.value = true
  try {
    const { data } = await api.post(
      `/clients/${client.value.customer_code}/change-code`,
      { new_customer_code: newCode.value },
    )
    showChangeCodeDialog.value = false
    toast.add({
      severity: 'success',
      summary: 'Code Changed',
      detail: `Customer code changed from ${data.old_code} to ${data.new_code}.`,
      life: 4000,
    })
    // Navigate to the new code URL
    await router.replace({ name: 'client-detail', params: { id: newCode.value } })
    await load()
  } catch (err: unknown) {
    const resp = (err as { response?: { data?: { error?: string } } })?.response?.data
    changeCodeError.value = resp?.error ?? 'Failed to change customer code.'
  } finally {
    changeCodeLoading.value = false
  }
}

function sendEmail() {
  const emailAddr = client.value?.emails?.[0]?.email ?? client.value?.email
  if (!emailAddr) {
    toast.add({ severity: 'warn', summary: 'No Email', detail: 'This client has no email address on file.', life: 3500 })
    return
  }
  showEmailDialog.value = true
}

const customerCode = computed(() => route.params['id'] as string)

// ── Account Members ────────────────────────────────────────────────────────
const accountMembers      = ref<AccountMember[]>([])
const membersLoading      = ref(false)
const entityMember        = computed(() => accountMembers.value.find(m => m.member_type === 'entity') ?? null)
const nonEntityMembers    = computed(() => accountMembers.value.filter(m => m.member_type !== 'entity'))
const memberFormVisible   = ref(false)
const memberFormSaving    = ref(false)
const memberFormMember    = ref<AccountMember | null>(null)
const memberFormCopyFrom  = ref<AccountMember | null>(null)  // pre-fill source for new member
const relationshipTypes   = ref<MemberRelationshipType[]>([])

const relationshipTypeOptions = computed(() =>
  relationshipTypes.value.map(r => ({ label: r.label, value: r.code }))
)

const emptyMemberForm = () => ({
  member_type:  'insured' as 'insured' | 'contact' | 'entity',
  relationship: null as string | null,
  company_name: '',
  first_name:   '',
  last_name:    '',
  dob:          null as Date | null,
  is_primary:   false,
  notes:        '',
})
const memberForm          = ref(emptyMemberForm())
// Simple single-value phone/email helpers for the form
const memberFormPhone     = ref('')
const memberFormEmail     = ref('')
const memberFormAddresses = ref<AddressEntry[]>([])

const addressTypeOptions = [
  { label: 'Mailing',  value: 'mailing'  },
  { label: 'Home',     value: 'home'     },
  { label: 'Billing',  value: 'billing'  },
  { label: 'Other',    value: 'other'    },
]

function emptyAddress(): AddressEntry {
  return { type: 'mailing', is_primary: false, address1: '', address2: null, city: '', province: '', postal_code: '' }
}

function addAddress() {
  const addr = emptyAddress()
  if (memberFormAddresses.value.length === 0) addr.is_primary = true
  memberFormAddresses.value.push(addr)
}

function removeAddress(idx: number) {
  memberFormAddresses.value.splice(idx, 1)
  // Ensure at least one primary if any remain
  if (memberFormAddresses.value.length > 0 && !memberFormAddresses.value.some(a => a.is_primary)) {
    memberFormAddresses.value[0]!.is_primary = true
  }
}

function setPrimaryAddress(idx: number) {
  memberFormAddresses.value.forEach((a, i) => { a.is_primary = (i === idx) })
}

function copyAddressesFrom(source: AccountMember) {
  memberFormAddresses.value = source.addresses?.map(a => ({ ...a })) ?? []
}

async function loadMembers() {
  membersLoading.value = true
  try {
    accountMembers.value = await clientsApi.listMembers(customerCode.value)
  } catch {
    accountMembers.value = []
  } finally {
    membersLoading.value = false
  }
}

async function loadRelationshipTypes() {
  try {
    relationshipTypes.value = await clientsApi.listRelationshipTypes()
  } catch { /* non-critical */ }
}

function openMemberForm(m: AccountMember | null) {
  memberFormMember.value = m
  memberFormCopyFrom.value = null
  if (m) {
    memberForm.value = {
      member_type:  m.member_type,
      relationship: m.relationship,
      company_name: m.company_name ?? '',
      first_name:   m.first_name ?? '',
      last_name:    m.last_name ?? '',
      dob:          m.dob ? new Date(m.dob) : null,
      is_primary:   m.is_primary,
      notes:        m.notes ?? '',
    }
    memberFormPhone.value     = m.phones?.[0]?.number ?? ''
    memberFormEmail.value     = m.emails?.[0]?.email  ?? ''
    memberFormAddresses.value = m.addresses?.map(a => ({ ...a })) ?? []
  } else {
    const isCommercial = client.value?.customer_type === 'commercial'
    const hasEntity    = accountMembers.value.some(x => x.member_type === 'entity')
    const defaultType: 'insured' | 'contact' | 'entity' =
      isCommercial ? (hasEntity ? 'contact' : 'entity') : 'insured'
    memberForm.value = { ...emptyMemberForm(), member_type: defaultType }
    memberFormPhone.value     = ''
    memberFormEmail.value     = ''
    memberFormAddresses.value = []
    // Offer to copy addresses from first existing member with addresses
    const withAddr = accountMembers.value.find(x => x.addresses?.length)
    if (withAddr) memberFormCopyFrom.value = withAddr
  }
  memberFormVisible.value = true
}

async function saveMember() {
  const isEntity = memberForm.value.member_type === 'entity'
  if (isEntity ? !memberForm.value.company_name.trim() : !memberForm.value.first_name.trim()) return
  memberFormSaving.value = true
  try {
    const phones = memberFormPhone.value.trim()
      ? [{ type: 'mobile', number: memberFormPhone.value.trim() }]
      : (memberFormMember.value?.phones ?? [])
    const emails = memberFormEmail.value.trim()
      ? [{ type: 'personal', email: memberFormEmail.value.trim() }]
      : (memberFormMember.value?.emails ?? [])

    const payload: AccountMemberPayload = {
      member_type:  memberForm.value.member_type,
      relationship: isEntity ? null : (memberForm.value.relationship || null),
      company_name: isEntity ? (memberForm.value.company_name.trim() || null) : null,
      first_name:   isEntity ? null : (memberForm.value.first_name.trim() || null),
      last_name:    isEntity ? null : (memberForm.value.last_name?.trim() || null),
      dob:          memberForm.value.dob
        ? memberForm.value.dob.toISOString().slice(0, 10)
        : null,
      phones,
      emails,
      addresses:    memberFormAddresses.value.filter(a => a.address1.trim()),
      is_primary:   memberForm.value.is_primary,
      notes:        memberForm.value.notes?.trim() || null,
    }

    if (memberFormMember.value) {
      const updated = await clientsApi.updateMember(customerCode.value, memberFormMember.value.id, payload)
      const idx = accountMembers.value.findIndex(m => m.id === updated.id)
      if (idx !== -1) accountMembers.value[idx] = updated
      if (updated.is_primary)
        accountMembers.value = accountMembers.value.map(m =>
          m.id !== updated.id && m.member_type === updated.member_type ? { ...m, is_primary: false } : m
        )
      // Reload client name (server may have changed it)
      load()
    } else {
      const created = await clientsApi.createMember(customerCode.value, payload)
      if (created.is_primary)
        accountMembers.value = accountMembers.value.map(m =>
          m.member_type === created.member_type ? { ...m, is_primary: false } : m
        )
      accountMembers.value.push(created)
      accountMembers.value.sort((a, b) => (b.is_primary ? 1 : 0) - (a.is_primary ? 1 : 0))
      load()
    }
    memberFormVisible.value = false
    toast.add({ severity: 'success', summary: 'Saved', detail: 'Member saved', life: 2500 })
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to save member', life: 3000 })
  } finally {
    memberFormSaving.value = false
  }
}

async function deleteMember(m: AccountMember) {
  confirm.require({
    message: m.member_type === 'entity'
      ? `Remove company entity "${m.company_name ?? 'this entity'}" from this account?`
      : `Remove ${m.first_name ?? 'this member'}${m.last_name ? ' ' + m.last_name : ''} from this account?`,
    header: m.member_type === 'entity' ? 'Delete Entity' : 'Delete Member',
    icon: 'pi pi-exclamation-triangle',
    acceptLabel: 'Delete',
    rejectLabel: 'Cancel',
    accept: async () => {
      try {
        await clientsApi.deleteMember(customerCode.value, m.id)
        accountMembers.value = accountMembers.value.filter(x => x.id !== m.id)
        load()
        toast.add({ severity: 'success', summary: 'Deleted', detail: 'Member removed', life: 2500 })
      } catch {
        toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to delete member', life: 3000 })
      }
    },
  })
}

// ── Google Contact section ──────────────────────────────────────────────────
type LinkedGoogleContact = GoogleContact & { linked_member_id: number | null; linked_member_name: string | null }

const gcLoading = ref(false)
const linkedGoogleContacts = ref<LinkedGoogleContact[]>([])

/** Map from AccountMember.id → its linked GoogleContact, rebuilt reactively */
const memberGcMap = computed(() => {
  const m = new Map<number, LinkedGoogleContact>()
  for (const gc of linkedGoogleContacts.value) {
    if (gc.linked_member_id != null) m.set(gc.linked_member_id, gc)
  }
  return m
})

function gcInitials(contact: GoogleContact): string {
  const name = contact.display_name ?? ''
  return name.split(' ').map(w => w[0]).join('').toUpperCase().slice(0, 2) || 'G'
}

async function loadLinkedGoogleContact() {
  gcLoading.value = true
  try {
    const res = await googleContactsApi.byClient(customerCode.value)
    linkedGoogleContacts.value = (res.data?.data ?? []) as unknown as LinkedGoogleContact[]
  } catch {
    linkedGoogleContacts.value = []
  } finally {
    gcLoading.value = false
  }
}

// Sync dialog state (reuse existing GoogleContact)
const gcSyncVisible = ref(false)
const gcSyncContact = ref<GoogleContact | null>(null)

function openGcSync(contact: LinkedGoogleContact | GoogleContact | undefined | null) {
  if (!contact) return
  gcSyncContact.value = contact
  gcSyncVisible.value = true
}

function onGcSynced(updated: GoogleContact) {
  const idx = linkedGoogleContacts.value.findIndex(c => c.id === updated.id)
  if (idx !== -1) {
    const prev = linkedGoogleContacts.value[idx]!
    linkedGoogleContacts.value[idx] = { ...updated, linked_member_id: prev.linked_member_id, linked_member_name: prev.linked_member_name }
    // linkedGoogleContacts update above is enough; memberGcMap recomputes reactively
  } else {
    linkedGoogleContacts.value.push({ ...updated, linked_member_id: null, linked_member_name: null })
  }
}

async function unlinkGc(gc: LinkedGoogleContact) {
  try {
    await googleContactsApi.unlink(gc.id)
    linkedGoogleContacts.value = linkedGoogleContacts.value.filter(c => c.id !== gc.id)
    // Clear google_contact_id on the matching member so the member card updates immediately
    if (gc.linked_member_id != null) {
      const member = accountMembers.value.find(m => m.id === gc.linked_member_id)
      if (member) member.google_contact_id = null
    }
    toast.add({ severity: 'success', summary: 'Unlinked', detail: `${gc.display_name} unlinked`, life: 3000 })
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to unlink contact', life: 3000 })
  }
}

// Link dialog state — open a search+approve flow inline
const gcFindVisible  = ref(false)
const gcFindQuery    = ref('')
const gcFindLoading  = ref(false)
const gcFindResults  = ref<GoogleContact[]>([])
const gcFindSelected = ref<GoogleContact | null>(null)
const gcFindSearched = ref(false)
const gcLinkLoading  = ref(false)

const gcLinkForMemberId = ref<number | null>(null)

async function openGcLink() {
  gcLinkForMemberId.value = null
  gcFindQuery.value    = client.value?.name ?? ''
  gcFindResults.value  = []
  gcFindSelected.value = null
  gcFindSearched.value = false
  gcFindVisible.value  = true
  if (gcFindQuery.value) searchGcContacts()
}

async function openGcLinkForMember(m: AccountMember) {
  gcLinkForMemberId.value = m.id
  gcFindQuery.value    = m.member_type === 'entity'
    ? (m.company_name ?? '')
    : `${m.first_name ?? ''}${m.last_name ? ' ' + m.last_name : ''}`.trim()
  gcFindResults.value  = []
  gcFindSelected.value = null
  gcFindSearched.value = false
  gcFindVisible.value  = true
  if (gcFindQuery.value) searchGcContacts()
}

async function searchGcContacts() {
  gcFindLoading.value = true
  gcFindSearched.value = false
  try {
    const res = await googleContactsApi.list({ search: gcFindQuery.value, per_page: 20 })
    gcFindResults.value = res.data?.data?.contacts ?? []
    gcFindSearched.value = true
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to search Google Contacts', life: 3000 })
  } finally {
    gcFindLoading.value = false
  }
}

async function confirmGcLink() {
  if (!gcFindSelected.value) return
  gcLinkLoading.value = true
  try {
    await googleContactsApi.approve(
      gcFindSelected.value.id,
      customerCode.value,
      gcLinkForMemberId.value ?? undefined,
    )
    toast.add({ severity: 'success', summary: 'Linked', detail: 'Google contact linked successfully', life: 3000 })
    gcFindVisible.value = false
    gcLinkForMemberId.value = null
    await Promise.all([loadLinkedGoogleContact(), loadMembers()])
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to link contact', life: 3000 })
  } finally {
    gcLinkLoading.value = false
  }
}

// ── Derived helpers ─────────────────────────────────────────────────────────
const phones = computed(() => {
  if (client.value?.customer_type === 'commercial' && entityMember.value?.phones?.length) {
    return entityMember.value.phones
  }
  if (client.value?.phones?.length) return client.value.phones
  if (client.value?.phone) return [{ type: 'phone', number: client.value.phone }]
  return []
})

const emails = computed(() => {
  if (client.value?.customer_type === 'commercial' && entityMember.value?.emails?.length) {
    return entityMember.value.emails
  }
  if (client.value?.emails?.length) return client.value.emails
  if (client.value?.email) return [{ type: 'email', email: client.value.email }]
  return []
})

const clientPrimaryEmail = computed<string | undefined>(() =>
  emails.value[0]?.email ?? undefined
)

const clientNotes = computed(() => {
  if (client.value?.customer_type === 'commercial' && entityMember.value?.notes) {
    return entityMember.value.notes
  }
  return client.value?.notes ?? null
})

const clientAddress = computed(() => {
  if (client.value?.customer_type === 'commercial' && entityMember.value?.addresses?.length) {
    return entityMember.value.addresses.find(a => a.is_primary) ?? entityMember.value.addresses[0]!
  }
  return null
})

const addressStreet = computed(() => {
  const c = client.value
  if (!c) return null
  if (c.customer_type === 'commercial' && entityMember.value) {
    const addr = entityMember.value.addresses?.find(a => a.is_primary) ?? entityMember.value.addresses?.[0]
    if (addr?.address1) return [addr.address1, addr.address2].filter(Boolean).join(', ') || null
  }
  return [c.address1 ?? c.address, c.address2].filter(Boolean).join(', ') || null
})

function formatDate(val: string | null | undefined): string {
  if (!val) return '—'
  const s = String(val)
  const d = s.includes('T') ? new Date(s) : new Date(s + 'T00:00:00')
  return d.toLocaleDateString('en-US', {
    year: 'numeric', month: 'short', day: 'numeric',
  })
}

function formatCurrency(val: string | number | null | undefined): string {
  if (val == null || val === '') return '—'
  const n = Number(val)
  if (isNaN(n)) return '—'
  return new Intl.NumberFormat('en-CA', { style: 'currency', currency: 'CAD' }).format(n)
}

const TX_LABELS: Record<string, string> = {
  NBS: 'New Business', RWL: 'Renewal', PCH: 'Policy Change',
  XLC: 'Cancellation', CAN: 'Cancellation', RII: 'Reinstatement',
  END: 'Endorsement', MTC: 'Mid-term Change', NSF: 'NSF',
}
function txLabel(type: string | null | undefined): string {
  if (!type) return '—'
  return TX_LABELS[type] ?? type
}

function statusSeverity(status: string): 'success' | 'danger' | 'warn' | 'secondary' {
  switch (status) {
    case 'active':       return 'success'
    case 'cancelled':    return 'danger'
    case 'lapsed':       return 'warn'
    case 'non_renewed':  return 'secondary'
    case 'renewed':      return 'secondary'
    default:             return 'secondary'
  }
}

function policyLabel(p: Policy): string {
  return p.is_renewal ? 'Renewal' : 'New Business'
}

// ── Issued policies: active first, then by start_date desc ────────────────
const issuedPolicies = computed(() => {
  const policies = client.value?.policies ?? []
  return [...policies]
    .filter(p => p.issued_at !== null)
    .sort((a, b) => {
      const aActive = a.policy_status === 'active' ? 0 : 1
      const bActive = b.policy_status === 'active' ? 0 : 1
      if (aActive !== bActive) return aActive - bActive
      return (b.start_date ?? '').localeCompare(a.start_date ?? '')
    })
})

// ── Unissued quotes: sorted by start_date desc ─────────────────────────────
const quotePolicies = computed(() => {
  const policies = client.value?.policies ?? []
  return [...policies]
    .filter(p => p.issued_at === null)
    .sort((a, b) => (b.start_date ?? '').localeCompare(a.start_date ?? ''))
})

// ── Policy action stubs ─────────────────────────────────────────────────────
function openCoverageTab(route: Parameters<typeof router.push>[0]) {
  tabStore.pendingNewTab = true
  router.push(route)
}

function onCoverage(p: Policy, event: MouseEvent) {
  const lob = (p.line_of_business ?? '').toLowerCase()
  const isAuto = lob.includes('auto') || lob.includes('automobile')
  if (isAuto) {
    openCoverageTab({ name: 'auto-coverage', params: { policyId: p.id } })
    return
  }
  // Build menu: static commercial + dynamic schemas
  coverageMenuPolicyId.value = p.id
  const items: typeof coverageMenuItems.value = [
    {
      label: 'Commercial Coverage',
      icon: 'pi pi-building',
      command: () => openCoverageTab({ name: 'commercial-coverage', params: { policyId: p.id } }),
    },
  ]
  if (coverageSchemas.value.length > 0) {
    items.push({ separator: true })
    for (const schema of coverageSchemas.value) {
      const capturedSchema = schema
      items.push({
        label: capturedSchema.name,
        icon: capturedSchema.icon ? `pi ${capturedSchema.icon}` : 'pi pi-th-large',
        command: () => openCoverageTab({ name: 'dynamic-coverage', params: { policyId: p.id, slug: capturedSchema.slug } }),
      })
    }
  }
  coverageMenuItems.value = items
  coverageMenuRef.value?.show(event)
}
function isRenewable(expiryDate: string | null | undefined): boolean {
  if (!expiryDate) return false
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  const expiry = new Date(expiryDate)
  const msPerDay = 24 * 60 * 60 * 1000
  const daysUntilExpiry = (expiry.getTime() - today.getTime()) / msPerDay
  return daysUntilExpiry <= 45
}

function onRenew(p: Policy)        { openAction(p, 'renewal') }
function onPolicyChange(p: Policy) { openAction(p, 'policy_change') }
function onCancel(p: Policy)       { openAction(p, 'cancel') }
function onNonRenew(p: Policy)     { openAction(p, 'non_renew') }
function onLapsed(p: Policy)       { openAction(p, 'lapse') }
function onReinstate(p: Policy)    { openAction(p, 'reinstate') }

function sortEvents(events: import('@/services/clientsApi').PolicyEvent[]) {
  return [...events].sort((a, b) =>
    (b.transaction_date ?? b.start_date ?? '').localeCompare(
      a.transaction_date ?? a.start_date ?? ''
    )
  )
}

// ── Tab data loaders ────────────────────────────────────────────────────────
async function loadActivities() {
  if (!customerCode.value) return
  loadingActivities.value = true
  try {
    const { data } = await api.get('/activities', {
      params: {
        'filter[client_customer_code_eq]': customerCode.value,
        sort: 'created_at',
        order: 'desc',
        limit: 200,
      },
    })
    activities.value = data.data ?? data
  } catch {
    activities.value = []
  } finally {
    loadingActivities.value = false
  }
}

async function loadCommercialApps() {
  if (!customerCode.value) return
  loadingCommercialApps.value = true
  try {
    const { data } = await api.get(`/clients/${customerCode.value}/commercial-applications`)
    commercialApps.value = data.data ?? []
  } catch {
    commercialApps.value = []
  } finally {
    loadingCommercialApps.value = false
  }
}

async function downloadCommercialApp(app: CommercialApp) {
  try {
    const { data: blob } = await commercialApplicationsApi.download(app.id)
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = `application_${app.id}.docx`
    anchor.click()
    URL.revokeObjectURL(url)
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Download failed', life: 3000 })
  }
}

async function duplicateCommercialApp(app: CommercialApp) {
  try {
    await commercialApplicationsApi.duplicate(app.id)
    toast.add({ severity: 'success', summary: 'Duplicated', detail: 'Application duplicated as draft', life: 3000 })
    await loadCommercialApps()
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Duplicate failed', life: 3000 })
  }
}

async function loadDocuments() {
  if (!customerCode.value) return
  loadingDocuments.value = true
  try {
    const { data } = await api.get(`/clients/${customerCode.value}/documents`)
    documents.value = data.data ?? []
  } catch {
    documents.value = []
  } finally {
    loadingDocuments.value = false
  }
}

function appTypeLabel(t: string): string {
  return t ? t.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase()) : '—'
}

function appStatusSeverity(status: string): 'secondary' | 'info' | 'warn' | 'success' {
  switch (status) {
    case 'draft':     return 'secondary'
    case 'completed': return 'info'
    case 'submitted': return 'info'
    case 'bound':     return 'success'
    default:          return 'secondary'
  }
}

const closingActivityId = ref<number | null>(null)
const showCloseDialog = ref(false)
const activityToClose = ref<{ id: number; title: string; client_name?: string | null } | null>(null)

async function toggleActivityStatus(activity: { id: number; status: string; title: string }) {
  if (activity.status === 'open') {
    activityToClose.value = {
      id: activity.id,
      title: activity.title,
      client_name: client.value?.name ?? null,
    }
    showCloseDialog.value = true
    return
  }
  // Reopen: no dialog needed
  closingActivityId.value = activity.id
  try {
    await activitiesApi.reopen(activity.id)
    await loadActivities()
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Failed to reopen activity', life: 3000 })
  } finally {
    closingActivityId.value = null
  }
}

function activityPrioritySeverity(p: string): 'secondary' | 'info' | 'warn' | 'danger' {
  switch (p) {
    case 'low':    return 'secondary'
    case 'medium': return 'info'
    case 'high':   return 'warn'
    case 'urgent': return 'danger'
    default:       return 'secondary'
  }
}

async function viewDocument(d: ClientDocument) {
  try {
    const response = await api.get(`/documents/${d.id}/view`, { responseType: 'blob' })
    const url = URL.createObjectURL(response.data as Blob)
    window.open(url, '_blank')
    setTimeout(() => URL.revokeObjectURL(url), 10000)
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Could not open file', life: 3000 })
  }
}

async function downloadDocument(d: ClientDocument) {
  try {
    const response = await api.get(`/documents/${d.id}/download`, { responseType: 'blob' })
    const url = URL.createObjectURL(response.data as Blob)
    const a = document.createElement('a')
    a.href = url
    a.download = d.filename
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  } catch {
    toast.add({ severity: 'error', summary: 'Error', detail: 'Could not download file', life: 3000 })
  }
}

function fileIcon(filename: string): string {
  const ext = (filename ?? '').split('.').pop()?.toLowerCase() ?? ''
  if (ext === 'pdf') return 'pi pi-file-pdf'
  if (['doc', 'docx'].includes(ext)) return 'pi pi-file-word'
  if (['xls', 'xlsx'].includes(ext)) return 'pi pi-file-excel'
  if (['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp'].includes(ext)) return 'pi pi-image'
  return 'pi pi-file'
}

function onDocumentGenerated() {
  loadDocuments()
}

function onDocumentUploaded() {
  loadDocuments()
}

// Lazy-load tabs on first visit
watch(activeTab, (tab) => {
  if (tab === 'activities' && !activities.value.length && !loadingActivities.value) loadActivities()
  if (tab === 'commercial-apps' && !commercialApps.value.length && !loadingCommercialApps.value) loadCommercialApps()
  if (tab === 'documents' && !documents.value.length && !loadingDocuments.value) loadDocuments()
  if (tab === 'financials' && !financialsLoaded.value && !loadingFinancials.value) loadFinancials()
  // quotes tab uses already-loaded client.value.policies (no separate load needed)
})

// Re-fetch when navigating between clients (Vue Router reuses the component instance)
watch(customerCode, () => {
  activities.value = []
  commercialApps.value = []
  documents.value = []
  void load()
})

// ── Data loading ────────────────────────────────────────────────────────────
async function load() {
  loading.value = true
  error.value = null
  try {
    client.value = await clientsApi.get(customerCode.value, ['policies', 'events'])
    // Save to recent clients for GlobalSearch history
    if (client.value) {
      const rec: import('@/utils/recentClients').RecentClientRecord = {
        customer_code: client.value.customer_code,
        name: client.value.name,
      }
      if (client.value.city) rec.city = client.value.city
      if (client.value.province) rec.province = client.value.province
      saveRecentClient(rec)
      setTabTitle(client.value.name)
    }
    // Pre-load activities in background
    loadActivities()
  } catch (e: unknown) {
    const msg = e instanceof Error ? e.message : 'Failed to load client'
    error.value = msg
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  // Honor ?tab= query param from GlobalSearch navigation
  const tabParam = route.query.tab
  if (typeof tabParam === 'string' && tabParam) {
    activeTab.value = tabParam
  }
  load()
  loadLinkedGoogleContact()
  loadMembers()
  loadRelationshipTypes()
  // Load active coverage schemas for the coverage dropdown menu
  listCoverageSchemas(true).then(schemas => { coverageSchemas.value = schemas }).catch(() => {})
})
</script>

