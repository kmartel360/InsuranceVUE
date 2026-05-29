# Document Management System Implementation Plan

## Status: Phase 1 ✅ | Phase 2 ✅ | Phase 3 ✅ | Phase 4-6 ⏸️

**Last Updated**: Phase 3 Complete (January 16, 2026)

## Overview
A comprehensive document storage system for client files with categorization, drag-and-drop upload, and organized filesystem storage.

**Phase 1**: Backend (Database + API) - ✅ **COMPLETE**
**Phase 2**: Vue.js Frontend (Upload + List + Filters) - ✅ **COMPLETE**
**Phase 3**: Category Management (Admin UI) - ✅ **COMPLETE**
**Phases 4-6**: Remaining features (Enhanced Features, Mobile, Tax UI) - ⏸️ **PENDING**

---

## 1. Database Schema

### Documents Table
```sql
CREATE TABLE documents (
    id INTEGER PRIMARY KEY,
    
    -- Client documents (insurance-related)
    client_customer_code VARCHAR(6),           -- FK to client (NULL for business docs)
    policy_id INTEGER,                         -- Optional FK to policy (for certificates)
    
    -- Business/tax documents (agent's own receipts)
    user_id INTEGER,                           -- FK to users (NULL for client docs)
    tax_category_id INTEGER,                   -- FK to tax_category (NULL for client docs)
    expense_date DATE,                         -- Date of expense (for tax year grouping)
    expense_amount DECIMAL(10, 2),             -- Amount on receipt
    
    -- Common fields
    document_category_id INTEGER NOT NULL,     -- FK to document_categories
    document_type VARCHAR(50) NOT NULL DEFAULT 'client',  -- 'client' or 'business'
    filename VARCHAR(255) NOT NULL,            -- Original filename
    stored_filename VARCHAR(255) NOT NULL,     -- UUID-based filename on disk
    file_path TEXT NOT NULL,                   -- Full path to file
    file_size INTEGER,                         -- Size in bytes
    mime_type VARCHAR(100),                    -- e.g., application/pdf, image/jpeg
    uploaded_by VARCHAR(128),                  -- User who uploaded
    uploaded_at DATE NOT NULL,
    notes TEXT,                                -- Optional description/annotation
    metadata_json TEXT,                        -- Optional JSON for certificate holder, custom fields
    
    FOREIGN KEY (client_customer_code) REFERENCES client(customer_code) ON DELETE CASCADE,
    FOREIGN KEY (document_category_id) REFERENCES document_categories(id),
    FOREIGN KEY (policy_id) REFERENCES policy(id) ON DELETE SET NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (tax_category_id) REFERENCES tax_category(id),
    
    -- Constraint: Must be either client doc OR business doc
    CHECK (
        (document_type = 'client' AND client_customer_code IS NOT NULL) OR
        (document_type = 'business' AND user_id IS NOT NULL)
    )
)
```

### Document Categories Table
```sql
CREATE TABLE document_categories (
    id INTEGER PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,         -- e.g., "MVR", "AUTOPLUS"
    description TEXT,
    sort_order INTEGER DEFAULT 0,              -- For UI ordering
    is_active BOOLEAN DEFAULT TRUE,
    created_at DATE NOT NULL,
    updated_at DATE NOT NULL
)
```

### Initial Categories (Insurance + Business/Tax)
```python
# Initial seed data - 18 categories (DATABASE TAGS ONLY, not folders)
# Categories are used for filtering/searching, NOT for directory structure

# CLIENT DOCUMENT CATEGORIES (insurance-related)
categories_client = [
    {"name": "MVR", "description": "Motor Vehicle Records", "sort_order": 1},
    {"name": "AUTOPLUS", "description": "AutoPlus Reports", "sort_order": 2},
    {"name": "LICENSE", "description": "Driver Licenses", "sort_order": 3},
    {"name": "OWNERSHIP", "description": "Vehicle Ownership Documents", "sort_order": 4},
    {"name": "AUTO NB", "description": "Auto New Business", "sort_order": 5},
    {"name": "HOME NB", "description": "Home New Business", "sort_order": 6},
    {"name": "CANCELLATION", "description": "Policy Cancellation Documents", "sort_order": 7},
    {"name": "POLICY CHANGE", "description": "Policy Change Requests", "sort_order": 8},
    {"name": "QUOTE", "description": "Insurance Quotes", "sort_order": 9},
    {"name": "UNDERWRITING", "description": "Underwriting Documents", "sort_order": 10},
    {"name": "HOME NB CHECKLIST", "description": "Home New Business Checklist", "sort_order": 11},
    {"name": "AUTO NB CHECKLIST", "description": "Auto New Business Checklist", "sort_order": 12},
    {"name": "CERTIFICATE", "description": "Generated Insurance Certificates", "sort_order": 13},
]

# BUSINESS/TAX DOCUMENT CATEGORIES (agent expenses)
categories_business = [
    {"name": "RECEIPT", "description": "Business Expense Receipt", "sort_order": 14},
    {"name": "INVOICE", "description": "Business Invoice", "sort_order": 15},
    {"name": "BANK STATEMENT", "description": "Bank Statement", "sort_order": 16},
    {"name": "TAX FORM", "description": "Tax Forms T4 T5 etc", "sort_order": 17},
    {"name": "MILEAGE LOG", "description": "Vehicle Mileage Log", "sort_order": 18},
]

categories = categories_client + categories_business
```

**Note**: 
- Categories are **database tags only** for filtering and organization
- Directory structure is based on **customer code** and **policy ID**, not category
- Documents can be reassigned between policies (move from general to policy folder)

---

## 2. File Storage Strategy

### Directory Structure
**Base Path**: `/docs/` (aligns with existing certificates structure)

```
docs/
├── mvr/
│   ├── 123456/          # Customer code
│   │   ├── uuid1.pdf
│   │   └── uuid2.pdf
│   └── 234567/
├── autoplus/
│   └── 123456/
├── license/
├── ownership/
├── auto_nb/
├── home_nb/
├── cancellation/
├── policy_change/
├── quote/
├── underwriting/+ newly generated certificates (integrated into document system)
    ├── CLI001/
    └── CLI002/
├── home_nb_checklist/
├── auto_nb_checklist/
└── certificates/        # Existing certificate storage
```

### File Naming Strategy
- **Original filename**: Store in database for display
- **Stored filename**: `{uuid4}.{extension}` (prevents conflicts, secure)
- **Full path**: `docs/{customer_code}/{policy_id or 'general'}/{stored_filename}`
- **Examples**: 
  - Policy-specific: `docs/CLI001/12345/a1b2c3d4-e5f6-7890-abcd-ef1234567890.pdf`
  - General: `docs/CLI001/general/b2c3d4e5-f6a7-8901-bcde-f12345678901.pdf`

### Storage Options

**Option A: Local Filesystem** (Recommended for MVP)
- ✅ Simple, no external dependencies
- ✅ Fast for small/medium scale
- ✅ Easy backup (just copy folder)
- ✅ Aligns with existing certificate storage
- ❌ Doesn't scale horizontally
- ❌ No built-in CDN

**Option B: Cloud Storage (S3/Azure Blob)** (Future)
- ✅ Scales infinitely
- ✅ Built-in CDN
- ✅ Redundancy/disaster recovery
- ❌ Cost per GB
- ❌ Additional complexity
- ❌ External dependency

**Decision**: Start with **Option A** (local), design API to abstract storage so you can migrate to cloud later.

---

## 3. Backend API Endpoints

### Document Categories API

#### List Categories
```
GET /api/document-categories
Query params: ?active_only=true
Response: [
    {
        "id": 1,
        "name": "MVR",
        "description": "Motor Vehicle Records",
        "folder_name": "mvr",
        "sort_order": 1
    },
    ...
]
```

