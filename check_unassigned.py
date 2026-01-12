from app.extensions import db
import models
from run import app

with app.app_context():
    PolicyLOB = db.aliased(models.Policy_Type)
    
    results = db.session.query(
        models.PolicyEvent.id,
        models.PolicyEvent.policy_number,
        models.PolicyEvent.transaction_type,
        models.PolicyEvent.statement_month,
        models.PolicyEvent.premium,
        models.PolicyEvent.actual_commission,
        models.Policy_Type.name.label('event_lob'),
        PolicyLOB.name.label('policy_lob')
    ).join(
        models.Policy, 
        models.PolicyEvent.policy_id == models.Policy.id
    ).outerjoin(
        models.Policy_Type,
        models.PolicyEvent.line_of_business_id == models.Policy_Type.id
    ).outerjoin(
        PolicyLOB,
        models.Policy.line_of_business_id == PolicyLOB.id
    ).filter(
        models.PolicyEvent.deleted_at.is_(None),
        db.or_(
            models.PolicyEvent.statement_month.like('2024-12%'),
            models.PolicyEvent.statement_month.like('2025-01%'),
            models.PolicyEvent.statement_month.like('2025-02%'),
            models.PolicyEvent.statement_month.like('2025-03%'),
            models.PolicyEvent.statement_month.like('2025-04%'),
            models.PolicyEvent.statement_month.like('2025-05%'),
            models.PolicyEvent.statement_month.like('2025-06%'),
            models.PolicyEvent.statement_month.like('2025-07%'),
            models.PolicyEvent.statement_month.like('2025-08%'),
            models.PolicyEvent.statement_month.like('2025-09%'),
            models.PolicyEvent.statement_month.like('2025-10%'),
            models.PolicyEvent.statement_month.like('2025-11%')
        ),
        models.Policy_Type.id.is_(None),
        PolicyLOB.id.is_(None)
    ).all()
    
    print(f'\nUnassigned LOB Events (FY 2025): {len(results)} events')
    print('=' * 120)
    print(f"{'ID':<6} | {'Policy Number':<15} | {'Type':<8} | {'Statement':<12} | {'Premium':>10} | {'Commission':>12}")
    print('-' * 120)
    
    for r in results:
        print(f"{r.id:<6} | {r.policy_number:<15} | {r.transaction_type or 'N/A':<8} | {r.statement_month:<12} | ${r.premium or 0:>9.2f} | ${r.actual_commission or 0:>11.2f}")
