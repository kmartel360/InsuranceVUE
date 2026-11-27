<template>
  <main class="flex flex-col gap-4">
    <!-- Compact Architectural Header (max 3 controls per DESIGN.md) -->
    <header class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h2 class="m-0 text-xl font-semibold tracking-tight text-surface-900">Social Content</h2>
        <p class="m-0 mt-0.5 text-xs text-surface-500">
          Draft Facebook &amp; Instagram campaigns with Google Gemini and queue them in Buffer.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <Button
          label="Integrations"
          icon="pi pi-sliders-h"
          severity="secondary"
          outlined
          size="small"
          @click="openIntegrationsSettings"
        />
        <Button label="New Post" icon="pi pi-plus" size="small" @click="openNewInStudio" />
      </div>
    </header>

    <!-- Conditional Full-Width Setup Banner -->
    <div
      v-if="showIntegrationBanner"
      class="flex flex-wrap items-center justify-between gap-2.5 rounded-[2px] border border-amber-200 border-l-[3px] border-l-amber-500 bg-amber-50 px-3.5 py-2 text-xs text-amber-800"
    >
      <div class="flex min-w-0 items-center gap-2">
        <span class="h-1.5 w-1.5 shrink-0 bg-amber-500" />
        <span class="truncate">
          <strong class="font-semibold">Setup needed:</strong> {{ integrationBannerMessage }}
        </span>
      </div>
      <button
        type="button"
        class="shrink-0 cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-amber-800 hover:underline"
        @click="openIntegrationsSettings"
      >
        Configure in Integrations &rarr;
      </button>
    </div>

    <!-- Joined 4-Column Hairline KPI Strip -->
    <section
      class="grid grid-cols-2 gap-px overflow-hidden rounded-[2px] border border-surface-200 bg-surface-200 lg:grid-cols-4"
    >
      <div class="bg-surface-0 px-4 py-3">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Active Drafts
        </div>
        <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
          {{ kpiCounts.draft + kpiCounts.ready }}
        </div>
        <div class="mt-0.5 text-xs tabular-nums text-surface-500">
          {{ kpiCounts.draft }} draft · {{ kpiCounts.ready }} ready
        </div>
      </div>

      <div class="bg-surface-0 px-4 py-3">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Buffer Pipeline
        </div>
        <div class="mt-1 text-2xl font-bold tabular-nums tracking-tight text-surface-900">
          {{ kpiCounts.scheduled }}
        </div>
        <div class="mt-0.5 text-xs tabular-nums text-surface-500">
          {{ kpiCounts.published }} published · {{ assets.length }} assets
        </div>
      </div>

      <div class="bg-surface-0 px-4 py-3">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Google Gemini
        </div>
        <div class="mt-1.5 flex items-center gap-1.5">
          <span
            class="h-1.5 w-1.5 shrink-0"
            :class="geminiMeta.connected ? 'bg-emerald-600' : 'bg-amber-500'"
          />
          <span class="text-sm font-semibold text-surface-900">
            {{ geminiMeta.connected ? "Connected" : "Not connected" }}
          </span>
        </div>
        <div class="mt-0.5 truncate text-xs text-surface-500">
          {{ geminiMeta.text_model }} · {{ geminiMeta.image_model }}
        </div>
      </div>

      <div class="bg-surface-0 px-4 py-3">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
          Buffer Channels
        </div>
        <div class="mt-1.5 flex items-center gap-1.5">
          <span
            class="h-1.5 w-1.5 shrink-0"
            :class="bufferMeta.connected ? 'bg-emerald-600' : 'bg-amber-500'"
          />
          <span class="text-sm font-semibold tabular-nums text-surface-900">
            {{
              bufferMeta.connected
                ? `${bufferMeta.channels.length} channel${bufferMeta.channels.length === 1 ? "" : "s"}`
                : "Not connected"
            }}
          </span>
        </div>
        <div class="mt-0.5 truncate text-xs text-surface-500">
          {{
            bufferMeta.connected
              ? bufferMeta.publish_now_enabled
                ? "Publish Now enabled"
                : "Safe mode (Publish Now off)"
              : "Facebook & Instagram"
          }}
        </div>
      </div>
    </section>

    <Message v-if="pageError" severity="error" :closable="false">{{ pageError }}</Message>

    <!-- 4-Tab Workspace -->
    <Tabs v-model:value="activeTab">
      <TabList>
        <Tab value="drafts"><i class="pi pi-list mr-2" />Post Queue</Tab>
        <Tab value="studio"><i class="pi pi-sparkles mr-2" />Gemini Studio</Tab>
        <Tab value="assets"><i class="pi pi-images mr-2" />Asset Library</Tab>
        <Tab value="branding"><i class="pi pi-palette mr-2" />Brand Identity</Tab>
      </TabList>

      <TabPanels>
        <!-- TAB 1: POST QUEUE & BUFFER LEDGER -->
        <TabPanel value="drafts">
          <div class="flex flex-col gap-3 pt-3">
            <!-- Single-Row Filter Bar -->
            <section
              class="flex flex-wrap items-center justify-between gap-2.5 rounded-[2px] border border-surface-200 bg-surface-0 px-3.5 py-2.5"
            >
              <div class="flex flex-1 flex-wrap items-center gap-2.5">
                <InputText
                  v-model="searchQuery"
                  placeholder="Filter posts by title or caption..."
                  aria-label="Filter posts by title or caption"
                  class="w-full sm:w-72"
                  size="small"
                />
                <Select
                  v-model="statusFilter"
                  :options="statusOptions"
                  option-label="label"
                  option-value="value"
                  aria-label="Filter post drafts by status"
                  class="w-full sm:w-48"
                  size="small"
                  @change="loadDrafts"
                />
                <button
                  v-if="searchQuery || statusFilter !== 'all'"
                  type="button"
                  class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-600 hover:text-surface-900 hover:underline"
                  @click="clearFilters"
                >
                  Clear
                </button>
              </div>
              <span class="text-xs tabular-nums text-surface-500">
                {{ filteredDrafts.length }} of {{ drafts.length }} posts
              </span>
            </section>

            <!-- Flat Hairline Ledger Table -->
            <section class="overflow-hidden rounded-[2px] border border-surface-200 bg-surface-0">
              <DataTable
                :value="filteredDrafts"
                data-key="id"
                size="small"
                :loading="draftsLoading"
                striped-rows
              >
                <template #empty>
                  <div class="py-10 text-center">
                    <i class="pi pi-sparkles mb-2.5 block text-2xl text-surface-300" />
                    <p class="m-0 text-sm font-semibold text-surface-700">No posts in this view</p>
                    <p class="m-0 mt-1 text-xs text-surface-500">
                      Open Gemini Studio to draft a campaign or import your Attempt 5 assets.
                    </p>
                    <Button
                      class="mt-3"
                      label="Open Gemini Studio"
                      icon="pi pi-sparkles"
                      size="small"
                      @click="openNewInStudio"
                    />
                  </div>
                </template>

                <Column header="Creative" style="width: 84px">
                  <template #body="{ data }">
                    <button
                      v-if="data.asset"
                      type="button"
                      class="block cursor-zoom-in rounded-[2px] border border-surface-200 bg-surface-50 p-0"
                      :aria-label="`Preview ${data.asset.original_filename}`"
                      @click="openAssetPreview(data.asset)"
                    >
                      <img
                        :src="socialAssetUrl(data.asset)"
                        :alt="data.asset.alt_text || data.asset.original_filename"
                        class="block h-14 w-11 rounded-[2px] object-cover"
                      />
                    </button>
                    <div
                      v-else
                      class="flex h-14 w-11 items-center justify-center rounded-[2px] border border-dashed border-surface-200 bg-surface-50 text-[10px] text-surface-400"
                    >
                      Text
                    </div>
                  </template>
                </Column>

                <Column field="title" header="Campaign Post">
                  <template #body="{ data }">
                    <p class="m-0 text-sm font-semibold text-surface-900">{{ data.title }}</p>
                    <p class="m-0 mt-0.5 line-clamp-2 text-xs text-surface-600">
                      {{ data.caption || "No caption yet" }}
                    </p>
                    <div
                      v-if="data.buffer_deliveries && data.buffer_deliveries.length"
                      class="mt-1.5 flex flex-wrap items-center gap-1.5"
                    >
                      <span
                        v-for="delivery in data.buffer_deliveries"
                        :key="delivery.id"
                        class="inline-flex items-center gap-1.5 rounded-[2px] border px-1.5 py-0.5 text-[11px] font-semibold"
                        :class="deliveryBadgeClass(delivery.status)"
                        :title="delivery.error_message || undefined"
                      >
                        <span
                          class="h-1.5 w-1.5 shrink-0"
                          :class="deliveryDotClass(delivery.status)"
                        />
                        {{ deliveryLabel(delivery) }}
                        <a
                          v-if="delivery.external_link"
                          :href="delivery.external_link"
                          target="_blank"
                          rel="noopener noreferrer"
                          class="ml-0.5 text-current hover:opacity-80"
                          aria-label="Open published post"
                        >
                          <i class="pi pi-external-link text-[10px]" />
                        </a>
                      </span>
                    </div>
                  </template>
                </Column>

                <Column header="Platforms" style="width: 150px">
                  <template #body="{ data }">
                    <div class="flex flex-wrap gap-1">
                      <span
                        v-for="platform in data.platforms"
                        :key="platform"
                        class="inline-flex items-center rounded-[2px] border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-[11px] font-semibold text-surface-700"
                      >
                        {{ platformLabel(platform) }}
                      </span>
                    </div>
                  </template>
                </Column>

                <Column field="status" header="Status" style="width: 135px">
                  <template #body="{ data }">
                    <span
                      class="inline-flex items-center gap-1.5 rounded-[2px] border px-1.5 py-0.5 text-[11px] font-semibold"
                      :class="statusBadgeClass(data.status)"
                    >
                      <span class="h-1.5 w-1.5 shrink-0" :class="statusDotClass(data.status)" />
                      {{ statusLabel(data.status) }}
                    </span>
                  </template>
                </Column>

                <Column field="updated_at" header="Updated" style="width: 120px">
                  <template #body="{ data }">
                    <span class="text-xs tabular-nums text-surface-500">
                      {{ formatDate(data.updated_at) }}
                    </span>
                  </template>
                </Column>

                <Column header="" style="width: 196px">
                  <template #body="{ data }">
                    <div class="flex justify-end gap-0.5">
                      <Button
                        v-if="data.status !== 'published'"
                        icon="pi pi-send"
                        text
                        size="small"
                        title="Send to Buffer"
                        aria-label="Send to Buffer"
                        @click="openBufferDialog(data)"
                      />
                      <Button
                        v-if="hasTrackedBufferPost(data)"
                        icon="pi pi-refresh"
                        text
                        size="small"
                        :loading="syncingDraftId === data.id"
                        title="Sync Buffer status"
                        aria-label="Sync Buffer status"
                        @click="syncDraftBufferStatus(data)"
                      />
                      <Button
                        v-if="data.status === 'ready' || data.status === 'scheduled'"
                        icon="pi pi-check"
                        text
                        size="small"
                        title="Record as published"
                        aria-label="Record as published"
                        @click="openPublish(data)"
                      />
                      <Button
                        v-if="data.status !== 'published'"
                        icon="pi pi-pencil"
                        text
                        size="small"
                        title="Edit in Studio"
                        aria-label="Edit draft"
                        @click="openEditInStudio(data)"
                      />
                      <Button
                        v-if="data.status !== 'published'"
                        icon="pi pi-trash"
                        text
                        size="small"
                        severity="danger"
                        title="Delete draft"
                        aria-label="Delete draft"
                        @click="confirmDeleteDraft(data)"
                      />
                    </div>
                  </template>
                </Column>
              </DataTable>
            </section>
          </div>
        </TabPanel>

        <!-- TAB 2: GEMINI STUDIO (UNIFIED 2-COLUMN CAMPAIGN WORKBENCH) -->
        <TabPanel value="studio">
          <div class="grid items-start gap-4 pt-3 xl:grid-cols-[minmax(0,1fr)_360px]">
            <!-- Left Column: Copy Assistant + Editor + Artwork -->
            <div class="flex min-w-0 flex-col gap-4">
              <!-- Panel 1: Gemini Copy Assistant -->
              <section class="rounded-[2px] border border-surface-200 bg-surface-0">
                <div
                  class="flex flex-wrap items-center justify-between gap-2 border-b border-surface-200 bg-surface-50 px-4 py-2.5"
                >
                  <div class="flex items-center gap-2">
                    <h3
                      class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      1. Draft Copy with Google Gemini
                    </h3>
                    <span
                      v-if="editingId"
                      class="rounded-[2px] border border-surface-200 bg-surface-100 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-surface-700"
                    >
                      Editing #{{ editingId }}
                    </span>
                  </div>
                  <button
                    v-if="editingId"
                    type="button"
                    class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-600 hover:text-surface-900 hover:underline"
                    @click="resetForm"
                  >
                    Start fresh post
                  </button>
                </div>

                <div class="flex flex-col gap-3 p-4">
                  <div>
                    <label
                      for="gemini-campaign-brief"
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Campaign brief
                    </label>
                    <Textarea
                      id="gemini-campaign-brief"
                      v-model="geminiBrief"
                      class="w-full"
                      rows="3"
                      maxlength="500"
                      placeholder="e.g. Remind Ontario homeowners to check sump pumps and roof drainage before spring thaw"
                    />
                    <p class="m-0 mt-1 text-xs text-surface-500">
                      Never include customer names or private policy details.
                    </p>
                  </div>

                  <div class="grid gap-3 sm:grid-cols-3">
                    <div>
                      <label
                        for="gemini-campaign-audience"
                        class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >
                        Audience
                      </label>
                      <Select
                        id="gemini-campaign-audience"
                        v-model="geminiAudience"
                        :options="geminiAudienceOptions"
                        option-label="label"
                        option-value="value"
                        class="w-full"
                      />
                    </div>
                    <div>
                      <label
                        for="gemini-campaign-tone"
                        class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >
                        Tone
                      </label>
                      <Select
                        id="gemini-campaign-tone"
                        v-model="geminiTone"
                        :options="geminiToneOptions"
                        option-label="label"
                        option-value="value"
                        class="w-full"
                      />
                    </div>
                    <fieldset class="m-0 border-0 p-0">
                      <legend
                        class="mb-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >
                        Target platforms
                      </legend>
                      <div class="flex flex-wrap gap-x-4 gap-y-2 pt-1">
                        <label class="flex items-center gap-2 text-sm text-surface-700">
                          <Checkbox
                            v-model="form.platforms"
                            input-id="platform-facebook"
                            value="facebook"
                          />
                          Facebook
                        </label>
                        <label class="flex items-center gap-2 text-sm text-surface-700">
                          <Checkbox
                            v-model="form.platforms"
                            input-id="platform-instagram"
                            value="instagram"
                          />
                          Instagram
                        </label>
                      </div>
                    </fieldset>
                  </div>

                  <Message v-if="geminiError" severity="error" :closable="false">
                    {{ geminiError }}
                  </Message>

                  <div class="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <span class="text-xs text-surface-500">
                      Fills title &amp; caption below for review—nothing is saved or posted
                      automatically.
                    </span>
                    <Button
                      label="Generate Draft"
                      icon="pi pi-sparkles"
                      size="small"
                      :loading="geminiGenerating"
                      :disabled="geminiBrief.trim().length < 4 || form.platforms.length === 0"
                      @click="generateWithGemini"
                    />
                  </div>
                </div>
              </section>

              <!-- Panel 2: Post Copy & Workflow -->
              <section class="rounded-[2px] border border-surface-200 bg-surface-0">
                <div
                  class="flex items-center justify-between border-b border-surface-200 bg-surface-50 px-4 py-2.5"
                >
                  <h3
                    class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    2. Review &amp; Refine Copy
                  </h3>
                  <span class="text-xs tabular-nums text-surface-500">
                    {{ form.caption.length }} / 5000 chars
                  </span>
                </div>
                <div class="flex flex-col gap-3.5 p-4">
                  <div class="grid gap-3 sm:grid-cols-[minmax(0,1fr)_180px]">
                    <div>
                      <label
                        for="social-post-title"
                        class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >
                        Internal title
                      </label>
                      <InputText
                        id="social-post-title"
                        v-model="form.title"
                        class="w-full"
                        maxlength="180"
                        placeholder="e.g. Spring water-damage checklist"
                      />
                    </div>
                    <div>
                      <label
                        for="social-post-status"
                        class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >
                        Workflow status
                      </label>
                      <Select
                        id="social-post-status"
                        v-model="form.status"
                        :options="workflowOptions"
                        option-label="label"
                        option-value="value"
                        class="w-full"
                      />
                    </div>
                  </div>
                  <div>
                    <label
                      for="social-post-caption"
                      class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                    >
                      Post caption
                    </label>
                    <Textarea
                      id="social-post-caption"
                      v-model="form.caption"
                      class="w-full"
                      rows="6"
                      maxlength="5000"
                      auto-resize
                      placeholder="Write or refine your Facebook / Instagram caption..."
                    />
                  </div>
                </div>
              </section>

              <!-- Panel 3: Artwork Selector + Inline Gemini Image Generator -->
              <section class="rounded-[2px] border border-surface-200 bg-surface-0">
                <div
                  class="flex flex-wrap items-center justify-between gap-2 border-b border-surface-200 bg-surface-50 px-4 py-2.5"
                >
                  <h3
                    class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    3. Campaign Artwork
                  </h3>
                  <button
                    type="button"
                    class="cursor-pointer border-none bg-transparent p-0 text-xs font-semibold text-surface-700 hover:text-surface-900 hover:underline"
                    @click="inlineImageOpen = !inlineImageOpen"
                  >
                    {{ inlineImageOpen ? "Hide Gemini image generator" : "+ Generate image with Gemini" }}
                  </button>
                </div>

                <div class="flex flex-col gap-3.5 p-4">
                  <div class="grid items-end gap-3 sm:grid-cols-[minmax(0,1fr)_auto]">
                    <div>
                      <label
                        for="social-post-asset"
                        class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >
                        Select from Asset Library
                      </label>
                      <Select
                        id="social-post-asset"
                        v-model="form.asset_id"
                        :options="assets"
                        option-label="original_filename"
                        option-value="id"
                        class="w-full"
                        placeholder="Choose an approved image"
                        show-clear
                      />
                    </div>
                    <Button
                      label="Browse Library"
                      icon="pi pi-images"
                      severity="secondary"
                      outlined
                      size="small"
                      @click="activeTab = 'assets'"
                    />
                  </div>

                  <!-- Compact Recent Asset Picker Strip -->
                  <div v-if="recentAssets.length" class="flex flex-wrap gap-2">
                    <button
                      v-for="asset in recentAssets"
                      :key="asset.id"
                      type="button"
                      class="group relative h-16 w-14 cursor-pointer overflow-hidden rounded-[2px] border bg-surface-50 p-0 transition-colors"
                      :class="
                        form.asset_id === asset.id
                          ? 'border-surface-900 ring-1 ring-surface-900'
                          : 'border-surface-200 hover:border-surface-400'
                      "
                      :title="asset.original_filename"
                      :aria-label="`Attach ${asset.original_filename}`"
                      @click="form.asset_id = form.asset_id === asset.id ? null : asset.id"
                    >
                      <img
                        :src="socialAssetUrl(asset)"
                        :alt="asset.alt_text || asset.original_filename"
                        class="h-full w-full object-cover"
                      />
                    </button>
                  </div>

                  <!-- Inline Gemini Image Generator -->
                  <div
                    v-if="inlineImageOpen"
                    class="flex flex-col gap-3 rounded-[2px] border border-surface-200 bg-surface-50 p-3.5"
                  >
                    <div class="flex items-center justify-between">
                      <span
                        class="text-[11px] font-semibold uppercase tracking-wider text-surface-600"
                      >
                        Generate new artwork with Gemini
                      </span>
                      <span class="text-xs text-surface-500">
                        {{ geminiMeta.image_model }}
                      </span>
                    </div>
                    <div>
                      <label
                        for="studio-image-prompt"
                        class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                      >
                        Image brief
                      </label>
                      <Textarea
                        id="studio-image-prompt"
                        v-model="inlineImagePrompt"
                        rows="2"
                        maxlength="1500"
                        class="w-full"
                        placeholder="Describe the scene (e.g. Clean Ontario suburban home in crisp autumn light, realistic photo, no text)"
                      />
                    </div>
                    <div class="flex flex-wrap items-center justify-between gap-3">
                      <div class="flex flex-wrap items-center gap-3">
                        <Select
                          v-model="inlineImageFormat"
                          :options="inlineImageFormatOptions"
                          option-label="label"
                          option-value="value"
                          aria-label="Generated image format"
                          size="small"
                        />
                        <label class="flex items-center gap-2 text-xs text-surface-700">
                          <Checkbox v-model="inlineApplyBranding" binary input-id="studio-branding" />
                          Apply saved brand footer
                        </label>
                      </div>
                      <Button
                        label="Generate Image"
                        icon="pi pi-sparkles"
                        size="small"
                        :loading="inlineImageGenerating"
                        :disabled="inlineImagePrompt.trim().length < 10"
                        @click="generateInlineImage"
                      />
                    </div>
                    <Message v-if="inlineImageError" severity="error" :closable="false">
                      {{ inlineImageError }}
                    </Message>
                    <div
                      v-if="inlineGeneratedImage"
                      class="flex flex-wrap items-center justify-between gap-3 rounded-[2px] border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800"
                    >
                      <span>
                        Preview ready ({{ inlineGeneratedImage.width }} ×
                        {{ inlineGeneratedImage.height }} px) — visible in Live Preview on the right.
                      </span>
                      <Button
                        label="Save & Attach Image"
                        icon="pi pi-check"
                        size="small"
                        :loading="inlineImageSaving"
                        @click="saveAndAttachInlineImage"
                      />
                    </div>
                  </div>
                </div>
              </section>

              <!-- Studio Action Footer -->
              <section
                class="flex flex-wrap items-center justify-between gap-3 rounded-[2px] border border-surface-200 bg-surface-0 px-4 py-3"
              >
                <Button
                  label="Reset Form"
                  severity="secondary"
                  text
                  size="small"
                  @click="resetForm"
                />
                <div class="flex flex-wrap items-center gap-2">
                  <Button
                    :label="editingId ? 'Save Changes' : 'Save Draft'"
                    icon="pi pi-check"
                    severity="secondary"
                    outlined
                    size="small"
                    :loading="saving"
                    :disabled="!form.title.trim() || form.platforms.length === 0"
                    @click="saveDraft(false)"
                  />
                  <Button
                    label="Save & Send to Buffer"
                    icon="pi pi-send"
                    size="small"
                    :loading="saving"
                    :disabled="!form.title.trim() || form.platforms.length === 0"
                    @click="saveDraft(true)"
                  />
                </div>
              </section>
            </div>

            <!-- Right Column: Sticky Live Social Post Preview -->
            <aside class="flex flex-col gap-3 xl:sticky xl:top-4">
              <section class="overflow-hidden rounded-[2px] border border-surface-200 bg-surface-0">
                <div
                  class="flex items-center justify-between border-b border-surface-200 bg-surface-50 px-3.5 py-2.5"
                >
                  <h3
                    class="m-0 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                  >
                    Live Preview
                  </h3>
                  <div class="flex rounded border border-surface-200 bg-surface-100 p-0.5">
                    <button
                      type="button"
                      class="cursor-pointer rounded-[2px] border-none px-2 py-0.5 text-[11px] font-semibold transition-colors"
                      :class="
                        previewPlatform === 'facebook'
                          ? 'bg-surface-0 text-surface-900'
                          : 'bg-transparent text-surface-500'
                      "
                      @click="previewPlatform = 'facebook'"
                    >
                      Facebook
                    </button>
                    <button
                      type="button"
                      class="cursor-pointer rounded-[2px] border-none px-2 py-0.5 text-[11px] font-semibold transition-colors"
                      :class="
                        previewPlatform === 'instagram'
                          ? 'bg-surface-0 text-surface-900'
                          : 'bg-transparent text-surface-500'
                      "
                      @click="previewPlatform = 'instagram'"
                    >
                      Instagram
                    </button>
                  </div>
                </div>

                <!-- Mock Social Card -->
                <div class="p-3.5">
                  <div class="flex items-center gap-2.5 pb-3">
                    <div
                      class="flex h-8 w-8 shrink-0 items-center justify-center rounded-[2px] text-xs font-bold text-white"
                      :style="{ backgroundColor: brandProfile.primary_color || '#152638' }"
                    >
                      {{ brandInitials }}
                    </div>
                    <div class="min-w-0">
                      <p class="m-0 truncate text-xs font-semibold text-surface-900">
                        {{ brandProfile.business_name || brandProfile.broker_name || "Your Brokerage" }}
                      </p>
                      <p class="m-0 text-[11px] text-surface-400">
                        {{ previewPlatform === "instagram" ? "Instagram Feed" : "Facebook Page" }} ·
                        Draft preview
                      </p>
                    </div>
                  </div>

                  <p
                    v-if="previewPlatform === 'facebook'"
                    class="m-0 mb-3 whitespace-pre-line text-xs leading-relaxed text-surface-800"
                  >
                    {{ form.caption || "Your post caption will appear here as you write or generate with Gemini." }}
                  </p>

                  <div
                    class="overflow-hidden rounded-[2px] border border-surface-200 bg-surface-50"
                  >
                    <img
                      v-if="livePreviewImageSrc"
                      :src="livePreviewImageSrc"
                      :alt="selectedAsset?.alt_text || selectedAsset?.original_filename || 'Campaign artwork preview'"
                      class="block max-h-80 w-full object-contain"
                    />
                    <div
                      v-else
                      class="flex aspect-[4/3] flex-col items-center justify-center gap-1.5 p-4 text-center text-surface-400"
                    >
                      <i class="pi pi-image text-2xl" />
                      <span class="text-xs">No artwork selected</span>
                    </div>
                  </div>

                  <p
                    v-if="previewPlatform === 'instagram'"
                    class="m-0 mt-3 whitespace-pre-line text-xs leading-relaxed text-surface-800"
                  >
                    <strong class="font-semibold text-surface-900">
                      {{ brandProfile.business_name || brandProfile.broker_name || "brokerage" }}
                    </strong>
                    {{ form.caption || "Your Instagram caption will appear here." }}
                  </p>
                </div>

                <!-- Pre-flight Readiness Checklist -->
                <div class="border-t border-surface-200 bg-surface-50 px-3.5 py-2.5">
                  <div class="text-[11px] font-semibold uppercase tracking-wider text-surface-500">
                    Buffer Readiness
                  </div>
                  <ul class="m-0 mt-1.5 flex list-none flex-col gap-1 p-0 text-xs">
                    <li class="flex items-center gap-1.5 text-surface-700">
                      <span
                        class="h-1.5 w-1.5 shrink-0"
                        :class="form.title.trim() ? 'bg-emerald-600' : 'bg-surface-300'"
                      />
                      Internal title {{ form.title.trim() ? "set" : "required" }}
                    </li>
                    <li class="flex items-center gap-1.5 text-surface-700">
                      <span
                        class="h-1.5 w-1.5 shrink-0"
                        :class="form.caption.trim() ? 'bg-emerald-600' : 'bg-surface-300'"
                      />
                      Caption {{ form.caption.trim() ? "ready" : "empty" }}
                    </li>
                    <li class="flex items-center gap-1.5 text-surface-700">
                      <span
                        class="h-1.5 w-1.5 shrink-0"
                        :class="
                          form.asset_id
                            ? 'bg-emerald-600'
                            : form.platforms.includes('instagram')
                              ? 'bg-amber-500'
                              : 'bg-surface-300'
                        "
                      />
                      {{
                        form.asset_id
                          ? "Artwork attached"
                          : form.platforms.includes("instagram")
                            ? "Image required for Instagram"
                            : "Artwork optional for Facebook"
                      }}
                    </li>
                  </ul>
                </div>
              </section>
            </aside>
          </div>
        </TabPanel>

        <!-- TAB 3: ASSET LIBRARY -->
        <TabPanel value="assets">
          <div class="flex flex-col gap-3 pt-3">
            <section
              class="flex flex-wrap items-end justify-between gap-3 rounded-[2px] border border-surface-200 bg-surface-0 p-3.5"
            >
              <div class="min-w-60 flex-1">
                <label
                  for="social-asset-alt"
                  class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
                >
                  Image description <span class="font-normal normal-case text-surface-400">(optional, applied on upload)</span>
                </label>
                <InputText
                  id="social-asset-alt"
                  v-model="uploadAltText"
                  class="w-full max-w-xl"
                  size="small"
                  maxlength="500"
                  placeholder="Briefly describe the image for alt text"
                />
              </div>
              <div class="flex flex-wrap gap-2">
                <Button
                  label="Import Attempt 5"
                  icon="pi pi-download"
                  severity="secondary"
                  outlined
                  size="small"
                  :loading="importing"
                  @click="importStarterPack"
                />
                <input
                  ref="fileInput"
                  class="hidden"
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  @change="onFileSelected"
                />
                <Button
                  label="Upload Image"
                  icon="pi pi-upload"
                  size="small"
                  :loading="uploading"
                  @click="fileInput?.click()"
                />
              </div>
            </section>

            <Message v-if="assetError" severity="error" :closable="false">{{ assetError }}</Message>

            <section class="overflow-hidden rounded-[2px] border border-surface-200 bg-surface-0">
              <DataTable
                :value="assets"
                data-key="id"
                size="small"
                :loading="assetsLoading"
                striped-rows
              >
                <template #empty>
                  <div class="py-10 text-center">
                    <i class="pi pi-images mb-2.5 block text-2xl text-surface-300" />
                    <p class="m-0 text-sm font-semibold text-surface-700">
                      Your asset library is empty
                    </p>
                    <p class="m-0 mt-1 text-xs text-surface-500">
                      Import the approved Attempt 5 set, upload an image, or generate one in Gemini
                      Studio.
                    </p>
                  </div>
                </template>
                <Column header="Preview" style="width: 96px">
                  <template #body="{ data }">
                    <button
                      type="button"
                      class="block cursor-zoom-in rounded-[2px] border border-surface-200 bg-surface-50 p-0"
                      :aria-label="`Expand ${data.original_filename}`"
                      title="Expand preview"
                      @click="openAssetPreview(data)"
                    >
                      <img
                        :src="socialAssetUrl(data)"
                        :alt="data.alt_text || data.original_filename"
                        class="block h-20 w-16 rounded-[2px] object-contain"
                      />
                    </button>
                  </template>
                </Column>
                <Column field="original_filename" header="Asset">
                  <template #body="{ data }">
                    <p class="m-0 text-sm font-semibold text-surface-900">
                      {{ data.original_filename }}
                    </p>
                    <p class="m-0 mt-0.5 text-xs tabular-nums text-surface-500">
                      {{ data.width }} × {{ data.height }} px · {{ formatBytes(data.size_bytes) }}
                    </p>
                  </template>
                </Column>
                <Column field="alt_text" header="Description">
                  <template #body="{ data }">
                    <span class="text-xs text-surface-700">{{ data.alt_text || "—" }}</span>
                  </template>
                </Column>
                <Column field="created_at" header="Added" style="width: 120px">
                  <template #body="{ data }">
                    <span class="text-xs tabular-nums text-surface-500">
                      {{ formatDate(data.created_at) }}
                    </span>
                  </template>
                </Column>
                <Column header="" style="width: 150px">
                  <template #body="{ data }">
                    <div class="flex justify-end gap-1">
                      <Button
                        label="Use"
                        icon="pi pi-arrow-right"
                        severity="secondary"
                        text
                        size="small"
                        title="Use in Gemini Studio"
                        @click="useAssetInStudio(data)"
                      />
                      <Button
                        icon="pi pi-trash"
                        text
                        size="small"
                        severity="danger"
                        title="Remove asset"
                        aria-label="Remove asset"
                        @click="confirmDeleteAsset(data)"
                      />
                    </div>
                  </template>
                </Column>
              </DataTable>
            </section>
          </div>
        </TabPanel>

        <!-- TAB 4: BRAND IDENTITY & STANDALONE GENERATOR -->
        <TabPanel value="branding">
          <SocialCreativeStudio :assets="assets" @saved="onStudioSaved" />
        </TabPanel>
      </TabPanels>
    </Tabs>

    <!-- Expanded Asset Preview Dialog -->
    <Dialog
      v-model:visible="assetPreviewVisible"
      :header="previewAsset?.original_filename ?? 'Asset Preview'"
      :style="{ width: 'min(96vw, 960px)' }"
      modal
    >
      <div v-if="previewAsset" class="flex flex-col gap-3">
        <div class="flex max-h-[78vh] items-center justify-center rounded-[2px] bg-surface-50 p-2">
          <img
            :src="socialAssetUrl(previewAsset)"
            :alt="previewAsset.alt_text || previewAsset.original_filename"
            class="social-content-asset-expanded max-h-[72vh] max-w-full object-contain"
          />
        </div>
        <div class="flex flex-wrap gap-x-5 gap-y-1 text-xs tabular-nums text-surface-700">
          <span>{{ previewAsset.width }} × {{ previewAsset.height }} px</span>
          <span>{{ formatBytes(previewAsset.size_bytes) }}</span>
          <span>{{ previewAsset.alt_text || "No image description" }}</span>
        </div>
      </div>
    </Dialog>

    <!-- Send Draft to Buffer Dialog -->
    <Dialog
      v-model:visible="bufferVisible"
      header="Send Draft to Buffer"
      :style="{ width: 'min(96vw, 560px)' }"
      modal
    >
      <div class="flex flex-col gap-4 pt-1">
        <!-- Draft Context Strip -->
        <div
          v-if="bufferTargetDraft"
          class="flex items-start gap-3 rounded-[2px] border border-surface-200 bg-surface-50 p-2.5"
        >
          <img
            v-if="bufferTargetDraft.asset"
            :src="socialAssetUrl(bufferTargetDraft.asset)"
            :alt="bufferTargetDraft.asset.alt_text || bufferTargetDraft.asset.original_filename"
            class="h-14 w-11 shrink-0 rounded-[2px] border border-surface-200 object-cover"
          />
          <div class="min-w-0">
            <p class="m-0 text-sm font-semibold text-surface-900">{{ bufferTargetDraft.title }}</p>
            <p class="m-0 mt-0.5 line-clamp-2 text-xs text-surface-600">
              {{ bufferTargetDraft.caption || "No caption" }}
            </p>
          </div>
        </div>

        <Message severity="info" :closable="false">
          Immediate publishing (Publish Now) is disabled for safety while testing. Send posts to
          your Buffer Drafts, Queue, or a scheduled date &amp; time.
        </Message>

        <Message v-if="bufferDialogError" severity="error" :closable="false">
          {{ bufferDialogError }}
        </Message>

        <div v-if="bufferChannelsLoading" class="py-4 text-center text-xs text-surface-500">
          Loading your Buffer channels...
        </div>

        <template v-else-if="!bufferMeta.connected">
          <p class="m-0 text-sm text-surface-700">
            Connect your personal Buffer API key in Account Settings → Integrations before sending
            drafts.
          </p>
          <div>
            <Button
              label="Open Integrations Settings"
              icon="pi pi-external-link"
              size="small"
              @click="openIntegrationsSettings"
            />
          </div>
        </template>

        <template v-else-if="bufferMeta.channels.length === 0">
          <Message severity="warn" :closable="false">
            No Facebook or Instagram channels were found in your connected Buffer account. Connect a
            Facebook Page or Instagram account in Buffer first.
          </Message>
        </template>

        <template v-else>
          <fieldset class="m-0 border-0 p-0">
            <legend
              class="mb-2 text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Buffer channels (Facebook &amp; Instagram)
            </legend>
            <div class="flex flex-col gap-2">
              <label
                v-for="channel in bufferMeta.channels"
                :key="channel.id"
                class="flex items-center justify-between gap-2 rounded-[2px] border border-surface-200 bg-surface-0 px-3 py-2 text-sm text-surface-800"
              >
                <span class="flex items-center gap-2">
                  <Checkbox
                    v-model="bufferSelectedChannels"
                    :input-id="`buffer-ch-${channel.id}`"
                    :value="channel.id"
                  />
                  <span class="font-medium">{{ channel.name }}</span>
                </span>
                <span
                  class="rounded-[2px] border border-surface-200 bg-surface-50 px-1.5 py-0.5 text-[11px] font-semibold text-surface-600"
                >
                  {{ channel.service === "instagram" ? "Instagram" : "Facebook" }}
                </span>
              </label>
            </div>
          </fieldset>

          <Message v-if="instagramMissingImage" severity="warn" :closable="false">
            Instagram requires an image. Attach an image from your Asset Library in Gemini Studio
            before sending to an Instagram channel.
          </Message>

          <div>
            <label
              for="buffer-delivery-mode"
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Delivery mode
            </label>
            <Select
              id="buffer-delivery-mode"
              v-model="bufferMode"
              :options="bufferModeOptions"
              option-label="label"
              option-value="value"
              class="w-full"
            />
          </div>

          <div v-if="bufferMode === 'custom_scheduled'">
            <label
              for="buffer-schedule-at"
              class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
            >
              Scheduled date &amp; time (local)
            </label>
            <input
              id="buffer-schedule-at"
              v-model="bufferScheduleAt"
              type="datetime-local"
              class="w-full rounded border border-surface-300 bg-surface-0 px-3 py-2 text-sm tabular-nums text-surface-900"
            />
          </div>
        </template>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text size="small" @click="bufferVisible = false" />
        <Button
          v-if="bufferMeta.connected && bufferMeta.channels.length > 0"
          label="Send to Buffer"
          icon="pi pi-send"
          size="small"
          :loading="bufferSending"
          :disabled="
            bufferSelectedChannels.length === 0 ||
            instagramMissingImage ||
            (bufferMode === 'custom_scheduled' && !bufferScheduleAt)
          "
          @click="submitSendToBuffer"
        />
      </template>
    </Dialog>

    <!-- Record Manual Publishing Dialog -->
    <Dialog
      v-model:visible="publishVisible"
      header="Record Manual Publishing"
      :style="{ width: 'min(96vw, 500px)' }"
      modal
    >
      <div class="flex flex-col gap-3.5 pt-1">
        <Message severity="info" :closable="false">
          Record a post published manually outside Buffer, or save its live URL.
        </Message>
        <div>
          <label
            for="published-url"
            class="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-surface-500"
          >
            Published post link (optional)
          </label>
          <InputText id="published-url" v-model="publishedUrl" class="w-full" placeholder="https://..." />
        </div>
      </div>
      <template #footer>
        <Button label="Cancel" severity="secondary" text size="small" @click="publishVisible = false" />
        <Button
          label="Record Published"
          icon="pi pi-check"
          size="small"
          :loading="saving"
          @click="recordPublished"
        />
      </template>
    </Dialog>
  </main>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { useConfirm } from "primevue/useconfirm";
