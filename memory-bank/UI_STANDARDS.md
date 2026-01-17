# UI Standards and Guidelines

## Icon Library

**Always use Remix Icons** for consistency across the application.

- Library: `remixicon` (https://remixicon.com/)
- Vue Component: `<VIcon icon="ri-icon-name" />`
- Never use Material Design Icons (mdi) for new features
- Convert existing mdi icons to Remix icons when updating components

### Common Icon Mappings

```
Action Icons:
- Add/Create: ri-add-line
- Edit: ri-edit-line
- Delete: ri-delete-bin-line
- Save: ri-save-line
- Cancel: ri-close-line
- Search: ri-search-line
- Filter: ri-filter-line
- Upload: ri-upload-line
- Download: ri-download-line
- Settings: ri-settings-line

Document Icons:
- Document: ri-file-text-line
- Template: ri-file-copy-line
- PDF: ri-file-pdf-line
- Image: ri-image-line

Status Icons:
- Success: ri-check-line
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
