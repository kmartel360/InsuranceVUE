<template>
  <Dialog
    v-model:visible="internalVisible"
    :header="
      step === 1
        ? `Link '${contact?.display_name || 'Contact'}' to a Client`
        : 'Review Data Before Linking'
    "
    :style="{ width: step === 1 ? '720px' : '900px' }"
    modal
    :draggable="false"
  >
    <!-- ── STEP 1: Pick a client ─────────────────────────────────────────── -->
    <div v-if="step === 1" class="flex flex-col gap-5">
      <!-- Contact summary -->
      <div class="flex items-center gap-3 p-3 bg-surface-50 rounded-lg border border-surface-200">
        <Avatar
          :image="contact?.photo_url || undefined"
          :label="contact?.photo_url ? undefined : avatarInitials"
          shape="circle"
          size="large"
          class="!bg-primary/10 !text-primary font-bold shrink-0"
        />
        <div class="min-w-0">
          <p class="text-sm font-semibold text-surface-900 m-0">
            {{ contact?.display_name || "(no name)" }}
          </p>
          <p v-if="contact?.organization" class="text-xs text-surface-500 m-0 mt-0.5">
            {{ contact.organization }}
          </p>
          <p v-if="contact?.emails?.length" class="text-xs text-surface-500 m-0">
            {{ contact.emails[0].value }}
          </p>
          <p v-if="contact?.phone_numbers?.length" class="text-xs text-surface-500 m-0">
            {{ contact.phone_numbers[0].value }}
          </p>
        </div>
      </div>

      <!-- Manual client search -->
      <div>
        <label class="block text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1">
          Search &amp; Link Manually
        </label>
        <AutoComplete
          v-model="manualSearch"
          :suggestions="clientSuggestions"
          option-label="name"
          placeholder="Type client name or code…"
          class="w-full"
          force-selection
          @complete="searchClients"
          @item-select="onManualSelect"
        >
          <template #option="{ option }">
            <div class="flex flex-col py-0.5">
              <span class="text-sm font-semibold text-surface-900">{{ option.name }}</span>
              <span class="text-xs text-surface-500">
                {{ option.customer_code }}
                <span v-if="option.email"> · {{ option.email }}</span>
              </span>
            </div>
          </template>
        </AutoComplete>
      </div>

      <!-- Fuzzy candidates -->
      <div>
        <div class="flex items-center justify-between mb-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider"
            >Suggested Matches</label
          >
          <Button
            icon="pi pi-refresh"
            text
            size="small"
            :loading="matchLoading"
            v-tooltip.top="'Refresh'"
            @click="loadMatches"
          />
        </div>
        <div v-if="matchLoading" class="flex justify-center py-8">
          <ProgressSpinner style="width: 30px; height: 30px" />
        </div>
        <DataTable v-else :value="matchCandidates" size="small" class="text-xs">
          <template #empty>
            <p class="text-center text-surface-400 py-5 text-sm">
              No close matches found — use the search above
            </p>
          </template>
          <Column header="Client" style="min-width: 160px">
            <template #body="{ data }">
              <div class="font-semibold text-surface-900">{{ data.name }}</div>
              <div v-if="data.company_name" class="text-surface-500">{{ data.company_name }}</div>
              <div class="text-surface-400">{{ data.customer_code }}</div>
            </template>
          </Column>
          <Column header="Email" style="min-width: 150px">
            <template #body="{ data }">
              <span class="text-surface-700">{{ data.email || "—" }}</span>
            </template>
          </Column>
          <Column header="Phone" style="min-width: 110px">
            <template #body="{ data }">
              <span class="text-surface-700">{{ data.phone || "—" }}</span>
            </template>
          </Column>
          <Column header="Score" style="width: 120px">
            <template #body="{ data }">
              <div class="flex items-center gap-1.5">
                <div class="h-1.5 flex-1 bg-surface-200 rounded-full overflow-hidden">
                  <div
                    class="h-full rounded-full"
                    :class="scoreBarColor(data.score)"
                    :style="{ width: `${Math.round(data.score * 100)}%` }"
                  />
                </div>
                <span class="text-surface-700 font-semibold shrink-0"
                  >{{ Math.round(data.score * 100) }}%</span
                >
              </div>
              <div class="text-surface-400 mt-0.5">{{ data.reasons.join(" · ") }}</div>
            </template>
          </Column>
          <Column style="width: 90px">
            <template #body="{ data }">
              <Button
                label="Select"
                size="small"
                severity="primary"
                :outlined="chosenCandidate?.customer_code !== data.customer_code"
                @click="selectCandidate(data)"
              />
            </template>
          </Column>
        </DataTable>
      </div>

      <!-- Member picker — shows once a client is chosen -->
      <Transition name="fade">
        <div v-if="chosenCandidate" class="flex flex-col gap-2">
          <label class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
            Link to Member
            <span v-if="membersLoading" class="ml-1 text-surface-400 normal-case font-normal"
              >Loading…</span
            >
          </label>
          <div v-if="!membersLoading && !clientMembers.length" class="text-xs text-surface-400">
            No members found for this account — Google contact will be linked to the account only.
          </div>
          <div v-else-if="!membersLoading" class="flex flex-wrap gap-2">
            <button
              v-for="m in clientMembers"
              :key="m.id"
              type="button"
              class="px-3 py-1.5 rounded-full border text-xs font-semibold transition-colors"
              :class="
                chosenMember?.id === m.id
                  ? 'bg-primary text-white border-primary'
                  : 'bg-surface-50 text-surface-700 border-surface-200 hover:border-primary/60'
              "
              @click="chosenMember = m"
            >
              {{ m.first_name }}{{ m.last_name ? " " + m.last_name : "" }}
              <span v-if="m.is_primary" class="opacity-60 ml-1">(primary)</span>
            </button>
            <button
              type="button"
              class="px-3 py-1.5 rounded-full border text-xs font-semibold transition-colors"
              :class="
                chosenMember === null
                  ? 'bg-primary text-white border-primary'
                  : 'bg-surface-50 text-surface-500 border-surface-200 hover:border-primary/60'
              "
              @click="chosenMember = null"
            >
              None
            </button>
          </div>
        </div>
      </Transition>
    </div>

    <!-- ── STEP 2: Review data ────────────────────────────────────────────── -->
    <div v-else-if="step === 2">
      <div v-if="loadingClient" class="flex justify-center items-center py-16">
        <ProgressSpinner style="width: 36px; height: 36px" />
      </div>
      <div v-else class="flex flex-col gap-5">
        <!-- Column header badges -->
        <div class="grid grid-cols-[1fr_48px_1fr] gap-3">
          <div
            class="flex items-center gap-2.5 px-3 py-2.5 bg-surface-50 border border-surface-200 rounded-lg"
          >
            <i class="pi pi-database text-surface-500 text-base" />
            <div>
              <div class="text-xs font-semibold text-surface-700">App Client</div>
              <div class="text-xs text-surface-400">
                {{ chosenCandidate?.customer_code }} · {{ chosenCandidate?.customer_type }}
              </div>
            </div>
          </div>
          <div />
          <div
            class="flex items-center gap-2.5 px-3 py-2.5 bg-blue-50 border border-blue-200 rounded-lg"
          >
            <i class="pi pi-google text-blue-500 text-base" />
            <div>
              <div class="text-xs font-semibold text-blue-700">Google Contact</div>
              <div class="text-xs text-blue-400 truncate">{{ contact?.display_name }}</div>
            </div>
          </div>
        </div>

        <!-- Name section -->
        <div class="flex flex-col gap-2.5">
          <div class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
            {{ isCommercial ? "Company &amp; Contact Person" : "Name" }}
          </div>

          <!-- Commercial: Company ↔ Organization -->
          <div v-if="isCommercial" class="grid grid-cols-[1fr_48px_1fr] gap-3 items-end">
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Company Name</label
              >
              <InputText
                v-model="appForm.company_name"
                class="w-full"
                size="small"
                :class="diffClass(appForm.company_name, googleForm.organization)"
              />
            </div>
            <div class="flex flex-col gap-1 items-center pb-0.5">
              <Button
                icon="pi pi-arrow-left"
                text
                rounded
                size="small"
                v-tooltip.top="'Copy from Google'"
                @click="appForm.company_name = googleForm.organization"
              />
              <Button
                icon="pi pi-arrow-right"
                text
                rounded
                size="small"
                v-tooltip.top="'Copy to Google'"
                @click="googleForm.organization = appForm.company_name"
              />
            </div>
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Organization</label
              >
              <InputText
                v-model="googleForm.organization"
                class="w-full"
                size="small"
                :class="diffClass(appForm.company_name, googleForm.organization)"
              />
            </div>
          </div>

          <!-- First Name -->
          <div class="grid grid-cols-[1fr_48px_1fr] gap-3 items-end">
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >
                {{ isCommercial ? "Contact First Name" : "First Name" }}
              </label>
              <InputText
                v-model="appForm.first_name"
                class="w-full"
                size="small"
                :class="diffClass(appForm.first_name, googleForm.given_name)"
              />
            </div>
            <div class="flex flex-col gap-1 items-center pb-0.5">
              <Button
                icon="pi pi-arrow-left"
                text
                rounded
                size="small"
                v-tooltip.top="'Copy from Google'"
                @click="appForm.first_name = googleForm.given_name"
              />
              <Button
                icon="pi pi-arrow-right"
                text
                rounded
                size="small"
                v-tooltip.top="'Copy to Google'"
                @click="googleForm.given_name = appForm.first_name"
              />
            </div>
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >First Name (Given)</label
              >
              <InputText
                v-model="googleForm.given_name"
                class="w-full"
                size="small"
                :class="diffClass(appForm.first_name, googleForm.given_name)"
              />
            </div>
          </div>

          <!-- Last Name -->
          <div class="grid grid-cols-[1fr_48px_1fr] gap-3 items-end">
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >
                {{ isCommercial ? "Contact Last Name" : "Last Name" }}
              </label>
              <InputText
                v-model="appForm.last_name"
                class="w-full"
                size="small"
                :class="diffClass(appForm.last_name, googleForm.family_name)"
              />
            </div>
            <div class="flex flex-col gap-1 items-center pb-0.5">
              <Button
                icon="pi pi-arrow-left"
                text
                rounded
                size="small"
                v-tooltip.top="'Copy from Google'"
                @click="appForm.last_name = googleForm.family_name"
              />
              <Button
                icon="pi pi-arrow-right"
                text
                rounded
                size="small"
                v-tooltip.top="'Copy to Google'"
                @click="googleForm.family_name = appForm.last_name"
              />
            </div>
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Last Name (Family)</label
              >
              <InputText
                v-model="googleForm.family_name"
                class="w-full"
                size="small"
                :class="diffClass(appForm.last_name, googleForm.family_name)"
              />
            </div>
          </div>
        </div>

        <Divider class="my-0" />

        <!-- Emails -->
        <div class="flex flex-col gap-2.5">
          <div class="flex items-center justify-between">
            <div class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
              Emails
            </div>
            <div class="flex gap-1">
              <Button
                label="← Use Google"
                size="small"
                text
                severity="secondary"
                @click="copyGoogleEmailsToApp"
              />
              <Button
                label="Use App →"
                size="small"
                text
                severity="secondary"
                @click="copyAppEmailsToGoogle"
              />
            </div>
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div class="border border-surface-200 rounded-lg p-3 flex flex-col gap-2">
              <div class="text-xs font-semibold text-surface-400 uppercase tracking-wider">
                App Emails
              </div>
              <div v-for="(e, i) in appForm.emails" :key="i" class="flex gap-2 items-center">
                <InputText
                  v-model="e.type"
                  class="w-28 shrink-0"
                  size="small"
                  placeholder="personal"
                />
                <InputText
                  v-model="e.email"
                  class="flex-1"
                  size="small"
                  placeholder="email address"
                />
                <Button
                  icon="pi pi-times"
                  text
                  rounded
                  size="small"
                  severity="danger"
                  @click="appForm.emails.splice(i, 1)"
                />
              </div>
              <Button
                label="Add Email"
                icon="pi pi-plus"
                text
                size="small"
                class="self-start"
                @click="appForm.emails.push({ type: 'personal', email: '' })"
              />
            </div>
            <div class="border border-blue-200 rounded-lg p-3 flex flex-col gap-2">
              <div class="text-xs font-semibold text-blue-400 uppercase tracking-wider">
                Google Emails
              </div>
              <div v-for="(e, i) in googleForm.emails" :key="i" class="flex gap-2 items-center">
                <InputText
                  v-model="e.type"
                  class="w-28 shrink-0"
                  size="small"
                  placeholder="home/work"
                />
                <InputText
                  v-model="e.value"
                  class="flex-1"
                  size="small"
                  placeholder="email address"
                />
                <Button
                  icon="pi pi-times"
                  text
                  rounded
                  size="small"
                  severity="danger"
                  @click="googleForm.emails.splice(i, 1)"
                />
              </div>
              <Button
                label="Add Email"
                icon="pi pi-plus"
                text
                size="small"
                class="self-start"
                @click="googleForm.emails.push({ type: 'home', value: '' })"
              />
            </div>
          </div>
        </div>

        <Divider class="my-0" />

        <!-- Phones -->
        <div class="flex flex-col gap-2.5">
          <div class="flex items-center justify-between">
            <div class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
              Phones
            </div>
            <div class="flex gap-1">
              <Button
                label="← Use Google"
                size="small"
                text
                severity="secondary"
                @click="copyGooglePhonesToApp"
              />
              <Button
                label="Use App →"
                size="small"
                text
                severity="secondary"
                @click="copyAppPhonesToGoogle"
              />
            </div>
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div class="border border-surface-200 rounded-lg p-3 flex flex-col gap-2">
              <div class="text-xs font-semibold text-surface-400 uppercase tracking-wider">
                App Phones
              </div>
              <div v-for="(p, i) in appForm.phones" :key="i" class="flex gap-2 items-center">
                <InputText
                  v-model="p.type"
                  class="w-28 shrink-0"
                  size="small"
                  placeholder="mobile"
                />
                <InputText
                  v-model="p.number"
                  class="flex-1"
                  size="small"
                  placeholder="phone number"
                />
                <Button
                  icon="pi pi-times"
                  text
                  rounded
                  size="small"
                  severity="danger"
                  @click="appForm.phones.splice(i, 1)"
                />
              </div>
              <Button
                label="Add Phone"
                icon="pi pi-plus"
                text
                size="small"
                class="self-start"
                @click="appForm.phones.push({ type: 'mobile', number: '' })"
              />
            </div>
            <div class="border border-blue-200 rounded-lg p-3 flex flex-col gap-2">
              <div class="text-xs font-semibold text-blue-400 uppercase tracking-wider">
                Google Phones
              </div>
              <div v-for="(p, i) in googleForm.phones" :key="i" class="flex gap-2 items-center">
                <InputText
                  v-model="p.type"
                  class="w-28 shrink-0"
                  size="small"
                  placeholder="mobile/home"
                />
                <InputText
                  v-model="p.value"
                  class="flex-1"
                  size="small"
                  placeholder="phone number"
                />
                <Button
                  icon="pi pi-times"
                  text
                  rounded
                  size="small"
                  severity="danger"
                  @click="googleForm.phones.splice(i, 1)"
                />
              </div>
              <Button
                label="Add Phone"
                icon="pi pi-plus"
                text
                size="small"
                class="self-start"
                @click="googleForm.phones.push({ type: 'mobile', value: '' })"
              />
            </div>
          </div>
        </div>
      </div>

      <Divider class="my-0" />

      <!-- ── Date of Birth ────────────────────────────────────────────────── -->
      <div class="flex flex-col gap-2.5">
        <div class="text-xs font-semibold text-surface-500 uppercase tracking-wider">
          Date of Birth
        </div>
        <div class="grid grid-cols-[1fr_48px_1fr] gap-3 items-end">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >App DOB</label
            >
            <InputText
              v-model="appForm.dob"
              class="w-full"
              size="small"
              placeholder="YYYY-MM-DD"
              :class="diffClass(appForm.dob, googleForm.dob)"
            />
          </div>
          <div class="flex flex-col gap-1 items-center pb-0.5">
            <Button
              icon="pi pi-arrow-left"
              text
              rounded
              size="small"
              v-tooltip.top="'Copy from Google'"
              @click="appForm.dob = googleForm.dob"
            />
            <Button
              icon="pi pi-arrow-right"
              text
              rounded
              size="small"
              v-tooltip.top="'Copy to Google'"
              @click="googleForm.dob = appForm.dob"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Google DOB</label
            >
            <InputText
              v-model="googleForm.dob"
              class="w-full"
              size="small"
              placeholder="YYYY-MM-DD"
              :class="diffClass(appForm.dob, googleForm.dob)"
            />
          </div>
        </div>
      </div>

      <Divider class="my-0" />

      <!-- ── Address ────────────────────────────────────────────────────── -->
      <div class="flex flex-col gap-2.5">
        <div class="flex items-center justify-between">
          <div class="text-xs font-semibold text-surface-500 uppercase tracking-wider">Address</div>
          <div class="flex gap-1">
            <Button
              label="← Use Google"
              size="small"
              text
              severity="secondary"
              @click="copyGoogleAddressToApp"
            />
            <Button
              label="Use App →"
              size="small"
              text
              severity="secondary"
              @click="copyAppAddressToGoogle"
            />
          </div>
        </div>
        <!-- Street -->
        <div class="grid grid-cols-[1fr_48px_1fr] gap-3 items-end">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Street Address</label
            >
            <InputText
              v-model="appForm.address1"
              class="w-full"
              size="small"
              :class="diffClass(appForm.address1, googleForm.address1)"
            />
          </div>
          <div class="flex flex-col gap-1 items-center pb-0.5">
            <Button
              icon="pi pi-arrow-left"
              text
              rounded
              size="small"
              v-tooltip.top="'Copy from Google'"
              @click="appForm.address1 = googleForm.address1"
            />
            <Button
              icon="pi pi-arrow-right"
              text
              rounded
              size="small"
              v-tooltip.top="'Copy to Google'"
              @click="googleForm.address1 = appForm.address1"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >Street Address</label
            >
            <InputText
              v-model="googleForm.address1"
              class="w-full"
              size="small"
              :class="diffClass(appForm.address1, googleForm.address1)"
            />
          </div>
        </div>
        <!-- City -->
        <div class="grid grid-cols-[1fr_48px_1fr] gap-3 items-end">
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >City</label
            >
            <InputText
              v-model="appForm.city"
              class="w-full"
              size="small"
              :class="diffClass(appForm.city, googleForm.city)"
            />
          </div>
          <div class="flex flex-col gap-1 items-center pb-0.5">
            <Button
              icon="pi pi-arrow-left"
              text
              rounded
              size="small"
              v-tooltip.top="'Copy from Google'"
              @click="appForm.city = googleForm.city"
            />
            <Button
              icon="pi pi-arrow-right"
              text
              rounded
              size="small"
              v-tooltip.top="'Copy to Google'"
              @click="googleForm.city = appForm.city"
            />
          </div>
          <div>
            <label
              class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
              >City</label
            >
            <InputText
              v-model="googleForm.city"
              class="w-full"
              size="small"
              :class="diffClass(appForm.city, googleForm.city)"
            />
          </div>
        </div>
        <!-- Province + Postal -->
        <div class="grid grid-cols-[1fr_48px_1fr] gap-3 items-end">
          <div class="grid grid-cols-2 gap-2">
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Province</label
              >
              <InputText
                v-model="appForm.province"
                class="w-full"
                size="small"
                :class="diffClass(appForm.province, googleForm.province)"
              />
            </div>
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Postal Code</label
              >
              <InputText
                v-model="appForm.postal_code"
                class="w-full"
                size="small"
                :class="diffClass(appForm.postal_code, googleForm.postal_code)"
              />
            </div>
          </div>
          <div class="flex flex-col gap-1 items-center pb-0.5">
            <Button
              icon="pi pi-arrow-left"
              text
              rounded
              size="small"
              v-tooltip.top="'Copy prov/postal from Google'"
              @click="
                appForm.province = googleForm.province;
                appForm.postal_code = googleForm.postal_code;
              "
            />
            <Button
              icon="pi pi-arrow-right"
              text
              rounded
              size="small"
              v-tooltip.top="'Copy prov/postal to Google'"
              @click="
                googleForm.province = appForm.province;
                googleForm.postal_code = appForm.postal_code;
              "
            />
          </div>
          <div class="grid grid-cols-2 gap-2">
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Region / Province</label
              >
              <InputText
                v-model="googleForm.province"
                class="w-full"
                size="small"
                :class="diffClass(appForm.province, googleForm.province)"
              />
            </div>
            <div>
              <label
                class="text-xs font-semibold text-surface-500 uppercase tracking-wider mb-1 block"
                >Postal Code</label
              >
              <InputText
                v-model="googleForm.postal_code"
                class="w-full"
                size="small"
                :class="diffClass(appForm.postal_code, googleForm.postal_code)"
              />
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ── Footer ─────────────────────────────────────────────────────────── -->
    <template #footer>
      <!-- Step 1 footer -->
      <div v-if="step === 1" class="flex items-center justify-between w-full">
        <Button label="Cancel" severity="secondary" outlined @click="close" />
        <div class="flex gap-2">
          <Button
            label="Link Only"
            icon="pi pi-link"
            severity="secondary"
            outlined
            :disabled="!chosenCandidate"
            :loading="saving"
            @click="linkOnly"
          />
          <Button
            label="Next: Review Data →"
            icon="pi pi-arrow-right"
            icon-pos="right"
            :disabled="!chosenCandidate"
            :loading="loadingClient"
            @click="proceedToStep2"
          />
        </div>
      </div>

      <!-- Step 2 footer -->
      <div v-else-if="step === 2" class="flex items-center justify-between w-full">
        <Button label="← Back" severity="secondary" outlined @click="step = 1" :disabled="saving" />
        <div class="flex gap-2">
          <Button
            label="Link &amp; Update App"
            icon="pi pi-database"
            severity="secondary"
            outlined
            :loading="saving"
            @click="linkAndSync('app')"
          />
          <Button
            label="Link &amp; Update Google"
            icon="pi pi-google"
            severity="info"
            outlined
            :loading="saving"
            @click="linkAndSync('google')"
          />
          <Button
            label="Link &amp; Sync Both"
            icon="pi pi-check"
            :loading="saving"
            @click="linkAndSync('both')"
          />
        </div>
      </div>
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { useToast } from "primevue/usetoast";
import ProgressSpinner from "primevue/progressspinner";
import Divider from "primevue/divider";
import Avatar from "primevue/avatar";
import AutoComplete from "primevue/autocomplete";
import DataTable from "primevue/datatable";
import Column from "primevue/column";
import {
  googleContactsApi,
  type GoogleContact,
  type ContactMatchCandidate,
  type SyncUpdatePayload,
} from "@/services/googleContactsApi";
import { clientsApi, type Client, type AccountMember } from "@/services/clientsApi";
import { api } from "@/services/api";

