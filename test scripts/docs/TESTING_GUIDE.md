# Document Management - Quick Testing Guide

## Ready to Test!

Phase 1 (Backend) and Phase 2 (Frontend) are now complete. Here's how to test the new document management system:

---

## Prerequisites

1. **Backend Running**: Make sure Flask server is running on port 5000
2. **Frontend Running**: Make sure Vue dev server is running (npm run dev)
3. **Database**: Migration applied (documents and document_categories tables exist)
4. **Authentication**: You need to be logged in to access the API

---

## Start Backend

```powershell
cd "d:\Insurance Client Management"
python run.py
```

Expected: Flask server running on http://localhost:5000

---

## Start Frontend

```powershell
cd "d:\Insurance Client Management\frontend-new"
npm run dev
```

Expected: Vite dev server running on http://localhost:5173 (or similar)

---

## Test Workflow

### 1. Navigate to Client Detail Page

- Go to client list
- Click on any client (e.g., customer code 123456)
- You should see the client detail page with tabs

### 2. Click "Documents" Tab

- Should be the third tab after "Policies" and "Todos"
- First time: You'll see an empty state with message:
  - "No documents yet"
  - "Upload your first document to get started"
  - Upload button

### 3. Test Upload

1. Click "Upload Document" button (primary color)
2. Upload dialog opens
3. **Drag & Drop Test**:
   - Drag a PDF file onto the drop zone
   - Drop zone should highlight in blue when dragging
   - File name appears after drop
4. **Browse Test**:
   - Click the drop zone
   - File browser opens
   - Select a file (PDF, image, or office doc)
   - File name appears
5. **Select Category** (required):
   - Dropdown shows: MVR, AUTOPLUS, LICENSE, OWNERSHIP, etc.
   - Select any category (e.g., "MVR")
6. **Select Policy** (optional):
   - Dropdown shows: "General (No Policy)" + client's policies
   - Leave as "General" or select a policy
7. **Add Notes** (optional):
   - Type some notes like "Driver's license scan"
8. **Upload**:
   - Click "Upload" button
   - Button shows loading spinner
   - Dialog closes on success
   - Green snackbar: "Document uploaded successfully"
   - Document appears in table

### 4. Verify Document in Table

Check that the table shows:

- ✅ **File Name**: Your filename with appropriate icon (PDF icon, image icon, etc.)
- ✅ **Category**: Blue chip with category name (e.g., "MVR")
- ✅ **Policy**: Policy number or "General" chip
- ✅ **Uploaded**: Today's date (e.g., "Jan 16, 2024")
- ✅ **Size**: File size (e.g., "1.2 MB" or "342.5 KB")
- ✅ **Actions**: Download icon and Delete icon

### 5. Test Category Filter

1. Upload documents with different categories
2. Use "Filter by Category" dropdown
3. Select a category (e.g., "MVR")
4. Table should show only MVR documents
5. Select "All Categories"
6. Table should show all documents again

### 6. Test Policy Filter

1. Upload documents with different policies
2. Use "Filter by Policy" dropdown
3. Select a policy
4. Table should show only documents for that policy
5. Select "General (No Policy)"
6. Table should show only general documents
7. Select "All Policies"
8. Table should show all documents

### 7. Test Download

1. Click the download icon (primary blue) on any document
2. Browser download should trigger
3. Check Downloads folder
4. Verify file has correct name and opens properly

### 8. Test Delete

1. Click the delete icon (red) on any document
2. Confirmation dialog appears:
   - "Confirm Delete"
   - "Are you sure you want to delete [filename]?"
   - "This action cannot be undone."
3. Click "Cancel" → Dialog closes, document remains
4. Click delete icon again
5. Click "Delete" → Document removed from table
6. Green snackbar: "Document deleted successfully"

### 9. Test File Validation

1. Try to upload a file > 10MB → Error message
2. Try to upload a .exe file → Error message: "File type .exe is not allowed"
3. Try to upload without selecting category → Upload button disabled

---

## Expected File Structure (Backend)

After uploading documents, check:

