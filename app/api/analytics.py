from flask import jsonify, request, g
import logging
logger = logging.getLogger(__name__)
from sqlalchemy import func, extract, case
from app.extensions import db
from . import api_bp
import models
from datetime import datetime
from dateutil.relativedelta import relativedelta
from decimal import Decimal
from app.utils.audit import get_operator
from app.services.earnings_reporting import adjustment_totals


@api_bp.route('/analytics/book-of-business', methods=['GET'])
def get_book_of_business():
    """
    Book of business for the currently logged-in writing agent.
    Scoped to policies where writing_user_id = current user.

    Uses 12-month rolling window from today.
    Commission figures come from CommissionAllocation.amount
    (the agent's actual earned share, not a gross estimate).

    Query Parameters:
    - active_only: Show only non-expired policies (default: true)
    - include_unassigned: Include policies without insurance company (default: true)
    """
    active_only = request.args.get('active_only', 'true').lower() == 'true'
    include_unassigned = request.args.get('include_unassigned', 'true').lower() == 'true'

    # The middleware sets g.current_user_id for every authenticated API request
    writing_user_id = getattr(g, 'current_user_id', None)

    # 12-month rolling window
    today = datetime.now().date()
    twelve_months_ago = today - relativedelta(years=1)

    # ------------------------------------------------------------------
    # Subquery: sum agent CommissionAllocation.amount per policy.
    cc_sq = db.session.query(
        models.PolicyTransaction.policy_id,
        func.sum(models.CommissionAllocation.amount).label('user_commission')
    ).join(
        models.CommissionAllocation,
        models.CommissionAllocation.transaction_id == models.PolicyTransaction.id
    ).filter(
        models.CommissionAllocation.recipient_type == 'agent',
        models.CommissionAllocation.recipient_id == writing_user_id,
        models.PolicyTransaction.deleted_at.is_(None),
        models.PolicyTransaction.status.in_(['confirmed', 'paid']),
        models.PolicyTransaction.transaction_type.notin_(['NRW', 'LAP']),
    ).group_by(models.PolicyTransaction.policy_id).subquery('cc')

    # ------------------------------------------------------------------
    # Helper: apply the standard policy scope to any query that already
    # has models.PolicyTerm joined.
    # ------------------------------------------------------------------
    def _scope(q):
        q = q.filter(
            models.PolicyTerm.is_active == True,
            models.PolicyTerm.issued_at.isnot(None),
            models.PolicyTerm.start_date <= today,
        )
        if writing_user_id:
            q = q.filter(models.PolicyTerm.writing_user_id == writing_user_id)
        if active_only:
            q = q.filter(db.or_(
                models.PolicyTerm.expiry_date >= today,
                models.PolicyTerm.expiry_date.is_(None)
            ))
        # 12-month window: must have been active at some point in the period
        q = q.filter(db.or_(
            models.PolicyTerm.expiry_date >= twelve_months_ago,
            models.PolicyTerm.expiry_date.is_(None)
        ))
        return q

    # ------------------------------------------------------------------
    # 1. Company-level totals
    # ------------------------------------------------------------------
    company_query = db.session.query(
        models.InsuranceCompany.id.label('company_id'),
        models.InsuranceCompany.name.label('company_name'),
        func.count(models.PolicyTerm.id).label('policy_count'),
        func.sum(func.coalesce(
            models.PolicyTerm.latest_premium, models.PolicyTerm.premium
        )).label('total_premium'),
        func.sum(func.coalesce(cc_sq.c.user_commission, 0)).label('total_commission')
    ).join(
        models.PolicyTerm, models.InsuranceCompany.id == models.PolicyTerm.insurance_company_id
    ).outerjoin(
        cc_sq, cc_sq.c.policy_id == models.PolicyTerm.id
    )
    company_query = _scope(company_query)
    company_query = company_query.group_by(
        models.InsuranceCompany.id,
        models.InsuranceCompany.name
    ).order_by(models.InsuranceCompany.name)

    company_results = company_query.all()

    companies = {}
    for row in company_results:
        companies[row.company_id] = {
            'id': row.company_id,
            'name': row.company_name,
            'policy_count': row.policy_count,
            'total_premium': float(row.total_premium or 0),
            'total_commission': float(row.total_commission or 0),
            'lines_of_business': []
        }

    # ------------------------------------------------------------------
    # 2. LOB breakdown per company (count + premium only; no commission
    #    needed at this level)
    # ------------------------------------------------------------------
    lob_query = db.session.query(
        models.PolicyTerm.insurance_company_id.label('company_id'),
        models.Policy_Type.name.label('lob_name'),
        func.count(models.PolicyTerm.id).label('lob_count'),
        func.sum(func.coalesce(
            models.PolicyTerm.latest_premium, models.PolicyTerm.premium
        )).label('lob_premium'),
        func.sum(func.coalesce(cc_sq.c.user_commission, 0)).label('lob_commission')
    ).join(
        models.Policy_Type,
        models.PolicyTerm.line_of_business_id == models.Policy_Type.id
    ).outerjoin(
        cc_sq, cc_sq.c.policy_id == models.PolicyTerm.id
    )
    lob_query = _scope(lob_query)
    lob_query = lob_query.group_by(
        models.PolicyTerm.insurance_company_id,
        models.Policy_Type.name
    ).order_by(models.PolicyTerm.insurance_company_id, models.Policy_Type.name)

    # ------------------------------------------------------------------
    # 3. Unassigned policies (no insurance company)
    # ------------------------------------------------------------------
    if include_unassigned:
        unassigned_query = db.session.query(
            func.count(models.PolicyTerm.id).label('policy_count'),
            func.sum(func.coalesce(
                models.PolicyTerm.latest_premium, models.PolicyTerm.premium
            )).label('total_premium'),
            func.sum(func.coalesce(cc_sq.c.user_commission, 0)).label('total_commission')
        ).outerjoin(
            cc_sq, cc_sq.c.policy_id == models.PolicyTerm.id
        ).filter(models.PolicyTerm.insurance_company_id.is_(None))
        unassigned_query = _scope(unassigned_query)
        unassigned = unassigned_query.first()
        if unassigned and unassigned.policy_count > 0:
            companies[None] = {
                'id': None,
                'name': 'Unassigned',
                'policy_count': unassigned.policy_count,
                'total_premium': float(unassigned.total_premium or 0),
                'total_commission': float(unassigned.total_commission or 0),
                'lines_of_business': []
            }

    for row in lob_query.all():
        if row.company_id in companies:
            companies[row.company_id]['lines_of_business'].append({
                'name': row.lob_name,
                'policy_count': row.lob_count,
                'total_premium': float(row.lob_premium or 0),
                'total_commission': float(row.lob_commission or 0)
            })

    # ------------------------------------------------------------------
    # 4. Personal vs commercial split
    # ------------------------------------------------------------------
    pc_query = db.session.query(
        models.LineOfBusiness.business_segment,
        func.count(models.PolicyTerm.id).label('policy_count'),
        func.sum(func.coalesce(
            models.PolicyTerm.latest_premium, models.PolicyTerm.premium
        )).label('total_premium'),
        func.sum(func.coalesce(cc_sq.c.user_commission, 0)).label('total_commission')
    ).join(
        models.LineOfBusiness,
        models.PolicyTerm.line_of_business_id == models.LineOfBusiness.id
    ).outerjoin(
        cc_sq, cc_sq.c.policy_id == models.PolicyTerm.id
    )
    pc_query = _scope(pc_query)
    pc_query = pc_query.group_by(models.LineOfBusiness.business_segment)

    personal_stats  = {'count': 0, 'premium': 0, 'commission': 0}
    commercial_stats = {'count': 0, 'premium': 0, 'commission': 0}
    for row in pc_query.all():
        stats = {
            'count': row.policy_count,
            'premium': float(row.total_premium or 0),
            'commission': float(row.total_commission or 0)
        }
        if row.business_segment == 'personal':
            personal_stats = stats
        elif row.business_segment == 'commercial':
            commercial_stats = stats

    # ------------------------------------------------------------------
    # Totals
    # ------------------------------------------------------------------
    total_policies   = sum(c['policy_count']   for c in companies.values())
    total_premium    = sum(c['total_premium']   for c in companies.values())
    total_commission = sum(c['total_commission'] for c in companies.values())

    # Identify the current user so the frontend can label the view
    current_user = getattr(g, 'current_user', None)
    agent_name = (
        f"{current_user.first_name} {current_user.last_name}".strip()
        if current_user and (getattr(current_user, 'first_name', None) or getattr(current_user, 'last_name', None))
        else getattr(current_user, 'email', None)
    ) if current_user else None

    return jsonify({
        'date_range': {
            'from': twelve_months_ago.isoformat(),
            'to': today.isoformat()
        },
        'agent': {
            'id': writing_user_id,
            'name': agent_name,
        },
        'summary': {
            'total_policies': total_policies,
            'total_premium': total_premium,
            'total_commission': total_commission,
            'company_count': len([c for c in companies.values() if c['id'] is not None]),
            'personal': personal_stats,
            'commercial': commercial_stats
        },
        'companies': sorted(companies.values(), key=lambda x: x['total_premium'], reverse=True)
    })



