"""
Marketing module API — Audience Segments, Email Campaigns, Automations, and Send Queue.

IMPORTANT: There is no Outlook/SMTP delivery integration in this application. Campaigns
and automations do NOT send email themselves — they resolve recipients, render each
recipient's personalised subject/body, and persist a "queue" of MarketingEmailSend rows
for a human to review, copy into their own mail client, and mark as sent (see /queue and
/sends/<id> below). This mirrors the existing per-prospect ProspectEmailDialog workflow.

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
    POST   /campaigns/<id>/send       generate the send queue for the segment
    GET    /campaigns/<id>/sends      individual queue rows for this campaign

  Automations
    GET    /automations               list automations
    POST   /automations               create automation
    GET    /automations/<id>          get single automation
    PUT    /automations/<id>          update automation
    DELETE /automations/<id>          delete automation
    POST   /automations/<id>/toggle   toggle is_active
    POST   /automations/run-daily     queue today's automation emails (manual trigger;
                                       also called automatically once/day by the scheduler)

  Send Queue
    GET    /queue                     list pending/sent rows across all campaigns+automations
    PATCH  /sends/<id>                mark a queued row as sent (or back to pending)

  Dashboard
    GET    /dashboard                 summary stats
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import List

from flask import Blueprint, jsonify, request

from app.extensions import db
from app.utils.audit import get_operator
from app.utils.email_renderer import render_email_template
import models
from models import (
    AccountMember,
    AccountMemberLink,
    Client,
    DocumentTemplate,
    EmailTemplate,
    LineOfBusiness,
    MarketingAutomation,
    MarketingAutomationLog,
    MarketingCampaign,
    MarketingEmailSend,
    MarketingSegment,
    PolicyTerm,
)

logger = logging.getLogger(__name__)

marketing_bp = Blueprint('marketing', __name__, url_prefix='/marketing')


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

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
        policy_q = db.session.query(PolicyTerm.client_customer_code).filter(PolicyTerm.is_active == True)

        for rule in rules:
            field = rule.get('field')
            op    = rule.get('op', 'eq')
            value = rule.get('value')

            if field == 'policy_status':
                if op == 'eq':
                    policy_q = policy_q.filter(PolicyTerm.policy_status == value)
                elif op == 'neq':
                    policy_q = policy_q.filter(PolicyTerm.policy_status != value)

            elif field == 'lob_id':
                if op == 'eq':
                    policy_q = policy_q.filter(PolicyTerm.line_of_business_id == int(value))
                elif op == 'in' and isinstance(value, list):
                    policy_q = policy_q.filter(PolicyTerm.line_of_business_id.in_([int(v) for v in value]))

            elif field == 'expiry_days':
                try:
                    days = int(value)
                except (ValueError, TypeError):
                    continue
                today = date.today()
                target = today + timedelta(days=days)
                if op == 'lte':
                    policy_q = policy_q.filter(PolicyTerm.expiry_date <= target, PolicyTerm.expiry_date >= today)
                elif op == 'gte':
                    policy_q = policy_q.filter(PolicyTerm.expiry_date >= target)
                elif op == 'eq':
                    policy_q = policy_q.filter(PolicyTerm.expiry_date == target)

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

        elif field == 'is_prospect':
            prospect_val = value if isinstance(value, bool) else str(value).lower() == 'true'
            client_q = client_q.filter(Client.is_prospect == prospect_val)

        elif field == 'lifecycle_status':
            if op == 'eq':
                client_q = client_q.filter(Client.lifecycle_status == value)
            elif op == 'neq':
                client_q = client_q.filter(Client.lifecycle_status != value)
            elif op == 'in' and isinstance(value, list):
                client_q = client_q.filter(Client.lifecycle_status.in_(value))

        elif field == 'prospect_stage':
            if op == 'eq':
                client_q = client_q.filter(Client.prospect_stage == value)
            elif op == 'in' and isinstance(value, list):
                client_q = client_q.filter(Client.prospect_stage.in_(value))

        elif field == 'source':
            if op == 'eq':
                client_q = client_q.filter(Client.source == value)
            elif op == 'in' and isinstance(value, list):
                client_q = client_q.filter(Client.source.in_(value))

    # Marketing opt-out is always enforced, regardless of segment rules.
    client_q = client_q.filter(Client.do_not_solicit == False)  # noqa: E712

    return client_q.all()


def _get_client_emails(client: Client) -> List[str]:
    """Return all non-empty email addresses for a client."""
    emails = client.emails or []
    if isinstance(emails, list):
        addrs = [e.get('email', '') if isinstance(e, dict) else str(e) for e in emails]
        return [a for a in addrs if a]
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
    per_page = min(request.args.get('per_page', 25, type=int), 500)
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
    """Resolve the segment and generate a queue of personalised, copyable emails.

    No email is actually delivered here — each recipient gets a MarketingEmailSend
    row (status='pending') with the fully rendered subject/body, which the operator
    reviews and sends manually from their own mail client (see /queue, /sends/<id>).
    """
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

    for client, email in recipients:
        rendered_body = render_email_template(template.body, client=client)
        rendered_subj = render_email_template(subject, client=client)

        send_record = MarketingEmailSend(
            campaign_id          = campaign.id,
            client_customer_code = client.customer_code,
            email_address        = email,
            subject              = rendered_subj,
            body                 = rendered_body,
            status               = 'pending',
        )
        db.session.add(send_record)

    campaign.status           = 'sending'  # queued, awaiting manual copy/send
    campaign.total_recipients = len(recipients)
    campaign.total_sent       = 0
    campaign.total_failed     = 0
    db.session.commit()

    return jsonify({
        'success': True,
        'data': {
            'queued': len(recipients),
            'total':  len(recipients),
        },
    })


@marketing_bp.route('/campaigns/<int:campaign_id>/sends', methods=['GET'])
def list_campaign_sends(campaign_id: int):
    MarketingCampaign.query.get_or_404(campaign_id)  # 404 guard
    page     = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 50, type=int), 500)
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
# Send Queue — mark rows as manually sent
# ─────────────────────────────────────────────────────────────────────────────

@marketing_bp.route('/queue', methods=['GET'])
def list_queue():
    """Unified queue of campaign + automation sends awaiting manual delivery."""
    status   = request.args.get('status', 'pending')
    page     = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 50, type=int), 500)

    q = MarketingEmailSend.query
    if status in ('pending', 'sent'):
        q = q.filter(MarketingEmailSend.status == status)
    q = q.order_by(MarketingEmailSend.created_at.desc())

    paginated = q.paginate(page=page, per_page=per_page, error_out=False)
    items = []
    for s in paginated.items:
        d = s.to_dict()
        d['source']      = 'campaign' if s.campaign_id else 'automation'
        d['source_name'] = (
            s.campaign.name if s.campaign_id and s.campaign
            else (s.automation.name if s.automation_id and s.automation else None)
        )
        items.append(d)

    return jsonify({
        'success': True,
        'data':  items,
        'total': paginated.total,
        'page':  paginated.page,
        'pages': paginated.pages,
    })


@marketing_bp.route('/sends/<int:send_id>', methods=['PATCH'])
def update_send_status(send_id: int):
    """Mark a queued email as sent (or revert to pending) once the operator has
    copied it into their own mail client — no email is delivered by this app."""
    send = MarketingEmailSend.query.get_or_404(send_id)
    body = request.get_json(silent=True) or {}
    mark_sent = bool(body.get('sent', True))

    send.status  = 'sent' if mark_sent else 'pending'
    send.sent_at = datetime.utcnow() if mark_sent else None
    send.sent_by = get_operator() if mark_sent else None
    db.session.commit()

    if send.campaign_id:
        campaign = MarketingCampaign.query.get(send.campaign_id)
        if campaign:
            total = MarketingEmailSend.query.filter_by(campaign_id=campaign.id).count()
            sent  = MarketingEmailSend.query.filter_by(campaign_id=campaign.id, status='sent').count()
            campaign.total_recipients = total
            campaign.total_sent       = sent
            if total > 0 and sent == total:
                campaign.status = 'sent'
                campaign.sent_at = campaign.sent_at or datetime.utcnow()
            else:
                campaign.status = 'sending'
            db.session.commit()

    return jsonify({'success': True, 'data': send.to_dict()})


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
    valid_triggers = ('renewal_reminder', 'win_back', 'welcome', 'birthday', 'prospect_x_date', 'custom')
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
        valid_triggers = ('renewal_reminder', 'win_back', 'welcome', 'birthday', 'prospect_x_date', 'custom')
        if body['trigger_type'] not in valid_triggers:
            return jsonify({'success': False, 'error': f'trigger_type must be one of {valid_triggers}'}), 422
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
    """Queue today's automation emails for every active automation (manual trigger)."""
    result = run_daily_automations_core()
    return jsonify({'success': True, 'data': result})


