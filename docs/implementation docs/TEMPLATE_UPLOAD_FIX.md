# Document Template Upload Error - RESOLVED

## Problem

Getting `net::ERR_FAILED` when trying to upload document templates through the web interface.

## Root Cause

The Flask server was not starting properly due to missing `docxtpl` dependency being imported in `app/utils/template_service.py`, which prevented the template blueprint from loading.

Additionally, when running `python run.py`, the system was using the global Python installation instead of the virtual environment where dependencies are installed.

## Issues Fixed

### 1. Server Startup Fixed

**Problem**: Flask server failing to start with `ModuleNotFoundError: No module named 'docxtpl'`

**Solution**:

- Verified `docxtpl` and `python-docx` are installed in `.venv`
- Started server using `.\.venv\Scripts\python.exe run.py` instead of just `python run.py`

### 2. File Upload Configuration Added

**File**: `app/config.py`

Added:

```python
# File upload configuration
MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB max file upload
UPLOAD_FOLDER = os.getenv('UPLOAD_FOLDER', 'instance/uploads')
TEMPLATE_FOLDER = os.getenv('TEMPLATE_FOLDER', 'instance/document_templates')
```

### 3. Enhanced Error Handling

**File**: `app/api/template.py`

Added:

- Error handler for 413 (file too large)
- Comprehensive logging in upload endpoint
- Better exception handling with detailed error messages
- File validation before processing
- Traceback logging for debugging

### 4. Template Storage Directory

Verified `instance/document_templates` directory exists for storing uploaded templates.

## Server Status

✅ Flask server running on:

- http://127.0.0.1:5000
- http://192.168.0.14:5000

## How to Start Server Correctly

**❌ Wrong (uses global Python):**

```bash
python run.py
```

**✅ Correct (uses venv Python):**

```bash
.\.venv\Scripts\python.exe run.py
```

Or activate venv first:

```bash
& .\.venv\Scripts\Activate.ps1
python run.py
```

## Testing Upload

Now try uploading a template again. The enhanced logging will show:

```
=== Template Upload Started ===
Request files: ['file']
Request form: {'name': '...', 'category': '...'}
File received: template.docx, content_type: application/vnd.openxmlformats-officedocument.wordprocessingml.document
Template name: ...
Metadata: ...
File validation passed, saving template...
Template saved successfully: ID=1
=== Template Upload Completed Successfully ===
```

If there are any errors, check the Flask terminal output for detailed logs.

## Related Files Modified

1. `app/config.py` - Added file upload configuration
2. `app/api/template.py` - Enhanced error handling and logging
3. Server startup method - Use venv Python

## Dependencies Verified

```bash
docxtpl==0.20.2
python-docx==1.2.0
jinja2==3.1.6
lxml==6.0.2
```

All installed in `.venv/lib/site-packages`
