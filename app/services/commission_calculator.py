"""
Commission Calculator Service

Core commission calculation engine that:
1. Finds applicable commission structure (priority: user > branch > default)
2. Looks up company-specific commission rate (or uses policy type default)
3. Calculates total commission from premium × rate
4. Applies three-way split (brokerage/branch/user percentages)
5. Creates audit record (CommissionCalculation)
6. Updates PolicyEvent with user amount

Priority System for Commission Structures:
    1. User-specific structure (user_id not NULL, highest priority)
    2. Branch-specific structure (branch_id not NULL)
    3. Default structure (is_default = True, fallback)

Example:
    Premium: $2,000
    Rate: 12.5% (from company agreement or policy type)
    Total commission: $250
    
    Structure: 10%/25%/65% split
    - Brokerage: $25.00 (10%)
    - Branch: $62.50 (25%)
    - Agent: $162.50 (65%)
"""
from decimal import Decimal
from datetime import date, datetime
from typing import Optional, Dict, Any
from sqlalchemy import or_

from app.extensions import db
from models import (
    CommissionStructure,
    CommissionCalculation,
    CommissionCompanyAgreement,
    BrokerageBranchAgreement,
    UserCommissionAgreement,
    Policy,
    PolicyEvent,
    Branch,
    User
)


class CommissionCalculationError(Exception):
    """Custom exception for commission calculation errors"""
    pass


class _SyntheticStructure:
    """
    Duck-typed CommissionStructure built on-the-fly from
    BrokerageBranchAgreement + UserCommissionAgreement.

    Has no database id — commission_structure_id will be NULL on the
    CommissionCalculation audit record when this path is taken.
    """
    def __init__(self, brokerage_pct: Decimal, branch_pct: Decimal, user_pct: Decimal):
        self.id = None
        self.code = 'DYNAMIC'
        self.name = 'Dynamic Agreement Split'
        self.brokerage_percentage = brokerage_pct
        self.branch_percentage = branch_pct
        self.user_percentage = user_pct

    def calculate_for_premium(self, total_commission: Decimal) -> dict:
        return {
            'brokerage_amount': total_commission * (self.brokerage_percentage / Decimal('100')),
            'branch_amount':    total_commission * (self.branch_percentage    / Decimal('100')),
            'user_amount':      total_commission * (self.user_percentage      / Decimal('100')),
        }