import { useToast } from "primevue/usetoast";
import Button from "primevue/button";
import Checkbox from "primevue/checkbox";
import Column from "primevue/column";
import DataTable from "primevue/datatable";
import Dialog from "primevue/dialog";
import InputText from "primevue/inputtext";
import Message from "primevue/message";
import Select from "primevue/select";
import Tab from "primevue/tab";
import TabList from "primevue/tablist";
import TabPanel from "primevue/tabpanel";
import TabPanels from "primevue/tabpanels";
import Tabs from "primevue/tabs";
import Textarea from "primevue/textarea";
import SocialCreativeStudio from "./SocialCreativeStudio.vue";
import {
  socialContentApi,
  socialAssetUrl,
  type BufferDeliveryMode,
  type GeneratedSocialImage,
  type SocialBrandProfile,
  type SocialBufferChannelsData,
  type SocialBufferDelivery,
  type SocialContentAsset,
  type SocialPlatform,
  type SocialPostDraft,
  type SocialPostStatus,
} from "@/services/socialContentApi";
import {
  socialIntegrationsApi,
  type GeminiIntegrationStatus,
} from "@/services/socialIntegrationsApi";

const router = useRouter();
const toast = useToast();
const confirm = useConfirm();

const activeTab = ref("drafts");
const statusFilter = ref<SocialPostStatus | "all">("all");
const searchQuery = ref("");
const drafts = ref<SocialPostDraft[]>([]);
const assets = ref<SocialContentAsset[]>([]);
const draftsLoading = ref(false);
const assetsLoading = ref(false);
const importing = ref(false);
const uploading = ref(false);
const saving = ref(false);
const pageError = ref("");
const assetError = ref("");
const fileInput = ref<HTMLInputElement | null>(null);
const uploadAltText = ref("");
const assetPreviewVisible = ref(false);
const previewAsset = ref<SocialContentAsset | null>(null);
const publishVisible = ref(false);
const editingId = ref<number | null>(null);
const publishingDraft = ref<SocialPostDraft | null>(null);
const publishedUrl = ref("");

