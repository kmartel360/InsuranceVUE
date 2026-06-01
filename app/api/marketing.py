"""
Marketing module API — Audience Segments, Email Campaigns, Automations, and Send Log.

Endpoints (all under /api/marketing):
  Segments
    GET    /segments                  list all segments with live client counts
    POST   /segments                  create segment
    GET    /segments/<id>             get single segment
    PUT    /segments/<id>             update segment
    DELETE /segments/<id>             delete segment (non-system only)
    GET    /segments/<id>/preview     return first 100 matching clients

  Campaigns
    GET    /campaigns                 list all campaigns
    POST   /campaigns                 create campaign (draft)
    GET    /campaigns/<id>            get single campaign
    PUT    /campaigns/<id>            update campaign (draft only)
    DELETE /campaigns/<id>            delete campaign (draft only)
    POST   /campaigns/<id>/send       execute send to segment
    GET    /campaigns/<id>/sends      individual send log

  Automations
    GET    /automations               list automations
    POST   /automations               create automation
    GET    /automations/<id>          get single automation
    PUT    /automations/<id>          update automation
    DELETE /automations/<id>          delete automation
    POST   /automations/<id>/toggle   toggle is_active
    POST   /automations/run-daily     run the daily automation pass (manual trigger)

  Dashboard
    GET    /dashboard                 summary stats
"""

from __future__ import annotations

import logging
import os
import smtplib
from datetime import date, datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List

from flask import Blueprint, jsonify, request

from app.extensions import db
from app.utils.email_renderer import render_email_template
from models import (
    Client,
    EmailTemplate,
    MarketingAutomation,
    MarketingAutomationLog,
    MarketingCampaign,
    MarketingEmailSend,
    MarketingSegment,
    Policy,
)

logger = logging.getLogger(__name__)

marketing_bp = Blueprint('marketing', __name__, url_prefix='/api/marketing')


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _send_email(to_email: str, subject: str, body: str) -> None:
    """Send a plain/HTML email via Gmail SMTP. Raises RuntimeError if unconfigured."""
    gmail_user = os.environ.get('GMAIL_USER', '').strip()
    gmail_password = os.environ.get('GMAIL_APP_PASSWORD', '').strip()

    if not gmail_user or not gmail_password:
        raise RuntimeError(
            'Email is not configured. Set GMAIL_USER and GMAIL_APP_PASSWORD environment variables.'
        )

    msg = MIMEMultipart('alternative')
    msg['Subject'] = subject
    msg['From'] = f'InsureManager <{gmail_user}>'
    msg['To'] = to_email

    msg.attach(MIMEText(body, 'plain'))
    html_body = (
        '<html><body style="font-family:sans-serif;color:#333;max-width:600px;line-height:1.6">'
        + body.replace('\n', '<br>')
        + '</body></html>'
    )
    msg.attach(MIMEText(html_body, 'html'))

    with smtplib.SMTP('smtp.gmail.com', 587, timeout=15) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(gmail_user, gmail_password)
        server.sendmail(gmail_user, [to_email], msg.as_string())


