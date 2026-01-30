# How to Get Outlook Add-in Error Logs

## Method 1: Online Validation Tool (Recommended First Step)

**Microsoft Office Add-in Validator:**
1. Go to: https://dev.office.com/addins/validator
2. Paste your entire manifest.xml content
3. Click "Validate"
4. Review any errors or warnings

This catches most common issues like:
- Invalid XML syntax
- Missing required fields
- Schema validation errors
- URL format issues

---

## Method 2: Outlook Desktop Runtime Logging (Windows)

### Enable Runtime Logging

1. **Close Outlook completely**

2. **Open Registry Editor** (Win+R, type `regedit`)

3. **Navigate to:**
   ```
   HKEY_CURRENT_USER\Software\Microsoft\Office\16.0\Wef\Developer
   ```
   *(If "Developer" key doesn't exist, create it: Right-click Wef → New → Key → name it "Developer")*

4. **Create these DWORD values** (Right-click Developer → New → DWORD (32-bit) Value):
   
   | Name | Value |
   |------|-------|
   | `EnableLogging` | `1` |
   | `LogLevel` | `1` |

5. **Restart Outlook**

### View the Logs

Logs are written to:
```
%TEMP%\wef\
```

To open this folder:
1. Press **Win+R**
2. Type: `%TEMP%\wef\`
3. Press **Enter**

Look for files like:
- `outlookwebaddins.log` - General add-in logs
- `RuntimeErrors.log` - Runtime errors
- Files with your add-in ID in the name

**Common errors in logs:**
- "Could not load source location" - URL not reachable or not HTTPS
- "Manifest validation error" - XML schema issues
- "Icon could not be loaded" - Icon URLs returning 404
- CORS errors - API server blocking requests

---

## Method 3: Browser Developer Tools (Web/Desktop)

### For Outlook on the Web:

1. **Open Outlook on the Web**
2. **Press F12** to open Developer Tools
3. **Go to Console tab**
4. **Try installing the add-in**
5. Watch for errors in console

### For Outlook Desktop (Task Pane):

1. **Open Outlook Desktop**
2. **Open your add-in's task pane**
3. **Right-click inside the task pane** → Select **"Inspect"**
   - If "Inspect" doesn't appear, you may need to enable it:
     - File → Options → Trust Center → Trust Center Settings → Add-in Options → Enable "Allow debugging Office Add-ins"
4. **Check Console and Network tabs** for errors

---

## Method 4: Test Manifest URLs Manually

The most common issue is unreachable URLs. Test each one:

**Test in browser:**
```
https://insurance.kmartel.com/outlook-addin/taskpane.html
https://insurance.kmartel.com/outlook-addin/commands.html
https://insurance.kmartel.com/outlook-addin/assets/icon-16.png
https://insurance.kmartel.com/outlook-addin/assets/icon-32.png
https://insurance.kmartel.com/outlook-addin/assets/icon-80.png
```

**Check for:**
- ✅ All URLs return 200 OK (not 404, 403, or 500)
- ✅ All URLs use HTTPS (not HTTP)
- ✅ No certificate errors
- ✅ No authentication required (or auth configured properly)
- ✅ Icons are valid PNG files in correct sizes

---

## Method 5: Use Office-Addin-Debugging

Microsoft provides a CLI tool for validation:

```powershell
# Install the tool
npm install -g office-addin-debugging office-addin-manifest

# Validate manifest
npx office-addin-manifest validate manifest.xml

# This will show detailed validation errors
```

---

## Method 6: Event Viewer (Windows)

For Windows users, check system event logs:

1. **Open Event Viewer** (Win+R, type `eventvwr`)
2. Navigate to: **Windows Logs** → **Application**
3. Filter by **Source: Office***
4. Look for errors around the time you tried to install

---

## Common Installation Errors & Fixes

### Error: "Add-in installation failed" (Generic)

**Likely Causes:**
1. **Unreachable URLs** - Files not uploaded or server down
2. **Invalid icons** - Missing or wrong format/size
3. **HTTPS required** - Using HTTP instead of HTTPS
4. **Certificate issues** - Invalid SSL certificate

**Quick Fix:**
- Test all URLs in browser
- Ensure HTTPS is working
- Check icon files exist and are valid PNG

### Error: "Manifest validation failed"

**Likely Causes:**
- Invalid XML syntax
- Missing required fields
- Wrong schema version
- Invalid GUID format

**Quick Fix:**
- Use online validator (Method 1)
- Check XML is well-formed
- Verify all required fields present

### Error: "Could not load source location"

**Likely Causes:**
- taskpane.html or commands.html not found (404)
- Server blocking requests
- CORS issues
- Network firewall blocking

**Quick Fix:**
- Visit URLs directly in browser
- Check server logs for 404s
- Ensure files are in correct location

### Error: "Icon could not be loaded"

**Likely Causes:**
- Icon files missing (404)
- Wrong image format (not PNG)
- Wrong image dimensions
- File corruption

**Quick Fix:**
- Create icon files if missing
- Ensure correct sizes: 16x16, 32x32, 80x80 pixels
- Use PNG format
- Test URLs in browser

### Error: "Domain not in AppDomains"

**Likely Causes:**
- API domain not listed in AppDomains
- Cross-domain request blocked

**Quick Fix:**
- Add domain to AppDomains section in manifest
```xml
<AppDomains>
  <AppDomain>https://insurance.kmartel.com</AppDomain>
  <AppDomain>https://api.kmartel.com</AppDomain>
</AppDomains>
```

---

## Testing Checklist

Before installing, verify:

- [ ] All URLs in manifest.xml are correct
- [ ] All URLs return 200 OK when visited in browser
- [ ] All URLs use HTTPS
- [ ] Icon files exist and are valid PNG (16x16, 32x32, 80x80)
- [ ] taskpane.html loads without errors
- [ ] commands.html exists (even if minimal)
- [ ] Manifest.xml is valid XML (no syntax errors)
- [ ] GUID in <Id> tag is unique (not used by another add-in)
- [ ] AppDomains includes your API domain
- [ ] Server has valid SSL certificate

---

## Quick Test with Local Files (Bypass Server Issues)

If you suspect server issues, test locally first:

1. **Create a minimal working manifest:**

```xml
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<OfficeApp xmlns="http://schemas.microsoft.com/office/appforoffice/1.1"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
  xsi:type="MailApp">
  
  <Id>TEST-1234-5678-90AB-CDEF</Id>
  <Version>1.0.0.0</Version>
  <ProviderName>Test</ProviderName>
  <DefaultLocale>en-US</DefaultLocale>
  <DisplayName DefaultValue="Test Add-in"/>
  <Description DefaultValue="Test"/>
  
  <Hosts>
    <Host Name="Mailbox"/>
  </Hosts>
  
  <Requirements>
    <Sets>
      <Set Name="Mailbox" MinVersion="1.1"/>
    </Sets>
  </Requirements>
  
  <FormSettings>
    <Form xsi:type="ItemRead">
      <DesktopSettings>
        <SourceLocation DefaultValue="https://localhost:8443/test.html"/>
        <RequestedHeight>250</RequestedHeight>
      </DesktopSettings>
    </Form>
  </FormSettings>
  
  <Permissions>ReadItem</Permissions>
  
  <Rule xsi:type="RuleCollection" Mode="Or">
    <Rule xsi:type="ItemIs" ItemType="Message" FormType="Read"/>
  </Rule>
</OfficeApp>
```

2. **Create simple test.html:**
```html
<!DOCTYPE html>
<html>
<head>
    <title>Test</title>
</head>
<body>
    <h1>It works!</h1>
    <script src="https://appsforoffice.microsoft.com/lib/1/hosted/office.js"></script>
    <script>
        Office.onReady(() => {
            console.log('Office.js loaded');
        });
    </script>
</body>
</html>
```

3. **Serve with HTTPS:**
```powershell
http-server -S -p 8443
```

4. **Install this minimal manifest**

If this works, your Outlook setup is fine - issue is with your production manifest/files.

---

## Next Steps After Getting Logs

1. **Post error messages here** - Share the specific error from logs
2. **Check URLs** - Verify all manifest URLs are accessible
3. **Validate manifest** - Use online validator
4. **Test locally** - Try minimal manifest first
5. **Check certificates** - Ensure valid SSL on server

