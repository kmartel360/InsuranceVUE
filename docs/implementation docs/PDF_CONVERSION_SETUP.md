# PDF Conversion Setup

The document generation system automatically converts generated .docx templates to PDF format. The conversion method varies by platform.

## How It Works

The system detects the operating system and uses the appropriate conversion tool:

### Windows (Development)

- **Tool**: `docx2pdf` Python library
- **Requirement**: Microsoft Word must be installed
- **Method**: Uses COM automation to control Word for conversion
- **Installation**: Already included in `requirements.txt`

### Linux/Docker (Production)

- **Tool**: LibreOffice (soffice command)
- **Requirement**: LibreOffice must be installed in the container
- **Method**: Uses headless LibreOffice to convert documents
- **Installation**: Already included in `Dockerfile`

## Docker Configuration

The Dockerfile includes LibreOffice installation:

```dockerfile
RUN apt-get update && apt-get install -y \
    libreoffice \
    libreoffice-writer \
    libreoffice-calc \
    libreoffice-java-common \
    default-jre-headless \
    && rm -rf /var/lib/apt/lists/*
```

## Fallback Behavior

If PDF conversion fails for any reason:

1. The system logs a warning message
2. Falls back to saving as .docx format
3. Updates the file metadata accordingly
4. The document is still saved and accessible

## Troubleshooting

### Windows Issues

**Problem**: "PDF conversion failed: com_error"

- **Cause**: Microsoft Word not installed or not activated
- **Solution**: Install Microsoft Office with Word

**Problem**: "PDF conversion failed: Access denied"

- **Cause**: Word is already open or COM permissions issue
- **Solution**: Close Word and try again, or run as administrator

### Docker/Linux Issues

**Problem**: "LibreOffice not found"

- **Cause**: LibreOffice not installed in container
- **Solution**: Rebuild Docker image with LibreOffice packages

**Problem**: "PDF conversion timed out"

- **Cause**: Large document or resource constraints
- **Solution**: Increase timeout in `convert_docx_to_pdf()` or increase container resources

**Problem**: Documents saving as .docx in production

- **Cause**: LibreOffice failing silently
- **Solution**: Check container logs with `docker logs <container-name>`

## Testing PDF Conversion

### Test on Windows

```bash
python -c "from app.utils.template_service import TemplateService; print(TemplateService.convert_docx_to_pdf('test.docx', 'test.pdf'))"
```

### Test in Docker

```bash
# Shell into container
docker exec -it insurance-backend bash

# Test LibreOffice
soffice --version

# Test conversion
soffice --headless --convert-to pdf --outdir /tmp /app/test.docx
```

## Checking Container Logs

To see PDF conversion errors in production:

```bash
# View recent logs
docker logs insurance-backend --tail 100

# Follow logs in real-time
docker logs insurance-backend -f

# Search for conversion errors
docker logs insurance-backend 2>&1 | grep -i "pdf\|conversion\|libreoffice"
```

## Performance Considerations

- **Windows**: Conversion is slower due to Word COM automation (2-5 seconds)
- **Linux/Docker**: Conversion is faster with LibreOffice (1-2 seconds)
- **Timeout**: Set to 60 seconds to handle large documents
- **Concurrency**: Multiple conversions can run in parallel

## Manual Installation (if needed)

### Ubuntu/Debian

```bash
apt-get update
apt-get install -y libreoffice-writer libreoffice-calc default-jre-headless
```

### Alpine Linux

```bash
apk add --no-cache libreoffice openjdk11-jre-headless
```

### CentOS/RHEL

```bash
yum install -y libreoffice-writer libreoffice-calc java-11-openjdk-headless
```

## Code Reference

The PDF conversion logic is in:

- `app/utils/template_service.py` - `convert_docx_to_pdf()` method
- Auto-detects platform: `platform.system() == 'Windows'`
- Windows: Uses `docx2pdf.convert()`
- Linux: Uses `subprocess.run(['soffice', ...])`

## Future Improvements

Potential enhancements:

1. Queue-based conversion for better resource management
2. Async conversion with progress tracking
3. Caching converted PDFs
4. Alternative converters (pandoc, unoconv)
5. Cloud-based conversion services (AWS Lambda, Google Cloud Functions)