// Integration metadata for KPI strip & setup banner
const integrationsLoaded = ref(false);
const geminiMeta = ref<GeminiIntegrationStatus>({
  configured: false,
  connected: false,
  source: "none",
  connected_at: null,
  text_model: "gemini-2.5-flash",
  image_model: "gemini-2.5-flash-image",
});
const bufferMeta = ref<SocialBufferChannelsData>({
  connected: false,
  organization_name: null,
  publish_now_enabled: false,
  channels: [],
});
const brandProfile = reactive<SocialBrandProfile>({
  business_name: "",
  broker_name: "",
  tagline: "",
  email: "",
  phone: "",
  website: "",
  primary_color: "#152638",
  secondary_color: "#009ddc",
  guidelines: "",
  logo_asset_id: null,
});

// Buffer dialog state
const bufferChannelsLoading = ref(false);
const bufferVisible = ref(false);
const bufferTargetDraft = ref<SocialPostDraft | null>(null);
const bufferSelectedChannels = ref<string[]>([]);
const bufferMode = ref<BufferDeliveryMode>("draft");
const bufferScheduleAt = ref("");
const bufferSending = ref(false);
const bufferDialogError = ref("");
const syncingDraftId = ref<number | null>(null);

// Studio Composer state
const previewPlatform = ref<SocialPlatform>("facebook");
const form = reactive<{
  title: string;
  caption: string;
  platforms: SocialPlatform[];
  asset_id: number | null;
  status: "draft" | "ready";
}>({
  title: "",
  caption: "",
  platforms: ["facebook"],
  asset_id: null,
  status: "draft",
});

