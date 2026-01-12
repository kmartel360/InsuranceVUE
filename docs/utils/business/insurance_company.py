"""Insurance company detection based on policy number patterns."""

def determine_insurance_company(policy_number: str) -> str | None:
    """
    Determine insurance company based on policy number patterns.
    
    Args:
        policy_number: The policy number to analyze
        
    Returns:
        Insurance company name or None if no pattern matches
    """
    if not policy_number:
        return None
    
    policy_upper = policy_number.upper().strip()
    
    # Check specific ending patterns first (most specific)
    # Aviva: ends with PLA, HAB, PWP
    if policy_upper.endswith(('PLA', 'HAB', 'PWP')):
        return 'Aviva'
    
    # Heartland: ends with A0{digit} or H0{digit} 
    if len(policy_upper) >= 3:
        last_three = policy_upper[-3:]
        if (last_three[0] in ['A', 'H'] and 
            last_three[1] == '0' and 
            last_three[2].isdigit()):
            return 'Heartland'
    
    # Intact: ends with {digit}{A or H}
    if len(policy_upper) >= 2:
        last_two = policy_upper[-2:]
        if last_two[0].isdigit() and last_two[1] in ['A', 'H']:
            return 'Intact'
    
    # Check beginning patterns
    # SGI: starts with Y, H50000, A50000
    if policy_upper.startswith(('Y', 'H50000', 'A50000')):
        return 'SGI'
    # Coachman: starts with B50000
    elif policy_upper.startswith('B50000'):
        return 'Coachman'
    # CAA: starts with P000, A000, A001
    elif policy_upper.startswith(('P000', 'A000', 'A001')):
        return 'CAA'
    # Gore Mutual: starts with GA
    elif policy_upper.startswith('GA'):
        return 'Gore Mutual'
    # Pembridge: starts with 240, 258, 340
    elif policy_upper.startswith(('240', '258', '340')):
        return 'Pembridge'
    # Economical: starts with 500, 501, 502
    elif policy_upper.startswith(('500', '501', '502')):
        return 'Economical Insurance'
    
    return None