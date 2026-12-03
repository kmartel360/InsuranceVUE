<template>
  <div class="mx-auto max-w-6xl space-y-4">
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="min-w-0">
        <RouterLink
          to="/prospects"
          class="mb-2 inline-flex items-center gap-1.5 text-xs font-semibold text-surface-600 no-underline hover:text-surface-900 hover:underline"
        >
          <i class="pi pi-arrow-left text-[11px]" /> Prospects
        </RouterLink>
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">
          Import a quote PDF
        </h2>
        <p class="m-0 mt-0.5 text-sm text-surface-500">
          Create or select an account, resolve the named insured and any Auto drivers, then save a
          rewrite quote.
        </p>
      </div>
    </header>

    <Message v-if="errorMessage" severity="error" :closable="false">
      {{ errorMessage }}
    </Message>

    <section v-if="!hasPreview" class="im-panel max-w-3xl space-y-4 p-4">
      <div>
        <label
          for="quote-import-type"
          class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >Quote type</label
        >
        <Select
          id="quote-import-type"
          v-model="coverageType"
          :options="quoteTypes"
          option-label="label"
          option-value="value"
          :disabled="parsing"
          size="small"
          class="w-full"
        />
      </div>
      <label
        for="auto-quote-pdf"
        class="block cursor-pointer rounded-[2px] border-2 border-dashed p-8 text-center transition-colors"
        :class="
          isDragging
            ? 'border-primary bg-surface-100'
            : 'border-surface-300 bg-surface-50 hover:border-primary/60'
        "
        @dragover.prevent="isDragging = true"
        @dragleave.prevent="isDragging = false"
        @drop.prevent="onDrop"
      >
        <input
          ref="fileInput"
          id="auto-quote-pdf"
          type="file"
          accept=".pdf,application/pdf"
          class="hidden"
          @change="onFileInput"
        />
        <i
          class="pi mb-3 block text-4xl"
          :class="isDragging ? 'pi-cloud-upload text-primary' : 'pi-file-pdf text-surface-400'"
        />
        <p class="m-0 text-sm font-semibold text-surface-900">
          {{
            isDragging
              ? "Drop the PDF to continue"
              : `Choose an ${coverageType === "auto" ? "Auto" : "Home"} quote PDF`
          }}
        </p>
        <p class="m-0 mt-1 text-sm text-surface-600">or drag and drop it here</p>
        <p class="m-0 mt-4 text-xs text-surface-500">
          Auto and Home imports use the rewrite PDF parsers. Review extracted details before saving.
        </p>
      </label>
      <div
        v-if="parsing"
        class="flex items-center justify-center gap-2 text-sm text-surface-600"
      >
        <i class="pi pi-spin pi-spinner" /> Reading quote details…
      </div>
    </section>

    <div v-else class="space-y-4">
      <Message v-if="previewWarnings.length" severity="warn" :closable="false">
        <p class="mb-2 mt-0 font-semibold">Review the extracted information carefully.</p>
        <ul class="m-0 list-disc space-y-1 pl-5">
          <li v-for="warning in previewWarnings" :key="warning">{{ warning }}</li>
        </ul>
      </Message>

      <section class="im-panel overflow-hidden">
        <div class="im-panel-header">
          <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Account
          </h3>
        </div>
        <div class="p-4">
          <p class="m-0 mb-3 text-xs text-surface-500">
            Search before creating a new prospect to avoid duplicate accounts.
          </p>

          <div class="flex flex-col gap-2.5 sm:flex-row">
            <InputText
              v-model="accountQuery"
              aria-label="Search accounts"
              size="small"
              class="w-full"
              placeholder="Search by account name, phone, email, or customer code"
              @keydown.enter.prevent="searchAccounts"
            />
            <Button
              label="Search accounts"
              icon="pi pi-search"
              severity="secondary"
              outlined
              size="small"
              :loading="accountSearchLoading"
              :disabled="accountQuery.trim().length < 2"
              class="shrink-0"
              @click="searchAccounts"
            />
          </div>
          <p v-if="accountSearchError" class="mb-0 mt-2 text-xs text-red-600" role="alert">
            {{ accountSearchError }}
          </p>

          <div
            v-if="accountResults.length"
            class="mt-3 divide-y divide-surface-200 overflow-hidden rounded-[2px] border border-surface-200"
          >
            <button
              v-for="account in accountResults"
              :key="account.customer_code"
              type="button"
              class="flex w-full cursor-pointer items-start justify-between gap-4 border-none bg-surface-0 p-3 text-left transition-colors hover:bg-surface-50"
              :class="
                selectedAccount?.customer_code === account.customer_code ? 'bg-surface-100!' : ''
              "
              @click="selectAccount(account)"
            >
              <span class="min-w-0">
                <span class="block truncate text-sm font-semibold text-surface-900">{{
                  account.name
                }}</span>
                <span class="mt-0.5 block text-xs tabular-nums text-surface-600">
                  {{ account.customer_code }}<span v-if="account.city"> · {{ account.city }}</span>
                  <span v-if="account.phone"> · {{ account.phone }}</span>
                </span>
              </span>
              <i
                class="pi mt-1 shrink-0"
                :class="
                  selectedAccount?.customer_code === account.customer_code
                    ? 'pi-check-circle text-emerald-600'
                    : 'pi-angle-right text-surface-400'
                "
              />
            </button>
          </div>
          <p
            v-else-if="accountSearchDone && !accountSearchError"
            class="mb-0 mt-3 text-xs text-surface-600"
          >
            No matching accounts found. You can create a new prospect below.
          </p>

          <div v-if="accountMode === 'unselected'" class="mt-3">
            <Button
              label="Create a new prospect"
              icon="pi pi-user-plus"
              severity="secondary"
              outlined
              size="small"
              @click="accountMode = 'new'"
            />
          </div>
          <div class="mt-4 border-t border-surface-200 pt-4">
            <div
              v-if="accountMode === 'existing' && selectedAccount"
              class="flex flex-wrap items-center justify-between gap-3"
            >
              <div>
                <p class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                  Selected account
                </p>
                <p class="m-0 mt-1 text-sm font-semibold text-surface-900">
                  {{ selectedAccount.name }}
                  <span class="font-normal tabular-nums text-surface-600"
                    >({{ selectedAccount.customer_code }})</span
                  >
                </p>
              </div>
              <Button
                label="Use a new prospect instead"
                severity="secondary"
                text
                size="small"
                @click="switchToNewProspect"
              />
            </div>
            <div v-else-if="accountMode === 'new'" class="max-w-xl">
              <label
                for="prospect-account-name"
                class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >
                New prospect name
              </label>
              <InputText
                v-model="accountName"
                id="prospect-account-name"
                size="small"
                class="w-full"
                placeholder="Name from the quote"
                autocomplete="organization"
              />
              <p class="mb-0 mt-1 text-xs text-surface-500">
                The prospect and quote will be created together when you save.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section class="im-panel overflow-hidden">
        <div class="im-panel-header">
          <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            Named insured and drivers
          </h3>
        </div>
        <div class="p-4">
          <p class="m-0 mb-4 text-xs text-surface-500">
            Link each person to an existing Member or create a new Member. Every driver must be
            resolved.
          </p>

          <div class="space-y-4">
            <article
              v-for="person in people"
              :key="person.key"
              class="rounded-[2px] border border-surface-200 bg-surface-0 p-4"
            >
              <div class="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div class="flex flex-wrap items-center gap-2">
                    <h4 class="m-0 text-sm font-semibold text-surface-900">
                      {{ personTitle(person) }}
                    </h4>
                    <Tag v-if="person.isNamedInsured" severity="info" value="Named insured" />
                    <Tag
                      v-if="person.driverIndexes.length"
                      severity="secondary"
                      :value="driverLabel(person)"
                    />
                    <Tag
                      v-if="person.mode === 'existing' || person.mode === 'new'"
                      :severity="person.mode === 'existing' ? 'success' : 'info'"
                      :value="person.mode === 'existing' ? 'Existing Member' : 'New Member'"
                    />
                  </div>
                  <p class="m-0 mt-1 text-sm text-surface-600">
                    {{
                      person.mode === "existing"
                        ? memberDisplayName(person.selectedMember!)
                        : extractedName(person)
                    }}
                    <span v-if="person.dob" class="ml-1 tabular-nums">· DOB {{ person.dob }}</span>
                  </p>
                </div>
                <Button
                  v-if="person.mode !== 'unresolved'"
                  label="Change resolution"
                  severity="secondary"
                  text
                  size="small"
                  @click="resetPerson(person)"
                />
              </div>

              <div v-if="person.mode === 'unresolved'" class="mt-4">
                <div class="flex flex-col gap-2 sm:flex-row">
                  <InputText
                    v-model="person.searchQuery"
                    :aria-label="`Search Members for ${personTitle(person)}`"
                    size="small"
                    class="w-full"
                    placeholder="Search Members by name, email, or phone"
                    @keydown.enter.prevent="searchMembers(person)"
                  />
                  <Button
                    label="Find Member"
                    icon="pi pi-search"
                    severity="secondary"
                    outlined
                    size="small"
                    :loading="person.searching"
                    :disabled="person.searchQuery.trim().length < 2"
                    class="shrink-0"
                    @click="searchMembers(person)"
                  />
                  <Button
                    label="Create new"
                    icon="pi pi-user-plus"
                    severity="secondary"
                    outlined
                    size="small"
                    class="shrink-0"
                    @click="startNewMember(person)"
                  />
                </div>
                <p v-if="person.searchError" class="mb-0 mt-2 text-xs text-red-600" role="alert">
                  {{ person.searchError }}
                </p>
                <div
                  v-if="person.matches.length"
                  class="mt-3 divide-y divide-surface-200 overflow-hidden rounded-[2px] border border-surface-200"
                >
                  <button
                    v-for="member in person.matches"
                    :key="member.id"
                    type="button"
                    class="flex w-full cursor-pointer items-center justify-between gap-3 border-none bg-surface-0 p-3 text-left transition-colors hover:bg-surface-50"
                    @click="selectMember(person, member)"
                  >
                    <span>
                      <span class="block text-sm font-semibold text-surface-900">{{
                        memberDisplayName(member)
                      }}</span>
                      <span class="mt-0.5 block text-xs tabular-nums text-surface-600">
                        {{ member.member_type
                        }}<span v-if="member.dob"> · DOB {{ member.dob }}</span> ·
                        {{ member.accounts.length }} linked account{{
                          member.accounts.length === 1 ? "" : "s"
                        }}
                      </span>
                    </span>
                    <i class="pi pi-angle-right text-surface-400" />
                  </button>
                </div>
                <p
                  v-else-if="person.searchDone && !person.searchError"
                  class="mb-0 mt-2 text-xs text-surface-600"
                >
                  No matching Members found. Create a new Member if this person is not already in the
                  system.
                </p>
              </div>

              <div v-else-if="person.mode === 'new'" class="mt-4 grid gap-3 sm:grid-cols-3">
                <div>
                  <label
                    :for="`${person.key}-first-name`"
                    class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >First name</label
                  >
                  <InputText
                    :id="`${person.key}-first-name`"
                    v-model="person.firstName"
                    size="small"
                    class="w-full"
                    autocomplete="given-name"
                  />
                </div>
                <div>
                  <label
                    :for="`${person.key}-last-name`"
                    class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >Last name</label
                  >
                  <InputText
                    :id="`${person.key}-last-name`"
                    v-model="person.lastName"
                    size="small"
                    class="w-full"
                    autocomplete="family-name"
                  />
                </div>
                <div>
                  <label
                    :for="`${person.key}-dob`"
                    class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >Date of birth</label
                  >
                  <InputText
                    :id="`${person.key}-dob`"
                    v-model="person.dob"
                    type="date"
                    size="small"
                    class="w-full"
                  />
                </div>
              </div>

              <section
                v-if="person.mode !== 'unresolved'"
                class="mt-4 border-t border-surface-200 pt-4"
              >
                <h4 class="m-0 text-sm font-semibold text-surface-900">Member contact details</h4>
                <p v-if="person.isNamedInsured" class="mt-1 text-xs text-surface-600">
                  Applicant details from the PDF are assigned only to the named insured. Review or
                  correct them before saving.
                </p>
                <template v-if="person.mode === 'existing' && person.selectedMember">
                  <p class="mb-1 text-xs font-semibold text-surface-900">Currently on file</p>
                  <ul class="mt-1 pl-5 text-sm text-surface-700">
                    <li
                      v-for="phone in person.selectedMember.phones"
                      :key="phone.number"
                      class="tabular-nums"
                    >
                      {{ phone.type }}: {{ phone.number }}
                    </li>
                    <li v-for="email in person.selectedMember.emails" :key="email.email">
                      {{ email.type }}: {{ email.email }}
                    </li>
                    <li v-for="(address, index) in person.selectedMember.addresses" :key="index">
                      {{ formatAddress(address) }}
                    </li>
                  </ul>
                  <p v-if="!hasContacts(person.selectedMember)" class="text-sm text-surface-500">
                    No contact details on file.
                  </p>
                  <div class="my-3 flex items-center gap-2">
                    <Checkbox
                      v-model="person.mergeContacts"
                      binary
                      :input-id="`${person.key}-merge-contacts`"
                      :disabled="
                        person.contactConflict ||
                        person.reloadingProfile ||
                        !person.selectedMember.version
                      "
                    />
                    <label
                      :for="`${person.key}-merge-contacts`"
                      class="cursor-pointer text-sm text-surface-700"
                    >
                      Add the reviewed contact details to this existing Member when saving
                    </label>
                  </div>
                  <p class="text-xs text-surface-600">
                    Existing values and primary selections will be kept. Duplicates are skipped. This
                    is a shared profile used by all linked accounts.
                  </p>
                  <Message
                    v-if="person.contactConflict"
                    severity="warn"
                    :closable="false"
                    class="mb-3"
                  >
                    The Member changed. Reload their profile, review it and opt in again. Your
                    imported contact edits have been kept; nothing was saved.
                  </Message>
                  <Button
                    label="Reload Member profile"
                    icon="pi pi-refresh"
                    severity="secondary"
                    text
                    size="small"
                    :loading="person.reloadingProfile"
                    :disabled="saving"
                    @click="reloadMemberProfile(person)"
                  />
                  <p v-if="person.profileError" class="text-xs text-red-600" role="alert">
                    {{ person.profileError }}
                  </p>
                  <div
                    v-if="!person.mergeContacts && hasContacts(person)"
                    class="text-sm text-surface-700"
                  >
                    <p class="mb-1 text-xs font-semibold">
                      Available from the PDF / draft (not selected for merge)
                    </p>
                    <ul class="mt-1 pl-5">
                      <li
                        v-for="phone in person.phones"
                        :key="phone.number"
                        class="tabular-nums"
                      >
                        {{ phone.number }}
                      </li>
                      <li v-for="email in person.emails" :key="email.email">{{ email.email }}</li>
                      <li v-for="(address, index) in person.addresses" :key="index">
                        {{ formatAddress(address) }}
                      </li>
                    </ul>
                  </div>
                </template>
                <div v-if="person.mode === 'new' || person.mergeContacts" class="mt-3 space-y-4">
                  <PhoneEmailEditor v-model:phones="person.phones" v-model:emails="person.emails" />
                  <div>
                    <div class="flex items-center justify-between gap-2">
                      <h5 class="m-0 text-sm font-semibold text-surface-900">Mailing addresses</h5>
                      <Button
                        label="Add address"
                        icon="pi pi-plus"
                        text
                        size="small"
                        @click="addAddress(person)"
                      />
                    </div>
                    <p v-if="!person.addresses.length" class="text-xs text-surface-600">
                      No address imported. Add one if available.
                    </p>
                    <div
                      v-for="(address, index) in person.addresses"
                      :key="index"
                      class="mt-3 grid gap-3 sm:grid-cols-2"
                    >
                      <div
                        v-for="field in addressFields"
                        :key="field.key"
                        class="flex flex-col gap-1"
                      >
                        <label
                          :for="`${person.key}-address-${index}-${field.key}`"
                          class="mb-1 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                        >
                          {{ field.label }}
                        </label>
                        <InputText
                          :id="`${person.key}-address-${index}-${field.key}`"
                          v-model="address[field.key]"
                          size="small"
                          class="w-full"
                        />
                      </div>
                      <Button
                        label="Remove address"
                        icon="pi pi-trash"
                        severity="danger"
                        text
                        size="small"
                        @click="person.addresses.splice(index, 1)"
                      />
                    </div>
                  </div>
                </div>
              </section>
            </article>
          </div>
        </div>
      </section>

      <section class="im-panel overflow-hidden">
        <div class="im-panel-header">
          <h3 class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500">
            {{ coverageType === "auto" ? "Auto" : "Home" }} quote details
          </h3>
        </div>
        <div class="p-4">
          <p class="m-0 mb-4 text-xs text-surface-500">
            Confirm the dates, premium, and insurer before creating the quote.
          </p>
          <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label
                for="auto-quote-effective-date"
                class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                >Effective date</label
              >
              <InputText
                id="auto-quote-effective-date"
                v-model="startDate"
                type="date"
                size="small"
                class="w-full"
              />
            </div>
            <div>
              <label
                for="auto-quote-expiry-date"
                class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                >Expiry date</label
              >
              <InputText
                id="auto-quote-expiry-date"
                v-model="expiryDate"
                type="date"
                size="small"
                class="w-full"
              />
            </div>
            <div>
              <label
                for="auto-quote-premium"
                class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                >Term premium</label
              >
              <InputText
                id="auto-quote-premium"
                v-model="premium"
                type="number"
                min="0"
                step="0.01"
                size="small"
                class="w-full tabular-nums"
              />
            </div>
            <div>
              <label
                for="auto-quote-insurer"
                class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                >Insurer</label
              >
              <p class="m-0 text-sm text-surface-700">
                {{ insurerName || "Not extracted; select an agreement below." }}
              </p>
            </div>
          </div>

          <div class="mt-4">
            <label
              for="quote-import-agreement"
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >Insurer, line of business and commission agreement</label
            >
            <Select
              id="quote-import-agreement"
              v-model="selectedAgreementId"
              :options="agreementOptions"
              option-label="label"
              option-value="value"
              option-disabled="disabled"
              :loading="optionsLoading"
              :disabled="optionsLoading || saving"
              placeholder="Select an eligible agreement"
              size="small"
              class="w-full"
            />
            <Message v-if="optionsError" severity="error" :closable="false" class="mt-3">{{
              optionsError
            }}</Message>
            <Button
              v-if="optionsError"
              label="Retry quote options"
              severity="secondary"
              outlined
              size="small"
              class="mt-2"
              @click="loadOptions"
            />
            <p
              v-if="options && !options.agreements.some((row) => row.eligible)"
              class="mt-2 text-xs text-surface-600"
            >
              No eligible agreement is available. Check account ownership and insurer, branch and
              agent agreements before importing.
            </p>
          </div>

          <div v-if="homeExtracted" class="mt-4 space-y-3">
            <label
              for="home-import-policy-type"
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
              >Home policy type</label
            >
            <Select
              id="home-import-policy-type"
              v-model="homePolicyType"
              :options="homePolicyTypes"
              option-label="label"
              option-value="value"
              placeholder="Select Home policy type"
              size="small"
              class="w-full"
            />
            <p class="m-0 text-sm text-surface-700">
              {{
                [
                  homeExtracted.property.risk_address,
                  homeExtracted.property.risk_city,
                  homeExtracted.property.risk_province,
                  homeExtracted.property.risk_postal_code,
                ]
                  .filter(Boolean)
                  .join(", ") ||
                "Risk address was not extracted. Complete it in the Home quote workspace."
              }}
            </p>
            <p class="m-0 text-sm text-surface-700">
              Imported coverages:
              {{ homeExtracted.coverages.map((row) => row.label).join(", ") || "None found" }}
            </p>
            <p class="m-0 text-xs text-surface-500">
              Resolve the named insured above. You can review and edit all property details and
              coverages in the saved Home quote.
            </p>
          </div>

          <details v-if="extracted" class="mt-5 border-t border-surface-200 pt-4">
            <summary class="cursor-pointer text-sm font-semibold text-surface-800 hover:text-primary">
              Review imported vehicles, drivers, and coverages
            </summary>
            <div class="mt-4 space-y-3">
              <div
                v-for="(vehicle, index) in extracted.vehicles"
                :key="index"
                class="rounded-[2px] border border-surface-200 bg-surface-50 p-3.5"
              >
                <p class="m-0 text-sm font-semibold text-surface-900">
                  {{
                    [vehicle.year, vehicle.make, vehicle.model].filter(Boolean).join(" ") ||
                    `Vehicle ${index + 1}`
                  }}
                  <span v-if="vehicle.vin" class="font-normal tabular-nums text-surface-600"
                    >· VIN {{ vehicle.vin }}</span
                  >
                </p>
                <p v-if="vehicle.coverages.length" class="m-0 mt-2 text-xs text-surface-700">
                  {{ vehicle.coverages.map((coverage) => coverage.coverage_code).join(", ") }}
                </p>
              </div>
              <p v-if="!extracted.vehicles.length" class="m-0 text-xs text-surface-600">
                No vehicles were extracted. The quote can still be saved, but review the PDF before
                proceeding.
              </p>
            </div>
          </details>
        </div>
      </section>

      <div
        class="im-panel flex flex-wrap items-center justify-between gap-3 px-4 py-3"
      >
        <Button
          label="Choose a different PDF"
          icon="pi pi-file-import"
          severity="secondary"
          text
          size="small"
          :disabled="saving"
          @click="resetIntake"
        />
        <div class="flex flex-wrap items-center gap-3">
          <p v-if="!canSave" class="m-0 text-xs text-surface-600">
            Select an account, resolve every person and choose an eligible agreement to continue.
          </p>
          <Button
            :label="
              accountMode === 'existing' ? 'Create quote on account' : 'Create prospect and quote'
            "
            icon="pi pi-check"
            size="small"
            :loading="saving"
            :disabled="!canSave"
            @click="saveIntake"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Tag from "primevue/tag";