// Gemini copy brief
const geminiBrief = ref("");
const geminiAudience = ref<"home" | "auto" | "commercial" | "general">("home");
const geminiTone = ref<"professional" | "friendly" | "educational">("professional");
const geminiGenerating = ref(false);
const geminiError = ref("");

// Inline Gemini image generation inside Studio
const inlineImageOpen = ref(false);
const inlineImagePrompt = ref("");
const inlineImageFormat = ref<"square" | "portrait">("portrait");
const inlineApplyBranding = ref(true);
const inlineImageGenerating = ref(false);
const inlineImageSaving = ref(false);
const inlineImageError = ref("");
const inlineGeneratedImage = ref<GeneratedSocialImage | null>(null);

const statusOptions = [
  { label: "All statuses", value: "all" },
  { label: "Draft", value: "draft" },
  { label: "Ready to post", value: "ready" },
  { label: "Scheduled / Queued", value: "scheduled" },
  { label: "Published", value: "published" },
];
const workflowOptions = [
  { label: "Draft", value: "draft" },
  { label: "Ready to post", value: "ready" },
];
const bufferModeOptions = [
  { label: "Save to Buffer Draft (safest for testing)", value: "draft" },
  { label: "Add to Buffer Queue", value: "add_to_queue" },
  { label: "Schedule Date & Time", value: "custom_scheduled" },
];
const geminiAudienceOptions = [
  { label: "Home insurance", value: "home" },
  { label: "Auto insurance", value: "auto" },
  { label: "Commercial insurance", value: "commercial" },
  { label: "General", value: "general" },
];
const geminiToneOptions = [
  { label: "Professional", value: "professional" },
  { label: "Friendly", value: "friendly" },
  { label: "Educational", value: "educational" },
];
const inlineImageFormatOptions = [
  { label: "Portrait (4:5)", value: "portrait" },
  { label: "Square (1:1)", value: "square" },
];