@api_bp.route('/analytics/earnings', methods=['GET'])
def get_earnings():
    """
    Get earnings data with fiscal year calculations.
    
    Fiscal Year Logic:
    - Statement month determines when commission is paid
    - November statement → paid in December (current fiscal year)
    - December statement → paid in January (next fiscal year)
    - Fiscal year runs December-November
    
    Query Parameters:
    - fiscal_year: Fiscal year to query (default: current fiscal year)
    - group_by: Grouping level - 'month', 'quarter', 'year' (default: 'month')
    
    Returns:
    - Monthly/quarterly breakdown of earnings
    - New business vs renewal
    - By line of business
    """
    # Determine current fiscal year (December-November)
    today = datetime.now()
    if today.month == 12:
        default_fiscal_year = today.year + 1
    else:
        default_fiscal_year = today.year
    
    fiscal_year = request.args.get('fiscal_year', type=int, default=default_fiscal_year)
    group_by = request.args.get('group_by', 'month')
    
    # Fiscal year date range
    # Fiscal year 2025 payments: Jan 2025 - Dec 2025
    # Statement months: Dec 2024 - Nov 2025 (statement month + 1 = payment month)
    fiscal_start_year = fiscal_year - 1
    fiscal_start_month = 12  # December statement → January payment (start of FY)
    fiscal_end_year = fiscal_year
    fiscal_end_month = 11  # November statement → December payment (end of FY)
    
    # Build list of statement months in YYYY-MM format for fiscal year
    statement_months = []
    # December of fiscal_start_year
    statement_months.append(f"{fiscal_start_year}-12")
    # January through November of fiscal_end_year
    for month in range(1, 12):
        statement_months.append(f"{fiscal_end_year}-{month:02d}")
    
    # Query PolicyTransactions instead of Policies
    # Note: statement_month can be in format YYYY-MM-DD or YYYY-MM, so we use LIKE
    # Also query the policy's LOB as fallback when event doesn't have one
    PolicyLOB = db.aliased(models.Policy_Type)
    
    query = db.session.query(
        models.PolicyTransaction.id,
        models.PolicyTransaction.policy_number,
        models.PolicyTransaction.client_customer_code,
        models.PolicyTransaction.transaction_type,
        models.PolicyTransaction.statement_month,
        models.PolicyTransaction.premium,
        models.PolicyTransaction.commission_rate,
        models.PolicyTransaction.actual_commission,
        models.PolicyTerm.term_type,
        models.Policy_Type.name.label('event_lob_name'),
        PolicyLOB.name.label('policy_lob_name'),
        models.InsuranceCompany.name.label('company_name')
    ).join(
        models.PolicyTerm,
        models.PolicyTransaction.policy_id == models.PolicyTerm.id
    ).outerjoin(
        models.Policy_Type,
        models.PolicyTransaction.line_of_business_id == models.Policy_Type.id
    ).outerjoin(
        PolicyLOB,
        models.PolicyTerm.line_of_business_id == PolicyLOB.id
    ).outerjoin(
        models.InsuranceCompany,
        models.PolicyTerm.insurance_company_id == models.InsuranceCompany.id
    ).filter(
        models.PolicyTransaction.deleted_at.is_(None),
        models.PolicyTerm.issued_at.isnot(None),
        models.PolicyTransaction.transaction_type.notin_(['NRW', 'LAP'])
    )
    
    # Build OR conditions for statement months (handles YYYY-MM and YYYY-MM-DD formats)
    statement_conditions = []
    for stmt_month in statement_months:
        statement_conditions.append(models.PolicyTransaction.statement_month.like(f"{stmt_month}%"))
    
    query = query.filter(db.or_(*statement_conditions))
    
    events = query.all()
    
    # Process earnings
    monthly_data = {}
    new_business_total = Decimal('0')
    renewal_total = Decimal('0')
    lob_breakdown = {}
    company_breakdown = {}
    
    for event in events:
        # Use actual_commission only — no gross estimate fallback
        # (quotes and uncalculated events are excluded by the query filter above)
        commission = event.actual_commission or Decimal('0')
        premium = event.premium or Decimal('0')
        commission_rate = event.commission_rate or Decimal('0')
        if commission == 0:
            continue  # skip events where commission wasn't calculated
        
        # Determine payment month (statement month + 1)
        stmt_month_str = event.statement_month  # Format: YYYY-MM-DD or YYYY-MM
        if not stmt_month_str:
            continue
        
        # Extract year and month from statement_month (handle YYYY-MM-DD or YYYY-MM)
        try:
            year, month = map(int, stmt_month_str[:7].split('-'))
        except:
            continue
        if month == 12:
            payment_month = f"{year + 1}-01"
        else:
            payment_month = f"{year}-{month + 1:02d}"
        
        # Initialize month if needed
        if payment_month not in monthly_data:
            monthly_data[payment_month] = {
                'month': payment_month,
                'new_business': Decimal('0'),
                'renewal': Decimal('0'),
                'total': Decimal('0'),
                'policy_count': 0
            }
        
        # Add to monthly totals
        monthly_data[payment_month]['total'] += commission
        monthly_data[payment_month]['policy_count'] += 1
        
        # Determine NBS vs RWL: transaction_type is authoritative for inception events;
        # policy.term_type is the fallback for mid-term adjustments (PCH, REI, etc.)
        tx_upper = (event.transaction_type or '').upper()
        if tx_upper in ('RWL', 'RENEWAL'):
            is_renewal = True
        elif tx_upper in ('NBS', 'NEW BUSINESS'):
            is_renewal = False
        else:
            is_renewal = (event.term_type or 'NBS').upper() == 'RWL'
        
        if is_renewal:
            monthly_data[payment_month]['renewal'] += commission
            renewal_total += commission
        else:
            monthly_data[payment_month]['new_business'] += commission
            new_business_total += commission
        
        # LOB breakdown - use event LOB if available, otherwise use policy LOB
        lob_name = event.event_lob_name or event.policy_lob_name or 'Unassigned'
        if lob_name not in lob_breakdown:
            lob_breakdown[lob_name] = {'new_business': Decimal('0'), 'renewal': Decimal('0'), 'count': 0}
        lob_breakdown[lob_name]['count'] += 1
        if is_renewal:
            lob_breakdown[lob_name]['renewal'] += commission
        else:
            lob_breakdown[lob_name]['new_business'] += commission
        
        # Company breakdown
        company_name = event.company_name or 'Unassigned'
        if company_name not in company_breakdown:
            company_breakdown[company_name] = {'new_business': Decimal('0'), 'renewal': Decimal('0'), 'count': 0}
        company_breakdown[company_name]['count'] += 1
        if is_renewal:
            company_breakdown[company_name]['renewal'] += commission
        else:
            company_breakdown[company_name]['new_business'] += commission
    
    # Convert to list and sort
    monthly_list = sorted(monthly_data.values(), key=lambda x: x['month'])
    for month in monthly_list:
        month['new_business'] = float(month['new_business'])
        month['renewal'] = float(month['renewal'])
        month['total'] = float(month['total'])

    # ------------------------------------------------------------------
    # Merge earnings adjustments
    # ------------------------------------------------------------------
    # Payment months for this fiscal year: Jan FY – Dec FY
    fy_payment_months = [f"{fiscal_year}-{m:02d}" for m in range(1, 13)]
    adj_by_month = adjustment_totals(fy_payment_months)
    adjustment_total = sum(adj_by_month.values(), Decimal('0'))

    # Add adjustment total to each existing monthly row
    for month in monthly_list:
        adj_total = float(adj_by_month.pop(month['month'], Decimal('0')))
        month['adjustment'] = adj_total
        month['total'] = round(month['total'] + adj_total, 2)

    # Months that have adjustments but no transaction data → add synthetic rows
    for pm, amount in adj_by_month.items():
        adj_total = float(amount)
        monthly_list.append({
            'month': pm,
            'new_business': 0.0,
            'renewal': 0.0,
            'adjustment': adj_total,
            'total': round(adj_total, 2),
            'policy_count': 0,
        })

    monthly_list.sort(key=lambda x: x['month'])

    # Ensure adjustment key exists on all rows (zero if no adjustment)
    for month in monthly_list:
        month.setdefault('adjustment', 0.0)

    # Recalculate summary totals to include adjustments
    total_commission = sum(m['total'] for m in monthly_list)
    
    # Convert LOB breakdown
    lob_list = [
        {
            'name': name,
            'new_business': float(data['new_business']),
            'renewal': float(data['renewal']),
            'total': float(data['new_business'] + data['renewal']),
            'count': data['count']
        }
        for name, data in sorted(lob_breakdown.items(), key=lambda x: x[1]['new_business'] + x[1]['renewal'], reverse=True)
    ]
    
    # Convert company breakdown
    company_list = [
        {
            'name': name,
            'new_business': float(data['new_business']),
            'renewal': float(data['renewal']),
            'total': float(data['new_business'] + data['renewal']),
            'count': data['count']
        }
        for name, data in sorted(company_breakdown.items(), key=lambda x: x[1]['new_business'] + x[1]['renewal'], reverse=True)
    ]
    
    return jsonify({
        'fiscal_year': fiscal_year,
        'period': f"December {fiscal_start_year} - November {fiscal_end_year} (Paid in {fiscal_year})",
        'summary': {
            'new_business': float(new_business_total),
            'renewal': float(renewal_total),
            'transaction_commission': float(new_business_total + renewal_total),
            'adjustment': float(adjustment_total),
            'total': float(new_business_total + renewal_total + adjustment_total),
            'policy_count': len(events)
        },
        'monthly': monthly_list,
        'by_line_of_business': lob_list,
        'by_company': company_list
    })


