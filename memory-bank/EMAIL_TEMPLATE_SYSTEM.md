# Email Template System - Complete Documentation

**Last Updated:** January 29, 2026  
**Status:** Production Ready - Needs documentation update for extended fields

---

## Overview

The email template system provides a flexible way to create, manage, and send personalized emails to clients using merge fields that automatically populate data from Client, Policy, and InsuranceCompany models.

### Key Features
- ✅ Template creation and management (CRUD operations)
- ✅ Variable substitution using `{variable_name}` syntax
- ✅ Live preview with sample or real data
- ✅ System vs user-created templates
- ✅ Available variables API for documentation
- ✅ Integration with client detail page for sending emails
- ✅ Support for Client, Policy, and InsuranceCompany fields
- ✅ Date and currency formatting
- ⚠️ **Documentation needs update for recent field additions**

---

## Architecture

### Database Model

**Table:** `email_template`  
**File:** [models.py](../../models.py) Lines 423-450

```python
class EmailTemplate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(128), nullable=False)  # Display name
    subject = db.Column(db.String(256), nullable=False)
    body = db.Column(db.Text, nullable=False)
    is_system = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
```

**Field Details:**
- `key`: Unique identifier (e.g., 'renewal', 'crossSellAuto') - used for API access
- `name`: Human-readable display name
- `subject`: Email subject line with variable support
- `body`: Email body content with variable support
- `is_system`: System templates cannot be deleted (only reset to defaults)
- Timestamps track creation and modification

### Backend API

**File:** [app/api/email_template.py](../../app/api/email_template.py)  
**Blueprint:** `email_template`, Prefix: `/api/email-templates`

#### Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/` | Get all templates | None |
| GET | `/<key>` | Get specific template | None |
| POST | `/` | Create new template | None |
| PUT | `/<key>` | Update template | None |
| DELETE | `/<key>` | Delete template (non-system only) | None |
| POST | `/<key>/reset` | Reset system template to default | None |
| GET | `/available-variables` | Get all merge fields | None |
| POST | `/<key>/preview` | Preview with data | None |

**Note:** Authentication likely handled at app level (no per-endpoint decorators)

### Rendering Engine

**File:** [app/utils/email_renderer.py](../../app/utils/email_renderer.py)

**Core Function:**
```python
render_email_template(template_text, client=None, policy=None, insurance_company=None)
```

**Features:**
- Regex-based variable substitution: `\{([a-zA-Z0-9_]+)\}`
- Automatic date formatting: `format_date(value)` → "January 29, 2026"
- Automatic currency formatting: `format_currency(value)` → "$1,500.00"
- Graceful handling of missing data (empty string fallback)
- Support for model relationships (e.g., `policy.line_of_business_rel.name`)

---

## Available Merge Fields

### Client Fields

| Variable | Source | Description | Example |
|----------|--------|-------------|---------|
| `{customer_code}` | `client.customer_code` | 6-digit client code | 123456 |
| `{customer_type}` | `client.customer_type` | personal/commercial | personal |
| `{name}` or `{client_name}` | `client.name` | Full name | John Smith |
| `{first_name}` | `client.first_name` | First name | John |
| `{last_name}` | `client.last_name` | Last name | Smith |
| `{first_name_2}` | `client.first_name_2` | Spouse first name | Jane |
| `{last_name_2}` | `client.last_name_2` | Spouse last name | Smith |
| `{company_name}` | `client.company_name` | Company (commercial) | ABC Corp |
| `{contact}` | `client.contact` | Contact person | John Smith |
| `{phone}` | `client.phone` | Phone number | (555) 123-4567 |
| `{email}` | `client.email` | Email address | john@example.com |
| `{address}` | `client.address` | Full address | 123 Main St... |
| `{address1}` | `client.address1` | Address line 1 | 123 Main Street |
| `{address2}` | `client.address2` | Address line 2 | Apt 4B |
| `{city}` | `client.city` | City | Anytown |
| `{province}` | `client.province` | Province/State | ON |
| `{postal_code}` | `client.postal_code` | Postal/ZIP code | 12345 |
| `{active}` | `client.active` | Active status | Yes/No |
| `{created_at}` | `client.created_at` | Date created | January 1, 2020 |
| `{updated_at}` | `client.updated_at` | Date updated | January 29, 2026 |