const filteredDrafts = computed(() => {
  const q = searchQuery.value.trim().toLowerCase();
  if (!q) return drafts.value;
  return drafts.value.filter(
    (item) =>
      item.title.toLowerCase().includes(q) || (item.caption || "").toLowerCase().includes(q),
  );
});

const kpiCounts = computed(() => {
  const counts = { draft: 0, ready: 0, scheduled: 0, published: 0 };
  for (const item of drafts.value) {
    if (item.status in counts) counts[item.status as keyof typeof counts] += 1;
  }
  return counts;
});

const showIntegrationBanner = computed(
  () => integrationsLoaded.value && (!geminiMeta.value.connected || !bufferMeta.value.connected),
);

const integrationBannerMessage = computed(() => {
  if (!geminiMeta.value.connected && !bufferMeta.value.connected) {
    return "Connect your Google Gemini API key and Buffer API key to generate campaigns and queue posts.";
  }
  if (!geminiMeta.value.connected) {
    return "Connect your Google Gemini API key to generate campaign captions and artwork.";
  }
  return "Connect your Buffer Personal API key to send Facebook & Instagram drafts to Buffer.";
});

const selectedAsset = computed(
  () => assets.value.find((asset) => asset.id === form.asset_id) ?? null,
);

const recentAssets = computed(() => assets.value.slice(0, 8));