@api_bp.route('/analytics/earnings/month-details', methods=['GET'])
def get_month_earnings_details():
    """
    Get detailed transaction breakdown for a specific month.
    
    Query Parameters:
    - month: Month in YYYY-MM format
    - fiscal_year: Fiscal year (for context)
    
    Returns:
    - List of all transactions/events for that payment month
    """
    month = request.args.get('month')  # Payment month in YYYY-MM format
    
    if not month:
        return jsonify({'error': 'Month parameter is required'}), 400
    
    # Calculate statement month (payment month - 1)
    try:
        year, payment_month_num = map(int, month.split('-'))
    except:
        return jsonify({'error': 'Invalid month format. Use YYYY-MM'}), 400
    
    # Statement month is payment month - 1
    if payment_month_num == 1:
        statement_year = year - 1
        statement_month = 12
    else:
        statement_year = year
        statement_month = payment_month_num - 1
    
    statement_month_str = f"{statement_year}-{statement_month:02d}"
    
    # Query PolicyTransactions for this statement month
    PolicyLOB = db.aliased(models.Policy_Type)
    ReconciledByUser = db.aliased(models.User)
    
    query = db.session.query(
        models.PolicyTransaction.id,
        models.PolicyTransaction.policy_id,
        models.PolicyTransaction.policy_number,
        models.PolicyTransaction.client_customer_code,
        models.PolicyTerm.client_customer_code.label('policy_customer_code'),
        models.PolicyTransaction.transaction_type,
        models.PolicyTransaction.statement_month,
        models.PolicyTransaction.premium,
        models.PolicyTransaction.commission_rate,
        models.PolicyTransaction.actual_commission,
        models.PolicyTransaction.reconciled,
        models.PolicyTransaction.reconciled_at,
        ReconciledByUser.email.label('reconciled_by'),
        models.PolicyTerm.term_type,
        models.Policy_Type.name.label('event_lob_name'),
        PolicyLOB.name.label('policy_lob_name'),
        models.InsuranceCompany.name.label('company_name'),
        models.Account.name.label('client_name')
    ).join(
        models.PolicyTerm,
        models.PolicyTransaction.policy_id == models.PolicyTerm.id
    ).outerjoin(
        models.Account,
        models.PolicyTerm.client_customer_code == models.Account.customer_code
    ).outerjoin(
        models.Policy_Type,
        models.PolicyTransaction.line_of_business_id == models.Policy_Type.id
    ).outerjoin(
        PolicyLOB,
        models.PolicyTerm.line_of_business_id == PolicyLOB.id
    ).outerjoin(
        models.InsuranceCompany,
        models.PolicyTerm.insurance_company_id == models.InsuranceCompany.id
    ).outerjoin(
        ReconciledByUser,
        models.PolicyTransaction.reconciled_by == ReconciledByUser.id
    ).filter(
        models.PolicyTransaction.deleted_at.is_(None),
        models.PolicyTerm.issued_at.isnot(None),
        models.PolicyTransaction.transaction_type.notin_(['NRW', 'LAP']),
        models.PolicyTransaction.statement_month.like(f"{statement_month_str}%")
    ).order_by(
        models.PolicyTransaction.policy_number
    )
    
    events = query.all()
    
    # ── Resolve "Last, First" display names from the policy's named insureds ──
    # (matches how insurer statements list names) — falls back to Account.name
    # (First Last / joint / company) when a policy has no PolicyInsured rows.
    policy_ids = {event.policy_id for event in events}
    insured_rows = (
        db.session.query(models.PolicyInsured.policy_id, models.AccountMember)
        .join(models.AccountMember, models.PolicyInsured.member_id == models.AccountMember.id)
        .filter(
            models.PolicyInsured.policy_id.in_(policy_ids),
            models.PolicyInsured.role == 'named_insured'
        )
        .all()
    ) if policy_ids else []

    names_by_policy: dict = {}
    for policy_id, member in insured_rows:
        if member.company_name:
            name = member.company_name.strip()
        else:
            first = (member.first_name or '').strip()
            last = (member.last_name or '').strip()
            name = f"{last}, {first}" if (first and last) else (last or first)
        if name:
            names_by_policy.setdefault(policy_id, []).append(name)

    display_name_by_policy = {
        policy_id: ' & '.join(names) for policy_id, names in names_by_policy.items()
    }

    def _fallback_last_first(name):
        """Best-effort 'Last, First' for names with no PolicyInsured rows.

        Leaves joint ("A & B") and single-word names untouched — splitting
        those safely isn't possible from a plain display string.
        """
        if not name or '&' in name:
            return name
        parts = name.strip().split(' ')
        if len(parts) < 2:
            return name
        return f"{parts[-1]}, {' '.join(parts[:-1])}"

    # Build transaction list
    transactions = []
    for event in events:
        # Use actual_commission only — no gross estimate fallback
        commission = event.actual_commission or Decimal('0')
        premium = event.premium or Decimal('0')
        commission_rate = event.commission_rate or Decimal('0')
        
        # Determine NBS vs RWL: transaction_type is authoritative for inception events;
        # policy.term_type is the fallback for mid-term adjustments (PCH, REI, etc.)
        tx_upper = (event.transaction_type or '').upper()
        if tx_upper in ('RWL', 'RENEWAL'):
            is_renewal = True
        elif tx_upper in ('NBS', 'NEW BUSINESS'):
            is_renewal = False
        else:
            is_renewal = (event.term_type or 'NBS').upper() == 'RWL'
        
        display_name = display_name_by_policy.get(event.policy_id) or _fallback_last_first(event.client_name)

        transactions.append({
            'id': event.id,
            'policy_number': event.policy_number,
            'client_customer_code': event.client_customer_code or event.policy_customer_code,
            'client_name': display_name,
            'company_name': event.company_name,
            'lob_name': event.event_lob_name or event.policy_lob_name,
            'transaction_type': event.transaction_type,
            'is_renewal': is_renewal,
            'premium': float(premium),
            'commission_rate': float(commission_rate) if commission_rate else None,
            'commission': float(commission),
            'reconciled': bool(event.reconciled),
            'reconciled_at': event.reconciled_at.isoformat() if event.reconciled_at else None,
            'reconciled_by': event.reconciled_by,
        })
    
    adjustments = models.EarningsAdjustment.query.filter_by(
        payment_month=month,
    ).order_by(models.EarningsAdjustment.id).all()
    transaction_commission = sum(
        (event.actual_commission or Decimal('0') for event in events), Decimal('0'),
    )
    adjustment_total = sum((adj.amount for adj in adjustments), Decimal('0'))
    return jsonify({
        'month': month,
        'statement_month': statement_month_str,
        'transactions': transactions,
        'adjustments': [
            {'id': adj.id, 'amount': float(adj.amount), 'description': adj.description}
            for adj in adjustments
        ],
        'transaction_commission': float(transaction_commission),
        'adjustment': float(adjustment_total),
        'total_commission': float(transaction_commission + adjustment_total),
    })