// ── Props / emits ─────────────────────────────────────────────────────────────
const props = defineProps<{
  modelValue: boolean;
  contact: GoogleContact | null;
}>();

const emit = defineEmits<{
  (e: "update:modelValue", val: boolean): void;
  (e: "linked", contact: GoogleContact): void;
}>();

const toast = useToast();

const internalVisible = computed({
  get: () => props.modelValue,
  set: (v) => emit("update:modelValue", v),
});

// ── Wizard state ──────────────────────────────────────────────────────────────
const step = ref<1 | 2>(1);
const matchLoading = ref(false);
const loadingClient = ref(false);
const saving = ref(false);

const matchCandidates = ref<ContactMatchCandidate[]>([]);
const chosenCandidate = ref<ContactMatchCandidate | null>(null);
const fullClient = ref<Client | null>(null);

const manualSearch = ref<any>(null);
const clientSuggestions = ref<any[]>([]);

// ── Member picker (shown after client is chosen in step 1) ────────────────────
const clientMembers = ref<AccountMember[]>([]);
const chosenMember = ref<AccountMember | null>(null);
const membersLoading = ref(false);

async function loadMembersForClient(customerCode: string) {
  membersLoading.value = true;
  chosenMember.value = null;
  clientMembers.value = [];
  try {
    const members = await clientsApi.listMembers(customerCode);
    clientMembers.value = members;
    // Auto-select the primary member if there is one
    chosenMember.value = members.find((m) => m.is_primary) ?? members[0] ?? null;
  } catch {
    /* non-critical */
  } finally {
    membersLoading.value = false;
  }
}