import Checkbox from "primevue/checkbox";
import Select from "primevue/select";
import PhoneEmailEditor from "@/components/ui/PhoneEmailEditor.vue";
import type { AppliedQuoteResult } from "@/modules/policy-rewrite/services/autoEditor";
import {
  homeReferenceApi,
  type RewriteHomeQuotePreview,
  type RewriteHomePolicyType,
} from "@/modules/policy-rewrite/services/homeReferenceApi";
import {
  policyRewriteApi,
  mapRewriteAutoPdf,
  type PolicyRewriteQuoteOptions,
} from "@/services/policyRewriteApi";
import {
  rewriteProspectIntakeApi,
  type ProspectImportContract,
} from "@/services/rewriteProspectIntakeApi";
import { rewritePolicyRoute } from "@/modules/policy-rewrite/services/navigation";
import {
  accountsApi,
  type AccountSearchResult,
  type MemberSearchResult,
  type AddressEntry,
  type EmailEntry,
  type PhoneEntry,
} from "@/services/accountsApi";
import { membersApi } from "@/services/membersApi";

interface PersonResolution {
  key: string;
  firstName: string;
  lastName: string;
  dob: string;
  relationship: string | null;
  isNamedInsured: boolean;
  driverIndexes: number[];
  mode: "unresolved" | "existing" | "new";
  selectedMember: MemberSearchResult | null;
  searchQuery: string;
  matches: MemberSearchResult[];
  searching: boolean;
  searchDone: boolean;
  searchError: string;
  phones: PhoneEntry[];
  emails: EmailEntry[];
  addresses: AddressEntry[];
  mergeContacts: boolean;
  contactConflict: boolean;
  reloadingProfile: boolean;
  profileError: string;
}

