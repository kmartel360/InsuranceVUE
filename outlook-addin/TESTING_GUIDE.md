# Outlook Add-in Testing Guide

Quick guide to install and test the Outlook add-in locally.

---

## Prerequisites

Before testing, you need:

1. **Web Server with HTTPS** - Office add-ins require secure connections
2. **Files uploaded** to a web-accessible location
3. **Outlook Desktop or Outlook on the Web**

---

## Option 1: Quick Test with Local Server (Recommended for Dev)

### Step 1: Install a Local HTTPS Server

Use `http-server` with SSL:

```powershell
# Install http-server globally (if not already installed)
npm install -g http-server

# Navigate to the outlook-addin folder
cd "D:\Insurance Client Management\outlook-addin"

# Generate self-signed certificate (one-time setup)
# You'll need OpenSSL installed, or use existing certs
```

### Step 2: Serve Files Locally with HTTPS

```powershell
# If you have SSL cert and key:
http-server -S -C cert.pem -K key.pem -p 8443

# Files will be served at: https://localhost:8443
```

### Step 3: Update manifest.xml URLs

Edit `manifest.xml` and update all URLs to point to localhost:

```xml
<!-- Change all URLs from production to local -->
<bt:Url id="Taskpane.Url" DefaultValue="https://localhost:8443/taskpane.html" />
<bt:Url id="Commands.Url" DefaultValue="https://localhost:8443/commands.html" />

<!-- Update icon URLs too -->
<Icon>
  <bt:Image size="16" resid="Icon.16x16" />
  <bt:Image size="32" resid="Icon.32x32" />
  <bt:Image size="80" resid="Icon.80x80" />
</Icon>
```

---

## Option 2: Deploy to Production Web Server

### Step 1: Upload Files

