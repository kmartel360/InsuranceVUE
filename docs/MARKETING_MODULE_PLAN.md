# Marketing Module — Build Plan

## Phase 1 — MVP ✅ COMPLETE

> Highest ROI, builds on existing code

- [x] Segments engine — `MarketingSegment` model, CRUD API, `SegmentsPage.vue`
- [x] Email campaigns + manual send — `MarketingCampaign` model, send API (Gmail SMTP), `CampaignsPage.vue`
- [x] Renewal reminder automation — `MarketingAutomation` model, `run-daily` endpoint, `AutomationsPage.vue`
- [x] Basic send log / history — `MarketingEmailSend` model, send log tab in Campaigns page
- [x] Marketing dashboard — `MarketingDashboardPage.vue` with KPI cards + recent campaigns
- [x] Database migration applied — `c81857469ca4_add_marketing_tables`
- [x] Frontend routing + sidebar nav + AppLayout icons

---

## Phase 2 — ✅ COMPLETE

> Win-back automations, lead nurture (welcome), direct mail DOCX export

- [x] **Win-back automation** — multi-step sequence at configurable days after policy lapse (`config.sequence_days`, default [30, 60, 90]); dedup by `(automation_id, client_customer_code, trigger_date=lapse_date+N)`
- [x] **New lead nurture automation** — welcome trigger fires at configurable days after Prospect creation (`config.sequence_days`, default [1, 3, 7, 14]); skips converted prospects; logs with `prospect_id`
- [x] **Direct mail DOCX batch export** — `POST /api/marketing/campaigns/<id>/export-mail-merge` body `{template_id}` → generates per-client .docx via `TemplateService`, zips all, returns ZIP download; "Export Mail Merge" button on Campaigns page
- [x] **DB migration** — `add_prospect_id_to_automation_log.py` adds `prospect_id` FK to `marketing_automation_log`
- [x] **AutomationsPage.vue** — sequence_days config editor for win_back and welcome types; auto-resets on trigger type change
- [x] **CampaignsPage.vue** — Export Mail Merge dialog (pick DocumentTemplate → download ZIP)
- [x] **marketingApi.ts** — `letterTemplatesApi`, `mailMergeApi`, `DocumentTemplateOption` added

---

## Phase 3 — ⏳ NOT STARTED

> Social scheduling, physical mail, analytics

- [ ] Social media scheduler — Buffer API integration (content calendar, post scheduling, LinkedIn + Facebook)
- [ ] Lob.com direct mail integration — send physical postcards/letters pay-per-piece, Canadian address support
- [ ] Campaign analytics / revenue attribution — open rate, click rate, unsubscribes; revenue from renewals that touched a campaign within 30 days

---

## Phase 4 — ⏳ NOT STARTED

> Advanced tooling

- [ ] Visual automation builder — drag-and-drop rule builder UI (`WHEN trigger IF condition THEN action`)
- [ ] AI post/email drafting — one-click GPT prompt to draft email or social post from a topic
- [ ] A/B testing for email subject lines

---

## Key Files

| Layer                  | File                                                                                                                                |
| ---------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| Models                 | `models.py` — `MarketingSegment`, `MarketingCampaign`, `MarketingEmailSend`, `MarketingAutomation`, `MarketingAutomationLog`        |
| Backend API            | `app/api/marketing.py` — blueprint at `/api/marketing`                                                                              |
| Blueprint registration | `app/api/__init__.py`                                                                                                               |
| Migration              | `migrations/versions/c81857469ca4_add_marketing_tables.py`                                                                          |
| API service (TS)       | `frontend-primevue/src/services/marketingApi.ts`                                                                                    |
| Dashboard page         | `frontend-primevue/src/pages/marketing/MarketingDashboardPage.vue`                                                                  |
| Segments page          | `frontend-primevue/src/pages/marketing/SegmentsPage.vue`                                                                            |
| Campaigns page         | `frontend-primevue/src/pages/marketing/CampaignsPage.vue`                                                                           |
| Automations page       | `frontend-primevue/src/pages/marketing/AutomationsPage.vue`                                                                         |
| Router                 | `frontend-primevue/src/router/index.ts` — routes: `marketing`, `marketing-segments`, `marketing-campaigns`, `marketing-automations` |
| Sidebar nav            | `frontend-primevue/src/components/layout/AppSidebar.vue`                                                                            |