const router = useRouter();
const toast = useToast();
const fileInput = ref<HTMLInputElement | null>(null);
const parsing = ref(false);
const saving = ref(false);
const isDragging = ref(false);
const errorMessage = ref("");
const extracted = ref<AppliedQuoteResult | null>(null);
const homeExtracted = ref<RewriteHomeQuotePreview | null>(null);
const coverageType = ref<"auto" | "home">("auto");
const homePolicyType = ref<RewriteHomePolicyType | null>(null);
const quoteTypes = [
  { label: "Auto", value: "auto" },
  { label: "Home", value: "home" },
];
const homePolicyTypes = [
  { label: "Homeowner", value: "homeowner" },
  { label: "Condo", value: "condo" },
  { label: "Tenant", value: "tenant" },
];
const hasPreview = computed(() => extracted.value !== null || homeExtracted.value !== null);
const previewWarnings = computed(
  () => extracted.value?.warnings ?? homeExtracted.value?.warnings ?? [],
);
const options = ref<PolicyRewriteQuoteOptions | null>(null);
const optionsLoading = ref(false);
const optionsError = ref("");
const selectedAgreementId = ref<number | null>(null);
let optionsRequest = 0;
const selectedAgreement = computed(() =>
  options.value?.agreements.find((row) => row.id === selectedAgreementId.value && row.eligible),
);
const agreementOptions = computed(() =>
  (options.value?.agreements ?? []).map((row) => ({
    value: row.id,
    disabled: !row.eligible,
    label: `${row.insurance_company_name} · ${row.line_of_business_name} · ${row.label || "Standard"} (${(row.commission_rate * 100).toFixed(2)}%)${row.eligible ? "" : ` — ${row.eligibility_error || "Ineligible"}`}`,
  })),
);
const people = ref<PersonResolution[]>([]);
const accountQuery = ref("");
const accountName = ref("");
const accountResults = ref<AccountSearchResult[]>([]);
const accountSearchLoading = ref(false);
const accountSearchDone = ref(false);
const accountSearchError = ref("");
const selectedAccount = ref<AccountSearchResult | null>(null);
const accountMode = ref<"unselected" | "existing" | "new">("unselected");
const startDate = ref("");
const expiryDate = ref("");
const premium = ref("");
const insurerName = ref("");

