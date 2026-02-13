# PDF Auto-Coverage Extraction Guide

## Overview

The PDF extraction feature allows you to upload insurance policy documents (declarations pages, coverage schedules, etc.) and automatically extract key information to auto-populate the Auto Coverage form.

## Features

### What Can Be Extracted

**Driver Information:**
- Name
- Date of birth
- License number
- License class
- Principal driver identification

**Vehicle Information:**
- VIN (17-character Vehicle Identification Number)
- Year, Make, Model
- Vehicle type
- Ownership status

**Coverage Details:**
- Liability limits
- Collision coverage with deductibles
- Comprehensive coverage with deductibles
- Accident Benefits
- DCPD (Direct Compensation Property Damage)
- Uninsured Automobile coverage
- Family Protection (SEF 44)

**Endorsements:**
- OPCF forms (e.g., OPCF 43R, OPCF 44R)
- SEF forms
- Custom endorsements

## Installation Requirements

### For Text-Based PDFs (Searchable PDFs)

No additional installation required. The system uses:
- PyPDF2 (already installed)

### For Scanned PDFs (Image-based PDFs)

Requires OCR (Optical Character Recognition):

1. **Install Tesseract OCR:**

   **Windows:**
   ```powershell
   # Download installer from:
   https://github.com/UB-Mannheim/tesseract/wiki
   
   # Or using Chocolatey:
   choco install tesseract
   ```

   **macOS:**
   ```bash
   brew install tesseract
   ```

   **Linux (Ubuntu/Debian):**
   ```bash
   sudo apt-get install tesseract-ocr
   ```

   **Linux (RHEL/CentOS):**
   ```bash
   sudo yum install tesseract
   ```

2. **Verify Installation:**
   ```bash
   tesseract --version
   ```

3. **Python packages are already included** in requirements.txt:
   - pdf2image
   - pytesseract

## API Usage

### Endpoint

```
POST /api/auto-coverage/extract-pdf
```

### Request

**Content-Type:** `multipart/form-data`

**Parameters:**
- `file`: PDF file (declarations page, coverage schedule, etc.)

### Example cURL Request