const livePreviewImageSrc = computed(() => {
  if (inlineGeneratedImage.value) {
    return `data:image/png;base64,${inlineGeneratedImage.value.image_base64}`;
  }
  return selectedAsset.value ? socialAssetUrl(selectedAsset.value) : "";
});

const brandInitials = computed(() => {
  const name = (brandProfile.business_name || brandProfile.broker_name || "IM").trim();
  const parts = name.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0]?.[0] ?? ""}${parts[1]?.[0] ?? ""}`.toUpperCase();
  }
  return name.slice(0, 2).toUpperCase();
});

const instagramMissingImage = computed(() => {
  if (!bufferTargetDraft.value || bufferTargetDraft.value.asset) return false;
  return bufferSelectedChannels.value.some((id) => {
    const channel = bufferMeta.value.channels.find((ch) => ch.id === id);
    return channel?.service === "instagram";
  });
});

function apiMessage(error: unknown, fallback: string): string {
  const response = error as { response?: { data?: { error?: string; message?: string } } };
  return response.response?.data?.message ?? response.response?.data?.error ?? fallback;
}
function platformLabel(platform: SocialPlatform): string {
  return platform === "facebook" ? "Facebook" : "Instagram";
}
function statusLabel(status: SocialPostStatus): string {
  return (
    {
      draft: "Draft",
      ready: "Ready",
      scheduled: "Scheduled",
      published: "Published",
    }[status] ?? status
  );
}
function statusBadgeClass(status: SocialPostStatus): string {
  return (
    {
      draft: "border-surface-200 bg-surface-50 text-surface-700",
      ready: "border-surface-300 bg-surface-100 text-surface-900",
      scheduled: "border-amber-200 bg-amber-50 text-amber-800",
      published: "border-emerald-200 bg-emerald-50 text-emerald-700",
    }[status] ?? "border-surface-200 bg-surface-50 text-surface-700"
  );
}
function statusDotClass(status: SocialPostStatus): string {
  return (
    {
      draft: "bg-surface-400",
      ready: "bg-surface-700",
      scheduled: "bg-amber-500",
      published: "bg-emerald-600",
    }[status] ?? "bg-surface-400"
  );
}
function deliveryLabel(delivery: SocialBufferDelivery): string {
  const platform = delivery.service === "instagram" ? "IG" : "FB";
  const statusMap: Record<string, string> = {
    draft: "Buffer Draft",
    queued: "Queued",
    scheduled: "Scheduled",
    sent: "Published",
    error: "Error",
  };
  return `${platform} · ${statusMap[delivery.status] ?? delivery.status}`;
}
function deliveryBadgeClass(status: string): string {
  return (
    {
      draft: "border-surface-200 bg-surface-50 text-surface-700",
      queued: "border-surface-300 bg-surface-100 text-surface-800",
      scheduled: "border-amber-200 bg-amber-50 text-amber-800",
      sent: "border-emerald-200 bg-emerald-50 text-emerald-700",
      error: "border-red-200 bg-red-50 text-red-700",
    }[status] ?? "border-surface-200 bg-surface-50 text-surface-700"
  );
}
function deliveryDotClass(status: string): string {
  return (
    {
      draft: "bg-surface-400",
      queued: "bg-surface-600",
      scheduled: "bg-amber-500",
      sent: "bg-emerald-600",
      error: "bg-red-600",
    }[status] ?? "bg-surface-400"
  );
}
function hasTrackedBufferPost(draft: SocialPostDraft): boolean {
  return Boolean(draft.buffer_deliveries?.some((d) => Boolean(d.buffer_post_id)));
}
function formatDate(value: string | null) {
  return value ? new Date(value).toLocaleDateString() : "—";
}
function formatBytes(bytes: number) {
  return bytes >= 1024 * 1024
    ? `${(bytes / (1024 * 1024)).toFixed(1)} MB`
    : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}
function clearFilters() {
  searchQuery.value = "";
  if (statusFilter.value !== "all") {
    statusFilter.value = "all";
    void loadDrafts();
  }
}
function openIntegrationsSettings() {
  bufferVisible.value = false;
  void router?.push({ path: "/account-settings", query: { tab: "integrations" } });
}
function openAssetPreview(asset: SocialContentAsset) {
  previewAsset.value = asset;
  assetPreviewVisible.value = true;
}

async function loadDrafts() {
  draftsLoading.value = true;
  pageError.value = "";
  try {
    drafts.value = (
      await socialContentApi.listDrafts(
        statusFilter.value === "all" ? undefined : statusFilter.value,
      )
    ).data;
  } catch (error) {
    pageError.value = apiMessage(error, "Could not load post drafts.");
  } finally {
    draftsLoading.value = false;
  }
}
async function loadAssets() {
  assetsLoading.value = true;
  assetError.value = "";
  try {
    assets.value = (await socialContentApi.listAssets()).data;
  } catch (error) {
    assetError.value = apiMessage(error, "Could not load the asset library.");
  } finally {
    assetsLoading.value = false;
  }
}
async function loadBufferChannels() {
  bufferChannelsLoading.value = true;
  try {
    bufferMeta.value = await socialContentApi.listBufferChannels();
  } catch {
    // non-fatal
  } finally {
    bufferChannelsLoading.value = false;
  }
}
async function loadGeminiStatus() {
  try {
    const { data } = await socialIntegrationsApi.getGeminiStatus();
    geminiMeta.value = data;
  } catch {
    // non-fatal
  }
}
async function loadBrandingSummary() {
  try {
    Object.assign(brandProfile, await socialContentApi.getBranding());
  } catch {
    // non-fatal
  }
}

function resetForm() {
  editingId.value = null;
  Object.assign(form, {
    title: "",
    caption: "",
    platforms: ["facebook"],
    asset_id: null,
    status: "draft",
  });
  geminiBrief.value = "";
  geminiError.value = "";
  inlineGeneratedImage.value = null;
  inlineImageError.value = "";
}

function openNewInStudio() {
  resetForm();
  activeTab.value = "studio";
}

function openEditInStudio(draft: SocialPostDraft) {
  editingId.value = draft.id;
  Object.assign(form, {
    title: draft.title,
    caption: draft.caption,
    platforms: [...draft.platforms],
    asset_id: draft.asset?.id ?? null,
    status: draft.status === "draft" || draft.status === "ready" ? draft.status : "ready",
  });
  previewPlatform.value = draft.platforms[0] ?? "facebook";
  inlineGeneratedImage.value = null;
  activeTab.value = "studio";
}

function useAssetInStudio(asset: SocialContentAsset) {
  form.asset_id = asset.id;
  inlineGeneratedImage.value = null;
  activeTab.value = "studio";
}

async function generateWithGemini() {
  geminiGenerating.value = true;
  geminiError.value = "";
  try {
    const generated = await socialContentApi.generateCampaignCopy({
      brief: geminiBrief.value.trim(),
      audience: geminiAudience.value,
      platforms: [...form.platforms],
      tone: geminiTone.value,
    });
    form.title = generated.title;
    form.caption = generated.caption;
    toast.add({
      severity: "success",
      summary: "Draft generated with Gemini",
      detail: "Review the copy before saving or sending to Buffer.",
      life: 3500,
    });
  } catch (error) {
    geminiError.value = apiMessage(
      error,
      "Could not generate copy. Check your Google Gemini API key in Account Settings → Integrations.",
    );
  } finally {
    geminiGenerating.value = false;
  }
}

async function generateInlineImage() {
  inlineImageGenerating.value = true;
  inlineImageError.value = "";
  try {
    inlineGeneratedImage.value = await socialContentApi.generateImage({
      prompt: inlineImagePrompt.value.trim(),
      format: inlineImageFormat.value,
      apply_branding: inlineApplyBranding.value,
    });
  } catch (error) {
    inlineImageError.value = apiMessage(
      error,
      "Could not generate an image with Gemini. Check your Gemini API key and billing credits.",
    );
  } finally {
    inlineImageGenerating.value = false;
  }
}

async function saveAndAttachInlineImage() {
  if (!inlineGeneratedImage.value) return;
  inlineImageSaving.value = true;
  inlineImageError.value = "";
  try {
    const bytes = Uint8Array.from(atob(inlineGeneratedImage.value.image_base64), (ch) =>
      ch.charCodeAt(0),
    );
    const saved = await socialContentApi.uploadAsset(
      new File([bytes], `gemini-${Date.now()}.png`, { type: "image/png" }),
      inlineImagePrompt.value.trim().slice(0, 500),
    );
    await loadAssets();
    form.asset_id = saved.id;
    inlineGeneratedImage.value = null;
    inlineImageOpen.value = false;
    toast.add({
      severity: "success",
      summary: "Artwork saved & attached",
      life: 3000,
    });
  } catch (error) {
    inlineImageError.value = apiMessage(error, "Could not save generated image.");
  } finally {
    inlineImageSaving.value = false;
  }
}

async function saveDraft(openBufferAfter = false) {
  saving.value = true;
  pageError.value = "";
  try {
    const payload = {
      title: form.title.trim(),
      caption: form.caption,
      platforms: form.platforms,
      asset_id: form.asset_id,
      status: form.status,
    };
    const saved = editingId.value
      ? await socialContentApi.updateDraft(editingId.value, payload)
      : await socialContentApi.createDraft(payload);
    editingId.value = saved.id;
    toast.add({ severity: "success", summary: "Post draft saved", life: 3000 });
    await loadDrafts();
    if (openBufferAfter) {
      await openBufferDialog(saved);
    } else {
      activeTab.value = "drafts";
    }
  } catch (error) {
    pageError.value = apiMessage(error, "Could not save this post draft.");
  } finally {
    saving.value = false;
  }
}

function confirmDeleteDraft(draft: SocialPostDraft) {
  confirm.require({
    message: `Delete “${draft.title}”?`,
    header: "Delete Post Draft",
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Delete",
    rejectLabel: "Cancel",
    acceptClass: "p-button-danger",
    accept: async () => {
      try {
        await socialContentApi.deleteDraft(draft.id);
        if (editingId.value === draft.id) resetForm();
        await loadDrafts();
        toast.add({ severity: "success", summary: "Draft deleted", life: 2500 });
      } catch (error) {
        pageError.value = apiMessage(error, "Could not delete the draft.");
      }
    },
  });
}

function confirmDeleteAsset(asset: SocialContentAsset) {
  confirm.require({
    message: `Remove “${asset.original_filename}”? Drafts using it will keep their captions but lose the image.`,
    header: "Remove Asset",
    icon: "pi pi-exclamation-triangle",
    acceptLabel: "Remove",
    rejectLabel: "Cancel",
    acceptClass: "p-button-danger",
    accept: async () => {
      try {
        await socialContentApi.deleteAsset(asset.id);
        if (form.asset_id === asset.id) form.asset_id = null;
        await Promise.all([loadAssets(), loadDrafts()]);
        toast.add({ severity: "success", summary: "Asset removed", life: 2500 });
      } catch (error) {
        assetError.value = apiMessage(error, "Could not remove the image.");
      }
    },
  });
}

async function openBufferDialog(draft: SocialPostDraft) {
  bufferTargetDraft.value = draft;
  bufferMode.value = "draft";
  bufferScheduleAt.value = "";
  bufferDialogError.value = "";
  bufferVisible.value = true;
  if (!bufferMeta.value.connected || bufferMeta.value.channels.length === 0) {
    await loadBufferChannels();
  }
  bufferSelectedChannels.value = bufferMeta.value.channels
    .filter((ch) => draft.platforms.includes(ch.service as SocialPlatform))
    .map((ch) => ch.id);
}

async function submitSendToBuffer() {
  if (!bufferTargetDraft.value) return;
  bufferSending.value = true;
  bufferDialogError.value = "";
  try {
    const dueAtIso =
      bufferMode.value === "custom_scheduled" && bufferScheduleAt.value
        ? new Date(bufferScheduleAt.value).toISOString()
        : null;
    const result = await socialContentApi.sendToBuffer(bufferTargetDraft.value.id, {
      channel_ids: [...bufferSelectedChannels.value],
      mode: bufferMode.value,
      due_at: dueAtIso,
    });
    bufferVisible.value = false;
    activeTab.value = "drafts";
    toast.add({
      severity: result.errors.length ? "warn" : "success",
      summary: "Sent to Buffer",
      detail: result.errors.length
        ? `Sent with warnings: ${result.errors.join("; ")}`
        : "Your post has been sent to Buffer.",
      life: 4500,
    });
    await loadDrafts();
  } catch (error) {
    bufferDialogError.value = apiMessage(error, "Could not send this post to Buffer.");
  } finally {
    bufferSending.value = false;
  }
}

async function syncDraftBufferStatus(draft: SocialPostDraft) {
  syncingDraftId.value = draft.id;
  pageError.value = "";
  try {
    await socialContentApi.syncBufferStatus(draft.id);
    await loadDrafts();
    toast.add({
      severity: "success",
      summary: "Buffer status synced",
      life: 2500,
    });
  } catch (error) {
    pageError.value = apiMessage(error, "Could not sync Buffer status.");
  } finally {
    syncingDraftId.value = null;
  }
}

function openPublish(draft: SocialPostDraft) {
  publishingDraft.value = draft;
  publishedUrl.value = "";
  publishVisible.value = true;
}

async function recordPublished() {
  if (!publishingDraft.value) return;
  saving.value = true;
  try {
    await socialContentApi.markPublished(
      publishingDraft.value.id,
      publishedUrl.value.trim() || null,
    );
    publishVisible.value = false;
    toast.add({ severity: "success", summary: "Publishing recorded", life: 3000 });
    await loadDrafts();
  } catch (error) {
    pageError.value = apiMessage(error, "Could not record this post.");
  } finally {
    saving.value = false;
  }
}

async function importStarterPack() {
  importing.value = true;
  assetError.value = "";
  try {
    const result = await socialContentApi.importStarterPack();
    await loadAssets();
    toast.add({
      severity: "success",
      summary: "Attempt 5 assets imported",
      detail: `${result.imported} added, ${result.skipped} already present.`,
      life: 4000,
    });
  } catch (error) {
    assetError.value = apiMessage(error, "Could not import the Attempt 5 assets.");
  } finally {
    importing.value = false;
  }
}

async function onFileSelected(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = "";
  if (!file) return;
  uploading.value = true;
  assetError.value = "";
  try {
    await socialContentApi.uploadAsset(file, uploadAltText.value);
    uploadAltText.value = "";
    await loadAssets();
    toast.add({ severity: "success", summary: "Image uploaded", life: 2500 });
  } catch (error) {
    assetError.value = apiMessage(error, "Could not upload this image.");
  } finally {
    uploading.value = false;
  }
}

async function onStudioSaved() {
  await Promise.all([loadAssets(), loadBrandingSummary()]);
}

onMounted(async () => {
  await Promise.all([
    loadDrafts(),
    loadAssets(),
    loadBufferChannels(),
    loadGeminiStatus(),
    loadBrandingSummary(),
  ]);
  integrationsLoaded.value = true;
});
</script>