def _resolve_segment_clients(segment: MarketingSegment) -> List[Client]:
    """Evaluate a segment's filter rules and return matching Client objects."""
    from sqlalchemy import and_, or_

    rules = (segment.filters or {}).get('rules', [])

    # Start from clients with at least one active policy (unless no rules require policies)
    # We'll build a set of client codes from policy queries when needed
    needs_policy_join = any(
        r.get('field') in ('expiry_days', 'policy_status', 'lob_id') for r in rules
    )

    if needs_policy_join:
        policy_q = db.session.query(Policy.client_customer_code).filter(Policy.is_active == True)

        for rule in rules:
            field = rule.get('field')
            op    = rule.get('op', 'eq')
            value = rule.get('value')

            if field == 'policy_status':
                if op == 'eq':
                    policy_q = policy_q.filter(Policy.policy_status == value)
                elif op == 'neq':
                    policy_q = policy_q.filter(Policy.policy_status != value)

            elif field == 'lob_id':
                if op == 'eq':
                    policy_q = policy_q.filter(Policy.line_of_business_id == int(value))
                elif op == 'in' and isinstance(value, list):
                    policy_q = policy_q.filter(Policy.line_of_business_id.in_([int(v) for v in value]))

            elif field == 'expiry_days':
                try:
                    days = int(value)
                except (ValueError, TypeError):
                    continue
                today = date.today()
                target = today + timedelta(days=days)
                if op == 'lte':
                    policy_q = policy_q.filter(Policy.expiry_date <= target, Policy.expiry_date >= today)
                elif op == 'gte':
                    policy_q = policy_q.filter(Policy.expiry_date >= target)
                elif op == 'eq':
                    policy_q = policy_q.filter(Policy.expiry_date == target)

        matching_codes = [row[0] for row in policy_q.distinct()]
        client_q = Client.query.filter(Client.customer_code.in_(matching_codes))
    else:
        client_q = Client.query

    # Apply client-level filters
    for rule in rules:
        field = rule.get('field')
        op    = rule.get('op', 'eq')
        value = rule.get('value')

        if field == 'customer_type':
            if op == 'eq':
                client_q = client_q.filter(Client.customer_type == value)
            elif op == 'neq':
                client_q = client_q.filter(Client.customer_type != value)

        elif field == 'province':
            if op == 'eq':
                client_q = client_q.filter(Client.province == value)
            elif op == 'in' and isinstance(value, list):
                client_q = client_q.filter(Client.province.in_(value))

        elif field == 'active':
            active_val = value if isinstance(value, bool) else str(value).lower() == 'true'
            client_q = client_q.filter(Client.active == active_val)

    return client_q.all()


def _get_client_emails(client: Client) -> List[str]:
    """Return all non-empty email addresses for a client."""
    emails = client.emails or []
    if isinstance(emails, list):
        return [e.get('address', e) if isinstance(e, dict) else str(e) for e in emails if e]
    return []


# ─────────────────────────────────────────────────────────────────────────────
# Segments
# ─────────────────────────────────────────────────────────────────────────────

@marketing_bp.route('/segments', methods=['GET'])
def list_segments():
    segments = MarketingSegment.query.order_by(MarketingSegment.name).all()
    result = []
    for seg in segments:
        d = seg.to_dict()
        try:
            d['client_count'] = len(_resolve_segment_clients(seg))
        except Exception:
            d['client_count'] = None
        result.append(d)
    return jsonify({'success': True, 'data': result})


@marketing_bp.route('/segments', methods=['POST'])
def create_segment():
    body = request.get_json() or {}
    name = (body.get('name') or '').strip()
    if not name:
        return jsonify({'success': False, 'error': 'name is required'}), 422

    seg = MarketingSegment(
        name        = name,
        description = body.get('description'),
        filters     = body.get('filters') or {},
        is_system   = False,
    )
    db.session.add(seg)
    db.session.commit()
    return jsonify({'success': True, 'data': seg.to_dict()}), 201


@marketing_bp.route('/segments/<int:seg_id>', methods=['GET'])
def get_segment(seg_id: int):
    seg = MarketingSegment.query.get_or_404(seg_id)
    d = seg.to_dict()
    try:
        d['client_count'] = len(_resolve_segment_clients(seg))
    except Exception:
        d['client_count'] = None
    return jsonify({'success': True, 'data': d})


@marketing_bp.route('/segments/<int:seg_id>', methods=['PUT'])
def update_segment(seg_id: int):
    seg = MarketingSegment.query.get_or_404(seg_id)
    body = request.get_json() or {}

    if 'name' in body:
        name = (body['name'] or '').strip()
        if not name:
            return jsonify({'success': False, 'error': 'name cannot be empty'}), 422
        seg.name = name
    if 'description' in body:
        seg.description = body['description']
    if 'filters' in body:
        seg.filters = body['filters'] or {}
    seg.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'success': True, 'data': seg.to_dict()})