```bash
curl -X POST http://localhost:5000/api/auto-coverage/extract-pdf \
  -F "file=@/path/to/coverage-document.pdf" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Response

**Success (200):**
```json
{
  "success": true,
  "message": "Extracted 2 driver(s) and 2 vehicle(s)",
  "data": {
    "drivers": [
      {
        "id": "driver_1",
        "name": "John Smith",
        "date_of_birth": "1985-03-15",
        "license_number": "S1234-56789-12345",
        "is_principal": true,
        "relationship": "self"
      }
    ],
    "vehicles": [
      {
        "id": "vehicle_1",
        "vin": "1HGCM82633A123456",
        "year": 2023,
        "make": "Honda",
        "model": "Accord",
        "vehicle_type": "private_passenger",
        "usage": "pleasure",
        "ownership": "owned",
        "liability": {
          "limit": 1000000
        },
        "physical_damage_coverages": [
          {
            "code": "COLL",
            "name": "Collision",
            "included": true,
            "deductible": 500
          },
          {
            "code": "COMP",
            "name": "Comprehensive",
            "included": true,
            "deductible": 500
          }
        ],
        "accident_benefits": {
          "type": "standard",
          "included": true
        },
        "dcpd": {
          "included": true
        },
        "uninsured_auto": {
          "included": true,
          "limit": 200000
        },
        "endorsements": [
          {
            "id": "endorsement_1",
            "opcf_code": "OPCF 43R",
            "name": "Removal of Depreciation Deduction",
            "included": true
          }
        ]
      }
    ],
    "metadata": {
      "extracted_at": "2026-02-11T16:30:00",
      "source": "pdf_extraction",
      "extraction_method": "text",
      "confidence": "medium"
    }
  }
}
```

**Error (400/500):**
```json
{
  "error": "Failed to extract data from PDF",
  "details": "Error message details"
}
```

## Frontend Integration

### JavaScript Example

```javascript
// Upload PDF and extract data
async function extractFromPDF(file) {
  const formData = new FormData()
  formData.append('file', file)
  
  const response = await fetch('/api/auto-coverage/extract-pdf', {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${authToken}`
    },
    body: formData
  })
  
  const result = await response.json()
  
  if (result.success) {
    // Auto-populate form with extracted data
    populateAutoCoverageForm(result.data)
  } else {
    console.error('Extraction failed:', result.error)
  }
}

function populateAutoCoverageForm(data) {
  // Set drivers
  driversArray.value = data.drivers
  
  // Set vehicles with coverages
  vehiclesArray.value = data.vehicles
  
  // Show success message
  showNotification(
    `Extracted ${data.drivers.length} driver(s) and ${data.vehicles.length} vehicle(s)`,
    'success'
  )
}
```

### Vue Integration Example

```vue
<template>
  <VFileInput
    label="Upload Coverage Document"
    accept="application/pdf"
    prepend-icon="ri-file-pdf-line"
    @change="handlePDFUpload"
  />
</template>

<script setup>
const handlePDFUpload = async (event) => {
  const file = event.target.files[0]
  if (!file) return
  
  try {
    loading.value = true
    
    const formData = new FormData()
    formData.append('file', file)
    
    const { data } = await axios.post(
      '/api/auto-coverage/extract-pdf',
      formData,
      {
        headers: { 'Content-Type': 'multipart/form-data' }
      }
    )
    
    if (data.success) {
      // Auto-populate form
      Object.assign(formData, data.data)
      
      showSuccess(`Extracted ${data.message}`)
    }
  } catch (error) {
    showError('Failed to extract PDF data: ' + error.message)
  } finally {
    loading.value = false
  }
}
</script>
```

## Extraction Accuracy

### Confidence Levels

- **High**: Structured data from API integration or database
- **Medium**: Text-based PDF with clear formatting
- **Low**: Scanned PDF using OCR (may have recognition errors)

### Tips for Better Extraction

1. **Use searchable PDFs** when possible (not scanned images)
2. **Clear, high-resolution scans** if using OCR (300 DPI recommended)
3. **Standard insurance formats** (declarations pages) work best
4. **Review extracted data** before saving to ensure accuracy

### Common Issues

**No Data Extracted:**
- PDF is encrypted or password-protected
- Handwritten forms (OCR struggles with handwriting)
- Non-standard layout or format
- Poor scan quality (too light, blurry, or skewed)

**Partial Data:**
- Some fields may not match expected patterns
- Unusual naming conventions for coverages
- Multiple policies on same document

**Incorrect Data:**
- OCR misreading characters (e.g., "I" vs "l", "O" vs "0")
- Ambiguous formatting (dates, numbers)
- Similar words from different sections

## Best Practices

1. **Always review extracted data** before saving
2. **Keep original PDF** attached to policy for reference
3. **Manual entry for critical fields** (if extraction confidence is low)
4. **Test with sample documents** to understand accuracy
5. **Use document templates** your carriers provide for consistency

## Technical Details

### Pattern Recognition

The extractor uses regex patterns to identify:
- VINs: 17-character alphanumeric (excluding I, O, Q)
- License numbers: Province-specific formats
- Dates: Multiple formats (YYYY-MM-DD, MM-DD-YYYY, Month DD, YYYY)
- Coverage limits: Dollar amounts and numeric limits
- Vehicle makes: Known manufacturer names
- OPCF/SEF codes: Standard endorsement patterns

### Processing Flow

1. **Upload PDF** → Temporary storage
2. **Text extraction** → Try direct extraction first
3. **OCR fallback** → If no text found and OCR enabled
4. **Pattern matching** → Apply regex patterns to extracted text
5. **Data structuring** →    Organize into JSON matching schema
6. **Validation** → Basic validation of required fields
7. **Return JSON** → Structured data ready for form

### Limitations

- Cannot extract from encrypted/password-protected PDFs
- Handwritten text not supported
- Accuracy depends on document quality and format
- May miss custom or non-standard coverages
- OCR has ~85-95% accuracy (varies by scan quality)

## Future Enhancements

- [ ] Machine learning models for better pattern recognition
- [ ] Support for multiple document formats (images, Word docs)
- [ ] Training/learning from manual corrections
- [ ] Integration with carrier APIs for direct data pull
- [ ] Batch processing multiple documents
- [ ] Confidence scoring per field
- [ ] User feedback loop for accuracy improvement

## Support

For issues or questions:
1. Check extraction metadata for confidence level
2. Review original PDF quality
3. Verify Tesseract installation (for scanned PDFs)
4. Check application logs for detailed error messages
5. Consider manual entry for poor-quality scans

## Example Documents

Test with common document types:
- Ontario Auto Pink Slip (declarations page)
- Policy summary/schedule
- Broker's coverage summary
- Insurance certificate