// ── Forms ─────────────────────────────────────────────────────────────────────
interface AppForm {
  first_name: string;
  last_name: string;
  company_name: string;
  contact: string;
  dob: string;
  emails: { type: string; email: string }[];
  phones: { type: string; number: string }[];
  address1: string;
  city: string;
  province: string;
  postal_code: string;
}
interface GoogleForm {
  given_name: string;
  family_name: string;
  organization: string;
  dob: string;
  emails: { value: string; type: string }[];
  phones: { value: string; type: string }[];
  address1: string;
  city: string;
  province: string;
  postal_code: string;
}

const appForm = ref<AppForm>({
  first_name: "",
  last_name: "",
  company_name: "",
  contact: "",
  dob: "",
  emails: [],
  phones: [],
  address1: "",
  city: "",
  province: "",
  postal_code: "",
});
const googleForm = ref<GoogleForm>({
  given_name: "",
  family_name: "",
  organization: "",
  dob: "",
  emails: [],
  phones: [],
  address1: "",
  city: "",
  province: "",
  postal_code: "",
});

const isCommercial = computed(() => chosenCandidate.value?.customer_type === "commercial");

const avatarInitials = computed(() => {
  const c = props.contact;
  if (!c) return "?";
  if (c.given_name && c.family_name) return (c.given_name[0] + c.family_name[0]).toUpperCase();
  if (c.display_name) return c.display_name.slice(0, 2).toUpperCase();
  return "?";
});