@marketing_bp.route('/segments/<int:seg_id>', methods=['DELETE'])
def delete_segment(seg_id: int):
    seg = MarketingSegment.query.get_or_404(seg_id)
    if seg.is_system:
        return jsonify({'success': False, 'error': 'Cannot delete a system segment'}), 409
    db.session.delete(seg)
    db.session.commit()
    return jsonify({'success': True})


@marketing_bp.route('/segments/<int:seg_id>/preview', methods=['GET'])
def preview_segment(seg_id: int):
    seg = MarketingSegment.query.get_or_404(seg_id)
    try:
        clients = _resolve_segment_clients(seg)
    except Exception as exc:
        return jsonify({'success': False, 'error': str(exc)}), 500

    preview = []
    for c in clients[:100]:
        emails = _get_client_emails(c)
        preview.append({
            'customer_code': c.customer_code,
            'display_name':  c.display_name,
            'email_count':   len(emails),
            'primary_email': emails[0] if emails else None,
        })
    return jsonify({'success': True, 'data': {'total': len(clients), 'preview': preview}})


# ─────────────────────────────────────────────────────────────────────────────
# Campaigns
# ─────────────────────────────────────────────────────────────────────────────

@marketing_bp.route('/campaigns', methods=['GET'])
def list_campaigns():
    page     = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 25, type=int)
    q = MarketingCampaign.query.order_by(MarketingCampaign.created_at.desc())
    paginated = q.paginate(page=page, per_page=per_page, error_out=False)
    return jsonify({
        'success': True,
        'data': [c.to_dict() for c in paginated.items],
        'total': paginated.total,
        'page':  paginated.page,
        'pages': paginated.pages,
    })


@marketing_bp.route('/campaigns', methods=['POST'])
def create_campaign():
    body = request.get_json() or {}
    name = (body.get('name') or '').strip()
    if not name:
        return jsonify({'success': False, 'error': 'name is required'}), 422

    campaign = MarketingCampaign(
        name              = name,
        segment_id        = body.get('segment_id'),
        email_template_id = body.get('email_template_id'),
        subject_override  = body.get('subject_override'),
        status            = 'draft',
    )
    db.session.add(campaign)
    db.session.commit()
    return jsonify({'success': True, 'data': campaign.to_dict()}), 201


@marketing_bp.route('/campaigns/<int:campaign_id>', methods=['GET'])
def get_campaign(campaign_id: int):
    campaign = MarketingCampaign.query.get_or_404(campaign_id)
    return jsonify({'success': True, 'data': campaign.to_dict()})


@marketing_bp.route('/campaigns/<int:campaign_id>', methods=['PUT'])
def update_campaign(campaign_id: int):
    campaign = MarketingCampaign.query.get_or_404(campaign_id)
    if campaign.status not in ('draft',):
        return jsonify({'success': False, 'error': 'Only draft campaigns can be edited'}), 409

    body = request.get_json() or {}
    for field in ('name', 'segment_id', 'email_template_id', 'subject_override'):
        if field in body:
            setattr(campaign, field, body[field])
    campaign.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'success': True, 'data': campaign.to_dict()})


@marketing_bp.route('/campaigns/<int:campaign_id>', methods=['DELETE'])
def delete_campaign(campaign_id: int):
    campaign = MarketingCampaign.query.get_or_404(campaign_id)
    if campaign.status not in ('draft', 'cancelled'):
        return jsonify({'success': False, 'error': 'Only draft or cancelled campaigns can be deleted'}), 409
    db.session.delete(campaign)
    db.session.commit()
    return jsonify({'success': True})