@api_bp.route('/analytics/earnings/transactions/<int:event_id>/reconcile', methods=['PATCH'])
def toggle_transaction_reconciled(event_id):
    """
    Toggle the manual 'reconciled' checkmark on a PolicyTransaction.

    Body: {"reconciled": true|false}
    """
    event = models.PolicyTransaction.query.get_or_404(event_id)
    data = request.get_json(silent=True) or {}
    reconciled = bool(data.get('reconciled', True))

    current_user = getattr(g, 'current_user', None)
    from app.services.policy.history_service import lock_transaction, PolicyHistoryError
    try:
        lock_transaction(event)
    except PolicyHistoryError as exc:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(exc)}), 400
    event.reconciled = reconciled
    event.reconciled_at = datetime.utcnow() if reconciled else None
    event.reconciled_by = (current_user.id if current_user else None) if reconciled else None
    db.session.commit()

    return jsonify({
        'success': True,
        'data': {
            'id': event.id,
            'reconciled': event.reconciled,
            'reconciled_at': event.reconciled_at.isoformat() if event.reconciled_at else None,
            'reconciled_by': event.reconciled_by_rel.email if event.reconciled_by_rel else None,
        }
    })


@api_bp.route('/analytics/retention-rate', methods=['GET'])
def get_retention_rate():
    """
    Calculate retention rate based on policies in the last 12 months.
    
    Retention Rate = (Renewed Policies / Policies Up for Renewal) * 100
    
    Logic:
    1. Find policies with expiry_date in the last 12 months (these are up for renewal)
    2. Exclude new business (is_renewal=False) from the "up for renewal" count
    3. Count how many of the expiring policies were renewed (still active or have renewal record)
    4. Calculate: renewed / policies_up_for_renewal * 100
    
    NOTE: This will become more accurate over time as more historical data accumulates.
    With limited data, the 12-month window may only capture a subset of policies.
    
    Returns:
    - rate: Retention percentage
    - renewed: Count of policies that renewed
    - not_renewed: Count of policies that expired without renewal
    - total: Total policies up for renewal (excluding new business)
    - period: 12 months
    """
    from sqlalchemy import distinct
    
    today = datetime.now().date()
    twelve_months_ago = today - relativedelta(months=12)
    
    # Get all distinct policy_numbers that had an expiry in the last 12 months
    # AND are not new business (to get true renewal candidates)
    expiring_policies = db.session.query(
        models.PolicyTerm.id,
        models.PolicyTerm.policy_number,
        models.PolicyTerm.is_active,
        models.PolicyTerm.expiry_date,
        models.PolicyTerm.is_renewal,
        models.PolicyTerm.policy_id
    ).filter(
        models.PolicyTerm.expiry_date >= twelve_months_ago,
        models.PolicyTerm.expiry_date <= today
    ).all()
    
    renewed_count = 0
    not_renewed_count = 0
    
    for policy in expiring_policies:
        # Check if this policy was renewed
        if policy.is_active:
            # Policy is still active, so it was renewed or extended
            renewed_count += 1
        else:
            # Check if this term was superseded by a later term in its identity chain
            has_renewal = False
            if policy.policy_id:
                identity = models.Policy.query.get(policy.policy_id)
                has_renewal = bool(identity) and identity.current_term_id != policy.id

            if has_renewal:
                renewed_count += 1
            else:
                not_renewed_count += 1
    
    total = renewed_count + not_renewed_count
    rate = (renewed_count / total * 100) if total > 0 else 0
    
    return jsonify({
        'rate': round(rate, 1),
        'renewed': renewed_count,
        'not_renewed': not_renewed_count,
        'total': total,
        'period': '12 months'
    })