#### Create Category
```
POST /api/document-categories
Body: {
    "name": "NEW CATEGORY",
    "description": "Description here",
    "folder_name": "new_category"
}
Response: {id: 13, name: "NEW CATEGORY", ...}
```

#### Update Category
```
PUT /api/document-categories/{id}
Body: {
    "name": "Updated Name",
    "description": "Updated description",
    "sort_order": 5,
    "is_active": true
}
Note: Cannot change folder_name if documents exist
```

#### Delete Category
```
DELETE /api/document-categories/{id}
- Soft delete (set is_active=False) if documents exist
- Hard delete if no documents
```

### Documents API

#### List Documents for Client
```
GET /api/clients/{customer_code}/documents
Query params: ?category_id=1
Response: {
    "data": [
        {
            "id": 1,
            "filename": "drivers_license.pdf",
            "category": {"id": 3, "name": "LICENSE"},
            "file_size": 245760,
            "mime_type": "application/pdf",
            "uploaded_at": "2026-01-15",
            "uploaded_by": "admin",
            "notes": "Front and back"
        },
        ...
    ],
    "total": 15
}
```

#### Upload Document
```
POST /api/clients/{customer_code}/documents
Content-Type: multipart/form-data
Body:
    - file: (binary)
    - category_id: 3
    - notes: "Optional notes"
Response: {
    "id": 123,
    "filename": "license.pdf",
    "download_url": "/api/documents/123/download"
}
```

#### Get Document Metadata
```
GET /api/documents/{id}
Response: {
    "id": 123,
    "filename": "license.pdf",
    "category": {"id": 3, "name": "LICENSE"},
    "client_customer_code": "123456",
    "file_size": 245760,
    "uploaded_at": "2026-01-15",
    "notes": "Front and back"
}
```

#### Download Document
```
GET /api/documents/{id}/download
Response: Binary file stream
Headers:
    Content-Disposition: attachment; filename="license.pdf"
    Content-Type: application/pdf
```

#### Update Document Metadata
```
PUT /api/documents/{id}
Body: {
    "category_id": 4,
    "notes": "Updated notes"
}
Note: Cannot change file itself, only metadata
```

#### Delete Document
```
DELETE /api/documents/{id}
Response: 204 No Content
Action: Deletes from DB and removes file from filesystem
```

---

## 4. Backend Implementation

### Models (models.py)
```python
class DocumentCategory(db.Model):
    __tablename__ = "document_categories"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    description = db.Column(db.Text)
    folder_name = db.Column(db.String(100), nullable=False, unique=True)
    sort_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True, index=True)
    created_at = db.Column(db.Date, default=date.today)
    updated_at = db.Column(db.Date, default=date.today, onupdate=date.today)
    
    # Relationships
    documents = db.relationship('Document', back_populates='category', lazy='dynamic')
    
    def __repr__(self):
        return f"<DocumentCategory {self.name}>"

class Document(db.Model):
    __tablename__ = "documents"
    id = db.Column(db.Integer, primary_key=True)
    client_customer_code = db.Column(
        db.String(6), 
        db.ForeignKey("client.customer_code", ondelete="CASCADE"), 
        nullable=False, 
        index=True
    )
    document_category_id = db.Column(
        db.Integer, 
        db.ForeignKey("document_categories.id"), 
        nullable=False, 
    policy_id = db.Column(
        db.Integer,
        db.ForeignKey("policy.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.Text, nullable=False)
    file_size = db.Column(db.Integer)
    mime_type = db.Column(db.String(100))
    uploaded_by = db.Column(db.String(128))
    uploaded_at = db.Column(db.Date, default=date.today, nullable=False)
    notes = db.Column(db.Text)  # Optional user annotation
    metadata_json = db.Column(db.Text)  # Optional JSON (certificate holder, custom fields)
    
    # Relationships
    client = db.relationship('Client', backref='documents')
    category = db.relationship('DocumentCategory', back_populates='documents')
    policy = db.relationship('Policy', backref
    client = db.relationship('Client', backref='documents')
    category = db.relationship('DocumentCategory', back_populates='documents')
```

### Document Service (app/services/document_service.py)
```python
from werkzeug.utils import secure_filename
import uuid
import os
import shutil
from pathlib import Path

class DocumentService:
    UPLOAD_FOLDER = 'docs'  # Aligns with certificates
    ALLOWED_EXTENSIONS = {
        'pdf', 'jpg', 'jpeg', 'png', 'gif', 'bmp',  # Images
        'doc', 'docx', 'xls', 'xlsx', 'txt', 'csv',  # Documents
        'zip', 'rar'  # Archives
    }
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
    
    @staticmethod
    def validate_file(file):
        """Validate file type and size"""
        if not file or file.filename == '':
            raise ValueError("No file provided")
        
        # Check file extension
        filename = secure_filename(file.filename)
        if '.' not in filename:
            raise ValueError("File has no extension")
        
        extension = filename.rsplit('.', 1)[1].lower()
        if extension not in DocumentService.ALLOWED_EXTENSIONS:
            raise ValueError(
                f"File type '.{extension}' not allowed. "
                f"Allowed types: {', '.join(sorted(DocumentService.ALLOWED_EXTENSIONS))}"
            )
        
        return filename, extension
    policy_id=None, notes=None, uploaded_by=None):
        """Save uploaded file and create DB record"""
        # Validate file
        original_filename, extension = DocumentService.validate_file(file)
        
        # Get category (validates category_id exists)
        category = DocumentCategory.query.get_or_404(category_id)
        
        # Generate unique filename
        stored_filename = f"{uuid.uuid4()}.{extension}"
        
        # Create directory structure: docs/{customer_code}/{policy_id or 'general'}/
        policy_folder = str(policy_id) if policy_id else 'general'
        file_dir = Path(DocumentService.UPLOAD_FOLDER) / customer_code / policy_folder
        # Create directory structure: docs/{category_folder}/{customer_code}/
        file_dir = Path(DocumentService.UPLOAD_FOLDER) / category.folder_name / customer_code
        file_dir.mkdir(parents=True, exist_ok=True)
        
        full_path = file_dir / stored_filename
        
        # Save file to disk
        file.save(str(full_path))
        
        # Get file size
        file_size = os.path.getsize(str(full_path))
        
        # Validate file size after saving
        if file_size > DocumentService.MAX_FILE_SIZE:
            os.remove(str(full_path))  # Clean up
            raise ValueError(f"File size exceeds maximum allowed size of 10MB")
        
        # Create DB record
        docupolicy_id=policy_id,  # Can be None for general documents
            filename=original_filename,
            stored_filename=stored_filename,
            file_path=str(full_path),
            file_size=file_size,
            mime_type=file.content_type or f'application/{extension}',
            uploaded_by=uploaded_by,
            uploaded_at=date.today(),
            notes=notes
        )
        
        db.session.add(document)
        db.session.commit()
        
        return document
    
    @staticmethod
    def reassign_document_to_policy(document_id, new_policy_id):
        """Move document from general folder to policy folder (or between policies)"""
        document = Document.query.get_or_404(document_id)
        
        old_path = Path(document.file_path)
        if not old_path.exists():
            raise FileNotFoundError(f"Document file not found: {document.file_path}")
        
        # Determine new folder
        customer_code = document.client_customer_code
        new_policy_folder = str(new_policy_id) if new_policy_id else 'general'
        new_dir = Path(DocumentService.UPLOAD_FOLDER) / customer_code / new_policy_folder
        new_dir.mkdir(parents=True, exist_ok=True)
        
        # Move file
        new_path = new_dir / document.stored_filename
        shutil.move(str(old_path), str(new_path))
        
        # Update database
        document.policy_id = new_policy_id
        document.file_path = str(new_path)
        db.session.commit()
        
        # Clean up empty old directory
        try:
            old_path.parent.rmdir()  # Only succeeds if empty
        except OSError:
            pass  # Directory not empty, that's fine
        
        db.session.add(document)
        db.session.commit()
        
        return document
    
    @staticmethod
    def delete_document(document_id):
        """Delete document from DB and filesystem"""
        document = Document.query.get_or_404(document_id)
        
        # Delete file from filesystem
        if os.path.exists(document.file_path):
            os.remove(document.file_path)
        
        # Delete from database
        db.session.delete(document)
        db.session.commit()
    
    @staticmethod
    def get_file_path(document_id):
        """Get file path for serving/downloading"""
        document = Document.query.get_or_404(document_id)
        
        if not os.path.exists(document.file_path):
            raise FileNotFoundError(f"File not found on disk: {document.file_path}")
        
        return document.file_path, document.filename, document.mime_type
```