**Note:** Client model also has JSON fields `phones` and `emails` that are NOT currently exposed as template variables.

### Policy Fields

| Variable | Source | Description | Example |
|----------|--------|-------------|---------|
| `{policy_number}` | `policy.policy_number` | Policy number | POL-2024-001 |
| `{line_of_business}` | `policy.line_of_business_rel.name` | LOB name | Auto Insurance |
| `{start_date}` | `policy.start_date` | Policy start date | January 1, 2024 |
| `{expiry_date}` | `policy.expiry_date` | Policy expiry date | January 1, 2025 |
| `{is_renewal}` | `policy.is_renewal` | Renewal flag | Yes/No |
| `{premium}` | `policy.premium` | Original premium | $1,500.00 |
| `{latest_premium}` | `policy.latest_premium` | Current premium | $1,500.00 |
| `{is_active}` | `policy.is_active` | Active status | Yes/No |
| `{commission_rate}` | `policy.commission_rate` | Commission rate | 15.00% |
| `{statement_month}` | `policy.statement_month` | Statement month | January 1, 2024 |
| `{actual_commission}` | `policy.actual_commission` | Commission amount | $225.00 |

### Insurance Company Fields

| Variable | Source | Description |
|----------|--------|-------------|
| `{insurance_company_name}` | `insurance_company.name` | Company name |
| `{insurance_company_phone}` | `insurance_company.phone` | Company phone |
| `{insurance_company_address1}` | `insurance_company.address1` | Address line 1 |
| `{insurance_company_address2}` | `insurance_company.address2` | Address line 2 |
| `{insurance_company_city}` | `insurance_company.city` | City |
| `{insurance_company_province}` | `insurance_company.province` | Province |
| `{insurance_company_postal_code}` | `insurance_company.postal_code` | Postal code |

---

## Default System Templates

### 1. Renewal Reminder (`renewal`)
**Purpose:** Notify clients about upcoming policy renewals  
**Key Variables:** `{client_name}`, optional policy fields  
**Use Case:** Send 30-60 days before expiry date

### 2. Cross-Sell Auto (`crossSellAuto`)
**Purpose:** Offer auto insurance to home insurance clients  
**Key Variables:** `{client_name}`  
**Use Case:** Bundle discount opportunities

### 3. Cross-Sell Home (`crossSellHome`)
**Purpose:** Offer home insurance to auto insurance clients  
**Key Variables:** `{client_name}`, `{company_name}` (optional)  
**Use Case:** Bundle discount opportunities

### 4. Commercial Insurance Review (`commercial`)
**Purpose:** Annual review for commercial clients  
**Key Variables:** `{client_name}`, `{company_name}`  
**Use Case:** Renewal time, coverage review

### 5. Referral Request (`referralRequest`)
**Purpose:** Ask satisfied clients for referrals  
**Key Variables:** `{client_name}`  
**Use Case:** Post-sale, after renewal

---

## Frontend Integration

### Email Templates Management Page

**File:** [frontend-new/src/views/pages/email-templates.vue](../../frontend-new/src/views/pages/email-templates.vue)

**Features:**
- Template list with icons and colors
- Live editor for subject and body
- Variable insertion helper
- Preview functionality
- Create/edit/delete operations
- Reset system templates

**UI Components:**
- Template selector (sidebar)
- Subject line editor
- Body text editor (multiline)
- Variable reference drawer
- Preview dialog
- Save/Reset buttons

### Client Detail Page Integration

**File:** [frontend-new/src/views/pages/clients/[customerCode].vue](../../frontend-new/src/views/pages/analytics/earnings.vue)