@api_bp.route('/analytics/policy-growth', methods=['GET'])
def get_policy_growth():
    """
    Calculate net policy growth based on transaction types.
    
    Growth = NBS (New Business) - (XLC (Cancelled) + Expired Policies)
    
    Returns:
    - net: Net growth (positive or negative)
    - added: New business policies (NBS) this month
    - cancelled: Cancelled (XLC) and expired policies this month
    - active: Total active policies
    - month: Current month
    """
    today = datetime.now().date()
    first_of_month = today.replace(day=1)
    current_month_str = first_of_month.strftime('%Y-%m')
    
    # Count NBS (new business) transactions this month
    nbs_count = db.session.query(models.PolicyTransaction).filter(
        models.PolicyTransaction.statement_month == current_month_str,
        models.PolicyTransaction.transaction_type == 'NBS',
        models.PolicyTransaction.deleted_at.is_(None)
    ).count()
    
    # Count XLC (cancelled) transactions this month
    xlc_count = db.session.query(models.PolicyTransaction).filter(
        models.PolicyTransaction.statement_month == current_month_str,
        models.PolicyTransaction.transaction_type == 'XLC',
        models.PolicyTransaction.deleted_at.is_(None)
    ).count()
    
    # Count expired policies this month
    expired_count = db.session.query(models.PolicyTerm).filter(
        models.PolicyTerm.expiry_date >= first_of_month,
        models.PolicyTerm.expiry_date <= today,
        models.PolicyTerm.is_active == False
    ).count()
    
    # Total active policies
    total_active = db.session.query(models.PolicyTerm).filter(
        models.PolicyTerm.is_active == True
    ).count()
    
    total_cancelled = xlc_count + expired_count
    net_growth = nbs_count - total_cancelled
    
    return jsonify({
        'net': net_growth,
        'added': nbs_count,
        'cancelled': total_cancelled,
        'active': total_active,
        'month': current_month_str
    })