```
d:\Insurance Client Management\docs\
└── [CUSTOMER_CODE]\
    ├── general\
    │   └── [uuid].pdf  (e.g., a1b2c3d4-e5f6-7890-abcd-ef1234567890.pdf)
    └── [POLICY_ID]\
        └── [uuid].jpg
```

Example:

```
docs\
└── 123456\
    ├── general\
    │   ├── a1b2c3d4-e5f6-7890-abcd-ef1234567890.pdf
    │   └── b2c3d4e5-f6a7-8901-bcde-f12345678901.jpg
    └── 12345\
        └── c3d4e5f6-a7b8-9012-cdef-123456789012.pdf
```

---

## Allowed File Types

✅ **Documents**: pdf, doc, docx, txt, csv, odt, ods  
✅ **Images**: jpg, jpeg, png, gif, bmp, webp  
✅ **Spreadsheets**: xls, xlsx

❌ **Not Allowed**: exe, zip, rar, mp4, etc.

---

## 18 Available Categories

### Client Documents (13):

1. MVR - Motor Vehicle Records
2. AUTOPLUS - AutoPlus Reports
3. LICENSE - Driver Licenses
4. OWNERSHIP - Vehicle Ownership Documents
5. AUTO NB - Auto New Business
6. HOME NB - Home New Business
7. CANCELLATION - Policy Cancellation Documents
8. POLICY CHANGE - Policy Change Requests
9. QUOTE - Insurance Quotes
10. UNDERWRITING - Underwriting Documents
11. HOME NB CHECKLIST - Home New Business Checklist
12. AUTO NB CHECKLIST - Auto New Business Checklist
13. CERTIFICATE - Generated Insurance Certificates

### Business/Tax Documents (5):

14. RECEIPT - Business Expense Receipt
15. INVOICE - Business Invoice
16. BANK STATEMENT - Bank Statement
17. TAX FORM - Tax Forms T4 T5 etc
18. MILEAGE LOG - Vehicle Mileage Log

---

## Troubleshooting

### "401 Unauthorized" error

- Make sure you're logged in
- Check that auth token is in localStorage
- Backend might not be running

### "404 Not Found" error on upload

- Backend API might not be running
- Check Flask console for errors
- Verify `app/api/document.py` is imported in `app/api/__init__.py`

### File doesn't appear after upload

- Check browser console for errors
- Check Flask console for errors
- Verify `docs/` directory exists and is writable
- Check database: `SELECT * FROM documents;`

### Download doesn't work

- Check that file exists on disk
- Check file path in database matches actual location
- Verify file permissions

### Documents tab doesn't appear

- Make sure you're on a CLIENT detail page (not client list)
- Check browser console for Vue errors
- Verify DocumentsTab component is imported

---

## Database Queries for Verification

```sql
-- Check categories
SELECT * FROM document_categories ORDER BY sort_order;

-- Check documents for a client
SELECT id, filename, category_name, policy_id, file_size, created_at
FROM documents
WHERE client_customer_code = '123456'
ORDER BY created_at DESC;

-- Check file paths
SELECT id, filename, file_path FROM documents;
```

---

## Success Criteria

✅ Can upload documents with drag & drop  
✅ Can upload documents by browsing  
✅ File validation works (size and type)  
✅ Category selection required  
✅ Policy selection optional  
✅ Documents appear in table immediately after upload  
✅ Can filter by category  
✅ Can filter by policy  
✅ Can download documents  
✅ Downloaded files have correct names  
✅ Can delete documents with confirmation  
✅ Deleted documents removed from filesystem  
✅ File icons show correctly  
✅ Empty state shows when no documents  
✅ Loading states appear appropriately  
✅ Success/error messages show in snackbar

---

## Next Steps After Testing

Once testing is complete:

1. **Fix any bugs found**
2. **Gather user feedback**
3. **Proceed to Phase 3**: Category Management UI
4. **Or Phase 4**: Enhanced features (search, bulk upload, stats)
5. **Or Phase 5**: Android app support
6. **Or Phase 6**: Tax receipt UI

---

## Questions or Issues?

Document any issues with:

- What you were doing
- What you expected
- What actually happened
- Browser console errors
- Flask console errors

**Phase 2 is ready to test! 🎉**