### policy_id = request.form.get('policy_id', type=int)  # Optional: None = general folder
    notes = request.form.get('notes', '')
    
    if not category_id:
        return {'error': 'category_id is required'}, 400
    
    try:
        document = DocumentService.save_document(
            file=file,
            customer_code=customer_code,
            category_id=category_id,
            policy_id=policy_id,  # Goes to general/ if None
@response(documents_schema)
def get_client_documents(customer_code):
    """Get all documents for a client"""
    category_id = request.args.get('category_id', type=int)
    
    query = Document.query.filter_by(client_customer_code=customer_code)
    
    if category_id:
        query = query.filter_by(document_category_id=category_id)
    
    query = query.order_by(Document.uploaded_at.desc())
    
    return {'data': query.all()}


@document_bp.route('/clients/<customer_code>/documents', methods=['POST'])
@authenticate()
def upload_document(customer_code):
    """Upload a document for a client"""
    if 'file' not in request.files:
        return {'error': 'No file provided'}, 400
    
    file = request.files['file']
    category_id = request.form.get('category_id', type=int)
    notes = request.form.get('notes', '')
    
    if not category_id:
        return {'error': 'category_id is required'}, 400
    
    try:
        document = DocumentService.save_document(
            file=file,
            customer_code=customer_code,
            category_id=category_id,
            notes=notes,
            uploaded_by=request.current_user.username  # If using auth
        )
        


@document_bp.route('/documents/<int:id>/reassign', methods=['PUT'])
@authenticate()
def reassign_document(id):
    """Reassign document to a different policy (or to general)"""
    new_policy_id = request.json.get('policy_id')  # None = move to general
    
    try:
        document = DocumentService.reassign_document_to_policy(id, new_policy_id)
        return {
            'id': document.id,
            'policy_id': document.policy_id,
            'file_path': document.file_path
        }
    except FileNotFoundError as e:
        return {'error': str(e)}, 404
    except Exception as e:
        return {'error': str(e)}, 500
        return {
            'id': document.id,
            'filename': document.filename,
            'download_url': f'/api/documents/{document.id}/download'
        }, 201
    except ValueError as e:
        return {'error': str(e)}, 400


@document_bp.route('/documents/<int:id>/download', methods=['GET'])
@authenticate()
def download_document(id):
    """Download a document"""
    try:
        file_path, filename, mime_type = DocumentService.get_file_path(id)
        
        return send_file(
            file_path,
            as_attachment=True,
            download_name=filename,
            mimetype=mime_type
        )
    except FileNotFoundError as e:
        return {'error': str(e)}, 404


@document_bp.route('/documents/<int:id>', methods=['DELETE'])
@authenticate()
def delete_document(id):
    """Delete a document"""
    try:
        DocumentService.delete_document(id)
        return '', 204
    except Exception as e:
        return {'error': str(e)}, 500


@document_bp.route('/document-categories', methods=['GET'])
@authenticate()
@response(document_categories_schema)
def get_categories():
    """Get all document categories"""
    active_only = request.args.get('active_only', 'true').lower() == 'true'
    
    query = DocumentCategory.query
    
    if active_only:
        query = query.filter_by(is_active=True)
    
    categories = query.order_by(DocumentCategory.sort_order).all()
    
    return {'data': categories}
```

### Security Considerations
```python
# 1. File Type Validation (Whitelist)
ALLOWED_EXTENSIONS = {'pdf', 'jpg', 'jpeg', 'png', ...}

# 2. File Size Limits
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

# 3. Secure Filename
from werkzeug.utils import secure_filename
filename = secure_filename(file.filename)

# 4. UUID-based Storage (prevents path traversal)
stored_filename = f"{uuid.uuid4()}.{extension}"

# 5. Authentication Required
@authenticate() on all endpoints

# 6. Virus Scanning (Optional - Future Enhancement)
import clamd
scanner = clamd.ClamdUnixSocket()
scan_result = scanner.scan_stream(file_stream)

# 7. Audit Logging
logger.info(f"Document uploaded: {document.id} by {uploaded_by}")
logger.info(f"Document downloaded: {document.id} by {current_user}")
```

---

## 5. Frontend Implementation (Vue.js)

### Client Detail Page - Documents Tab

```vue
<template>
  <div>
    <VCard>
      <VCardTitle class="d-flex align-center justify-space-between">
        <div class="d-flex align-center">
          <VIcon icon="ri-folder-line" class="me-2" />
          Documents
        </div>
        <VBtn
          color="primary"
          @click="showUploadDialog = true"
        >
          <VIcon start icon="ri-upload-line" />
          Upload Documents
        </VBtn>
      </VCardTitle>
      
      <VCardText>
        <!-- Category Filter Tabs -->
        <VTabs v-model="selectedCategory" class="mb-4">
          <VTab value="all">
            All Documents
            <VChip size="small" class="ml-2">{{ documents.length }}</VChip>
          </VTab>
          <VTab 
            v-for="cat in categories" 
            :key="cat.id"
            :value="cat.id"
          >
            {{ cat.name }}
            <VChip size="small" class="ml-2">
              {{ getDocumentCountByCategory(cat.id) }}
            </VChip>
          </VTab>
        </VTabs>
        
        <!-- Document List -->
        <VDataTable
          :headers="documentHeaders"
          :items="filteredDocuments"
          :loading="loading"
          :items-per-page="10"
        >
          <template #item.filename="{ item }">
            <div clas
          
          <template #item.policy="{ item }">
            <div v-if="item.policy_id">
              <VChip size="small" color="primary" variant="outlined">
                Policy {{ item.policy?.policy_number || item.policy_id }}
              </VChip>
            </div>
            <div v-else class="text-caption text-medium-emphasis">
              General
            </div>
          </template>s="d-flex align-center">
              <VIcon 
                :icon="getFileIcon(item.mime_type)" 
                :color="getFileIconColor(item.mime_type)"
                class="me-2" 
              />
              <div>
                <div class="font-weight-medium">{{ item.filename }}</div>
                <div v-if="item.notes" class="text-caption text-medium-emphasis">
                  {{ item.notes }}
                </div>
              </div>
            </div>
          </template>
          
          <template #item.category="{ item }">
            <VChip size="small" variant="tonal">
              {{ item.category.name }}
            </VChip>
          </template>
          
          <template #item.file_size="{ item }">
            <span class="text-caption">{{ formatFileSize(item.file_size) }}</span>
          </template>
          
          <template #item.uploaded_at="{ item }">
            <div>
              <div>{{ formatDate(item.uploaded_at) }}</div>
              <div v-if="item.uploaded_by" class="text-caption text-medium-emphasis">
                by {{ item.uploaded_by }}
              </div>
            </div>
          </template>
          
          <template #item.actions="{ item }">
            <div class="d-flex gap-1">
              <VBtn
                icon
                size="small"
                variant="text"
                color="primary"
                @click="downloadDocument(item)"
              >
                <VIcon icon="ri-download-line" />
                <VTooltip activator="parent" location="top">
                  Download
                </VTooltip>
              </VBtn>
              <VBtn(Tag) *"
                  :rules="[v => !!v || 'Category is required']"
                  prepend-inner-icon="ri-tag-line"
                />
              </VCol>
              
              <VCol cols="12">
                <VSelect
                  v-model="uploadForm.policy_id"
                  :items="clientPolicies"
                  item-title="policy_number"
                  item-value="id"
                  label="Associated Policy (optional)"
                  clearable
                  prepend-inner-icon="ri-file-list-line"
                  hint="Leave empty for general documents"
                  persistent-hint
                variant="text"
                color="info"
                @click="editDocument(item)"
              >
                <VIcon icon="ri-edit-line" />
                <VTooltip activator="parent" location="top">
                  Edit Notes
                </VTooltip>
              </VBtn>
              <VBtn
                icon
                size="small"
                variant="text"
                color="error"
                @click="confirmDelete(item)"
              >
                <VIcon icon="ri-delete-bin-line" />
                <VTooltip activator="parent" location="top">
                  Delete
                </VTooltip>
              </VBtn>
            </div>
          </template>
          
          <template #no-data>
            <div class="text-center pa-8">
              <VIcon icon="ri-file-line" size="64" color="grey" />
              <p class="text-h6 mt-4">No documents uploaded yet</p>
              <p class="text-medium-emphasis">Upload documents to get started</p>
            </div>
          </template>
        </VDataTable>
      </VCardText>
    </VCard>
    
    <!-- Upload Dialog with Drag & Drop -->
    <VDialog v-model="showUploadDialog" max-width="600">
      <VCard>
        <VCardTitle>
          <VIcon icon="ri-upload-cloud-line" class="me-2" />
          Upload Documents
        </VCardTitle>
        <VCardText>
          <VForm ref="uploadFormRef">
            <VRow>
              <VCol cols="12">
                <VSelect
                  v-model="uploadForm.category_id"
                  :items="categories"
                  item-title="name"
                  item-value="id"
                  label="Category *"
                  :rules="[v => !!v || 'Category is required']"
                  prepend-inner-icon="ri-folder-line"
                />
              </VCol>
              
              <VCol cols="12">
                <!-- Drag & Drop Zone -->
                <div
                  class="drop-zone"
                  :class="{ 'drag-over': isDragging }"
                  @drop.prevent="handleDrop"
                  @dragover.prevent="isDragging = true"
                  @dragleave="isDragging = false"
                  @click="$refs.fileInput.click()"
                >
                  <VIcon 
                    icon="ri-upload-cloud-line" 
                    size="48" 
                    :color="isDragging ? 'primary' : 'grey'"
                  />
                  <p class="text-h6 mt-2">
                    {{ isDragging ? 'Drop files here' : 'Drag files here or click to browse' }}
                  </p>
                  <p class="text-caption text-medium-emphasis">
                    Supported: PDF, Images, Documents (Max 10MB each)
                  </p>
                  <input
                    ref="fileInput"
                    type="file"
                    multiple
                    hidden
                    accept=".pdf,.jpg,.jpeg,.png,.doc,.docx,.xls,.xlsx"
                    @change="handleFileSelect"
                  />
                </div>
              </VCol>
              
              <!-- Selected Files List -->
              <VCol v-if="selectedFiles.length" cols="12">
                <VList class="border rounded">
                  <VListSubheader>
                    Selected Files ({{ selectedFiles.length }})
                  </VListSubheader>
                  <VListItem
                    v-for="(file, idx) in selectedFiles"
                    :key="idx"
                    :prepend-icon="getFileIconFromName(file.name)"
                  >
                    <VListItemTitle>{{ file.name }}</VListItemTitle>
                    <VListItemSubtitle>{{ formatFileSize(file.size) }}</VListItemSubtitle>
                    <template #append>
                      <VBtn
                        icon
                        size="small"
                        variant="text"
                        @click="removeFile(idx)"
                      >
                        <VIcon icon="ri-close-line" />
                      </VBtn>
                    </template>
                  </VListItem>
                </VList>
              </VCol>
              
              <VCol cols="12">
                <VTextarea
                  v-model="uploadForm.notes"
                  label="Notes (optional)"
                  placeholder="Add any additional notes about these documents..."
                  rows="2"
                  prepend-inner-icon="ri-file-text-line"
                />
              </VCol>
            </VRow>
          </VForm>
        </VCardText>
        <VCardActions>
          <VSpacer />
          <VBtn20px' },
  { title: 'Policy', key: 'policy', sortable: true, width: '12
            variant="text"
            @click="showUploadDialog = false"
          >
            Cancel
          </VBtn>
          <VBtn
            color="primary"
            :loading="uploading"
            :disabled="!uploadForm.category_id || selectedFiles.length === 0"
            @click="uploadDocuments"
          >
            <VIcon start icon="ri-upload-line" />
            Upload {{ selectedFiles.length }} file(s)
          </VBtn>
        </VCardActions>
      </VCard>
    </VDialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { documentApi } from '@/services/api'

const route = useRoute()

const loading = ref(false)
const documents = ref([])
const categories = ref([])
const selectedCategory = ref('all')

const showUploadDialog = ref(false)
const uploading = ref(false)
const isDragging = ref(false)
const selectedFiles = ref([])
const uploadForm = ref({
  category_id: null,
  notes: ''
})

const documentHeaders = [
  { title: 'File', key: 'filename', sortable: true },
  { title: 'Category', key: 'category', sortable: true, width: '150px' },
  { title: 'Size', key: 'file_size', sortable: true, width: '100px' },
  { title: 'Uploaded', key: 'uploaded_at', sortable: true, width: '180px' },
  { title: 'Actions', key: 'actions', sortable: false, width: '150px' },
]

const filteredDocuments = computed(() => {
  if (selectedCategory.value === 'all') {
    return documents.value
  }
  return documents.value.filter(doc => doc.category.id === selectedCategory.value)
})

const getDocumentCountByCategory = (categoryId) => {
  return documents.value.filter(doc => doc.category.id === categoryId).length
}

const loadDocuments = async () => {
  loading.value = true
  try {
    const response = await documentApi.getClientDocuments(route.params.customerCode)
    documents.value = response.data.data
  } catch (error) {
    console.error('Error loading documents:', error)
  } finally {
    loading.value = false
  }if (uploadForm.value.policy_id) {
        formData.append('policy_id', uploadForm.value.policy_id)
      }
      formData.append('notes', uploadForm.value.notes)
      
      await documentApi.uploadDocument(route.params.customerCode, formData)
    }
    
    await loadDocuments()
    showUploadDialog.value = false
    selectedFiles.value = []
    uploadForm.value = { category_id: null, polic categories:', error)
  }
}

const handleDrop = (e) => {
  isDragging.value = false
  const files = Array.from(e.dataTransfer.files)
  selectedFiles.value.push(...files)
}

const handleFileSelect = (e) => {
  const files = Array.from(e.target.files)
  selectedFiles.value.push(...files)
}

const removeFile = (index) => {
  selectedFiles.value.splice(index, 1)
}

const uploadDocuments = async () => {
  uploading.value = true
  
  try {
    for (const file of selectedFiles.value) {
      const formData = new FormData()
      formData.append('file', file)
      formData.append('category_id', uploadForm.value.category_id)
      formData.append('notes', uploadForm.value.notes)
      
      await documentApi.uploadDocument(route.params.customerCode, formData)
    }
    
    await loadDocuments()
    showUploadDialog.value = false
    selectedFiles.value = []
    uploadForm.value = { category_id: null, notes: '' }
  } catch (error) {
    console.error('Error uploading documents:', error)
    alert('Error uploading documents. Please try again.')
  } finally {
    uploading.value = false
  }
}

const downloadDocument = async (document) => {
  try {
    const response = await documentApi.downloadDocument(document.id)
    const blob = new Blob([response.data])
    const url = window.URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = document.filename
    a.click()
    window.URL.revokeObjectURL(url)
  } catch (error) {
    console.error('Error downloading document:', error)
  }
}

const confirmDelete = async (document) => {
  if (confirm(`Are you sure you want to delete "${document.filename}"?`)) {
    try {
      await documentApi.deleteDocument(document.id)
      await loadDocuments()
    } catch (error) {
      console.error('Error deleting document:', error)
      alert('Error deleting document. Please try again.')
    }
  }
}

const formatFileSize = (bytes) => {
  if (!bytes) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i]
}