Upload all files to your web server (e.g., https://insurance.kmartel.com/outlook-addin/):
- taskpane.html
- taskpane.js
- commands.html
- manifest.xml
- icon-16.png (create)
- icon-32.png (create)
- icon-80.png (create)

### Step 2: Verify HTTPS

Visit https://insurance.kmartel.com/outlook-addin/taskpane.html to ensure it loads.

### Step 3: Update manifest.xml

Ensure all URLs in manifest.xml point to your production server.

---

## Sideloading the Add-in

### For Outlook on Windows (Desktop)

1. **Open Outlook** on your Windows machine

2. **Create a new email** (or open an existing one)

3. **Access Add-ins Menu:**
   - Click on the **"..."** (More options) in the ribbon
   - Select **"Get Add-ins"**

4. **Sideload Manifest:**
   - In the Office Add-ins dialog, click **"My Add-ins"** tab
   - At the bottom, click **"+ Add a custom add-in"**
   - Select **"Add from File..."**
   - Browse to your `manifest.xml` file
   - Click **"Install"**

5. **Accept Warning:**
   - You'll see a warning about installing an add-in from your organization
   - Click **"Install"** to proceed

6. **Add-in Installed!**
   - The add-in should now appear in your ribbon or task pane

### For Outlook on the Web (OWA)

1. **Open Outlook on the Web:** https://outlook.office365.com or https://outlook.office.com

2. **Go to Settings:**
   - Click the **gear icon** (⚙️) in the top right
   - Click **"View all Outlook settings"**

3. **Navigate to Add-ins:**
   - Go to **"General"** → **"Manage add-ins"**
   - Or directly: Settings → Mail → Customize actions → Manage add-ins

4. **Add Custom Add-in:**
   - Click **"+ Add from file"**
   - Click **"Choose File"** and select your `manifest.xml`
   - Click **"Install"**

5. **Accept Installation:**
   - Review the details and click **"Install"**

6. **Use the Add-in:**
   - Open or compose an email
   - Click **"..."** (More actions) in the toolbar
   - Your add-in should appear in the list

### For Outlook on Mac

1. **Open Outlook on Mac**

2. **Create/Open Email**

3. **Get Add-ins:**
   - Click **"Get Add-ins"** from the ribbon or message toolbar

4. **My Add-ins:**
   - Click **"My Add-ins"** tab
   - Under **"Custom add-ins"**, click **"+ Add a custom add-in"**
   - Select **"Add from file"**

5. **Select Manifest:**
   - Choose your `manifest.xml` file
   - Click **"Install"**

---

## Testing the Add-in

### 1. Test in Read Mode (Viewing an Email)

1. **Select an email** from a known client in your inbox
2. **Look for your add-in icon** in the ribbon or click "..." → Select add-in
3. **Verify it shows:**
   - Client information (if email sender is in your database)
   - Save email button
   - Create todo section

### 2. Test in Compose Mode (Writing an Email)

1. **Click "New Email"**
2. **Add a recipient** (use a client's email address from your database)
3. **Open the add-in** from the ribbon or "..." menu
4. **Verify it shows:**
   - Client information
   - Document list with attach buttons
   - Create todo section
   - Email template section with dropdown
   - Policy selector (if client has policies)

### 3. Test Each Feature

**Document Attachment:**
- Select a document and click "Attach"
- Verify it appears in the email attachments

**Todo Creation:**
- Enter a task description
- Select priority and category
- Click "Create Todo"
- Verify success message

**Email Template:**
- Select a template from dropdown
- Select a policy (if available)
- Click "Preview & Insert Template"
- Verify preview modal shows rendered content
- Click "Insert into Email"
- Verify subject and body are populated

**Save Email (Read Mode):**
- In read mode, click "Save Email to Client File"
- Verify success message

---

## Troubleshooting

### Add-in Doesn't Appear

**Check:**
- Is the web server running and accessible via HTTPS?
- Can you access taskpane.html directly in a browser?
- Are all URLs in manifest.xml correct?
- Did you accept the installation warning?

**Fix:**
- Try refreshing Outlook
- Remove and re-sideload the add-in
- Check browser console for errors (F12 in task pane)

### "Please log in to the Insurance Management System first" Error

**Issue:** Add-in can't find authentication token

**Fix:**
1. Open your main insurance app: https://insurance.kmartel.com
2. Log in normally
3. The JWT token should be stored in localStorage
4. Refresh Outlook and try the add-in again

**Alternative:**
The add-in shares authentication with the main app via localStorage. Make sure you're logged into the main app in the same browser profile.

### "Client not found" Message

**Issue:** Email sender/recipient is not in your database

**Expected Behavior:** This is normal if the email is from someone who isn't a client

**Test with Known Client:**
- Find an email from a client already in your system
- Or compose an email to a known client's email address

### SSL Certificate Errors (Localhost Testing)

**Issue:** Browser blocks self-signed certificates

**Fix:**
1. Visit https://localhost:8443/taskpane.html directly in browser
2. Click "Advanced" → "Proceed to localhost (unsafe)"
3. This tells the browser to trust the certificate
4. Restart Outlook after accepting

### Add-in Loads but Shows Blank Screen

**Check:**
- Open browser DevTools in the task pane (right-click → Inspect)
- Look for JavaScript errors in console
- Verify Office.js is loading
- Check network tab for failed API requests

**Common Issues:**
- CORS errors - ensure API server allows requests from add-in domain
- Authentication errors - ensure JWT token is valid
- API_BASE_URL incorrect in taskpane.js

### Template Preview Shows Empty or Error

**Check:**
- Is the email templates API working? Test: https://api.kmartel.com/api/email-templates
- Does the client exist in the database?
- Are there any templates created?

**Debug:**
1. Open browser console in task pane
2. Look for error messages from API calls
3. Verify network requests succeed (Status 200)

---

## Quick Development Workflow

For rapid testing during development:

```powershell
# Terminal 1: Run backend
cd "D:\Insurance Client Management"
.venv\Scripts\Activate.ps1
python run.py

# Terminal 2: Serve add-in files
cd "D:\Insurance Client Management\outlook-addin"
http-server -S -C cert.pem -K key.pem -p 8443

# Then sideload manifest.xml pointing to https://localhost:8443
```

**After making changes:**
1. Save file changes
2. Refresh Outlook task pane (or close and reopen)
3. Test changes

**Note:** You may need to remove and re-sideload the add-in if you change manifest.xml.

---

## Production Deployment Checklist

Before deploying to production:

- [ ] All files uploaded to web server with HTTPS
- [ ] manifest.xml URLs point to production server
- [ ] Icons created (16x16, 32x32, 80x80 PNG)
- [ ] API_BASE_URL in taskpane.js set to production API
- [ ] CORS configured on API server to allow requests from add-in domain
- [ ] Tested in Outlook Desktop (Windows/Mac)
- [ ] Tested in Outlook on the Web
- [ ] Tested with multiple client scenarios
- [ ] Error handling verified for all features

---

## Getting Help

If you encounter issues:

1. **Check browser console** - Most errors appear here
2. **Check network tab** - See if API calls are succeeding
3. **Test API endpoints directly** - Use Postman or browser
4. **Verify authentication** - Ensure JWT token exists in localStorage
5. **Check manifest.xml** - Ensure all URLs are correct and accessible

---

## Next Steps After Testing

Once testing is successful:

1. Deploy to production web server
2. Update manifest.xml with production URLs
3. Optionally submit to AppSource for organization-wide deployment
4. Train users on how to use the add-in features
5. Monitor usage and gather feedback for improvements