**Usage:**
```javascript
// Load all templates
const emailTemplates = ref({})
await emailTemplateApi.getAll()

// Render template with client data
const sendEmail = async (templateKey) => {
  const template = emailTemplates.value[templateKey]
  
  // Preview endpoint renders with client/policy data
  const preview = await emailTemplateApi.preview(templateKey, {
    customer_code: client.customer_code,
    policy_id: selectedPolicy?.id
  })
  
  // Opens email client with rendered subject and body
  window.location.href = `mailto:${client.email}?subject=${encodeURIComponent(preview.subject)}&body=${encodeURIComponent(preview.body)}`
}
```

**Features:**
- Radio button template selector
- "Blank Email" option
- Pre-render templates before sending
- Integration with client's active policies
- Default to 'renewal' template if available

### API Service

**File:** [frontend-new/src/services/api.js](../../frontend-new/src/services/api.js) Lines 364-395

```javascript
export const emailTemplateApi = {
  getAll: () => api.get('/email-templates'),
  get: (key) => api.get(`/email-templates/${key}`),
  create: (data) => api.post('/email-templates', data),
  update: (key, data) => api.put(`/email-templates/${key}`, data),
  delete: (key) => api.delete(`/email-templates/${key}`),
  reset: (key) => api.post(`/email-templates/${key}/reset`),
  getAvailableVariables: () => api.get('/email-templates/available-variables'),
  preview: (key, data) => api.post(`/email-templates/${key}/preview`, data)
}
```

---

## Usage Examples

### Creating a New Template

**API Request:**
```json
POST /api/email-templates
{
  "key": "welcome",
  "name": "Welcome Email",
  "subject": "Welcome to Our Agency, {client_name}!",
  "body": "Dear {client_name},\n\nThank you for choosing us for your insurance needs.\n\nYour customer code is: {customer_code}\n\nBest regards"
}
```

### Previewing with Client Data

**API Request:**
```json
POST /api/email-templates/renewal/preview
{
  "customer_code": "123456",
  "policy_id": 42
}
```

**Response:**
```json
{
  "subject": "Your Policy Renewal - Action Required",
  "body": "Dear John Smith,\n\nI hope this message finds you well...",
  "using_sample_data": false
}
```

### Rendering in Code

```python
from app.utils.email_renderer import render_email_template
from models import Client, Policy

client = Client.query.get('123456')
policy = Policy.query.get(42)

subject = render_email_template(template.subject, client, policy)
body = render_email_template(template.body, client, policy)
```

---

## Outstanding Issues & Improvements Needed

### 🚨 High Priority

1. **Documentation Outdated**
   - Variable reference needs to include ALL current fields
   - `available-variables` endpoint response is comprehensive but docs lag behind
   - Frontend VariableReference component may not show all fields

2. **JSON Field Support Missing**
   - Client has `phones` and `emails` JSON arrays
   - These are NOT accessible as template variables
   - Need: `{client_phones[0]}`, `{client_emails[0]}`, or similar syntax

3. **Limited Relationship Support**
   - Only `line_of_business_rel` relationship is supported
   - Missing: Referral source, other related data
   - Need: Better navigation of model relationships

### ⚠️ Medium Priority

4. **No Email History/Tracking**
   - System doesn't track sent emails
   - No way to see email history per client
   - Consider: EmailLog or EmailHistory table

5. **No Authentication on Endpoints**
   - All endpoints are unprotected
   - Relies on application-level auth
   - Risk: Ensure protection at higher level

6. **No Validation**
   - No validation of variable names in templates
   - Invalid variables just render as empty strings
   - Could add: Template validation on save

### 💡 Nice to Have

7. **Limited Preview Options**
   - Preview requires specific client/policy IDs
   - Sample data is hardcoded
   - Could add: Random sample selection

8. **No Scheduling**
   - Templates sent immediately via mailto:
   - No way to schedule sends
   - Could add: Email queue system

9. **No A/B Testing**
   - Can't test different template variations
   - No tracking of open rates, click rates
   - Consider: Integration with email service (SendGrid, Mailchimp)

---

## Integration with Outlook Add-in

### Requirements for Add-in

The Outlook add-in needs to:

1. **Fetch Available Templates**
   ```javascript
   GET /api/email-templates
   // Returns all templates with key, name, subject, body
   ```