@marketing_bp.route('/campaigns/<int:campaign_id>/send', methods=['POST'])
def send_campaign(campaign_id: int):
    """Resolve the segment, build send records, send emails, update campaign stats."""
    campaign = MarketingCampaign.query.get_or_404(campaign_id)
    if campaign.status not in ('draft',):
        return jsonify({'success': False, 'error': 'Campaign is not in draft status'}), 409

    template = campaign.email_template
    if not template:
        return jsonify({'success': False, 'error': 'Campaign has no email template assigned'}), 422

    subject = campaign.subject_override or template.subject or '(No subject)'

    # Resolve recipients
    if campaign.segment_id:
        seg = MarketingSegment.query.get(campaign.segment_id)
        if not seg:
            return jsonify({'success': False, 'error': 'Segment not found'}), 422
        clients = _resolve_segment_clients(seg)
    else:
        return jsonify({'success': False, 'error': 'No segment assigned to campaign'}), 422

    # Collect unique (client, email) pairs
    recipients: list[tuple[Client, str]] = []
    for client in clients:
        for email in _get_client_emails(client):
            recipients.append((client, email))

    if not recipients:
        return jsonify({'success': False, 'error': 'No valid email addresses found in segment'}), 422

    campaign.status          = 'sending'
    campaign.total_recipients = len(recipients)
    campaign.total_sent       = 0
    campaign.total_failed     = 0
    db.session.commit()

    sent_count   = 0
    failed_count = 0

    for client, email in recipients:
        rendered_body = render_email_template(template.body, client=client)
        rendered_subj = render_email_template(subject, client=client)

        send_record = MarketingEmailSend(
            campaign_id          = campaign.id,
            client_customer_code = client.customer_code,
            email_address        = email,
            subject              = rendered_subj,
            status               = 'pending',
        )
        db.session.add(send_record)
        db.session.flush()

        try:
            _send_email(email, rendered_subj, rendered_body)
            send_record.status  = 'sent'
            send_record.sent_at = datetime.utcnow()
            sent_count += 1
        except Exception as exc:
            logger.error('Marketing send failed for %s: %s', email, exc)
            send_record.status        = 'failed'
            send_record.error_message = str(exc)
            failed_count += 1

        db.session.commit()

    campaign.status       = 'sent'
    campaign.sent_at      = datetime.utcnow()
    campaign.total_sent   = sent_count
    campaign.total_failed = failed_count
    db.session.commit()

    return jsonify({
        'success': True,
        'data': {
            'sent':   sent_count,
            'failed': failed_count,
            'total':  len(recipients),
        },
    })


@marketing_bp.route('/campaigns/<int:campaign_id>/sends', methods=['GET'])
def list_campaign_sends(campaign_id: int):
    MarketingCampaign.query.get_or_404(campaign_id)  # 404 guard
    page     = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 50, type=int)
    q = (
        MarketingEmailSend.query
        .filter_by(campaign_id=campaign_id)
        .order_by(MarketingEmailSend.created_at.desc())
    )
    paginated = q.paginate(page=page, per_page=per_page, error_out=False)
    return jsonify({
        'success': True,
        'data':  [s.to_dict() for s in paginated.items],
        'total': paginated.total,
    })


# ─────────────────────────────────────────────────────────────────────────────
# Automations
# ─────────────────────────────────────────────────────────────────────────────

@marketing_bp.route('/automations', methods=['GET'])
def list_automations():
    automations = MarketingAutomation.query.order_by(MarketingAutomation.name).all()
    return jsonify({'success': True, 'data': [a.to_dict() for a in automations]})


@marketing_bp.route('/automations', methods=['POST'])
def create_automation():
    body = request.get_json() or {}
    name         = (body.get('name') or '').strip()
    trigger_type = (body.get('trigger_type') or '').strip()

    if not name:
        return jsonify({'success': False, 'error': 'name is required'}), 422
    valid_triggers = ('renewal_reminder', 'win_back', 'welcome', 'custom')
    if trigger_type not in valid_triggers:
        return jsonify({'success': False, 'error': f'trigger_type must be one of {valid_triggers}'}), 422

    automation = MarketingAutomation(
        name              = name,
        trigger_type      = trigger_type,
        config            = body.get('config') or {},
        email_template_id = body.get('email_template_id'),
        segment_id        = body.get('segment_id'),
        is_active         = bool(body.get('is_active', True)),
    )
    db.session.add(automation)
    db.session.commit()
    return jsonify({'success': True, 'data': automation.to_dict()}), 201


@marketing_bp.route('/automations/<int:auto_id>', methods=['GET'])
def get_automation(auto_id: int):
    auto = MarketingAutomation.query.get_or_404(auto_id)
    return jsonify({'success': True, 'data': auto.to_dict()})


