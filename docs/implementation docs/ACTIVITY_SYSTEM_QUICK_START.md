# Client Activity Log System - Quick Start Guide

## What is the Activity Log System?

The Activity Log System automatically tracks all important events and interactions with your insurance clients:

- **Automatic Tracking**: Policy changes, renewals, cancellations, document uploads, and document generation
- **Manual Activities**: Create custom activities for calls, meetings, follow-ups, and notes
- **Dashboard Integration**: See upcoming follow-ups at a glance
- **Client View**: All activities for a specific client in one place

---

## How to Use

### Viewing Activities

#### Main Activities Page

Navigate to **Activities** in the left menu to see all activities across all clients.

**Features**:

- **Filters**: Status (all/open/closed), Activity Type, Priority, Client Code, Search
- **Sorting**: Click column headers to sort
- **Multi-select**: Select multiple activities for bulk actions
- **Inline Toggle**: Click status chip to toggle open/closed

#### Client Activities Tab

On any client detail page, click the **Activities** tab to see activities for that specific client.

**Features**:

- **Status Filter**: All, Open, or Closed
- **New Activity Button**: Create new activity pre-filled with client
- **View Policy**: Quick link to related policy
- **Inline Toggle**: Click status chip to change status

### Creating Manual Activities

#### From Activities Page

1. Click **New Activity** button (top right)
2. Fill in the form:
   - **Activity Type**: Choose from manual, follow_up, call, meeting, note, email_sent
   - **Title**: Brief description (required)
   - **Description**: Detailed notes (optional)
   - **Priority**: Low, Medium, High, or Urgent
   - **Client**: Search and select client
   - **Follow-up Date**: Set reminder date (optional)
   - **Related Policy ID**: Link to specific policy (optional)
   - **Status**: Open or Closed
3. Click **Create**

#### From Client Page

1. Open client detail page
2. Click **Activities** tab
3. Click **New Activity** button
4. Form pre-fills with current client
5. Fill in remaining fields
6. Click **Create**

### Managing Activities

#### Toggle Status

Click the status chip (OPEN or CLOSED) on any activity to toggle its status.

**What happens**:

- Open → Closed: Sets `closed_at` timestamp and `closed_by` user
- Closed → Open: Clears `closed_at` and `closed_by`

#### Bulk Operations

1. Select multiple activities using checkboxes
2. Alert appears at top with actions:
   - **Close Selected**: Close all selected open activities
   - **Reopen Selected**: Reopen all selected closed activities

#### Edit Activity

Click the **eye icon** to view/edit an activity.

**Notes**:

- System-generated activities are **read-only** (policy events, document operations)
- Manual activities can be **edited and deleted**

#### Delete Activity

Click the **trash icon** on manual activities to delete.

**Note**: System-generated activities cannot be deleted.

---

## Activity Types Explained

### System-Generated (Automatic)

These are created automatically by the system:

| Type                    | When Created                        | Status |
| ----------------------- | ----------------------------------- | ------ |
| **policy_change**       | Policy modification (NBS, PCH, REI) | Closed |
| **policy_renewal**      | Policy renewal (RWL, RII, REW)      | Closed |
| **policy_cancellation** | Policy cancelled (XLC, CANCEL)      | Closed |
| **document_generated**  | Commercial application generated    | Closed |
| **document_uploaded**   | Document uploaded to client         | Closed |
| **certificate_issued**  | Certificate generated               | Closed |

### Manual (User-Created)

Create these manually for tracking:

| Type           | Use For                               |
| -------------- | ------------------------------------- |
| **manual**     | General tasks and activities          |
| **follow_up**  | Client follow-ups with date reminders |
| **call**       | Phone call logs                       |
| **meeting**    | Meeting notes and outcomes            |
| **note**       | General notes and observations        |
| **email_sent** | Email communication logs              |

---

## Priority Levels

| Priority   | Color  | When to Use                               |
| ---------- | ------ | ----------------------------------------- |
| **Urgent** | Red    | Immediate action required, time-sensitive |
| **High**   | Orange | Important, needs attention soon           |
| **Medium** | Blue   | Normal priority, handle in due course     |
| **Low**    | Green  | Nice to have, can wait                    |

---

## Dashboard Widget

### Upcoming Follow-ups

Shows the next 5 activities with follow-up dates.