// ── Open: reset and load candidates ──────────────────────────────────────────
watch(
  () => props.modelValue,
  async (open) => {
    if (open && props.contact) {
      step.value = 1;
      chosenCandidate.value = null;
      fullClient.value = null;
      manualSearch.value = null;
      matchCandidates.value = [];
      clientMembers.value = [];
      chosenMember.value = null;
      await loadMatches();
    }
  },
);

async function loadMatches() {
  if (!props.contact) return;
  matchLoading.value = true;
  try {
    const r = await googleContactsApi.getMatches(props.contact.id);
    matchCandidates.value = r.data.data;
    // Auto-select the top candidate if score is strong
    if (matchCandidates.value.length && matchCandidates.value[0].score >= 0.85) {
      chosenCandidate.value = matchCandidates.value[0];
    }
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not load match candidates",
      life: 3000,
    });
  } finally {
    matchLoading.value = false;
  }
}

// ── Client search (manual) ────────────────────────────────────────────────────
async function searchClients(event: { query: string }) {
  if (!event.query || event.query.length < 2) {
    clientSuggestions.value = [];
    return;
  }
  try {
    const r = await api.get("/clients/search", { params: { q: event.query, limit: 20 } });
    clientSuggestions.value = Array.isArray(r.data) ? r.data : r.data.data || [];
  } catch {
    clientSuggestions.value = [];
  }
}