@marketing_bp.route('/automations/<int:auto_id>', methods=['PUT'])
def update_automation(auto_id: int):
    auto = MarketingAutomation.query.get_or_404(auto_id)
    body = request.get_json() or {}

    if 'name' in body:
        name = (body['name'] or '').strip()
        if not name:
            return jsonify({'success': False, 'error': 'name cannot be empty'}), 422
        auto.name = name
    if 'trigger_type' in body:
        auto.trigger_type = body['trigger_type']
    if 'config' in body:
        auto.config = body['config'] or {}
    if 'email_template_id' in body:
        auto.email_template_id = body['email_template_id']
    if 'segment_id' in body:
        auto.segment_id = body['segment_id']
    if 'is_active' in body:
        auto.is_active = bool(body['is_active'])

    auto.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'success': True, 'data': auto.to_dict()})


@marketing_bp.route('/automations/<int:auto_id>', methods=['DELETE'])
def delete_automation(auto_id: int):
    auto = MarketingAutomation.query.get_or_404(auto_id)
    db.session.delete(auto)
    db.session.commit()
    return jsonify({'success': True})


@marketing_bp.route('/automations/<int:auto_id>/toggle', methods=['POST'])
def toggle_automation(auto_id: int):
    auto = MarketingAutomation.query.get_or_404(auto_id)
    auto.is_active  = not auto.is_active
    auto.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'success': True, 'data': {'is_active': auto.is_active}})


@marketing_bp.route('/automations/run-daily', methods=['POST'])
def run_daily_automations():
    """Execute all active automations. Intended to be called by a cron job or manually."""
    today      = date.today()
    fired      = 0
    skipped    = 0
    failed_cnt = 0

    active_automations = MarketingAutomation.query.filter_by(is_active=True).all()

    for auto in active_automations:
        template = auto.email_template
        if not template:
            logger.warning('Automation %d has no email template — skipping', auto.id)
            continue

        subject = template.subject or '(No subject)'

        if auto.trigger_type == 'renewal_reminder':
            days_before = int((auto.config or {}).get('days_before', 90))
            target_date = today + timedelta(days=days_before)

            # Find active policies expiring on target_date
            policies = (
                Policy.query
                .filter(
                    Policy.expiry_date == target_date,
                    Policy.is_active == True,
                    Policy.policy_status == 'active',
                )
                .all()
            )

            for policy in policies:
                client = policy.client
                if not client:
                    continue

                # Dedup: skip if already fired for this automation + client + trigger_date
                already = MarketingAutomationLog.query.filter_by(
                    automation_id        = auto.id,
                    client_customer_code = client.customer_code,
                    trigger_date         = target_date,
                ).first()
                if already:
                    skipped += 1
                    continue

                for email in _get_client_emails(client):
                    rendered_body = render_email_template(template.body, client=client, policy=policy)
                    rendered_subj = render_email_template(subject, client=client, policy=policy)

                    send_record = MarketingEmailSend(
                        automation_id        = auto.id,
                        client_customer_code = client.customer_code,
                        email_address        = email,
                        subject              = rendered_subj,
                        status               = 'pending',
                    )
                    db.session.add(send_record)
                    db.session.flush()

                    try:
                        _send_email(email, rendered_subj, rendered_body)
                        send_record.status  = 'sent'
                        send_record.sent_at = datetime.utcnow()

                        log = MarketingAutomationLog(
                            automation_id        = auto.id,
                            client_customer_code = client.customer_code,
                            policy_id            = policy.id,
                            trigger_date         = target_date,
                            email_send_id        = send_record.id,
                            status               = 'fired',
                        )
                        db.session.add(log)
                        fired += 1
                    except Exception as exc:
                        logger.error('Automation %d send failed: %s', auto.id, exc)
                        send_record.status        = 'failed'
                        send_record.error_message = str(exc)

                        log = MarketingAutomationLog(
                            automation_id        = auto.id,
                            client_customer_code = client.customer_code,
                            policy_id            = policy.id,
                            trigger_date         = target_date,
                            email_send_id        = send_record.id,
                            status               = 'failed',
                        )
                        db.session.add(log)
                        failed_cnt += 1

                    db.session.commit()

        elif auto.trigger_type == 'win_back':
            inactive_days = int((auto.config or {}).get('inactive_days', 365))
            cutoff = today - timedelta(days=inactive_days)

            # Clients whose last policy expired before cutoff and have no active policies
            from sqlalchemy import not_, exists
            from sqlalchemy.orm import aliased

            active_sub = (
                db.session.query(Policy.client_customer_code)
                .filter(Policy.is_active == True, Policy.policy_status == 'active')
                .subquery()
            )
            inactive_clients = (
                Client.query
                .filter(not_(Client.customer_code.in_(active_sub)))
                .all()
            )

            for client in inactive_clients:
                already = MarketingAutomationLog.query.filter_by(
                    automation_id        = auto.id,
                    client_customer_code = client.customer_code,
                    trigger_date         = today,
                ).first()
                if already:
                    skipped += 1
                    continue

                for email in _get_client_emails(client):
                    rendered_body = render_email_template(template.body, client=client)
                    rendered_subj = render_email_template(subject, client=client)

                    send_record = MarketingEmailSend(
                        automation_id        = auto.id,
                        client_customer_code = client.customer_code,
                        email_address        = email,
                        subject              = rendered_subj,
                        status               = 'pending',
                    )
                    db.session.add(send_record)
                    db.session.flush()

                    try:
                        _send_email(email, rendered_subj, rendered_body)
                        send_record.status  = 'sent'
                        send_record.sent_at = datetime.utcnow()
                        fired += 1
                    except Exception as exc:
                        send_record.status        = 'failed'
                        send_record.error_message = str(exc)
                        failed_cnt += 1

                    log = MarketingAutomationLog(
                        automation_id        = auto.id,
                        client_customer_code = client.customer_code,
                        trigger_date         = today,
                        email_send_id        = send_record.id,
                        status               = 'fired' if send_record.status == 'sent' else 'failed',
                    )
                    db.session.add(log)
                    db.session.commit()

    return jsonify({
        'success': True,
        'data': {'fired': fired, 'skipped': skipped, 'failed': failed_cnt},
    })