**Displayed Information**:

- Priority chip (color-coded)
- Activity title
- Client name (clickable)
- Activity type
- Follow-up date (highlighted in orange)

**Actions**:

- Click activity to go to Activities page
- Click client name to go to Client detail page
- Click "View All" to see all activities

---

## Best Practices

### Follow-up Dates

- Always set follow-up dates for activities that need action
- Use realistic dates - don't set everything to today
- Review upcoming follow-ups daily from the dashboard widget

### Priorities

- Reserve "Urgent" for true emergencies
- Most activities should be Medium or Low
- Use High for important client deadlines

### Status Management

- Close activities when complete
- Don't leave old activities open forever
- Use bulk close for completed activities

### Descriptions

- Add details in the description field
- Include outcomes, next steps, or key information
- Future you (and your team) will thank you

---

## Filtering Tips

### Main Activities Page

**Find all open follow-ups for this week**:

- Status: Open
- Activity Type: follow_up
- Sort by: follow_up_date

**Find all urgent policy cancellations**:

- Activity Type: policy_cancellation
- Priority: Urgent
- Status: Open

**Find activities for specific client**:

- Client Customer Code: (enter code)
- Status: All (to see history)

### Client Page

**See what needs attention**:

- Status Filter: Open
- Sort by follow_up_date (click column header)

**Review completed work**:

- Status Filter: Closed
- Sort by closed_at (newest first)

---

## Integration with Other Features

### Policies

- All policy events automatically create activities
- Activities link back to the policy
- Click policy number to view policy details

### Documents

- Document uploads create activities
- Document generation creates activities
- Activities link to the document for quick access

### Client History

- Activities tab shows complete client interaction history
- Combines automatic tracking with manual notes
- Timeline view of all client touchpoints

---

## API Integration

For developers building integrations:

### Endpoints

```
GET    /api/activities                  # List with filters
GET    /api/activities/<id>             # Get single activity
POST   /api/activities                  # Create activity
PUT    /api/activities/<id>             # Update activity
DELETE /api/activities/<id>             # Delete activity
POST   /api/activities/bulk-close       # Bulk close
POST   /api/activities/bulk-open        # Bulk reopen
GET    /api/activities/statistics       # Dashboard stats
```

### Example: Create Activity via API

```javascript
const response = await fetch("/api/activities", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    Authorization: "Bearer YOUR_TOKEN",
  },
  body: JSON.stringify({
    activity_type: "follow_up",
    title: "Review policy renewal options",
    description: "Client expressed interest in increasing coverage",
    priority: "high",
    status: "open",
    client_customer_code: "123456",
    follow_up_date: "2026-02-15",
    source: "manual",
  }),
});
```

---

## Troubleshooting

### Activity not appearing in client tab

- Check the status filter (All/Open/Closed)
- Verify the client_customer_code matches
- Refresh the page

### Can't edit an activity

- System-generated activities are read-only
- Only manual activities can be edited
- Look for the pencil icon to confirm it's editable

### Bulk actions not working

- Ensure you have activities selected (checkboxes)
- Can only close open activities
- Can only reopen closed activities

### Follow-up dates not showing in widget

- Widget only shows next 5 upcoming follow-ups
- Check that activities have status=open
- Verify follow_up_date is in the future

---

## Support

For issues or feature requests:

1. Check this guide first
2. Review the implementation docs
3. Contact your system administrator
4. Check the application logs

---

## Quick Reference Card

```
┌─────────────────────────────────────────────────┐
│  CLIENT ACTIVITY LOG - QUICK REFERENCE         │
├─────────────────────────────────────────────────┤
│  NEW ACTIVITY:     Click "New Activity" button  │
│  TOGGLE STATUS:    Click status chip            │
│  BULK CLOSE:       Select → "Close Selected"    │
│  EDIT:             Click eye icon               │
│  DELETE:           Click trash icon (manual)    │
│  FILTER:           Use dropdowns at top         │
│  SORT:             Click column headers         │
│  CLIENT VIEW:      Client page → Activities tab │
│  DASHBOARD:        Homepage → Upcoming Widget   │
└─────────────────────────────────────────────────┘
```

---

**Last Updated**: February 1, 2026  
**Version**: 1.0  
**System**: Insurance Client Management - Activity Log