def run_daily_automations_core() -> dict:
    """Queue today's automation emails for every active automation.

    No email is delivered here — rows are added to the send queue (status='pending')
    for the operator to review and send manually (see /queue, /sends/<id>). Called by
    the /automations/run-daily route and, once/day, by the in-process scheduler
    (see app/scheduler.py).
    """
    today   = date.today()
    queued  = 0
    skipped = 0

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
                PolicyTerm.query
                .filter(
                    PolicyTerm.expiry_date == target_date,
                    PolicyTerm.is_active == True,
                    PolicyTerm.policy_status == 'active',
                )
                .all()
            )

            for policy in policies:
                client = policy.account_rel
                if not client or client.do_not_solicit:
                    continue

                # Dedup: skip if already queued for this automation + client + trigger_date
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
                        body                 = rendered_body,
                        status               = 'pending',
                    )
                    db.session.add(send_record)
                    db.session.flush()

                    log = MarketingAutomationLog(
                        automation_id        = auto.id,
                        client_customer_code = client.customer_code,
                        policy_id            = policy.id,
                        trigger_date         = target_date,
                        email_send_id        = send_record.id,
                        status               = 'queued',
                    )
                    db.session.add(log)
                    queued += 1
                    db.session.commit()


        elif auto.trigger_type == 'win_back':
            # Multi-step sequence: fire at specific days after policy lapse.
            # Config: {sequence_days: [30, 60, 90]}  (default: [30, 60, 90])
            sequence_days = (auto.config or {}).get('sequence_days', [30, 60, 90])
            if not isinstance(sequence_days, list):
                sequence_days = [int(sequence_days)]

            from sqlalchemy import not_

            active_sub = (
                db.session.query(PolicyTerm.client_customer_code)
                .filter(PolicyTerm.is_active == True, PolicyTerm.policy_status == 'active')
                .subquery()
            )

            for step_day in sequence_days:
                step_day = int(step_day)
                # The policy lapsed exactly step_day days ago
                lapse_date = today - timedelta(days=step_day)
                trigger_date = today  # == lapse_date + step_day

                # Find clients whose most-recently-expired policy lapsed on lapse_date
                # and who have no currently active policies
                lapsed_policies = (
                    PolicyTerm.query
                    .filter(
                        PolicyTerm.expiry_date == lapse_date,
                        PolicyTerm.is_active == False,
                    )
                    .all()
                )

                seen_clients: set = set()
                for policy in lapsed_policies:
                    if not policy.client_customer_code:
                        continue
                    if policy.client_customer_code in seen_clients:
                        continue
                    # Skip if client has any active policy
                    if db.session.query(
                        db.session.query(PolicyTerm).filter(
                            PolicyTerm.client_customer_code == policy.client_customer_code,
                            PolicyTerm.is_active == True,
                            PolicyTerm.policy_status == 'active',
                        ).exists()
                    ).scalar():
                        continue

                    seen_clients.add(policy.client_customer_code)
                    client = policy.account_rel
                    if not client or client.do_not_solicit:
                        continue

                    # Dedup: one log per automation + client + trigger_date
                    already = MarketingAutomationLog.query.filter_by(
                        automation_id        = auto.id,
                        client_customer_code = client.customer_code,
                        trigger_date         = trigger_date,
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
                            body                 = rendered_body,
                            status               = 'pending',
                        )
                        db.session.add(send_record)
                        db.session.flush()

                        log = MarketingAutomationLog(
                            automation_id        = auto.id,
                            client_customer_code = client.customer_code,
                            policy_id            = policy.id,
                            trigger_date         = trigger_date,
                            email_send_id        = send_record.id,
                            status               = 'queued',
                        )
                        db.session.add(log)
                        queued += 1
                        db.session.commit()

        elif auto.trigger_type == 'welcome':
            # Lead-nurture sequence for prospects (Client rows with is_prospect=True).
            # Config: {sequence_days: [1, 3, 7, 14]}  (default)
            sequence_days = (auto.config or {}).get('sequence_days', [1, 3, 7, 14])
            if not isinstance(sequence_days, list):
                sequence_days = [int(sequence_days)]

            for step_day in sequence_days:
                step_day = int(step_day)
                # Prospects created exactly step_day days ago
                prospect_created_date = today - timedelta(days=step_day)
                trigger_date = today  # == created_date + step_day

                prospects = (
                    Client.query
                    .filter(
                        db.func.date(Client.created_at) == prospect_created_date,
                        Client.is_prospect == True,  # noqa: E712
                        Client.lifecycle_status.notin_(['won', 'lost']),
                        Client.do_not_solicit == False,  # noqa: E712
                    )
                    .all()
                )

                for prospect in prospects:
                    emails = _get_client_emails(prospect)
                    if not emails:
                        continue

                    # Dedup by (automation_id, client_customer_code, trigger_date)
                    already = MarketingAutomationLog.query.filter_by(
                        automation_id        = auto.id,
                        client_customer_code = prospect.customer_code,
                        trigger_date         = trigger_date,
                    ).first()
                    if already:
                        skipped += 1
                        continue

                    rendered_body = render_email_template(template.body, client=prospect)
                    rendered_subj = render_email_template(subject, client=prospect)

                    for email in emails:
                        send_record = MarketingEmailSend(
                            automation_id         = auto.id,
                            client_customer_code  = prospect.customer_code,
                            email_address         = email,
                            subject               = rendered_subj,
                            body                  = rendered_body,
                            status                = 'pending',
                        )
                        db.session.add(send_record)
                        db.session.flush()

                        log = MarketingAutomationLog(
                            automation_id         = auto.id,
                            client_customer_code  = prospect.customer_code,
                            trigger_date          = trigger_date,
                            email_send_id         = send_record.id,
                            status                = 'queued',
                        )
                        db.session.add(log)
                        queued += 1
                        db.session.commit()

        elif auto.trigger_type == 'prospect_x_date':
            # Fire N days before a prospect's quoted PolicyTerm start_date (the x-date —
            # the date their current/competitor policy expires and our quote would take
            # effect). Config: {"days_before": 30, "lob": "home"}  (lob is an optional
            # substring match against the LineOfBusiness name)
            days_before = int((auto.config or {}).get('days_before', 30))
            lob_filter  = (auto.config or {}).get('lob')  # None = all LOBs

            target_date = today + timedelta(days=days_before)

            quote_query = (
                PolicyTerm.query
                .join(Client, PolicyTerm.client_customer_code == Client.customer_code)
                .filter(
                    PolicyTerm.issued_at.is_(None),
                    PolicyTerm.start_date == target_date,
                    Client.is_prospect == True,   # noqa: E712
                    Client.do_not_solicit == False,   # noqa: E712
                    Client.lifecycle_status.notin_(['won', 'lost']),
                )
            )
            if lob_filter:
                quote_query = quote_query.join(LineOfBusiness, PolicyTerm.line_of_business_id == LineOfBusiness.id).filter(
                    LineOfBusiness.name.ilike(f'%{lob_filter}%')
                )

            for quote in quote_query.all():
                prospect = models.Account.query.get(quote.client_customer_code)
                if not prospect:
                    continue
                emails = _get_client_emails(prospect)
                if not emails:
                    continue

                already = MarketingAutomationLog.query.filter_by(
                    automation_id        = auto.id,
                    client_customer_code = prospect.customer_code,
                    trigger_date         = target_date,
                ).first()
                if already:
                    skipped += 1
                    continue

                # Build context with quote-specific variables
                if not template or not template.body:
                    continue

                ctx_extra = {
                    'x_date':           quote.start_date.isoformat() if quote.start_date else '',
                    'lob':              quote.line_of_business_rel.name if quote.line_of_business_rel else '',
                    'quoted_premium':   str(quote.premium or ''),
                    'days_before':      str(days_before),
                }
                rendered_body = render_email_template(template.body, client=prospect)
                rendered_subj = render_email_template(subject, client=prospect)
                for key, val in ctx_extra.items():
                    rendered_body = rendered_body.replace('{' + key + '}', val)
                    rendered_subj = rendered_subj.replace('{' + key + '}', val)

                for email in emails:
                    send_record = MarketingEmailSend(
                        automation_id        = auto.id,
                        client_customer_code = prospect.customer_code,
                        email_address        = email,
                        subject              = rendered_subj,
                        body                 = rendered_body,
                        status               = 'pending',
                    )
                    db.session.add(send_record)
                    db.session.flush()

                    log = MarketingAutomationLog(
                        automation_id        = auto.id,
                        client_customer_code = prospect.customer_code,
                        trigger_date         = target_date,
                        email_send_id        = send_record.id,
                        status               = 'queued',
                    )
                    db.session.add(log)
                    queued += 1
                    db.session.commit()

        elif auto.trigger_type == 'birthday':
            # Send a birthday greeting on (or N days before) each account member's birthday.
            # Config: {"days_before": 0}
            days_before = int((auto.config or {}).get('days_before', 0))
            target_date = today + timedelta(days=days_before)

            rows = (
                db.session.query(AccountMember, Client)
                .join(AccountMemberLink, AccountMemberLink.member_id == AccountMember.id)
                .join(Client, AccountMemberLink.customer_code == Client.customer_code)
                .filter(
                    AccountMemberLink.end_date.is_(None),
                    AccountMember.dob.isnot(None),
                    db.extract('month', AccountMember.dob) == target_date.month,
                    db.extract('day', AccountMember.dob) == target_date.day,
                    Client.do_not_solicit == False,  # noqa: E712
                )
                .all()
            )

            for member, client in rows:
                emails = _get_client_emails(client)
                if not emails:
                    continue

                already = MarketingAutomationLog.query.filter_by(
                    automation_id        = auto.id,
                    client_customer_code = client.customer_code,
                    trigger_date         = target_date,
                ).first()
                if already:
                    skipped += 1
                    continue

                ctx_extra = {
                    'first_name':     member.first_name or client.contact or '',
                    'birthday_name':  member.first_name or client.display_name or '',
                }
                rendered_body = render_email_template(template.body, client=client)
                rendered_subj = render_email_template(subject, client=client)
                for key, val in ctx_extra.items():
                    rendered_body = rendered_body.replace('{' + key + '}', val)
                    rendered_subj = rendered_subj.replace('{' + key + '}', val)

                for email in emails:
                    send_record = MarketingEmailSend(
                        automation_id        = auto.id,
                        client_customer_code = client.customer_code,
                        email_address        = email,
                        subject              = rendered_subj,
                        body                 = rendered_body,
                        status               = 'pending',
                    )
                    db.session.add(send_record)
                    db.session.flush()

                    log = MarketingAutomationLog(
                        automation_id        = auto.id,
                        client_customer_code = client.customer_code,
                        trigger_date         = target_date,
                        email_send_id        = send_record.id,
                        status               = 'queued',
                    )
                    db.session.add(log)
                    queued += 1
                    db.session.commit()

    return {'queued': queued, 'skipped': skipped}