const formatDate = (date) => {
  return new Date(date).toLocaleDateString()
}

const getFileIcon = (mimeType) => {
  if (mimeType.includes('pdf')) return 'ri-file-pdf-line'
  if (mimeType.includes('image')) return 'ri-image-line'
  if (mimeType.includes('word') || mimeType.includes('document')) return 'ri-file-word-line'
  if (mimeType.includes('excel') || mimeType.includes('spreadsheet')) return 'ri-file-excel-line'
  return 'ri-file-line'
}

const getFileIconColor = (mimeType) => {
  if (mimeType.includes('pdf')) return 'error'
  if (mimeType.includes('image')) return 'success'
  if (mimeType.includes('word')) return 'primary'
  if (mimeType.includes('excel')) return 'success'
  return 'grey'
}

const getFileIconFromName = (filename) => {
  const ext = filename.split('.').pop().toLowerCase()
  if (ext === 'pdf') return 'ri-file-pdf-line'
  if (['jpg', 'jpeg', 'png', 'gif'].includes(ext)) return 'ri-image-line'
  if (['doc', 'docx'].includes(ext)) return 'ri-file-word-line'
  if (['xls', 'xlsx'].includes(ext)) return 'ri-file-excel-line'
  return 'ri-file-line'
}

onMounted(() => {
  loadCategories()
  loadDocuments()
})
</script>