@api_bp.route('/analytics/avg-policy-value', methods=['GET'])
def get_avg_policy_value():
    """
    Calculate average premium and commission per active policy.
    
    Returns:
    - avg_premium: Average premium across all active policies
    - avg_commission: Average commission across all active policies
    - count: Number of active policies
    """
    active_policies = db.session.query(
        func.count(models.PolicyTerm.id).label('count'),
        func.avg(func.coalesce(models.PolicyTerm.latest_premium, models.PolicyTerm.premium)).label('avg_premium'),
        func.avg(
            func.coalesce(models.PolicyTerm.latest_premium, models.PolicyTerm.premium) * 
            func.coalesce(models.PolicyTerm.commission_rate, 0)
        ).label('avg_commission')
    ).filter(
        models.PolicyTerm.is_active == True
    ).first()
    
    return jsonify({
        'avg_premium': float(active_policies.avg_premium or 0),
        'avg_commission': float(active_policies.avg_commission or 0),
        'count': active_policies.count or 0
    })


@api_bp.route('/analytics/client-acquisition', methods=['GET'])
def get_client_acquisition():
    """
    Track new client acquisition this month based on first policy start date.
    
    Since created_at may not be accurate (bulk imports), we use the client's
    earliest policy start_date to determine when they became a client.
    
    Returns:
    - this_month: Clients whose first policy was this month
    - total: Total active clients
    - month: Current month
    """
    today = datetime.now().date()
    first_of_month = today.replace(day=1)
    
    # Find clients whose earliest policy start_date is this month
    # Subquery to get each client's first policy date
    first_policy_dates = db.session.query(
        models.PolicyTerm.client_customer_code,
        func.min(models.PolicyTerm.start_date).label('first_policy_date')
    ).group_by(models.PolicyTerm.client_customer_code).subquery()
    
    # Count clients whose first policy was this month
    new_this_month = db.session.query(first_policy_dates).filter(
        first_policy_dates.c.first_policy_date >= first_of_month,
        first_policy_dates.c.first_policy_date <= today
    ).count()
    
    # Total active clients
    total_active = db.session.query(models.Account).filter(
        models.Account.active == True
    ).count()
    
    return jsonify({
        'this_month': new_this_month,
        'total': total_active,
        'month': first_of_month.strftime('%Y-%m')
    })