# ─────────────────────────────────────────────────────────────────────────────
# Dashboard
# ─────────────────────────────────────────────────────────────────────────────

@marketing_bp.route('/dashboard', methods=['GET'])
def dashboard():
    total_segments   = MarketingSegment.query.count()
    total_campaigns  = MarketingCampaign.query.count()
    sent_campaigns   = MarketingCampaign.query.filter_by(status='sent').count()
    active_autos     = MarketingAutomation.query.filter_by(is_active=True).count()

    # Emails sent in the last 30 days
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    recent_sent = (
        MarketingEmailSend.query
        .filter(MarketingEmailSend.status == 'sent', MarketingEmailSend.sent_at >= thirty_days_ago)
        .count()
    )

    # Last 5 campaigns
    recent_campaigns = (
        MarketingCampaign.query
        .filter_by(status='sent')
        .order_by(MarketingCampaign.sent_at.desc())
        .limit(5)
        .all()
    )

    # Upcoming renewal automations in next 7 days (informational)
    today  = date.today()
    in_7   = today + timedelta(days=7)
    upcoming_renewals = (
        Policy.query
        .filter(
            Policy.expiry_date >= today,
            Policy.expiry_date <= in_7,
            Policy.is_active == True,
            Policy.policy_status == 'active',
        )
        .count()
    )

    return jsonify({
        'success': True,
        'data': {
            'total_segments':      total_segments,
            'total_campaigns':     total_campaigns,
            'sent_campaigns':      sent_campaigns,
            'active_automations':  active_autos,
            'emails_last_30_days': recent_sent,
            'recent_campaigns':    [c.to_dict() for c in recent_campaigns],
            'renewals_next_7_days': upcoming_renewals,
        },
    })