const canSave = computed(() => {
  if (!hasPreview.value || saving.value || optionsLoading.value || !selectedAgreement.value)
    return false;
  if (coverageType.value === "home" && !homePolicyType.value) return false;
  if (accountMode.value === "unselected") return false;
  if (accountMode.value === "existing" && !selectedAccount.value) return false;
  if (accountMode.value === "new" && !accountName.value.trim()) return false;
  if (!people.value.length || people.value.some((person) => person.mode === "unresolved"))
    return false;
  if (
    people.value.some(
      (person) => person.mode === "new" && !person.firstName.trim() && !person.lastName.trim(),
    )
  )
    return false;
  if (
    people.value.some(
      (person) =>
        person.reloadingProfile ||
        person.contactConflict ||
        (person.mergeContacts && !person.selectedMember?.version),
    )
  )
    return false;
  if (!startDate.value || !expiryDate.value || expiryDate.value <= startDate.value) return false;
  if (
    premium.value !== "" &&
    (!Number.isFinite(Number(premium.value)) || Number(premium.value) < 0)
  ) {
    return false;
  }
  return true;
});

function localDateString(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function defaultExpiryDate(start: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(start);
  if (!match) return "";
  const year = Number(match[1]) + 1;
  const month = Number(match[2]);
  const day = Number(match[3]);
  const lastDay = new Date(year, month, 0).getDate();
  return `${year}-${match[2]}-${String(Math.min(day, lastDay)).padStart(2, "0")}`;
}

function personFromName(name: string | null | undefined): { firstName: string; lastName: string } {
  const parts = (name ?? "").trim().split(/\s+/).filter(Boolean);
  return { firstName: parts[0] ?? "", lastName: parts.slice(1).join(" ") };
}

function normalizeName(firstName: string, lastName: string): string {
  return `${firstName} ${lastName}`.trim().toLocaleLowerCase().replace(/\s+/g, " ");
}

function makePerson(
  key: string,
  firstName: string,
  lastName: string,
  dob: string | null,
  isNamedInsured: boolean,
  driverIndex?: number,
  relationship?: string | null,
): PersonResolution {
  const displayName = `${firstName} ${lastName}`.trim();
  return {
    key,
    firstName,
    lastName,
    dob: dob ?? "",
    relationship: relationship ?? null,
    isNamedInsured,
    driverIndexes: driverIndex === undefined ? [] : [driverIndex],
    mode: "unresolved",
    selectedMember: null,
    searchQuery: displayName,
    matches: [],
    searching: false,
    searchDone: false,
    searchError: "",
    phones: [],
    emails: [],
    addresses: [],
    mergeContacts: false,
    contactConflict: false,
    reloadingProfile: false,
    profileError: "",
  };
}

function buildPeople(quote: AppliedQuoteResult): PersonResolution[] {
  const insuredParts = personFromName(quote.insured_name);
  const named = makePerson("person_0", insuredParts.firstName, insuredParts.lastName, null, true);
  named.phones = (quote.applicant_contact?.phones ?? []).map((entry) => ({ ...entry }));
  named.emails = (quote.applicant_contact?.emails ?? []).map((entry) => ({ ...entry }));
  named.addresses = (quote.applicant_contact?.addresses ?? []).map((entry) => ({ ...entry }));
  const resolvedPeople = [named];

  quote.drivers.forEach((driver, driverIndex) => {
    const sameAsNamed =
      normalizeName(driver.first_name, driver.last_name) ===
      normalizeName(named.firstName, named.lastName);
    const compatibleDob = !driver.date_of_birth || !named.dob || driver.date_of_birth === named.dob;
    if (sameAsNamed && compatibleDob && !named.driverIndexes.length) {
      named.driverIndexes.push(driverIndex);
      named.relationship = driver.relationship ?? null;
      if (driver.date_of_birth) named.dob = driver.date_of_birth;
      return;
    }

    const key = `person_${resolvedPeople.length}`;
    resolvedPeople.push(
      makePerson(
        key,
        driver.first_name,
        driver.last_name,
        driver.date_of_birth,
        false,
        driverIndex,
        driver.relationship,
      ),
    );
  });
  return resolvedPeople;
}

async function acceptFile(file: File | undefined) {
  if (!file) return;
  errorMessage.value = "";
  if (file.type !== "application/pdf" && !file.name.toLocaleLowerCase().endsWith(".pdf")) {
    errorMessage.value = "Choose an Auto or Home quote PDF.";
    return;
  }

  parsing.value = true;
  try {
    if (coverageType.value === "auto") {
      const quote = await policyRewriteApi.parseAutoQuotePdf(file);
      extracted.value = quote;
      people.value = buildPeople(quote);
      accountQuery.value = quote.insured_name ?? "";
      accountName.value = quote.insured_name ?? "";
      startDate.value = quote.effective_date || localDateString(new Date());
      expiryDate.value = quote.expiry_date || defaultExpiryDate(startDate.value);
      premium.value = quote.premium == null ? "" : String(quote.premium);
      insurerName.value = quote.carrier ?? "";
    } else {
      const quote = await homeReferenceApi.parseQuote(file);
      homeExtracted.value = quote;
      homePolicyType.value = quote.policy_type;
      people.value = [makePerson("person_0", "", "", null, true)];
      startDate.value = quote.term.effective_date || localDateString(new Date());
      expiryDate.value = quote.term.expiry_date || defaultExpiryDate(startDate.value);
      premium.value = quote.premium.annual == null ? "" : String(quote.premium.annual);
      insurerName.value = quote.carrier ?? "";
    }
    await searchAccounts();
  } catch (error) {
    errorMessage.value = errorText(
      error,
      "The PDF could not be read. Confirm it is a supported Auto or Home quote and try again.",
    );
  } finally {
    parsing.value = false;
    if (fileInput.value) fileInput.value.value = "";
  }
}

function onFileInput(event: Event) {
  const input = event.target as HTMLInputElement;
  void acceptFile(input.files?.[0]);
}

function onDrop(event: DragEvent) {
  isDragging.value = false;
  void acceptFile(event.dataTransfer?.files[0]);
}

async function searchAccounts() {
  const query = accountQuery.value.trim();
  accountSearchError.value = "";
  if (query.length < 2) {
    accountResults.value = [];
    accountSearchDone.value = false;
    return;
  }
  accountSearchLoading.value = true;
  accountSearchDone.value = false;
  try {
    accountResults.value = await accountsApi.search(query, 10);
    accountSearchDone.value = true;
  } catch (error) {
    accountResults.value = [];
    accountSearchError.value = errorText(error, "Accounts could not be searched. Try again.");
  } finally {
    accountSearchLoading.value = false;
  }
}

function selectAccount(account: AccountSearchResult) {
  selectedAccount.value = account;
  accountMode.value = "existing";
}

function switchToNewProspect() {
  selectedAccount.value = null;
  accountMode.value = "new";
}

async function searchMembers(person: PersonResolution) {
  const query = person.searchQuery.trim();
  person.searchError = "";
  if (query.length < 2) return;
  person.searching = true;
  person.searchDone = false;
  try {
    const results = await membersApi.search({ q: query, limit: 20 });
    person.matches = results.filter((member) => {
      if (member.member_type === "entity") return false;
      return !people.value.some(
        (other) =>
          other.key !== person.key &&
          other.mode === "existing" &&
          other.selectedMember?.id === member.id,
      );
    });
    person.searchDone = true;
  } catch (error) {
    person.matches = [];
    person.searchError = errorText(error, "Members could not be searched. Try again.");
  } finally {
    person.searching = false;
  }
}

function selectMember(person: PersonResolution, member: MemberSearchResult) {
  const alreadySelected = people.value.some(
    (other) =>
      other.key !== person.key &&
      other.mode === "existing" &&
      other.selectedMember?.id === member.id,
  );
  if (alreadySelected) {
    person.searchError = "This Member is already assigned to another person in the quote.";
    return;
  }
  person.mode = "existing";
  person.selectedMember = member;
  person.matches = [];
  person.searchError = "";
  person.mergeContacts = false;
  person.contactConflict = false;
  person.profileError = "";
}

function startNewMember(person: PersonResolution) {
  person.mode = "new";
  person.selectedMember = null;
  person.matches = [];
  person.searchError = "";
  person.mergeContacts = false;
  person.contactConflict = false;
  person.profileError = "";
}

function resetPerson(person: PersonResolution) {
  person.mode = "unresolved";
  person.selectedMember = null;
  person.matches = [];
  person.searchDone = false;
  person.searchError = "";
  person.mergeContacts = false;
  person.contactConflict = false;
  person.profileError = "";
}

const addressFields = [
  { key: "address1", label: "Address line 1" },
  { key: "address2", label: "Address line 2" },
  { key: "city", label: "City" },
  { key: "province", label: "Province" },
  { key: "postal_code", label: "Postal code" },
] as const;

function hasContacts(value: {
  phones?: PhoneEntry[] | null;
  emails?: EmailEntry[] | null;
  addresses?: AddressEntry[] | null;
}): boolean {
  return !!(value.phones?.length || value.emails?.length || value.addresses?.length);
}

function formatAddress(address: AddressEntry): string {
  return [address.address1, address.address2, address.city, address.province, address.postal_code]
    .filter(Boolean)
    .join(", ");
}

function addAddress(person: PersonResolution) {
  person.addresses.push({
    type: "mailing",
    is_primary: !person.addresses.length,
    address1: "",
    address2: null,
    city: "",
    province: "",
    postal_code: "",
  });
}

async function reloadMemberProfile(person: PersonResolution) {
  const memberId = person.selectedMember?.id;
  if (memberId == null) return;
  person.mergeContacts = false;
  person.reloadingProfile = true;
  person.profileError = "";
  try {
    const member = await membersApi.get(memberId);
    if (person.selectedMember?.id !== memberId) return;
    person.selectedMember = member;
    person.contactConflict = false;
  } catch (error) {
    person.profileError = errorText(error, "The Member profile could not be reloaded. Try again.");
  } finally {
    person.reloadingProfile = false;
  }
}

function memberDisplayName(member: MemberSearchResult): string {
  return [member.first_name, member.last_name].filter(Boolean).join(" ") || "Unnamed member";
}

function extractedName(person: PersonResolution): string {
  return `${person.firstName} ${person.lastName}`.trim() || "Name not detected";
}

function personTitle(person: PersonResolution): string {
  return person.driverIndexes.length > 0 && person.isNamedInsured
    ? "Named insured and driver"
    : person.isNamedInsured
      ? "Named insured"
      : `Driver ${person.driverIndexes[0] + 1}`;
}

function driverLabel(person: PersonResolution): string {
  return person.driverIndexes.map((index) => `Driver ${index + 1}`).join(", ");
}

function errorText(error: unknown, fallback: string): string {
  if (typeof error === "object" && error !== null && "response" in error) {
    const response = (
      error as {
        response?: {
          data?: {
            message?: string;
            error?: string;
            details?: Record<string, unknown>;
          };
        };
      }
    ).response;
    const data = response?.data;
    const detailMessages = validationMessages(data?.details);
    const message = data?.message ?? data?.error;
    if (message || detailMessages.length)
      return [message, ...detailMessages].filter(Boolean).join(" ");
  }
  if (
    error instanceof Error &&
    !(typeof error === "object" && error !== null && "response" in error)
  ) {
    return error.message;
  }
  return fallback;
}

function validationMessages(value: unknown, path = ""): string[] {
  if (typeof value === "string") return [path ? `${path}: ${value}` : value];
  if (Array.isArray(value)) return value.flatMap((item) => validationMessages(item, path));
  if (typeof value === "object" && value !== null) {
    return Object.entries(value).flatMap(([key, item]) =>
      validationMessages(item, path ? `${path}.${key}` : key),
    );
  }
  return [];
}

async function saveIntake() {
  const agreement = selectedAgreement.value;
  if (!hasPreview.value || !canSave.value || !agreement) return;
  errorMessage.value = "";
  saving.value = true;
  try {
    const driverPersonKeys = (extracted.value?.drivers ?? []).map(
      (_, index) => people.value.find((person) => person.driverIndexes.includes(index))?.key ?? "",
    );
    if (driverPersonKeys.some((key) => !key)) {
      throw new Error("Every imported driver must resolve to a Member before saving.");
    }

    let contract: ProspectImportContract;
    if (extracted.value) {
      const imported = mapRewriteAutoPdf(extracted.value, []);
      contract = {
        vehicles: imported.vehicles,
        drivers: imported.unmatchedDrivers.map((driver) => driver.details),
      };
    } else if (homeExtracted.value && homePolicyType.value) {
      const catalogue = await homeReferenceApi.getCoverageCatalogue(homePolicyType.value);
      const allowedCodes = new Set(
        [...catalogue.coverages, ...catalogue.endorsements]
          .map((item) => item.source_code ?? item.code ?? item.key ?? null)
          .filter((code): code is string => !!code),
      );
      const locationId =
        typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
          ? crypto.randomUUID()
          : `location-${Date.now()}-${Math.random().toString(16).slice(2)}`;
      contract = {
        schema_version: 2,
        locations: [
          {
            location_id: locationId,
            policy_type: homePolicyType.value,
            property: homeExtracted.value.property,
            coverages: homeExtracted.value.coverages.map((row) => ({
              ...row,
              code: allowedCodes.has(row.code)
                ? row.code
                : row.code.startsWith("other:")
                  ? row.code
                  : `other:${row.code}`,
              source_pages: [...row.source_pages],
            })),
            mortgages: [],
          },
        ],
      };
    } else {
      throw new Error("Review the parsed quote before saving.");
    }
    const result = await rewriteProspectIntakeApi.importQuote({
      coverage_type: coverageType.value,
      existing_customer_code:
        accountMode.value === "existing" ? (selectedAccount.value?.customer_code ?? null) : null,
      account_name: accountMode.value === "new" ? accountName.value.trim() : null,
      members: people.value.map((person) =>
        person.mode === "existing"
          ? {
              key: person.key,
              member_id: person.selectedMember!.id,
              relationship: person.relationship,
              ...(person.mergeContacts
                ? {
                    merge_contacts: true,
                    member_version: person.selectedMember!.version,
                    phones: person.phones,
                    emails: person.emails,
                    addresses: person.addresses,
                  }
                : {}),
            }
          : {
              key: person.key,
              first_name: person.firstName.trim(),
              last_name: person.lastName.trim(),
              dob: person.dob || null,
              relationship: person.relationship,
              phones: person.phones,
              emails: person.emails,
              addresses: person.addresses,
            },
      ),
      named_insured_key: people.value.find((person) => person.isNamedInsured)?.key ?? "",
      driver_member_keys: driverPersonKeys,
      quote: {
        insurance_company_id: agreement.insurance_company_id,
        line_of_business_id: agreement.line_of_business_id,
        commission_agreement_id: agreement.id,
        start_date: startDate.value,
        expiry_date: expiryDate.value,
        premium: premium.value === "" ? null : Number(premium.value),
        contract_data: contract,
      },
    });
    toast.add({
      severity: "success",
      summary: `${coverageType.value === "auto" ? "Auto" : "Home"} rewrite quote created`,
      detail: result.account_name,
      life: 5000,
    });
    await router.push({
      name: rewritePolicyRoute(result.quote, "quote-edit"),
      params: { customerCode: result.customer_code, quoteId: result.quote.id },
    });
  } catch (error) {
    if ((error as { response?: { status?: number } })?.response?.status === 409) {
      for (const person of people.value) {
        if (person.mode === "existing" && person.mergeContacts) {
          person.contactConflict = true;
          person.mergeContacts = false;
        }
      }
    }
    errorMessage.value = errorText(
      error,
      "The prospect and quote could not be saved. No records were created.",
    );
  } finally {
    saving.value = false;
  }
}

function resetIntake() {
  extracted.value = null;
  homeExtracted.value = null;
  homePolicyType.value = null;
  options.value = null;
  selectedAgreementId.value = null;
  people.value = [];
  selectedAccount.value = null;
  accountMode.value = "unselected";
  accountQuery.value = "";
  accountName.value = "";
  startDate.value = "";
  expiryDate.value = "";
  premium.value = "";
  insurerName.value = "";
  accountResults.value = [];
  accountSearchDone.value = false;
  accountSearchError.value = "";
  errorMessage.value = "";
}

async function loadOptions() {
  const request = ++optionsRequest;
  options.value = null;
  optionsError.value = "";
  if (!hasPreview.value || !startDate.value || accountMode.value === "unselected") {
    optionsLoading.value = false;
    return;
  }
  optionsLoading.value = true;
  try {
    const result = await rewriteProspectIntakeApi.getOptions(
      coverageType.value,
      startDate.value,
      accountMode.value === "existing" ? selectedAccount.value?.customer_code : undefined,
    );
    if (request !== optionsRequest) return;
    options.value = result;
    if (!result.agreements.some((row) => row.id === selectedAgreementId.value && row.eligible)) {
      const matches = result.agreements.filter(
        (row) =>
          row.eligible &&
          row.insurance_company_name?.trim().toLowerCase() ===
            insurerName.value.trim().toLowerCase(),
      );
      selectedAgreementId.value = matches.length === 1 ? matches[0].id : null;
    }
  } catch (error) {
    if (request !== optionsRequest) return;
    selectedAgreementId.value = null;
    optionsError.value = errorText(error, "Could not load rewrite quote agreements.");
  } finally {
    if (request === optionsRequest) optionsLoading.value = false;
  }
}

watch(
  [hasPreview, startDate, accountMode, () => selectedAccount.value?.customer_code],
  loadOptions,
);
</script>