function onManualSelect(event: { value: any }) {
  const c = event.value;
  chosenCandidate.value = {
    customer_code: c.customer_code,
    name: c.name,
    company_name: c.company_name,
    email: c.email,
    phone: c.phone,
    customer_type: c.customer_type,
    score: 0,
    reasons: [],
  };
  loadMembersForClient(c.customer_code);
}

function selectCandidate(c: ContactMatchCandidate) {
  chosenCandidate.value = c;
  manualSearch.value = null;
  loadMembersForClient(c.customer_code);
}

// ── Step 2: fetch full client + populate forms ────────────────────────────────
async function proceedToStep2() {
  if (!chosenCandidate.value) return;
  loadingClient.value = true;
  step.value = 2;
  try {
    fullClient.value = await clientsApi.get(chosenCandidate.value.customer_code);
    // Also ensure members are loaded (in case user skipped auto-load)
    if (!clientMembers.value.length)
      await loadMembersForClient(chosenCandidate.value.customer_code);
    populateForms();
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Could not load client data",
      life: 3000,
    });
    step.value = 1;
  } finally {
    loadingClient.value = false;
  }
}

function populateForms() {
  const c = fullClient.value;
  const g = props.contact;
  if (!c || !g) return;
  // If there's a chosen member, use their data as the app name/contact fields
  const m = chosenMember.value;
  appForm.value = {
    first_name: m?.first_name ?? "",
    last_name: m?.last_name ?? "",
    company_name: c.customer_type === "commercial" ? (c.name ?? "") : "",
    contact: c.contact ?? "",
    dob: m?.dob ? String(m.dob) : "",
    emails: (c.emails || []).map((e) => ({ type: e.type || "personal", email: e.email || "" })),
    phones: (c.phones || []).map((p) => ({ type: p.type || "mobile", number: p.number || "" })),
    address1: c.address1 ?? "",
    city: c.city ?? "",
    province: c.province ?? "",
    postal_code: c.postal_code ?? "",
  };
  googleForm.value = {
    given_name: g.given_name ?? "",
    family_name: g.family_name ?? "",
    organization: g.organization ?? "",
    dob: (g as any).google_dob ?? "",
    emails: (g.emails || []).map((e) => ({ value: e.value || "", type: e.type || "" })),
    phones: (g.phone_numbers || []).map((p) => ({ value: p.value || "", type: p.type || "" })),
    address1: g.google_address1 ?? "",
    city: g.google_city ?? "",
    province: g.google_province ?? "",
    postal_code: g.google_postal_code ?? "",
  };
}

