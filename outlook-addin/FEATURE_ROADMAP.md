# Outlook Add-in Feature Roadmap

## Current Status (MVP Complete)
- ✅ Client lookup by email address
- ✅ Document attachment from client records
- ✅ Email archiving to client files
- ✅ Todo creation from emails
- ✅ Works in both read and compose modes
- ✅ JWT authentication integration

---

## High Priority Features - Immediate Workflow Impact

### 1. Email Templates with Merge Fields
**Priority:** HIGH  
**Effort:** Medium  
**Impact:** High - Saves significant time on repetitive emails

**Description:**
- Pre-defined templates for common scenarios
  - Policy renewals
  - Quote follow-ups
  - Claim updates
  - Welcome emails
  - Payment reminders
- Auto-fill client information (name, policy numbers, renewal dates)
- Merge field system: `{{client_name}}`, `{{policy_number}}`, `{{renewal_date}}`
- Template management in main app
- Quick template selection in Outlook

**Implementation Notes:**
- Backend: New EmailTemplate model
- API endpoints: GET /api/email-templates, GET /api/email-templates/:id/render
- Frontend: Template selector dropdown in compose mode
- Variable replacement logic for client-specific data

---

### 2. Quick Client Summary Panel
**Priority:** HIGH  
**Effort:** Medium  
**Impact:** High - Provides critical context without leaving Outlook

**Description:**
- Expandable section showing comprehensive client overview
- Active policies with status, premium, renewal dates
- Outstanding todos count with quick view
- Recent activity/notes (last 5 interactions)
- Open claims count (if applicable)
- Total premium/earnings from client
- Quick stats: policy count, years as client

**Implementation Notes:**
- Backend: New endpoint GET /api/clients/:code/summary
- Aggregate data from multiple tables
- Cache-friendly response structure
- Collapsible sections in UI

---

### 3. Quick Link to Full Client Record
**Priority:** MEDIUM  
**Effort:** Low  
**Impact:** Medium - Reduces context switching

**Description:**
- Button to open client detail page in default browser
- Deep links to specific sections
  - Policies tab
  - Documents tab
  - Todos tab
  - Activity/events tab
- "View in App" button prominently displayed

**Implementation Notes:**
- Simple URL construction
- Office.js: Shell.openExternal() or window.open()
- Format: https://app.kmartel.com/clients/:customer_code?tab=policies

---

### 4. Display Client's Outstanding Todos
**Priority:** HIGH  
**Effort:** Low  
**Impact:** Medium - Quick visibility into pending tasks

**Description:**
- List of incomplete todos for current client
- Show: priority, category, due date, description
- Quick complete button (mark as done without leaving Outlook)
- Filter: overdue, today, upcoming
- Badge count on section header

**Implementation Notes:**
- Backend: Existing endpoint GET /api/clients/:code/todos
- Filter for completed=false
- Frontend: Collapsible todo list
- PATCH endpoint to mark complete

---

### 5. Batch Document Attachment
**Priority:** MEDIUM  
**Effort:** Low  
**Impact:** Medium - Faster document sharing

**Description:**
- Select multiple documents with checkboxes
- "Attach Selected" button
- Pre-defined document sets/packages
  - "Policy Package" = cert + coverage schedule + invoice
  - "Renewal Package" = renewal notice + current policy
  - Custom sets saved per user
- Attach all with one click

**Implementation Notes:**
- Frontend: Checkbox selection state
- Loop through Office.js addFileAttachmentAsync
- Backend: Document sets API (future enhancement)

---

## Medium Priority Features - Enhanced Communication

### 6. Quick Notes/Client Log Entry
**Priority:** MEDIUM  
**Effort:** Low  
**Impact:** Medium - Keeps communication history complete

**Description:**
- Add brief note/log entry to client record
- Different from todos - just for record-keeping
- Categories: phone call, in-person meeting, email discussion, general
- Timestamp and user automatically recorded
- Character limit (500 chars) for quick entries

**Implementation Notes:**
- Backend: Use existing ClientEvent model or create Note model
- Endpoint: POST /api/clients/:code/notes
- Simple textarea in add-in
- No follow-up date required

---

### 7. Recent Email History
**Priority:** MEDIUM  
**Effort:** Medium  
**Impact:** Medium - Avoid duplicate communications

**Description:**
- Show last 5-10 emails with this client
- Display: date, subject, snippet
- Click to open in Outlook (if available)
- Filter: sent vs received
- Prevents sending duplicate follow-ups

**Implementation Notes:**
- Requires EmailArchive table implementation
- Backend: GET /api/clients/:code/emails
- Consider Exchange Graph API integration for real email history
- MVP: Show archived emails only

---

### 8. Smart Suggestions Based on Context
**Priority:** LOW  
**Effort:** High  
**Impact:** High - Intelligent workflow assistance

