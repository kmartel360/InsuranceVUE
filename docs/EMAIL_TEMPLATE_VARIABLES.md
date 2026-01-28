# Email Template Variable Expansion

## Overview
Email templates now support comprehensive variable substitution from Client, Policy, and Insurance Company models. This allows you to personalize emails with any field from these data models.

## Features

### 1. Available Variables Endpoint
- **Endpoint**: `GET /api/email-templates/available-variables`
- **Returns**: All available variables grouped by model (Client, Policy, InsuranceCompany)
- **Usage**: Displays all fields that can be used in email templates

### 2. Variable Reference UI Component
- **Component**: `VariableReference.vue`
- **Features**:
  - Modal dialog showing all available variables
  - Filter by model (Client, Policy, Insurance Company)
  - Search functionality
  - Click to copy or insert variables
  - Visual indicators for each model type

### 3. Enhanced Template Editor
- **Location**: `/email-templates` page
- **Features**:
  - "Insert Variable" button in template editor
  - Dynamic variable loading from API
  - Cursor-position aware variable insertion
  - Updated hints showing new capabilities

### 4. Backend Email Rendering
- **Module**: `app/utils/email_renderer.py`
- **Functions**:
  - `render_email_template(template_text, client, policy, insurance_company)`: Renders templates with actual data
  - `get_preview_context()`: Provides sample data for previewing
  - `format_date(value)`: Formats dates consistently
  - `format_currency(value)`: Formats monetary values

### 5. Preview Endpoint
- **Endpoint**: `POST /api/email-templates/{key}/preview`
- **Request Body**:
  ```json
  {
    "customer_code": "123456",  // Optional
    "policy_id": 1,              // Optional
    "use_sample_data": true      // Default: true
  }
  ```
- **Returns**: Rendered subject and body with sample or actual data

## Available Variables

### Client Variables
- `{customer_code}` - Client customer code (6 digits)
- `{customer_type}` - Client type (personal or commercial)
- `{name}` or `{client_name}` - Full name
- `{first_name}` - First name
- `{last_name}` - Last name
- `{first_name_2}` - Second person first name (spouse)
- `{last_name_2}` - Second person last name (spouse)
- `{company_name}` - Company name (for commercial clients)
- `{contact}` - Contact person
- `{phone}` - Phone number
- `{email}` - Email address
- `{address}` - Full address
- `{address1}` - Address line 1
- `{address2}` - Address line 2
- `{city}` - City
- `{province}` - Province/State
- `{postal_code}` - Postal/ZIP code
- `{active}` - Active status (Yes/No)
- `{created_at}` - Date created (formatted)
- `{updated_at}` - Date updated (formatted)

### Policy Variables
- `{policy_number}` - Policy number
- `{line_of_business}` - Line of business name
- `{start_date}` - Policy start date (formatted)
- `{expiry_date}` - Policy expiry date (formatted)
- `{is_renewal}` - Is renewal policy (Yes/No)
- `{premium}` - Original premium amount (formatted as currency)
- `{latest_premium}` - Current premium amount (formatted as currency)
- `{is_active}` - Policy active status (Yes/No)
- `{commission_rate}` - Commission rate (percentage)
- `{statement_month}` - Statement month (formatted)
- `{actual_commission}` - Actual commission amount (formatted as currency)

### Insurance Company Variables
- `{insurance_company_name}` - Insurance company name
- `{insurance_company_phone}` - Insurance company phone
- `{insurance_company_address1}` - Insurance company address line 1
- `{insurance_company_address2}` - Insurance company address line 2
- `{insurance_company_city}` - Insurance company city
- `{insurance_company_province}` - Insurance company province
- `{insurance_company_postal_code}` - Insurance company postal code

## Usage Examples

### Example 1: Renewal Email with Policy Details
```
Subject: Your {policy_number} Policy Renewal

Dear {first_name},

Your {line_of_business} policy ({policy_number}) is expiring on {expiry_date}.

Current Premium: {latest_premium}
Policy Start Date: {start_date}

Let's review your coverage to ensure you're still protected.
```

### Example 2: Commercial Client Email
```
Subject: {company_name} Insurance Review

Dear {contact},

I hope business at {company_name} is going well. I wanted to reach out regarding your commercial insurance coverage.

Business Address: {address1}, {city}, {province}
Current Policy: {policy_number}

Let's schedule a review to ensure your coverage meets your current needs.
```

### Example 3: Cross-Sell with Insurance Company Info
```
Subject: Bundle and Save with {insurance_company_name}

Dear {first_name},

As a current client with {insurance_company_name}, you're eligible for special bundle discounts!

Your Current Premium: {latest_premium}
Potential Savings: Up to 20%

Contact us at {insurance_company_phone} to learn more.
```

## Implementation Notes

### Variable Substitution
- Variables use the format `{variable_name}`
- Missing/null values are replaced with empty strings
- Dates are formatted as "Month DD, YYYY" (e.g., "January 15, 2024")
- Currency values are formatted as "$X,XXX.XX"
- Boolean values are displayed as "Yes" or "No"

### Backwards Compatibility
- Old variables like `{client_name}` still work (aliased to `{name}`)
- Existing templates continue to function without changes
- System templates can be reset to defaults

### Frontend Integration
- Marketing page still uses client-side replacement (limited variables)
- Consider updating marketing page to use backend rendering for full variable support

## Future Enhancements
- Add custom fields support
- Template variable validation
- Rich text editor with autocomplete
- Email tracking and analytics
- Batch email sending with actual data
