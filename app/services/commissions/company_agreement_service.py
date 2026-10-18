"""
Company Agreement Service

Manages insurance company-specific commission rate agreements.

Key Features:
- Create, update, and end commission agreements
- Conflict detection (overlapping agreements for same company/policy type)
- Historical tracking with effective/end dates
- Priority system for multiple applicable agreements

Example:
    Company XYZ agrees to 12.5% commission for Auto policies starting Q1 2026:
    
    >>> CompanyAgreementService.create_agreement(
    ...     insurance_company_id=1,
    ...     line_of_business_id=2,
    ...     commission_rate=Decimal('0.125'),
    ...     effective_date=date(2026, 1, 1),
    ...     transaction_types='NBS,RWL',
    ...     priority=1
    ... )
"""
from decimal import Decimal
from datetime import date
from typing import Optional, List, Dict, Any
from sqlalchemy import or_, and_

from app.extensions import db
from models import CommissionCompanyAgreement, LineOfBusiness, InsuranceCompany


class CompanyAgreementError(Exception):
    """Custom exception for company agreement errors"""
    pass


class CompanyAgreementService:
    """
    Service for managing insurance company commission agreements
    
    Methods:
        create_agreement: Create new agreement
        update_agreement: Update existing agreement
        end_agreement: Set end_date to terminate agreement
        find_conflicts: Detect overlapping agreements
        get_active_agreements: Get all active agreements for company
    """
    
    @staticmethod
    def create_agreement(
        insurance_company_id: int,
        line_of_business_id: int,
        commission_rate: Decimal,
        effective_date: date,
        label: Optional[str] = None,
        transaction_types: Optional[str] = None,
        end_date: Optional[date] = None,
        priority: int = 1,
        notes: Optional[str] = None,
        check_conflicts: bool = False,
        commit: bool = True
    ) -> CommissionCompanyAgreement:
        """
        Create new commission rate agreement with insurance company
        
        Args:
            insurance_company_id: Insurance company ID
            line_of_business_id: Line of business ID (Auto, Home, etc.)
            commission_rate: Rate as decimal (e.g., 0.125 for 12.5%)
            effective_date: When agreement starts
            label: Human-readable label (e.g. "Standard", "Young Driver")
            transaction_types: CSV of applicable types (NBS, RWL); None = all types
            end_date: Optional end date
            priority: Priority level (higher = preferred when conflicts exist)
            notes: Optional notes about agreement
            check_conflicts: If True, check for overlapping agreements
            commit: Whether to commit to database
            
        Returns:
            CommissionCompanyAgreement instance
            
        Raises:
            CompanyAgreementError: If validation fails or conflicts exist
        """
        # Validate company exists
        company = InsuranceCompany.query.get(insurance_company_id)
        if not company:
            raise CompanyAgreementError(f"Insurance company {insurance_company_id} not found")
        
        # Validate line of business exists
        lob = LineOfBusiness.query.get(line_of_business_id)
        if not lob:
            raise CompanyAgreementError(f"Line of business {line_of_business_id} not found")
        
        # Validate rate range (0% to 100%)
        if commission_rate < 0 or commission_rate > 1:
            raise CompanyAgreementError(
                f"Commission rate must be between 0 and 1 (got {commission_rate})"
            )
        
        # Validate dates
        if end_date and end_date < effective_date:
            raise CompanyAgreementError(
                f"End date ({end_date}) cannot be before effective date ({effective_date})"
            )
        
        # Check for conflicts if requested
        if check_conflicts:
            conflicts = CompanyAgreementService.find_conflicts(
                insurance_company_id=insurance_company_id,
                line_of_business_id=line_of_business_id,
                effective_date=effective_date,
                end_date=end_date,
                transaction_types=transaction_types
            )
            
            if conflicts:
                conflict_info = "\n".join([
                    f"  - Agreement #{c.id}: {c.commission_rate} "
                    f"({c.effective_date} to {c.end_date or 'ongoing'})"
                    for c in conflicts
                ])
                raise CompanyAgreementError(
                    f"Conflicting agreements found:\n{conflict_info}"
                )
        
        # Create agreement
        agreement = CommissionCompanyAgreement(
            insurance_company_id=insurance_company_id,
            line_of_business_id=line_of_business_id,
            label=label,
            commission_rate=commission_rate,
            effective_date=effective_date,
            end_date=end_date,
            transaction_types=transaction_types,
            priority=priority,
            notes=notes
        )
        
        db.session.add(agreement)
        
        if commit:
            db.session.commit()
        
        return agreement
    
    @staticmethod
    def update_agreement(
        agreement_id: int,
        commission_rate: Optional[Decimal] = None,
        line_of_business_id: Optional[int] = None,
        effective_date: Optional[date] = None,
        end_date: Optional[date] = None,
        transaction_types: Optional[str] = None,
        label: Optional[str] = None,
        priority: Optional[int] = None,
        notes: Optional[str] = None,
        check_conflicts: bool = True,
        commit: bool = True
    ) -> CommissionCompanyAgreement:
        """
        Update existing commission agreement
        
        Args:
            agreement_id: Agreement ID to update
            commission_rate: New rate (optional)
            effective_date: New effective date (optional)
            end_date: New end date (optional)
            transaction_types: New transaction types (optional)
            priority: New priority (optional)
            notes: New notes (optional)
            check_conflicts: If True, check for conflicts after update
            commit: Whether to commit to database
            
        Returns:
            Updated CommissionCompanyAgreement
            
        Raises:
            CompanyAgreementError: If agreement not found or validation fails
        """
        agreement = CommissionCompanyAgreement.query.get(agreement_id)
        if not agreement:
            raise CompanyAgreementError(f"Agreement {agreement_id} not found")
        
        # Update fields if provided
        if commission_rate is not None:
            if commission_rate < 0 or commission_rate > 1:
                raise CompanyAgreementError(
                    f"Commission rate must be between 0 and 1 (got {commission_rate})"
                )
            agreement.commission_rate = commission_rate
        
        if line_of_business_id is not None:
            agreement.line_of_business_id = line_of_business_id
        
        if effective_date is not None:
            agreement.effective_date = effective_date
        
        if end_date is not None:
            agreement.end_date = end_date
        
        if transaction_types is not None:
            agreement.transaction_types = transaction_types
        
        if priority is not None:
            agreement.priority = priority
        
        if notes is not None:
            agreement.notes = notes
        
        if label is not None:
            agreement.label = label
        
        # Validate dates after update
        if agreement.end_date and agreement.end_date < agreement.effective_date:
            raise CompanyAgreementError(
                f"End date ({agreement.end_date}) cannot be before "
                f"effective date ({agreement.effective_date})"
            )
        
        # Check for conflicts if requested
        if check_conflicts:
            conflicts = CompanyAgreementService.find_conflicts(
                insurance_company_id=agreement.insurance_company_id,
                line_of_business_id=agreement.line_of_business_id,
                effective_date=agreement.effective_date,
                end_date=agreement.end_date,
                transaction_types=agreement.transaction_types,
                exclude_id=agreement_id
            )
            
            if conflicts:
                conflict_info = "\n".join([
                    f"  - Agreement #{c.id}: {c.commission_rate} "
                    f"({c.effective_date} to {c.end_date or 'ongoing'})"
                    for c in conflicts
                ])
                raise CompanyAgreementError(
                    f"Update would create conflicting agreements:\n{conflict_info}"
                )
        
        if commit:
            db.session.commit()
        
        return agreement
    
    @staticmethod
    def end_agreement(
        agreement_id: int,
        end_date: date,
        notes: Optional[str] = None,
        commit: bool = True
    ) -> CommissionCompanyAgreement:
        """
        Terminate agreement by setting end_date
        
        Args:
            agreement_id: Agreement ID to end
            end_date: Date to end agreement
            notes: Optional notes about termination
            commit: Whether to commit to database
            
        Returns:
            Updated CommissionCompanyAgreement
            
        Raises:
            CompanyAgreementError: If agreement not found or validation fails
        """
        agreement = CommissionCompanyAgreement.query.get(agreement_id)
        if not agreement:
            raise CompanyAgreementError(f"Agreement {agreement_id} not found")
        
        # Validate end date
        if end_date < agreement.effective_date:
            raise CompanyAgreementError(
                f"End date ({end_date}) cannot be before "
                f"effective date ({agreement.effective_date})"
            )
        
        agreement.end_date = end_date
        
        if notes:
            if agreement.notes:
                agreement.notes += f"\n\nTerminated: {notes}"
            else:
                agreement.notes = f"Terminated: {notes}"
        
        if commit:
            db.session.commit()
        
        return agreement

    @staticmethod
    def delete(agreement_id: int, commit: bool = True) -> None:
        """Hard-delete a commission agreement.

        NULLs ``commission_agreement_id`` on any :class:`~models.PolicyTerm` and
        :class:`~models.PolicyTransaction` rows that reference the agreement before
        deleting, so the delete never fails on a FK constraint.

        Args:
            agreement_id: PK of the agreement to delete.
            commit:        Whether to commit after deletion.

        Raises:
            CompanyAgreementError: If the agreement does not exist.
        """
        from models import PolicyTerm, PolicyTransaction

        agreement = CommissionCompanyAgreement.query.get(agreement_id)
        if not agreement:
            raise CompanyAgreementError(f'Agreement {agreement_id} not found')

        PolicyTerm.query.filter_by(commission_agreement_id=agreement_id).update(
            {'commission_agreement_id': None}, synchronize_session=False
        )
        PolicyTransaction.query.filter_by(commission_agreement_id=agreement_id).update(
            {'commission_agreement_id': None}, synchronize_session=False
        )

        db.session.delete(agreement)
        if commit:
            db.session.commit()

    @staticmethod
    def find_conflicts(
        insurance_company_id: int,
        line_of_business_id: int,
        effective_date: date,
        end_date: Optional[date] = None,
        transaction_types: Optional[str] = None,
        exclude_id: Optional[int] = None
    ) -> List[CommissionCompanyAgreement]:
        """
        Find overlapping agreements that would conflict
        
        Two agreements conflict if they:
        1. Apply to same company and line of business
        2. Have overlapping date ranges
        3. Share at least one transaction type (or either covers all types)
        
        Args:
            insurance_company_id: Company ID
            line_of_business_id: Line of business ID
            effective_date: Start date to check
            end_date: End date to check (None = ongoing)
            transaction_types: CSV of transaction types
            exclude_id: Optional agreement ID to exclude (for updates)
            
        Returns:
            List of conflicting CommissionCompanyAgreement instances
        """
        query = CommissionCompanyAgreement.query.filter(
            CommissionCompanyAgreement.insurance_company_id == insurance_company_id,
            CommissionCompanyAgreement.line_of_business_id == line_of_business_id
        )
        
        # Exclude specific agreement if updating
        if exclude_id:
            query = query.filter(CommissionCompanyAgreement.id != exclude_id)
        
        # Check for date range overlap
        # Logic: Two ranges [A1,A2] and [B1,B2] overlap if: A1 <= B2 AND B1 <= A2
        if end_date:
            # New agreement has end date
            query = query.filter(
                and_(
                    CommissionCompanyAgreement.effective_date <= end_date,
                    or_(
                        CommissionCompanyAgreement.end_date.is_(None),
                        CommissionCompanyAgreement.end_date >= effective_date
                    )
                )
            )
        else:
            # New agreement is ongoing
            query = query.filter(
                or_(
                    CommissionCompanyAgreement.end_date.is_(None),
                    CommissionCompanyAgreement.end_date >= effective_date
                )
            )
        
        agreements = query.all()
        
        # If transaction_types specified, filter for overlapping types
        if transaction_types:
            new_types = set(t.strip() for t in transaction_types.split(','))
            conflicts = []
            
            for agreement in agreements:
                if not agreement.transaction_types:
                    # Existing agreement applies to all types
                    conflicts.append(agreement)
                else:
                    existing_types = set(t.strip() for t in agreement.transaction_types.split(','))
                    # Check for overlap
                    if new_types & existing_types:
                        conflicts.append(agreement)
            
            return conflicts
        
        return agreements
    
    @staticmethod
    def get_active_agreements(
        insurance_company_id: int,
        as_of_date: Optional[date] = None,
        line_of_business_id: Optional[int] = None
    ) -> List[CommissionCompanyAgreement]:
        """
        Get all active agreements for company
        
        Args:
            insurance_company_id: Company ID
            as_of_date: Date to check active status (default: today)
            line_of_business_id: Optional filter to specific line of business
            
        Returns:
            List of active CommissionCompanyAgreement instances
        """
        if not as_of_date:
            as_of_date = date.today()
        
        query = CommissionCompanyAgreement.query.filter(
            CommissionCompanyAgreement.insurance_company_id == insurance_company_id,
            CommissionCompanyAgreement.effective_date <= as_of_date,
            or_(
                CommissionCompanyAgreement.end_date.is_(None),
                CommissionCompanyAgreement.end_date >= as_of_date
            )
        )
        
        if line_of_business_id:
            query = query.filter(CommissionCompanyAgreement.line_of_business_id == line_of_business_id)
        
        return query.order_by(
            CommissionCompanyAgreement.priority.desc(),
            CommissionCompanyAgreement.effective_date.desc()
        ).all()
    
    @staticmethod
    def get_agreement_history(
        insurance_company_id: int,
        line_of_business_id: int
    ) -> List[CommissionCompanyAgreement]:
        """
        Get full history of agreements for company/line of business
        
        Args:
            insurance_company_id: Company ID
            line_of_business_id: Line of business ID
            
        Returns:
            List of CommissionCompanyAgreement instances ordered by date
        """
        return CommissionCompanyAgreement.query.filter(
            CommissionCompanyAgreement.insurance_company_id == insurance_company_id,
            CommissionCompanyAgreement.line_of_business_id == line_of_business_id
        ).order_by(
            CommissionCompanyAgreement.effective_date.desc()
        ).all()