2. **Render Template with Client Context**
   ```javascript
   POST /api/email-templates/{key}/preview
   {
     "customer_code": "123456",  // From add-in's identified client
     "policy_id": null,           // Optional: if specific policy selected
     "use_sample_data": false
   }
   ```

3. **Insert Rendered Content into Email**
   ```javascript
   Office.context.mailbox.item.subject.setAsync(renderedSubject)
   Office.context.mailbox.item.body.setAsync(renderedBody, {
     coercionType: Office.CoercionType.Text
   })
   ```

### Recommended Add-in Flow

1. User opens compose window in Outlook
2. Add-in identifies client by recipient email
3. Add-in loads list of available templates
4. User selects template from dropdown
5. Add-in calls preview endpoint with client data
6. Add-in inserts rendered subject and body into email
7. User can edit before sending

### Add-in Features to Build

✅ **Already Decided:**
- Template selector dropdown in add-in UI
- Automatic client context detection
- Render and insert into compose window

⚠️ **To Consider:**
- Should we show template preview before insertion?
- Should templates be filtered by client type (personal vs commercial)?
- Should we cache templates or fetch on each use?
- How to handle policy selection if client has multiple policies?
- Should we allow variable override/editing in add-in?

---

## Technical Considerations

### Performance
- Templates loaded once and cached in frontend
- Rendering is fast (simple regex replacement)
- Preview endpoint does DB queries for actual data
- Consider: Redis caching for frequently accessed clients/policies

### Security
- No XSS risk (templates are admin-created, not user input)
- No SQL injection (using ORM)
- Variables cannot execute code
- Email content sanitization handled by email client

### Scalability
- Templates stored in DB (not filesystem)
- No file attachments in template system
- Rendering is stateless
- Can scale horizontally without shared state

### Error Handling
- Missing variables render as empty strings (graceful degradation)
- Missing client/policy data falls back to sample data in preview
- Invalid template keys return 404
- System templates protected from deletion

---

## Future Enhancements

### Short Term
1. Update documentation for all available variables
2. Add JSON field support (`phones`, `emails`)
3. Add template validation on save
4. Build Outlook add-in template integration

### Medium Term
5. Email history tracking (EmailLog table)
6. Template categories/tags for organization
7. Template search functionality
8. Variable autocomplete in editor

### Long Term
9. Rich text/HTML email support
10. Email scheduling system
11. Integration with email service providers
12. A/B testing and analytics
13. Conditional content blocks
14. Multi-language template support

---

## Migration Notes

If adding new fields to models that should be available as template variables:

1. **Update email_renderer.py**
   - Add field to context dictionary in `render_email_template()`
   - Add formatting if needed (dates, currency, etc.)

2. **Update available-variables endpoint**
   - Add to `field_descriptions` dictionary
   - Ensure field is not in `excluded_fields`

3. **Update documentation**
   - Add to this file's variable tables
   - Update frontend VariableReference component

4. **Test thoroughly**
   - Ensure variable renders correctly
   - Test with null/empty values
   - Test with sample data preview

---

## Related Files

- **Model:** [models.py](../../models.py#L423-L450)
- **API:** [app/api/email_template.py](../../app/api/email_template.py)
- **Renderer:** [app/utils/email_renderer.py](../../app/utils/email_renderer.py)
- **Frontend Page:** [frontend-new/src/views/pages/email-templates.vue](../../frontend-new/src/views/pages/email-templates.vue)
- **Frontend Service:** [frontend-new/src/services/api.js](../../frontend-new/src/services/api.js#L364-L395)
- **Client Integration:** [frontend-new/src/views/pages/clients/[customerCode].vue](../../frontend-new/src/views/pages/clients/[customerCode].vue)

---

## Questions for Outlook Add-in Implementation

1. Should templates be filtered by client type (personal vs commercial)?
2. If client has multiple policies, how should we handle policy selection?
3. Should we show a preview modal before inserting into email?
4. Should template body preserve line breaks and formatting?
5. Should we allow manual variable overrides in the add-in?
6. Should we cache template list in add-in or fetch each time?
7. Should we track which templates are used most frequently?
8. Should we support template favorites/pinning in add-in?

