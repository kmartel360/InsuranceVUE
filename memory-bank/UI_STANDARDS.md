# UI Standards and Guidelines

## Icon Library

**⚠️ CRITICAL: Always use Remix Icons** for consistency across the application.

- Library: `remixicon` (https://remixicon.com/)
- Vue Component: `<VIcon icon="ri-icon-name" />`
- **NEVER use Material Design Icons (mdi-) for new features**
- **Convert existing mdi icons to Remix icons when updating components**
- Use `-line` suffix for outlined icons (standard)
- Use `-fill` suffix for filled icons (emphasis)

### Common Icon Mappings

```
Action Icons:
- Add/Create: ri-add-line, ri-add-circle-line (with circle)
- Edit: ri-edit-line
- Delete: ri-delete-bin-line
- Save: ri-save-line
- Cancel/Close: ri-close-line, ri-close-circle-line
- Search: ri-search-line
- Filter: ri-filter-line
- Refresh: ri-refresh-line
- Upload: ri-upload-line
- Download: ri-download-line
- Settings: ri-settings-line
- View/Eye: ri-eye-line

Document Icons:
- Document: ri-file-text-line
- Multiple Documents: ri-file-list-line
- Template: ri-file-copy-line
- PDF: ri-file-pdf-line
- Image: ri-image-line

Business Icons:
- Building/Office: ri-building-line
- Branch Office: ri-building-2-line
- Organization: ri-community-line
- Location/Map: ri-map-pin-line
- Handshake/Agreement: ri-hand-heart-line
- Money/Dollar: ri-money-dollar-box-line
- Cash: ri-hand-coin-line
- Multiple Cash: ri-money-dollar-circle-line
- Exchange: ri-exchange-dollar-line

Communication Icons:
- Phone: ri-phone-line
- Email: ri-mail-line
- Calendar: ri-calendar-line
- User: ri-user-line
- Team: ri-team-line

Chart/Analytics Icons:
- Bar Chart: ri-bar-chart-line
- Line Chart: ri-line-chart-line
- Pie Chart: ri-pie-chart-line
- Dashboard: ri-dashboard-line
- Target: ri-focus-3-line
- Percent: ri-percent-line

Status Icons:
- Success: ri-check-line, ri-checkbox-circle-line
- Error: ri-close-circle-line
- Warning: ri-alert-line
- Info: ri-information-line

Navigation Icons:
- Back: ri-arrow-left-line
- Forward: ri-arrow-right-line
- Up: ri-arrow-up-line
- Down: ri-arrow-down-line
```

## Component Standards

### Buttons

- Use Vuetify VBtn component
- Primary actions: `color="primary"`
- Destructive actions: `color="error"`
- Always include icon for clarity

### Dialogs

- Use Vuetify VDialog component
- Max width: 600px for forms, 1200px for data tables
- Always include close button in top-right

### Tables

- Use Vuetify VDataTable component
- Include search and pagination
- Row actions should be in last column