<style scoped>
.drop-zone {
  border: 2px dashed #ccc;
  border-radius: 12px;
  padding: 48px 24px;
  text-align: center;
  cursor: pointer;
  transition: all 0.3s;
  background: rgba(0, 0, 0, 0.02);
}

.drop-zone:hover {
  border-color: #999;
  background: rgba(0, 0, 0, 0.04);
}

.drop-zone.drag-over {
  border-color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.08);
  transform: scale(1.02);
}
</style>
```

### API Service (services/api.js)
```javascript
export const documentApi = {
  getClientDocuments: (customerCode, params = {}) =>
    axios.get(`/api/clients/${customerCode}/documents`, { params }),
  
  uploadDocument: (customerCode, formData) =>
    axios.post(`/api/clients/${customerCode}/documents`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    }),
  
  downloadDocument: (documentId) =>
    axios.get(`/api/documents/${documentId}/download`, {
      responseType: 'blob'
    }),
  
  deleteDocument: (documentId) =>
    axios.delete(`/api/documents/${documentId}`),
  
  updateDocument: (documentId, data) =>
    axios.put(`/api/documents/${documentId}`, data),
  
  getCategories: (activeOnly = true) =>
    axios.get('/api/document-categories', { 
      params: { active_only: activeOnly } 
    }),
}
```

---

## 6. Android Implementation (Future Phase)

### Document List Screen
```kotlin
@Composable
fun DocumentsTab(
    clientCode: String,
    viewModel: ClientDetailViewModel
) {
    val documents by viewModel.documents.collectAsState()
    val categories by viewModel.documentCategories.collectAsState()
    val selectedCategory by viewModel.selectedDocumentCategory.collectAsState()
    
    Column(modifier = Modifier.fillMaxSize()) {
        // Category Filter Chips
        LazyRow(
            contentPadding = PaddingValues(16.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            item {
                FilterChip(
                    selected = selectedCategory == null,
                    onClick = { viewModel.filterByCategory(null) },
                    label = { Text("All (${documents.size})") }
                )
            }
            items(categories) { category ->
                FilterChip(
                    selected = selectedCategory == category.id,
                    onClick = { viewModel.filterByCategory(category.id) },
                    label = { 
                        Text("${category.name} (${getDocCount(category.id)})") 
                    }
                )
            }
        }
        
        // Document List
        LazyColumn(
            modifier = Modifier.weight(1f)
        ) {
            items(documents) { document ->
                DocumentListItem(
                    document = document,
                    onDownload = { viewModel.downloadDocument(it) },
                    onDelete = { viewModel.deleteDocument(it) }
                )
            }
        }
        
        // FAB for Upload
        FloatingActionButton(
            onClick = { viewModel.showDocumentUploadSheet() },
            modifier = Modifier
                .align(Alignment.End)
                .padding(16.dp)
        ) {
            Icon(Icons.Default.Upload, "Upload Document")
        }
    }
}

@Composable
fun DocumentListItem(
    document: DocumentDTO,
    onDownload: (DocumentDTO) -> Unit,
    onDelete: (DocumentDTO) -> Unit
) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 8.dp)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            // File Icon
            Icon(
                painter = painterResource(getFileIcon(document.mimeType)),
                contentDescription = null,
                modifier = Modifier.size(40.dp),
                tint = getFileIconColor(document.mimeType)
            )
            
            Spacer(Modifier.width(16.dp))
            
            // File Info
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = document.filename,
                    style = MaterialTheme.typography.bodyLarge,
                    fontWeight = FontWeight.Medium
                )
                Text(
                    text = document.category.name,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = "${formatFileSize(document.fileSize)} • ${formatDate(document.uploadedAt)}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            
            // Actions
            IconButton(onClick = { onDownload(document) }) {
                Icon(Icons.Default.Download, "Download")
            }
            IconButton(onClick = { onDelete(document) }) {
                Icon(Icons.Default.Delete, "Delete")
            }
        }
    }
}
```

### File Picker
```kotlin
// Use ActivityResultContract for file picking
val pickFileLauncher = rememberLauncherForActivityResult(
    contract = ActivityResultContracts.GetMultipleContents()
) { uris ->
    if (uris.isNotEmpty()) {
        viewModel.uploadDocuments(clientCode, categoryId, uris)
    }
}