class CommissionCalculator:
    """
    Core commission calculation engine
    
    Methods:
        calculate_for_policy_event: Main entry point for calculating commissions
        recalculate_for_date_range: Bulk recalculation for historical events
        preview_calculation: Calculate without saving (for UI preview)
    """
    
    @staticmethod
    def calculate_for_policy_event(
        event: PolicyEvent, 
        user_id: Optional[int] = None,
        commit: bool = True
    ) -> CommissionCalculation:
        """
        Main entry point for commission calculation
        
        Args:
            event: PolicyEvent that triggered calculation
            user_id: User who created/processed the policy (agent)
            commit: Whether to commit to database (default True)
            
        Returns:
            CommissionCalculation record with breakdown
            
        Raises:
            CommissionCalculationError: If calculation fails
        
        Example:
            >>> event = PolicyEvent.query.get(123)
            >>> calc = CommissionCalculator.calculate_for_policy_event(event, user_id=5)
            >>> print(f"Agent gets: ${calc.user_amount}")
            Agent gets: $162.50
        """
        try:
            # Get policy for additional context
            policy = event.policy
            
            # Determine user_id if not provided
            if not user_id:
                # Try to get from policy first
                user_id = policy.writing_user_id or policy.servicing_user_id
            
            # Get branch_id for structure lookup.
            # If NULL on the policy (e.g. created before the auto-fill fix was deployed),
            # resolve from the user's most-recent active UserCommissionAgreement.
            branch_id = policy.branch_id
            if not branch_id and user_id:
                uca_fallback = UserCommissionAgreement.query.filter_by(
                    user_id=user_id, is_active=True
                ).order_by(UserCommissionAgreement.id.desc()).first()
                if uca_fallback:
                    branch_id = uca_fallback.branch_id
                    # Back-fill the policy so future calculations don't need this fallback
                    policy.branch_id = branch_id
            
            # Calculate transaction date (use transaction_date or start_date)
            transaction_date = event.transaction_date or event.start_date or date.today()

            # PCH / XLC / REI / RII / RNN etc. are derived from the parent term's origin
            # transaction type (NBS for new business, RWL for renewals).  Use that origin
            # type for commission structure lookup so the split percentages are correct.
            _ORIGIN_TYPES = {'NBS', 'RWL', 'REW'}   # these look up themselves
            # Use the explicit term_type field; fall back to deriving from is_renewal
            # for policies not yet backfilled by the migration.
            _policy_term = policy.term_type or ('RWL' if policy.is_renewal else 'NBS')
            _origin_tx_type = (
                event.transaction_type
                if event.transaction_type in _ORIGIN_TYPES
                else _policy_term
            )

            # 1. Get commission rate — use explicit per-policy agreement first, else auto-match
            _explicit_agreement_id = (
                event.commission_agreement_id
                or policy.commission_agreement_id
            )
            commission_rate = CommissionCalculator._get_commission_rate(
                insurance_company_id=event.insurance_company_id or policy.insurance_company_id,
                line_of_business_id=event.line_of_business_id or policy.line_of_business_id,
                transaction_type=event.transaction_type,
                date=transaction_date,
                commission_agreement_id=_explicit_agreement_id
            )
            
            # 2. Calculate total commission
            premium = event.premium or Decimal('0')
            total_commission = premium * commission_rate
            
            # 3. Find applicable commission structure (use origin type for split lookup)
            structure = CommissionCalculator._find_structure(
                user_id=user_id,
                branch_id=branch_id,
                transaction_type=_origin_tx_type,
                effective_date=transaction_date
            )
            
            # 4. Apply three-way split
            split = structure.calculate_for_premium(total_commission)
            
            # 5. Create calculation record
            calculation = CommissionCalculation(
                policy_event_id=event.id,
                policy_id=event.policy_id,
                commission_structure_id=structure.id,  # None for _SyntheticStructure
                premium=premium,
                commission_rate=commission_rate,
                total_commission=total_commission,
                brokerage_amount=split['brokerage_amount'],
                branch_amount=split['branch_amount'],
                user_amount=split['user_amount'],
                calculated_at=datetime.utcnow(),
                calculated_by=user_id,
                notes=(
                    (
                        f"Calculated using dynamic agreements "
                        f"(brokerage={structure.brokerage_percentage}% "
                        f"branch={structure.branch_percentage}% "
                        f"user={structure.user_percentage}%)"
                        + (f"; structure resolved via parent term type {_origin_tx_type}"
                           if _origin_tx_type != event.transaction_type else "")
                    )
                    if structure.id is None
                    else (
                        f"Calculated using structure: {structure.code}"
                        + (f" (resolved via parent term type {_origin_tx_type})"
                           if _origin_tx_type != event.transaction_type else "")
                    )
                ),
            )
            
            db.session.add(calculation)
            
            # Always flush so calculation.id is populated (caller controls the commit)
            db.session.flush()
            
            # 6. Update event with user amount and link to calculation
            event.actual_commission = split['user_amount']
            event.commission_calculation_id = calculation.id
            event.processed_by_user_id = user_id
            # Propagate the explicit agreement ID from policy → event if not already set
            if _explicit_agreement_id and not event.commission_agreement_id:
                event.commission_agreement_id = _explicit_agreement_id
            
            if commit:
                db.session.commit()
            
            return calculation
            
        except Exception as e:
            if commit:
                db.session.rollback()
            raise CommissionCalculationError(f"Failed to calculate commission: {str(e)}")
    
    @staticmethod
    def _get_commission_rate(
        insurance_company_id: Optional[int],
        line_of_business_id: Optional[int],
        transaction_type: str,
        date: date,
        commission_agreement_id: Optional[int] = None
    ) -> Decimal:
        """
        Lookup commission rate from company agreement or line of business default
        
        Priority:
        0. Explicitly assigned agreement on the policy (commission_agreement_id)
        1. Company-specific agreement (auto-matched by date/type/priority)
        2. Line of business default commission_rate (fallback)
        
        Args:
            insurance_company_id: Insurance company ID
            line_of_business_id: Line of business ID
            transaction_type: Transaction type (NBS, RWL, etc.)
            date: Effective date for lookup
            commission_agreement_id: Explicitly assigned agreement ID on the policy (highest priority)
            
        Returns:
            Commission rate as Decimal (e.g., 0.125 for 12.5%)
        """
        # Priority 0: Use the explicitly assigned agreement on the policy
        if commission_agreement_id:
            explicit_agreement = CommissionCompanyAgreement.query.get(commission_agreement_id)
            if explicit_agreement:
                return explicit_agreement.commission_rate

        # Try to find company agreement
        if insurance_company_id and line_of_business_id:
            # transaction_types is nullable (None = applies to all)
            agreement = CommissionCompanyAgreement.query.filter(
                CommissionCompanyAgreement.insurance_company_id == insurance_company_id,
                CommissionCompanyAgreement.line_of_business_id == line_of_business_id,
                CommissionCompanyAgreement.effective_date <= date,
                or_(
                    CommissionCompanyAgreement.end_date.is_(None),
                    CommissionCompanyAgreement.end_date >= date
                )
            ).filter(
                # Null transaction_types = applies to all types
                or_(
                    CommissionCompanyAgreement.transaction_types.is_(None),
                    CommissionCompanyAgreement.transaction_types.like(f'%{transaction_type}%')
                )
            ).order_by(
                CommissionCompanyAgreement.priority.desc(),
                CommissionCompanyAgreement.effective_date.desc()
            ).first()
            
            if agreement:
                return agreement.commission_rate
        
        # No agreement found — raise so the caller knows to fix the setup
        raise CommissionCalculationError(
            f"No active CommissionCompanyAgreement found for "
            f"company_id={insurance_company_id}, lob_id={line_of_business_id}, "
            f"type={transaction_type}, date={date}. "
            f"Please configure an agreement in Admin → Commissions → Company Agreements."
        )
    
    @staticmethod
    def _find_structure(
        user_id: Optional[int],
        branch_id: Optional[int],
        transaction_type: str,
        effective_date: date
    ) -> CommissionStructure:
        """
        Find applicable commission structure with priority system
        
        Priority:
        1. User-specific structure (user_id not NULL, highest priority)
        2. Branch-specific structure (branch_id not NULL)
        3. Default structure (is_default = True, fallback)
        
        Also filters by:
        - transaction_types (if specified in structure)
        - effective_date and end_date range
        - is_active = True
        
        Args:
            user_id: User ID for user-specific lookup
            branch_id: Branch ID for branch-specific lookup
            transaction_type: Transaction type (NBS, RWL, etc.)
            effective_date: Date to check against effective/end dates
            
        Returns:
            CommissionStructure instance
            
        Raises:
            CommissionCalculationError: If no applicable structure found
        """
        # Priority 0: New-style BrokerageBranchAgreement + UserCommissionAgreement
        # These tables are populated by the current UI. When they exist they take
        # precedence over the legacy CommissionStructure monolith.
        #
        # If branch_id is still NULL here but user_id is known, try to resolve
        # branch from UCA (handles legacy policies created before auto-fill fix).
        resolved_branch_id = branch_id
        if not resolved_branch_id and user_id:
            uca_for_branch = UserCommissionAgreement.query.filter_by(
                user_id=user_id, is_active=True
            ).order_by(UserCommissionAgreement.id.desc()).first()
            if uca_for_branch:
                resolved_branch_id = uca_for_branch.branch_id

        if resolved_branch_id:
            branch_obj = Branch.query.get(resolved_branch_id)
            if branch_obj and branch_obj.brokerage_id:
                # The caller passes the origin transaction type (NBS/RWL) already resolved
                # from policy.is_renewal for derived types (PCH/XLC/REI/RII etc.).
                # Keep a secondary fallback in case the BBA row is still missing.
                _bba_type_candidates = list(dict.fromkeys([transaction_type, 'NBS', 'RWL']))
                bba = None
                bba_type_used = transaction_type
                for _tt in _bba_type_candidates:
                    bba = BrokerageBranchAgreement.query.filter(
                        BrokerageBranchAgreement.brokerage_id == branch_obj.brokerage_id,
                        BrokerageBranchAgreement.branch_id == resolved_branch_id,
                        BrokerageBranchAgreement.transaction_type == _tt,
                        BrokerageBranchAgreement.is_active == True,
                        or_(
                            BrokerageBranchAgreement.effective_date.is_(None),
                            BrokerageBranchAgreement.effective_date <= effective_date,
                        ),
                        or_(
                            BrokerageBranchAgreement.end_date.is_(None),
                            BrokerageBranchAgreement.end_date >= effective_date,
                        ),
                    ).order_by(BrokerageBranchAgreement.effective_date.desc()).first()
                    if bba:
                        bba_type_used = _tt
                        break

                if bba:
                    user_pct = Decimal('0')
                    if user_id:
                        _uca_type_candidates = list(dict.fromkeys([transaction_type, bba_type_used, 'NBS', 'RWL']))
                        for _utt in _uca_type_candidates:
                            uca = UserCommissionAgreement.query.filter(
                                UserCommissionAgreement.user_id == user_id,
                                UserCommissionAgreement.branch_id == resolved_branch_id,
                                UserCommissionAgreement.transaction_type == _utt,
                                UserCommissionAgreement.is_active == True,
                                or_(
                                    UserCommissionAgreement.effective_date.is_(None),
                                    UserCommissionAgreement.effective_date <= effective_date,
                                ),
                                or_(
                                    UserCommissionAgreement.end_date.is_(None),
                                    UserCommissionAgreement.end_date >= effective_date,
                                ),
                            ).order_by(UserCommissionAgreement.effective_date.desc()).first()
                            if uca:
                                user_pct = uca.user_percentage
                                break

                    brokerage_pct = bba.brokerage_percentage
                    branch_pct = Decimal('100') - brokerage_pct - user_pct
                    return _SyntheticStructure(brokerage_pct, branch_pct, user_pct)

        # Priority 1: User-specific structure
        if user_id:
            structure = CommissionStructure.query.filter(
                CommissionStructure.user_id == user_id,
                CommissionStructure.is_active == True,
                or_(
                    CommissionStructure.effective_date.is_(None),
                    CommissionStructure.effective_date <= effective_date
                ),
                or_(
                    CommissionStructure.end_date.is_(None),
                    CommissionStructure.end_date >= effective_date
                )
            ).filter(
                # Check transaction type if specified
                or_(
                    CommissionStructure.transaction_types.is_(None),
                    CommissionStructure.transaction_types == '',
                    CommissionStructure.transaction_types.like(f'%{transaction_type}%')
                )
            ).order_by(
                CommissionStructure.effective_date.desc()
            ).first()
            
            if structure:
                return structure
        
        # Priority 2: Branch-specific structure
        if resolved_branch_id:
            # First check if branch has a linked commission_structure_id
            branch = Branch.query.get(resolved_branch_id)
            if branch and branch.commission_structure_id:
                structure = CommissionStructure.query.filter(
                    CommissionStructure.id == branch.commission_structure_id,
                    CommissionStructure.is_active == True
                ).first()
                
                if structure:
                    # Verify it's applicable for this transaction type and date
                    if structure.is_applicable(transaction_type, effective_date):
                        return structure
            
            # Fallback: Look for branch-specific structures
            structure = CommissionStructure.query.filter(
                CommissionStructure.branch_id == resolved_branch_id,
                CommissionStructure.is_active == True,
                or_(
                    CommissionStructure.effective_date.is_(None),
                    CommissionStructure.effective_date <= effective_date
                ),
                or_(
                    CommissionStructure.end_date.is_(None),
                    CommissionStructure.end_date >= effective_date
                )
            ).filter(
                or_(
                    CommissionStructure.transaction_types.is_(None),
                    CommissionStructure.transaction_types == '',
                    CommissionStructure.transaction_types.like(f'%{transaction_type}%')
                )
            ).order_by(
                CommissionStructure.effective_date.desc()
            ).first()
            
            if structure:
                return structure
        
        # Priority 3: Default structure
        structure = CommissionStructure.query.filter(
            CommissionStructure.is_default == True,
            CommissionStructure.is_active == True
        ).order_by(
            CommissionStructure.effective_date.desc()
        ).first()
        
        if not structure:
            raise CommissionCalculationError(
                "No applicable commission structure found. "
                "Please create a default structure or ensure existing structures are active."
            )
        
        return structure
    
    @staticmethod
    def preview_calculation(
        premium: Decimal,
        commission_rate: Decimal,
        structure: CommissionStructure
    ) -> Dict[str, Any]:
        """
        Preview calculation without saving to database
        
        Useful for UI to show expected commission breakdown before finalizing
        
        Args:
            premium: Policy premium amount
            commission_rate: Commission rate (e.g., 0.125 for 12.5%)
            structure: CommissionStructure to apply
            
        Returns:
            Dictionary with calculation breakdown
            
        Example:
            >>> structure = CommissionStructure.query.filter_by(code='STD_10_25_65').first()
            >>> result = CommissionCalculator.preview_calculation(
            ...     premium=Decimal('2000'),
            ...     commission_rate=Decimal('0.125'),
            ...     structure=structure
            ... )
            >>> print(result)
            {
                'premium': 2000.00,
                'commission_rate': 0.125,
                'total_commission': 250.00,
                'brokerage_amount': 25.00,
                'branch_amount': 62.50,
                'user_amount': 162.50,
                'structure': {
                    'code': 'STD_10_25_65',
                    'brokerage_percentage': 10.00,
                    'branch_percentage': 25.00,
                    'user_percentage': 65.00
                }
            }
        """
        total_commission = premium * commission_rate
        split = structure.calculate_for_premium(total_commission)
        
        return {
            'premium': float(premium),
            'commission_rate': float(commission_rate),
            'total_commission': float(total_commission),
            'brokerage_amount': float(split['brokerage_amount']),
            'branch_amount': float(split['branch_amount']),
            'user_amount': float(split['user_amount']),
            'structure': {
                'code': structure.code,
                'name': structure.name,
                'brokerage_percentage': float(structure.brokerage_percentage),
                'branch_percentage': float(structure.branch_percentage),
                'user_percentage': float(structure.user_percentage)
            }
        }
    
    @staticmethod
    def recalculate_for_date_range(
        start_date: date,
        end_date: date,
        user_id: Optional[int] = None,
        branch_id: Optional[int] = None,
        force: bool = False
    ) -> Dict[str, Any]:
        """
        Bulk recalculation for historical policy events
        
        Useful for:
        - Migrating from old commission system
        - Fixing calculation errors
        - Applying new commission structures retroactively
        
        Args:
            start_date: Start of date range
            end_date: End of date range
            user_id: Optional filter to specific user
            branch_id: Optional filter to specific branch
            force: If True, recalculate even if calculation already exists
            
        Returns:
            Dictionary with results summary
            
        Example:
            >>> results = CommissionCalculator.recalculate_for_date_range(
            ...     start_date=date(2026, 1, 1),
            ...     end_date=date(2026, 1, 31),
            ...     branch_id=1
            ... )
            >>> print(results)
            {
                'success': 45,
                'failed': 2,
                'skipped': 10,
                'errors': [...]
            }
        """
        # Build query for events in date range
        query = PolicyEvent.query.filter(
            or_(
                PolicyEvent.transaction_date.between(start_date, end_date),
                PolicyEvent.start_date.between(start_date, end_date)
            )
        )
        
        # Filter by user if specified
        if user_id:
            query = query.join(Policy).filter(
                or_(
                    Policy.writing_user_id == user_id,
                    Policy.servicing_user_id == user_id
                )
            )
        
        # Filter by branch if specified
        if branch_id:
            query = query.join(Policy).filter(Policy.branch_id == branch_id)
        
        events = query.all()
        
        results = {
            'success': 0,
            'failed': 0,
            'skipped': 0,
            'errors': []
        }
        
        for event in events:
            try:
                # Skip if already has calculation (unless force=True)
                if event.commission_calculation_id and not force:
                    results['skipped'] += 1
                    continue
                
                # Get user_id from policy
                policy = event.policy
                calc_user_id = policy.writing_user_id or policy.servicing_user_id
                
                # Calculate
                CommissionCalculator.calculate_for_policy_event(
                    event=event,
                    user_id=calc_user_id,
                    commit=True
                )
                
                results['success'] += 1
                
            except Exception as e:
                results['failed'] += 1
                results['errors'].append({
                    'event_id': event.id,
                    'policy_number': event.policy_number,
                    'error': str(e)
                })
        
        return results