# ─────────────────────────────────────────────────────────────────────────────
# Mail Merge Export
# ─────────────────────────────────────────────────────────────────────────────

@marketing_bp.route('/campaigns/<int:campaign_id>/export-mail-merge', methods=['POST'])
def export_mail_merge(campaign_id: int):
    """
    Generate a .docx letter for every client in the campaign's segment
    using the specified DocumentTemplate, zip them all, and return the ZIP.
    """
    import io
    import zipfile
    from flask import send_file
    from app.utils.template_service import TemplateService

    campaign = MarketingCampaign.query.get_or_404(campaign_id)
    body = request.get_json() or {}
    template_id = body.get('template_id')
    if not template_id:
        return jsonify({'success': False, 'error': 'template_id is required'}), 422

    template_doc = DocumentTemplate.query.get(template_id)
    if not template_doc or not template_doc.is_active:
        return jsonify({'success': False, 'error': 'Template not found or inactive'}), 404

    if not campaign.segment_id:
        return jsonify({'success': False, 'error': 'Campaign has no segment'}), 422

    segment = MarketingSegment.query.get(campaign.segment_id)
    if not segment:
        return jsonify({'success': False, 'error': 'Segment not found'}), 404

    clients = _resolve_segment_clients(segment)
    if not clients:
        return jsonify({'success': False, 'error': 'No clients found in segment'}), 422

    zip_buffer = io.BytesIO()
    generated = 0
    errors: List[str] = []

    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        for client in clients:
            try:
                doc = TemplateService.generate_document(
                    template_id   = template_id,
                    client_code   = client.customer_code,
                    policy_id     = None,
                    custom_values = {},
                    generated_by  = 'marketing_export',
                )
                if doc and doc.file_path and os.path.exists(doc.file_path):
                    arcname = f"{client.customer_code}_{(client.name or 'client').replace('/', '_')}.docx"
                    with open(doc.file_path, 'rb') as fh:
                        zf.writestr(arcname, fh.read())
                    generated += 1
            except Exception as exc:
                logger.error('Mail merge failed for client %s: %s', client.customer_code, exc)
                errors.append(f"{client.customer_code}: {exc}")

    if generated == 0:
        return jsonify({
            'success': False,
            'error': 'No documents were generated',
            'details': errors,
        }), 500

    zip_buffer.seek(0)
    from flask import send_file as _send_file
    zip_name = f"mail_merge_{campaign.name.replace(' ', '_')}_{date.today().isoformat()}.zip"
    return _send_file(
        zip_buffer,
        mimetype      = 'application/zip',
        as_attachment = True,
        download_name = zip_name,
    )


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
    pending_queue = MarketingEmailSend.query.filter(MarketingEmailSend.status == 'pending').count()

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
        PolicyTerm.query
        .filter(
            PolicyTerm.expiry_date >= today,
            PolicyTerm.expiry_date <= in_7,
            PolicyTerm.is_active == True,
            PolicyTerm.policy_status == 'active',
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
            'pending_queue':       pending_queue,
            'recent_campaigns':    [c.to_dict() for c in recent_campaigns],
            'renewals_next_7_days': upcoming_renewals,
        },
    })