// Upload implementation in ViewModel
suspend fun uploadDocuments(clientCode: String, categoryId: Int, uris: List<Uri>) {
    _uploadState.value = UploadState.Loading
    
    uris.forEach { uri ->
        try {
            val file = prepareFileFromUri(uri)
            documentRepository.uploadDocument(clientCode, categoryId, file)
        } catch (e: Exception) {
            Timber.e(e, "Failed to upload document")
            _uploadState.value = UploadState.Error(e.message ?: "Upload failed")
        }
    }
    
    _uploadState.value = UploadState.Success
    loadDocuments(clientCode)
}
```

---

## 7. Database Migration

### Migration File (migrations/versions/xxx_add_documents.py)
```python
"""Add document management tables

Revision ID: xxx
Revises: yyy
Create Date: 2026-01-16

"""
from alembic import op
import sqlalchemy asort_order', sa.Integer(), server_default='0'),
        sa.Column('is_active', sa.Boolean(), server_default='1'),
        sa.Column('created_at', sa.Date(), nullable=False),
        sa.Column('updated_at', sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('
def upgrade():
    # Create document_categories table
    op.create_table(
        'document_categories',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('description', sa.Text()),
        sa.Column('sort_order', sa.Integer(), server_default='0'),
        sa.Column('is_active', sa.Boolean(), server_default='1'),
        sa.Column('created_at', sa.Date(), nullable=False),
        sa.Column('updated_at', sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name')
    )
    
    # Create index on is_active
    op.create_index('ix_document_categories_active', 'document_categories', ['is_active'])
    
    # Note: Categories are database tags only, NOT filesystem folders
    today = date.today().isoformat()
    op.execute(f"""
        INSERT INTO document_categories (name, description, sort_order, is_active, created_at, updated_at)
        VALUES 
            ('MVR', 'Motor Vehicle Records', 1, 1, '{today}', '{today}'),
            ('AUTOPLUS', 'AutoPlus Reports', 2, 1, '{today}', '{today}'),
            ('LICENSE', 'Driver''s Licenses', 3, 1, '{today}', '{today}'),
            ('OWNERSHIP', 'Vehicle Ownership Documents', 4, 1, '{today}', '{today}'),
            ('AUTO NB', 'Auto New Business', 5, 1, '{today}', '{today}'),
            ('HOME NB', 'Home New Business', 6, 1, '{today}', '{today}'),
            ('CANCELLATION', 'Policy Cancellation Documents', 7, 1, '{today}', '{today}'),
            ('POLICY CHANGE', 'Policy Change Requests', 8, 1, '{today}', '{today}'),
            ('QUOTE', 'Insurance Quotes', 9, 1, '{today}', '{today}'),
            ('UNDERWRITING', 'Underwriting Documents', 10, 1, '{today}', '{today}'),
            ('HOME NB CHECKLIST', 'Home New Business Checklist', 11, 1, '{today}', '{today}'),
            ('AUTO NB CHECKLIST', 'Auto New Business Checklist', 12, 1, '{today}', '{today}'),
            ('CERTIFICATE
        sa.ForeignKeyConstraint(['client_customer_code'], ['client.customer_code'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['document_category_id'], ['document_categories.id']),
        sa.ForeignKeyConstraint(['policy_id'], ['policy.id'], ondelete='SET NULL')
    )
    
    # Create indexes
    op.create_index('ix_documents_client', 'documents', ['client_customer_code'])
    op.create_index('ix_documents_category', 'documents', ['document_category_id'])
    op.create_index('ix_documents_uploaded_at', 'documents', ['uploaded_at'])
    op.create_index('ix_documents_policy', 'documents', ['policy_id'])
    
    # Seed default categories (13 total including CERTIFICATE)
    today = date.today().isoformat()
    op.execute(f"""
        INSERT INTO document_categories (name, folder_name, description, sort_order, is_active, created_at, updated_at)
        VALUES 
            ('MVR', 'mvr', 'Motor Vehicle Records', 1, 1, '{today}', '{today}'),
            ('AUTOPLUS', 'autoplus', 'AutoPlus Reports', 2, 1, '{today}', '{today}'),
            ('LICENSE', 'license', 'Driver''s Licenses', 3, 1, '{today}', '{today}'),
            ('OWNERSHIP', 'ownership', 'Vehicle Ownership Documents', 4, 1, '{today}', '{today}'),
            ('AUTO NB', 'auto_nb', 'Auto New Business', 5, 1, '{today}', '{today}'),
            ('HOME NB', 'home_nb', 'Home New Business', 6, 1, '{today}', '{today}'),
            ('CANCELLATION', 'cancellation', 'Policy Cancellation Documents', 7, 1, '{today}', '{today}'),
            ('POLICY CHANGE', 'policy_change', 'Policy Change Requests', 8, 1, '{today}', '{today}'),
            ('QUOTE', 'quote', 'Insurance Quotes', 9, 1, '{today}', '{today}'),
            ('UNDERWRITING', 'underwriting', 'Underwriting Documents', 10, 1, '{today}', '{today}'),
            ('HOME NB CHECKLIST', 'home_nb_checklist', 'Home New Business Checklist', 11, 1, '{today}', '{today}'),
            ('AUTO NB CHECKLIST', 'auto_nb_checklist', 'Auto New Business Checklist', 12, 1, '{today}', '{today}'),
            ('CERTIFICATE', 'certificates', 'Generated Insurance Certificates', 13, 1, '{today}', '{today}')
    """)

def downgrade():
    op.drop_table('documents')
    op.drop_table('document_categories')
```

---

## 8. Phase Implementation Plan

### Phase 1: Database Schema & Backend Foundation (Week 1) ✓ COMPLETE
**Goals**: Database setup with tax receipt support, core API, basic file upload

- [x] Create database migration
  - [x] document_categories table
  - [x] documents table with tax receipt fields:
    - [x] user_id (nullable, FK to users)
    - [x] tax_category_id (nullable, FK to tax_category)
    - [x] expense_date (nullable)
    - [x] expense_amount (nullable, DECIMAL)
    - [x] document_type (VARCHAR, default 'client')
  - [x] Add CHECK constraint (client vs business)
  - [x] Seed 18 default categories (13 client + 5 business)
  - [x] Add indexes on user_id, tax_category_id, expense_date
- [x] Create models (DocumentCategory, Document)
  - [x] Document model with all tax receipt fields
  - [x] Relationships to TaxCategory model
- [x] Migration applied successfully to SQLite
- [x] Create DocumentService with basic CRUD
- [x] Implement API endpoints for CLIENT documents:
  - [x] GET /api/document-categories
  - [x] GET /api/clients/{customer_code}/documents
  - [x] POST /api/clients/{customer_code}/documents (single file)
  - [x] GET /api/documents/{id}/download
  - [x] DELETE /api/documents/{id}
  - [x] PUT /api/documents/{id} (update metadata)
  - [x] POST /api/documents/{id}/reassign (policy reassignment)
- [x] Test with direct service calls
- [x] Ensure docs/ directory structure is created
- [x] **Memory bank files updated**

**Implementation Notes**:
- **Date Completed**: January 16, 2026
- **Migration**: `add_document_system.py` (revision: add_document_system)
- **Categories**: All apostrophes removed for DB/API compatibility
- **Service Class**: `app/utils/document_service.py` - DocumentService
- **API Routes**: `app/api/document.py` - 8 endpoints
- **File Validation**: Max 10MB, allowed types: pdf, jpg, jpeg, png, gif, bmp, webp, doc, docx, xls, xlsx, txt, csv, odt, ods
- **File Storage**: Policy-based structure with UUID filenames
- **Testing**: All CRUD operations verified ✓

**Success Criteria**: 
- ✓ Can upload, list, download, and delete CLIENT documents via API
- ✓ Schema supports tax receipts (fields ready for Phase 6)
- ✓ Database works on SQLite (dev) and PostgreSQL (production)
- ✓ File storage structure automatically created
- ✓ All 18 categories seeded and accessible

---

### Phase 2: Vue.js Frontend (Week 2) ✓ COMPLETE
**Goals**: User-friendly upload interface with drag & drop

- [x] Create documentApi.js service with 8 API methods
- [x] Create DocumentUploadDialog component with:
  - [x] Category selection dropdown
  - [x] Policy selection dropdown
  - [x] Drag & drop zone
  - [x] File validation (10MB, allowed types)
  - [x] Notes field
- [x] Create DocumentsTab component for client detail page with:
  - [x] VDataTable with columns: filename, category, policy, uploaded date, size, actions
  - [x] Category filter dropdown
  - [x] Policy filter dropdown
  - [x] File icons based on type
  - [x] Empty state with upload prompt
- [x] Integrate DocumentsTab into [customerCode].vue
  - [x] Added "Documents" tab to VTabs
  - [x] Added VWindowItem for documents
  - [x] Imported DocumentsTab component
- [x] Add download functionality with blob handling
- [x] Add delete confirmation dialog
- [x] Style with Vuetify components
- 🔄 Test user workflows (Ready for testing)

**Implementation Notes**:
- **Date Completed**: January 16, 2026
- **API Service**: `frontend-new/src/services/documentApi.js`
- **Upload Dialog**: `frontend-new/src/components/DocumentUploadDialog.vue`
- **Main Component**: `frontend-new/src/components/DocumentsTab.vue`
- **Integration**: `frontend-new/src/views/pages/clients/[customerCode].vue`
- **Features**: Upload, list, download, delete, filter by category/policy
- **File Icons**: Custom getFileIcon() helper with Remix Icons
- **Snackbar**: Success/error notifications
- **No Data State**: Friendly empty state with upload button

**Success Criteria**: 
- ✓ Users can upload documents with drag & drop
- ✓ Documents displayed in filterable table
- ✓ Download works with proper filename
- ✓ Delete requires confirmation
- ✓ Good UX with Vuetify styling

---

---

### Phase 3: Category Management (Week 3) ✓ COMPLETE
**Goals**: Admin interface for managing categories

- [x] Create category management page (/admin/document-categories)
- [x] Implement category CRUD endpoints:
  - [x] POST /api/document-categories
  - [x] PUT /api/document-categories/{id}
  - [x] DELETE /api/document-categories/{id}
  - [x] POST /api/document-categories/{id}/toggle-active
- [x] Add category listing with sort order
- [x] Implement inline editing with dialog
- [x] Add validation (prevent delete if docs exist, unique names, auto sort_order)
- 🔄 Test category lifecycle (Ready for testing)

**Implementation Notes**:
- **Date Completed**: January 16, 2026
- **Backend API**: Added 4 new endpoints to `app/api/document.py`
  - `POST /api/document-categories` - Create new category
  - `PUT /api/document-categories/{id}` - Update category
  - `DELETE /api/document-categories/{id}` - Delete (hard delete if no docs)
  - `POST /api/document-categories/{id}/toggle-active` - Toggle active/inactive
- **Frontend API**: Added 5 methods to `documentApi.js`
  - `createCategory()`, `updateCategory()`, `deleteCategory()`, `toggleCategoryActive()`, `getAllCategories()`
- **Admin Page**: `frontend-new/src/views/pages/admin/document-categories.vue`
  - VDataTable with columns: sort_order, name, description, document_count, status, actions
  - Create/Edit dialog with form validation
  - Delete confirmation with protection for categories with documents
  - Toggle active/inactive button
  - Show/hide inactive categories filter
- **Validation**:
  - Name must be uppercase letters, numbers, spaces, hyphens, underscores only
  - Name must be unique
  - Cannot delete category if documents exist (shows error with count)
  - Auto-assigns sort_order to max+1 if not provided
- **Model Enhancement**: Added `document_count` to `DocumentCategory.to_dict()` using lazy relationship count
- **Route**: Added `/admin/document-categories` to Vue router

**Success Criteria**: ✅ Admins can add/edit/deactivate categories, protected deletion

---

### Phase 4: Enhanced Features (Week 4)
**Goals**: Improve UX and add search/filter

- [ ] Add document search by filename
- [ ] Implement bulk upload (multiple files at once)
- [ ] Add storage usage stats per client
- [ ] Implement document count badges on category tabs
- [ ] Add file type icons with colors
- [ ] Create audit log for uploads/downloads
- [ ] Add pagination for large document lists
- [ ] Optimize performance

**Success Criteria**: System handles 100+ documents per client smoothly

---

### Phase 5: Android App Support (Week 5-6)
**Goals**: Mobile document access

- [ ] Create Android DTOs (DocumentDTO, DocumentCategoryDTO)
- [ ] Implement API service methods
- [ ] Build DocumentsTab composable
- [ ] Add file picker integration
- [ ] Implement upload with progress
- [ ] Add download with save to device
- [ ] Handle permissions (storage, camera)
- [ ] Test on multiple Android versions

**Success Criteria**: Android users can view, upload, and download documents

---

### Phase 6: Tax Receipt/Business Expense UI (Week 7-8)
**Goals**: Enable business expense receipt tracking for agent's own taxes

**Decision**: Implement on Budget screen OR standalone Tax Documents screen

#### Option A: Budget Screen Integration (Recommended)
- [ ] Add "Tax Documents" tab to Budget page
- [ ] Show receipts grouped by tax year and category
- [ ] Enable linking receipts to budget entries
- [ ] Benefit: See expenses alongside receipts

#### Option B: Standalone Tax Documents Screen
- [ ] Create new route `/tax/documents`
- [ ] Navigation menu item
- [ ] Standalone tax receipt management
- [ ] Benefit: Separate from budget workflow

#### Backend API Endpoints
- [ ] POST /api/business/documents (upload receipt)
- [ ] GET /api/business/documents?year={year}&tax_category_id={id}
- [ ] GET /api/business/tax-summary?year={year}
- [ ] DELETE /api/business/documents/{id}
- [ ] Implement DocumentService.save_business_receipt()
- [ ] Implement DocumentService.get_tax_summary()

#### Frontend Implementation
- [ ] Receipt upload dialog:
  - [ ] Drag & drop file upload (reuse from client docs)
  - [ ] Document type dropdown (RECEIPT, INVOICE, etc.)
  - [ ] Tax category dropdown (from tax_category table)
  - [ ] Expense date picker
  - [ ] Amount input field
  - [ ] Notes textarea
- [ ] Receipt list view:
  - [ ] Group by tax year and category
  - [ ] Show totals per category
  - [ ] Display grand total for year
  - [ ] Download/delete actions
- [ ] Tax summary export:
  - [ ] Export to CSV (for accountant)
  - [ ] Export to PDF (tax summary)
  - [ ] Categorized expense report

#### File Storage
- [ ] Path: `/docs/users/{user_id}/tax/{tax_year}/{uuid}.ext`
- [ ] Auto-create user directories
- [ ] Organize by tax year automatically

#### Success Criteria
- ✅ Can upload receipts with tax category
- ✅ See expense totals by category
- ✅ Export tax summary for accountant
- ✅ Mobile-friendly (take photo of receipt)

**See**: `androidapp/memory-bank/planning/document-tax-receipts-extension.md` for detailed design

---

### Phase 7: Advanced Features (Future)
**Goals**: Professional-grade document management

- [ ] **PDF Viewer**: Inline preview in browser/app
- [ ] **Image Preview**: Thumbnail generation
- [ ] **OCR**: Extract text from images/PDFs
- [ ] **Version Control**: Track document revisions
- [ ] **Document Expiry**: Set expiration dates (e.g., licenses)
- [ ] **Templates**: Pre-filled forms for common documents
- [ ] **E-Signature**: Sign documents electronically
- [ ] **Cloud Storage**: Migrate to S3/Azure Blob
- [ ] **Full-Text Search**: Search within document content
- [ ] **Batch Operations**: Bulk download, delete, move
- [ ] **Document Sharing**: Share links with external parties
- [ ] **Compression**: Auto-compress large files

---

## 9. Security & Compliance

### File Validation
```python
# Whitelist approach
ALLOWED_EXTENSIONS = {
    'pdf', 'jpg', 'jpeg', 'png', 'gif', 'bmp',  # Images
    'doc', 'docx', 'xls', 'xlsx', 'txt', 'csv'  # Documents
}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

# Virus scanning (optional but recommended for insurance docs)
import clamd
scanner = clamd.ClamdUnixSocket()
scan_result = scanner.scan_stream(file_stream)
if scan_result['stream'][0] == 'FOUND':
    raise ValueError("Virus detected in uploaded file")
```

### Access Control
- ✅ Only authenticated users can upload/download
- ✅ Users can only access documents for their assigned clients
- ✅ Admin role can access all documents
- ✅ Log all document access for audit trail
- ✅ Rate limiting on upload endpoints

### Data Retention
- Set retention policies per category (e.g., keep MVR for 3 years)
- Automatic archival after X years
- Compliance with insurance regulations (varies by jurisdiction)
- Soft delete with 30-day recovery window

### Audit Logging
```python
# Log every document operation
logger.info(f"Document uploaded: id={doc.id}, file={doc.filename}, user={current_user}, client={customer_code}")
logger.info(f"Document downloaded: id={doc.id}, file={doc.filename}, user={current_user}, ip={request.remote_addr}")
logger.info(f"Document deleted: id={doc.id}, file={doc.filename}, user={current_user}")
```

---

## 10. Testing Checklist

### Backend Testing
- [ ] Upload single file (valid extension)
- [ ] Upload multiple files (batch)
- [ ] Reject invalid file types (.exe, .sh, .bat)
- [ ] Reject oversized files (> 10MB)
- [ ] Download document (verify content)
- [ ] Delete document (verify file removed from disk)
- [ ] List documents by client
- [ ] Filter documents by category
- [ ] Handle missing files gracefully (404)
- [ ] Handle disk full error
- [ ] Handle permission denied error

### Frontend Testing
- [ ] Drag & drop single file
- [ ] Drag & drop multiple files
- [ ] Click to browse and select files
- [ ] Remove file from selection before upload
- [ ] Upload with category and notes
- [ ] Display documents grouped by category
- [ ] Switch between category tabs
- [ ] Download document (opens/downloads)
- [ ] Delete document with confirmation
- [ ] Edit document notes
- [ ] Empty state when no documents
- [ ] Loading states
- [ ] Error handling (network, permissions)
- [ ] Mobile responsive layout
- [ ] Cross-browser (Chrome, Firefox, Safari, Edge)

### Android Testing
- [ ] File picker opens
- [ ] Select single file
- [ ] Select multiple files
- [ ] Upload progress indicator
- [ ] Download to device storage
- [ ] Open downloaded file with system app
- [ ] Handle permissions (storage, camera)
- [ ] Handle network errors
- [ ] Test on Android 8-14

### Performance Testing
- [ ] Upload 100MB total (10 files x 10MB)
- [ ] List 1000 documents
- [ ] Download 10MB file (speed)
- [ ] Concurrent uploads (5 users)
- [ ] Database query performance
- [ ] Storage usage tracking

---

## 11. Deployment Checklist

### Server Setup
- [ ] Create `/docs/` directory with proper permissions
- [ ] Set ownership: `chown -R www-data:www-data /path/to/docs/`
- [ ] Set permissions: `chmod -R 755 /path/to/docs/`
- [ ] Configure nginx/apache to serve from docs/ (or use X-Sendfile)
- [ ] Set upload limits in nginx: `client_max_body_size 10M;`
- [ ] Enable gzip compression for downloads
- [ ] Setup backup cron job for /docs/ directory

### Database
- [ ] Run migration: `flask db upgrade`
- [ ] Verify categories seeded correctly
- [ ] Setup database backups

### Monitoring
- [ ] Monitor disk usage for /docs/
- [ ] Alert if disk > 80% full
- [ ] Log upload/download metrics
- [ ] Track most uploaded categories

---

## 12. Future Enhancements

### Certificate System Integration

**Current State**: Existing certificate system uses `client_document` table for storing generated certificates (Commercial Certificate, Auto Binder, Home Binder, Liability Slip).

**Integration Plan**:
1. **Phase 1**: New system coexists with existing certificates
   - Documents table includes CERTIFICATE category
   - Existing certificate generation continues using `client_document` table
   - Both accessible via unified UI

2. **Phase 2**: Gradual migration (optional future enhancement)
   - Migrate existing `client_document` records to `documents` table
   - Map certificate_holder_name/id to `metadata_json` field
   - Update certificate generation to write to `documents` table
   - Soft-deprecate `client_document` table

3. **Benefits of Integration**:
   - ✅ Single source of truth for all client files
   - ✅ Unified UI for certificates + other documents
   - ✅ Consistent API patterns
   - ✅ Notes field available for certificates
   - ✅ Better organization with category filtering

**See**: `androidapp/memory-bank/planning/document-management-integration.md` for detailed integration design.

---

## 13. Memory Bank Maintenance

**IMPORTANT**: After completing each phase, update the memory bank files:

### Files to Update After Phase 1
1. **`document-management-summary.md`**:
   - Update "Current Status" section
   - Mark Phase 1 tasks as complete
   - Note any schema changes or deviations
   - Add migration file name

2. **`document-policy-structure.md`**:
   - Add actual file path examples from implementation
   - Document any edge cases discovered
   - Update code snippets with actual implementation

3. **`document-tax-receipts-extension.md`**:
   - Confirm tax receipt fields are in schema
   - Update "Status" section to "Schema Ready"
   - Note any changes to field names/types

4. **`DOCUMENT_MANAGEMENT_PLAN.md`** (this file):
   - Check off completed tasks
   - Add "Implementation Notes" section per phase
   - Document any deviations from plan

### Ongoing Maintenance
- **Before starting new phase**: Review relevant memory bank files
- **During implementation**: Note deviations/discoveries
- **After phase completion**: Update all 4 memory bank files
- **When bugs found**: Document workarounds in memory bank

### Memory Bank File Locations
```
androidapp/memory-bank/planning/
├── DOCUMENT_MANAGEMENT_PLAN.md          # Master plan (this file)
├── document-management-summary.md       # Quick reference
├── document-policy-structure.md         # Policy-based design
├── document-management-integration.md   # Certificate integration
└── document-tax-receipts-extension.md   # Tax receipt design
```

---

## 14. Cloud Storage Migration
When you outgrow local storage:
```python
# Abstract storage layer
class StorageBackend(ABC):
    @abstractmethod
    def save(self, file, path): pass
    
    @abstractmethod
    def delete(self, path): pass
    
    @abstractmethod
    def get_url(self, path): pass

class LocalStorage(StorageBackend):
    def save(self, file, path):
        file.save(path)

class S3Storage(StorageBackend):
    def save(self, file, path):
        s3_client.upload_fileobj(file, bucket, path)
```

### Document Preview
```javascript
// PDF.js integration
<object data="/api/documents/123/preview" type="application/pdf" width="100%" height="600px">
  <p>PDF preview not available</p>
</object>
```

### OCR & Full-Text Search
```python
import pytesseract
from PIL import Image

# Extract text from image
text = pytesseract.image_to_string(Image.open(file_path))

# Store in documents.ocr_text column
# Enable full-text search with SQLite FTS5
```

---

## Summary

This plan provides a complete roadmap for implementing a professional document management system tailored for your insurance business. Start with **Phase 1** to get core functionality working, then iterate based on user feedback.

**Key Design Decisions:**
- ✅ Use `/docs/` directory (aligns with certificates)
- ✅ Policy-based structure (not category folders)
- ✅ 18 categories (13 client + 5 business/tax)
- ✅ UUID-based file storage (secure)
- ✅ Local filesystem first (simple, fast)
- ✅ Drag & drop UX (modern, intuitive)
- ✅ Tax receipt support (schema ready for Phase 6)
- ✅ Extensible design (can add cloud storage later)

**Estimated Timeline**: 
- Phases 1-5: 6 weeks (client documents)
- Phase 6: 2 weeks (tax receipt UI)
- Phase 7+: Future enhancements

**Next Steps**:
1. Review and approve this plan
2. Create database migration
3. Start Phase 1 implementation