@api_bp.route('/analytics/customer-type-breakdown', methods=['GET'])
def get_customer_type_breakdown():
    """
    Get breakdown of policies by customer type (personal vs commercial).
    
    Returns:
    - personal: count, premium, commission for personal clients
    - commercial: count, premium, commission for commercial clients
    - total: overall totals
    """
    try:
        # Query active policies grouped by LOB business_segment (not client type)
        results = db.session.query(
            models.LineOfBusiness.business_segment,
            func.count(models.PolicyTerm.id).label('count'),
            func.sum(func.coalesce(models.PolicyTerm.latest_premium, models.PolicyTerm.premium)).label('total_premium'),
            func.sum(
                func.coalesce(models.PolicyTerm.latest_premium, models.PolicyTerm.premium) *
                func.coalesce(models.PolicyTerm.commission_rate, 0)
            ).label('total_commission')
        ).join(
            models.LineOfBusiness,
            models.PolicyTerm.line_of_business_id == models.LineOfBusiness.id
        ).filter(
            models.PolicyTerm.is_active == True
        ).group_by(
            models.LineOfBusiness.business_segment
        ).all()

        # Initialize data
        personal = {'count': 0, 'premium': 0, 'commission': 0}
        commercial = {'count': 0, 'premium': 0, 'commission': 0}

        # Process results
        for row in results:
            data = {
                'count': row.count,
                'premium': float(row.total_premium or 0),
                'commission': float(row.total_commission or 0)
            }

            if row.business_segment == 'personal':
                personal = data
            elif row.business_segment == 'commercial':
                commercial = data
        
        # Calculate totals
        total = {
            'count': personal['count'] + commercial['count'],
            'premium': personal['premium'] + commercial['premium'],
            'commission': personal['commission'] + commercial['commission']
        }
        
        return jsonify({
            'personal': personal,
            'commercial': commercial,
            'total': total
        })
        
    except Exception as e:
        import traceback
        logger.exception('An error occurred')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/analytics/top-insurance-companies', methods=['GET'])