// ── Diff highlighting ─────────────────────────────────────────────────────────
function norm(s: string | null | undefined) {
  return (s ?? "").trim().toLowerCase();
}
function diffClass(a: string | null | undefined, b: string | null | undefined) {
  return norm(a) !== norm(b) ? "field-mismatch" : "";
}

// ── Array copy helpers ────────────────────────────────────────────────────────
function copyGoogleEmailsToApp() {
  appForm.value.emails = googleForm.value.emails.map((e) => ({
    type: e.type || "personal",
    email: e.value || "",
  }));
}
function copyAppEmailsToGoogle() {
  googleForm.value.emails = appForm.value.emails.map((e) => ({
    value: e.email || "",
    type: e.type || "home",
  }));
}
function copyGooglePhonesToApp() {
  appForm.value.phones = googleForm.value.phones.map((p) => ({
    type: p.type || "mobile",
    number: p.value || "",
  }));
}
function copyAppPhonesToGoogle() {
  googleForm.value.phones = appForm.value.phones.map((p) => ({
    value: p.number || "",
    type: p.type || "mobile",
  }));
}

function copyGoogleAddressToApp() {
  appForm.value.address1 = googleForm.value.address1;
  appForm.value.city = googleForm.value.city;
  appForm.value.province = googleForm.value.province;
  appForm.value.postal_code = googleForm.value.postal_code;
}
function copyAppAddressToGoogle() {
  googleForm.value.address1 = appForm.value.address1;
  googleForm.value.city = appForm.value.city;
  googleForm.value.province = appForm.value.province;
  googleForm.value.postal_code = appForm.value.postal_code;
}

