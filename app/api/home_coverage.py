"""Home Coverage API - PDF extraction for homeowners / tenants / condo policies."""

import os
import tempfile

from flask import current_app, jsonify, request

from . import api_bp


@api_bp.route('/home-coverage/extract-pdf', methods=['POST'])
def extract_home_coverage_from_pdf():
    """
    Extract home coverage details from an uploaded Applied Systems PDF.

    Accepts a PDF file printed using "Microsoft Print to PDF" from the Applied
    Systems Coverage report.  Returns structured JSON with:
    - Insured / co-insured info
    - Coverage type, limits, deductibles
    - Dwelling details (year built, structure type, construction, area)
    - Security details (burglar alarm, sump pump, backflow valve)
    - Extended water coverages (sewer backup, overland, ground water, above-ground)
    """
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': 'No file provided'}), 400

    file = request.files['file']

    if file.filename == '':
        return jsonify({'success': False, 'error': 'No file selected'}), 400

    if not file.filename.lower().endswith('.pdf'):
        return jsonify({'success': False, 'error': 'File must be a PDF'}), 400

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode='wb', suffix='.pdf', delete=False) as tmp:
            temp_path = tmp.name
            file.save(temp_path)

        from app.services.applied_systems_home_extractor import AppliedSystemsHomeExtractor
        extractor = AppliedSystemsHomeExtractor(temp_path)
        extracted = extractor.extract_all()

        # Log raw page text for debugging, then strip before returning
        for i, page_text in enumerate(extracted.get('metadata', {}).get('pages_text', []), 1):
            current_app.logger.debug(f"[Home PDF Extract] Page {i} text:\n{page_text[:2000]}")

        extracted.get('metadata', {}).pop('pages_text', None)

        if 'error' in extracted:
            return jsonify({'success': False, 'error': extracted['error']}), 422

        current_app.logger.info(
            f"[Home PDF Extract] policy_type={extracted.get('policy_type')}, "
            f"insured={extracted.get('insured_name')}, "
            f"location={extracted.get('location')}"
        )

        return jsonify({
            'success': True,
            'data': extracted,
            'message': (
                f"Extracted {extracted.get('policy_type', 'home')} policy "
                f"for {extracted.get('insured_name') or 'unknown insured'} "
                f"at {extracted.get('location') or 'unknown location'}"
            ),
        })

    except Exception as exc:
        current_app.logger.exception(f"[Home PDF Extract] Unexpected error: {exc}")
        return jsonify({'success': False, 'error': 'PDF extraction failed', 'message': str(exc)}), 500

    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