def get_top_insurance_companies():
    """
    Get top insurance companies by policy count.
    
    Query Parameters:
    - limit: Number of companies to return (default: 5)
    
    Returns:
    - List of companies with name, count, premium, commission
    """
    try:
        limit = int(request.args.get('limit', 5))
        
        # Query active policies grouped by insurance company
        results = db.session.query(
            models.InsuranceCompany.name,
            func.count(models.PolicyTerm.id).label('count'),
            func.sum(func.coalesce(models.PolicyTerm.latest_premium, models.PolicyTerm.premium)).label('total_premium'),
            func.sum(
                func.coalesce(models.PolicyTerm.latest_premium, models.PolicyTerm.premium) * 
                func.coalesce(models.PolicyTerm.commission_rate, 0)
            ).label('total_commission')
        ).join(
            models.PolicyTerm,
            models.InsuranceCompany.id == models.PolicyTerm.insurance_company_id
        ).filter(
            models.PolicyTerm.is_active == True
        ).group_by(
            models.InsuranceCompany.name
        ).order_by(
            func.count(models.PolicyTerm.id).desc()
        ).limit(limit).all()
        
        companies = []
        for row in results:
            companies.append({
                'name': row.name,
                'count': row.count,
                'premium': float(row.total_premium or 0),
                'commission': float(row.total_commission or 0)
            })
        
        return jsonify({
            'companies': companies,
            'limit': limit
        })
        
    except Exception as e:
        import traceback
        logger.exception('An error occurred')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/analytics/renewal-pipeline-summary', methods=['GET'])
def get_renewal_pipeline_summary():
    """
    Current-month renewal pipeline status breakdown.
    Returns counts and total premium at risk for each renewal_status,
    scoped to active policies expiring in the current calendar month.
    """
    from datetime import date as _date
    today = _date.today()
    month_start = today.replace(day=1)
    if today.month == 12:
        month_end = _date(today.year + 1, 1, 1)
    else:
        month_end = _date(today.year, today.month + 1, 1)

    rows = db.session.query(
        models.PolicyTerm.renewal_status,
        func.count(models.PolicyTerm.id).label('count'),
        func.sum(
            func.coalesce(models.PolicyTerm.latest_premium, models.PolicyTerm.premium)
        ).label('total_premium'),
    ).filter(
        models.PolicyTerm.is_active == True,
        models.PolicyTerm.expiry_date >= month_start,
        models.PolicyTerm.expiry_date < month_end,
    ).group_by(models.PolicyTerm.renewal_status).all()

    statuses = ['pending', 'contacted', 'quoted', 'renewed', 'lost', 'non_renewed']
    lookup = {r.renewal_status: r for r in rows}

    result = []
    for s in statuses:
        r = lookup.get(s)
        result.append({
            'status': s,
            'count': r.count if r else 0,
            'total_premium': float(r.total_premium or 0) if r else 0.0,
        })

    total_count = sum(x['count'] for x in result)
    total_premium = sum(x['total_premium'] for x in result)

    return jsonify({
        'success': True,
        'data': {
            'month': month_start.strftime('%Y-%m'),
            'statuses': result,
            'total_count': total_count,
            'total_premium': total_premium,
        }
    })


@api_bp.route('/analytics/statements-pending', methods=['GET'])
def get_statements_pending():
    """
    Count and total value of unreconciled (unmatched) statement items.
    """
    row = db.session.query(
        func.count(models.StatementItem.id).label('count'),
        func.sum(models.StatementItem.raw_commission).label('total_commission'),
    ).filter(
        models.StatementItem.match_status == models.StatementItem.MATCH_UNMATCHED
    ).one()

    return jsonify({
        'success': True,
        'data': {
            'unmatched_count': row.count or 0,
            'total_commission': float(row.total_commission or 0),
        }
    })


@api_bp.route('/analytics/commission-trend', methods=['GET'])
def get_commission_trend():
    """
    Monthly total commission for the last N months (default 6).
    Based on PolicyTransaction.transaction_date (non-deleted events).
    """
    try:
        months = min(int(request.args.get('months', 6)), 24)
    except (ValueError, TypeError):
        months = 6

    from datetime import date as _date
    from dateutil.relativedelta import relativedelta as _rd
    today = _date.today()
    month_start = today.replace(day=1)
    window_start = month_start - _rd(months=months - 1)

    rows = db.session.query(
        extract('year',  models.PolicyTransaction.transaction_date).label('yr'),
        extract('month', models.PolicyTransaction.transaction_date).label('mo'),
        func.sum(
            func.coalesce(models.PolicyTransaction.actual_commission, 0)
        ).label('commission'),
    ).filter(
        models.PolicyTransaction.transaction_date >= window_start,
        models.PolicyTransaction.deleted_at.is_(None),
    ).group_by('yr', 'mo').order_by('yr', 'mo').all()

    lookup = {(int(r.yr), int(r.mo)): float(r.commission or 0) for r in rows}

    result = []
    for i in range(months):
        d = month_start - _rd(months=months - 1 - i)
        result.append({
            'month': d.strftime('%Y-%m'),
            'label': d.strftime('%b'),
            'commission': lookup.get((d.year, d.month), 0.0),
        })

    return jsonify({'success': True, 'data': result})