**Description:**
- Context-aware suggestions
  - Policy renewal approaching → suggest renewal template
  - Quote sent recently → suggest follow-up template/todo
  - Claim open → show claim status, suggest updates
  - Birthday month → suggest birthday greeting
- Smart todo recommendations
- Document attachment suggestions

**Implementation Notes:**
- Backend: Business logic layer
- Analyze policy dates, recent activity, open claims
- Return suggestions array with actions
- Machine learning potential (future)

---

### 9. Contact Quick-Add for New Clients
**Priority:** LOW  
**Effort:** Medium  
**Impact:** Medium - Faster prospect onboarding

**Description:**
- If email not recognized, show "Add New Client" option
- Pre-fill form with:
  - Name (from sender display name)
  - Email address
  - Phone (if in signature)
- Minimal required fields
- Creates client and returns to normal add-in view

**Implementation Notes:**
- Backend: POST /api/clients (quick-add version)
- Parse email signature for contact info
- Client type: "Prospect" by default
- Generate customer_code automatically

---

## Lower Priority Features - Nice to Have

### 10. Calendar Integration
**Priority:** LOW  
**Effort:** Medium  
**Impact:** Low - Convenience feature

**Description:**
- Schedule callbacks/meetings directly
- Send meeting invitations with client info
- Sync with renewal dates and follow-up reminders
- Add to Outlook calendar with client context

**Implementation Notes:**
- Office.js Mailbox.item.displayNewAppointmentForm
- Pre-fill attendees, subject, body
- Optional: sync to todo as meeting reminder

---

### 11. Document Preview
**Priority:** LOW  
**Effort:** High  
**Impact:** Low - Ensures correct selection

**Description:**
- View document contents before attaching
- Thumbnail or quick preview
- Support for PDF, images, Office docs
- Reduces accidental wrong attachments

**Implementation Notes:**
- Backend: PDF thumbnail generation
- Frontend: Modal preview window
- Consider file size limits
- Security: ensure user has permission

---

### 12. Email Categorization/Tagging
**Priority:** LOW  
**Effort:** Medium  
**Impact:** Low - Better organization

**Description:**
- Tag archived emails with categories
  - Claim
  - Renewal
  - Quote Request
  - Policy Change
  - General Inquiry
- Auto-suggest based on content
- Searchable in main app

**Implementation Notes:**
- Requires EmailArchive table enhancement
- Add tags/categories field
- Basic keyword detection for auto-suggestions
- Tag management UI

---

### 13. Policy Search Within Add-in
**Priority:** LOW  
**Effort:** Medium  
**Impact:** Low - Specialized use case

**Description:**
- Search by policy number
- Show policy details without leaving Outlook
- Attach specific policy documents
- View coverage, premium, dates

**Implementation Notes:**
- Backend: GET /api/policies/search?q=:number
- Policy detail view in add-in
- Related documents for quick attachment

---

### 14. Referral Tracking
**Priority:** LOW  
**Effort:** Low  
**Impact:** Low - Specialized feature

**Description:**
- Show client's referral credit balance
- Option to mention referral program in email
- Track referral sources
- Quick referral documentation

**Implementation Notes:**
- Requires referral system in place
- Display referral info in client summary
- Template variables for referral mentions

---

### 15. Multi-Client Support
**Priority:** LOW  
**Effort:** High  
**Impact:** Low - Edge case

**Description:**
- Handle emails with multiple client recipients
- Show all recognized clients
- Batch operations
  - Add same todo to multiple clients
  - Archive to multiple client files
- Useful for group communications

**Implementation Notes:**
- Detect multiple client emails in recipients
- UI: Multi-select client view
- Backend: Batch operation endpoints

---

## Recommended Implementation Order

### Phase 1 (Next Sprint)
1. ✅ Todo creation (COMPLETED)
2. Outstanding Todos Display
3. Quick Link to Full Client Record

### Phase 2 (Following Sprint)
4. Email Templates with Merge Fields
5. Quick Client Summary Panel

### Phase 3 (Future)
6. Batch Document Attachment
7. Quick Notes/Client Log Entry
8. Recent Email History

### Phase 4 (Low Priority / As Needed)
9. Smart Suggestions
10. Contact Quick-Add
11. Remaining features as requested

---

## Technical Considerations

### Performance
- Cache client data for session
- Minimize API calls (batch requests where possible)
- Lazy load heavy features (summaries, history)

### Security
- Maintain JWT token authentication
- Validate all client access permissions
- Secure document downloads

### User Experience
- Keep interface clean and uncluttered
- Collapsible sections for optional features
- Loading states for all async operations
- Clear error messages

### Maintenance
- Version API endpoints
- Backward compatibility considerations
- Feature flags for gradual rollout

---

## Feature Requests Log
*Add user-requested features here with date and priority*

| Date | Feature | Priority | Status | Notes |
|------|---------|----------|--------|-------|
| 2026-01-29 | Todo creation | HIGH | ✅ Complete | MVP feature |
| | | | | |