// ── Save: Link Only ───────────────────────────────────────────────────────────
async function linkOnly() {
  if (!props.contact || !chosenCandidate.value) return;
  saving.value = true;
  try {
    const r = await googleContactsApi.approve(
      props.contact.id,
      chosenCandidate.value.customer_code,
      chosenMember.value?.id,
    );
    toast.add({
      severity: "success",
      summary: "Linked",
      detail: `Contact linked to ${chosenCandidate.value.name}`,
      life: 3000,
    });
    emit("linked", r.data.data);
    close();
  } catch {
    toast.add({
      severity: "error",
      summary: "Error",
      detail: "Failed to link contact",
      life: 3000,
    });
  } finally {
    saving.value = false;
  }
}

// ── Save: Link + Sync ─────────────────────────────────────────────────────────
async function linkAndSync(target: "app" | "google" | "both") {
  if (!props.contact || !chosenCandidate.value) return;
  saving.value = true;
  try {
    // 1. Approve the link
    await googleContactsApi.approve(
      props.contact.id,
      chosenCandidate.value.customer_code,
      chosenMember.value?.id,
    );

    // 2. Sync data in the chosen direction
    const payload: SyncUpdatePayload = {
      update_app: target === "app" || target === "both",
      update_google: target === "google" || target === "both",
      app: {
        first_name: appForm.value.first_name || null,
        last_name: appForm.value.last_name || null,
        company_name: appForm.value.company_name || null,
        contact: appForm.value.contact || null,
        dob: appForm.value.dob || null,
        emails: appForm.value.emails.filter((e) => e.email),
        phones: appForm.value.phones.filter((p) => p.number),
        address1: appForm.value.address1 || null,
        city: appForm.value.city || null,
        province: appForm.value.province || null,
        postal_code: appForm.value.postal_code || null,
      },
      google: {
        given_name: googleForm.value.given_name || null,
        family_name: googleForm.value.family_name || null,
        organization: googleForm.value.organization || null,
        emails: googleForm.value.emails.filter((e) => e.value),
        phones: googleForm.value.phones.filter((p) => p.value),
        address1: googleForm.value.address1 || null,
        city: googleForm.value.city || null,
        province: googleForm.value.province || null,
        postal_code: googleForm.value.postal_code || null,
      },
    };

    const syncResult = await googleContactsApi.syncUpdate(props.contact.id, payload);
    const { app_updated, google_updated } = syncResult.data.data;

    const detail =
      app_updated && google_updated
        ? "App & Google updated"
        : app_updated
          ? "App client updated"
          : google_updated
            ? "Google contact updated"
            : "Contact linked";

    toast.add({ severity: "success", summary: "Linked & Synced", detail, life: 3000 });
    emit("linked", syncResult.data.data.contact);
    close();
  } catch (err: unknown) {
    const errData = (err as { response?: { data?: { error?: string; message?: string } } })
      ?.response?.data;
    if (errData?.error === "INSUFFICIENT_SCOPE" || errData?.error === "REAUTH_REQUIRED") {
      toast.add({
        severity: "warn",
        summary: "Google Re-authorization Required",
        detail: "Please disconnect and reconnect your Google account to enable contact write-back.",
        life: 8000,
      });
    } else {
      toast.add({
        severity: "error",
        summary: "Error",
        detail: errData?.message || "Failed to link/sync contact",
        life: 4000,
      });
    }
  } finally {
    saving.value = false;
  }
}

// ── Helpers ───────────────────────────────────────────────────────────────────
function scoreBarColor(score: number) {
  if (score >= 0.85) return "bg-emerald-500";
  if (score >= 0.65) return "bg-yellow-400";
  return "bg-orange-400";
}

function close() {
  emit("update:modelValue", false);
}
</script>
