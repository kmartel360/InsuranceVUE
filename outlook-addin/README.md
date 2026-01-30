# Insurance Client Manager - Outlook Add-in

MVP Outlook add-in for managing client communications directly from Outlook.

## Features

### ✅ MVP (Current)
- **Client Lookup**: Automatically identifies clients by email address
- **Document Attachment**: Browse and attach generated documents to emails
- **Email Archiving**: Save received emails to client records

### 🚧 Future Enhancements
- Email templates with placeholders
- Quick policy lookup
- Create todos from emails
- Email scheduling

## Setup Instructions

### 1. Deploy Add-in Files

The add-in files need to be hosted on your server with HTTPS:

```bash
# Copy outlook-addin folder to your web server
scp -r outlook-addin/* user@insurance.kmartel.com:/var/www/insurance/outlook-addin/
```

### 2. Update manifest.xml

Edit `manifest.xml` and update these URLs to match your deployment:
- Icon URLs (lines 11-13)
- SourceLocation URLs (lines 100-101)

For local testing:
```xml
<SourceLocation DefaultValue="https://localhost:3000/outlook-addin/taskpane.html"/>
```

For production:
```xml
<SourceLocation DefaultValue="https://insurance.kmartel.com/outlook-addin/taskpane.html"/>
```

### 3. Configure API URL

Edit `taskpane.js` and set the correct API URL:

```javascript
// For production
const API_BASE_URL = 'https://api.kmartel.com/api';

// For local development
const API_BASE_URL = 'http://localhost:5000/api';
```

### 4. Sideload the Add-in (Testing)

#### Outlook on Windows
1. Save `manifest.xml` to a network share or local folder
2. Open Outlook
3. Go to **File > Manage Add-ins**
4. Click **+ Add a custom add-in**
5. Select **Add from file**
6. Browse to your `manifest.xml` file

#### Outlook on Web
1. Go to https://outlook.office.com
2. Click Settings (gear icon) > **View all Outlook settings**
3. Go to **Mail > Customize actions > Get Add-ins**
4. Click **My add-ins** > **+ Add a custom add-in**
5. Select **Add from URL** and enter:
   ```
   https://insurance.kmartel.com/outlook-addin/manifest.xml
   ```

### 5. Authentication

The add-in requires a valid JWT token to access the API. Users need to:

1. Log in to the Insurance Management System (https://insurance.kmartel.com)
2. The auth token will be stored in localStorage
3. The Outlook add-in will use this token for API calls

## API Endpoints

The following endpoints are added to support the Outlook add-in:

### Client Lookup
```
GET /api/clients/lookup-by-email?email=client@example.com
```

### Get Client Documents
```
GET /api/clients/{customer_code}/documents
```

### Download Document
```
GET /api/documents/{document_id}/download
```

### Archive Email
```
POST /api/clients/{customer_code}/emails
{
  "subject": "Email subject",
  "from": "sender@example.com",
  "date": "2026-01-29T10:30:00",
  "body": "Email body text"
}
```

## File Structure

```
outlook-addin/
├── manifest.xml          # Add-in manifest (installation file)
├── taskpane.html        # Main UI
├── taskpane.js          # Vue.js app logic
├── commands.html        # Required empty file
└── assets/              # Icons (create this folder)
    ├── icon-16.png
    ├── icon-32.png
    └── icon-80.png
```

## Icons

You need to create three icon files:
- `icon-16.png` (16x16px)
- `icon-32.png` (32x32px)
- `icon-80.png` (80x80px)

Use your company logo or a generic insurance icon.

## Testing Checklist

- [ ] Add-in loads in Outlook desktop
- [ ] Add-in loads in Outlook web
- [ ] Client lookup works for existing clients
- [ ] Shows "not found" for unknown emails
- [ ] Document list loads correctly
- [ ] Documents attach to email successfully
- [ ] Save email function works
- [ ] Error messages display properly
- [ ] Authentication token persists

## Troubleshooting

### Add-in doesn't load
- Check browser console (F12) for errors
- Verify manifest.xml URLs are correct and accessible
- Ensure HTTPS is used (Office requires HTTPS)

### Authentication fails
- Log in to https://insurance.kmartel.com first
- Check that token is stored in localStorage
- Verify CORS headers allow requests from Outlook domains

### Documents won't attach
- Check that document URLs are publicly accessible
- Verify file permissions on server
- Check Office.js console for attachment errors

## Production Deployment

1. **Update URLs** in manifest.xml and taskpane.js
2. **Create icons** and upload to server
3. **Test thoroughly** in both Outlook desktop and web
4. **Publish manifest** to organization's add-in catalog or Microsoft AppSource

## Support

For issues or questions, contact the development team.
