# Deprecated Todo System

**Date Deprecated:** February 5, 2026

## File Deprecated:
- `todos.vue` → `todos.vue.deprecated`

## Reason:
The old Todo system has been replaced by the **Activities System** which provides:
- Comprehensive activity tracking (not just tasks)
- Policy-specific activities
- Document generation tracking
- Email sent tracking
- Automatic activity creation from system events
- Better filtering and priority management
- Integration with policies and documents

## Migration:
All todo functionality has been migrated to the Activities system. Users can now:
- Create manual activities (like todos)
- Track policy changes automatically
- See document generation history
- Filter by activity type (follow_up, renewal, call, meeting, note, etc.)
- Link activities to specific policies
- Attach documents to activities

## Routes Changed:
- ❌ `/todos` → Now redirects to `/activities`
- ❌ Todos tab in client detail page → Removed (use Activities tab)

## Data Preservation:
- Old todo data remains in the database (`todo_items` table)
- Backend API endpoints still exist for data migration if needed
- No automatic data migration performed

## Backend API Still Available:
The following endpoints are still active for data access/migration:
- `GET /todos` - List all todos
- `GET /todos/:id` - Get specific todo
- `GET /clients/:code/todos` - Get client todos
- `POST /todos` - Create todo
- `PUT /todos/:id` - Update todo
- `DELETE /todos/:id` - Delete todo

## Frontend Components Deprecated:
- ❌ `views/pages/todos.vue` - Main todos page
- ❌ Todo tab in `[customerCode].vue` - Client detail todo section
- ❌ Todo-related state and functions in customer detail page

## New System:
- ✅ `/activities` - New activities page
- ✅ Activities tab in client detail page
- ✅ `components/ActivityDialog.vue` - Create/edit activities
- ✅ `services/activitiesApi.js` - Activities API service

## Safe to Delete After:
Monitor the system for 2-3 weeks. If no issues with the Activities system, the deprecated file and backend routes can be removed.
