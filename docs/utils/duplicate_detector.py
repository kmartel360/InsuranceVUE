"""
Duplicate detection utilities for identifying similar records.

Uses fuzzy matching algorithms to detect potential duplicates based on:
- Exact matches on unique identifiers
- Similarity scores on names and contact information
- Phonetic matching for names
"""

from difflib import SequenceMatcher
import re
from typing import List, Dict, Tuple


class DuplicateDetector:
    """
    Detect potential duplicate records using fuzzy matching.
    
    Similarity algorithms:
    - String similarity (difflib)
    - Token-based matching (Jaccard similarity)
    - Phone number normalization
    """
    
    # Thresholds for similarity scores (0.0 to 1.0)
    DEFAULT_THRESHOLDS = {
        'name_high': 0.90,      # Very likely duplicate
        'name_medium': 0.75,    # Possible duplicate
        'contact_high': 0.85,
        'contact_medium': 0.70,
    }
    
    def __init__(self, thresholds=None):
        """
        Initialize duplicate detector.
        
        Args:
            thresholds: Custom similarity thresholds (dict)
        """
        self.thresholds = thresholds or self.DEFAULT_THRESHOLDS
    
    def check_client_duplicate(self, candidate, existing_clients, fields=None):
        """
        Check if a candidate client is a duplicate of existing clients.
        
        Args:
            candidate: Dict with client data (name, customer_code, email, phone, etc.)
            existing_clients: List of existing client dicts to compare against
            fields: List of fields to compare (default: ['name', 'email', 'phone', 'customer_code'])
        
        Returns:
            Dict with:
            - is_duplicate: bool
            - confidence: 'high' | 'medium' | 'low'
            - matches: List of matching clients with similarity scores
        """
        if fields is None:
            fields = ['name', 'email', 'phone', 'customer_code']
        
        matches = []
        
        for existing in existing_clients:
            match_result = self._compare_clients(candidate, existing, fields)
            if match_result['score'] > 0:
                matches.append(match_result)
        
        # Sort by score descending
        matches.sort(key=lambda x: x['score'], reverse=True)
        
        # Determine if duplicate
        is_duplicate = False
        confidence = 'low'
        
        if matches:
            top_score = matches[0]['score']
            if top_score >= 0.90:
                is_duplicate = True
                confidence = 'high'
            elif top_score >= 0.75:
                is_duplicate = True
                confidence = 'medium'
            elif top_score >= 0.60:
                confidence = 'low'
        
        return {
            'is_duplicate': is_duplicate,
            'confidence': confidence,
            'matches': matches[:5]  # Return top 5 matches
        }
    
    def _compare_clients(self, client1, client2, fields):
        """
        Compare two clients and return similarity score.
        
        Returns:
            Dict with:
            - client_id: ID of existing client
            - score: Overall similarity score (0.0 to 1.0)
            - field_scores: Dict of per-field similarity scores
        """
        field_scores = {}
        weights = {
            'customer_code': 1.5,  # Exact match is strong signal
            'email': 1.2,
            'phone': 1.2,
            'name': 1.0,
            'company_name': 0.8,
        }
        
        total_weight = 0
        weighted_score = 0
        
        for field in fields:
            val1 = client1.get(field, '')
            val2 = client2.get(field, '')
            
            if not val1 or not val2:
                continue
            
            # Calculate field similarity
            if field in ('email', 'phone', 'customer_code'):
                score = self._exact_similarity(val1, val2)
            elif field in ('name', 'company_name', 'first_name', 'last_name'):
                score = self._name_similarity(val1, val2)
            else:
                score = self._string_similarity(val1, val2)
            
            field_scores[field] = score
            
            # Apply weight
            weight = weights.get(field, 1.0)
            weighted_score += score * weight
            total_weight += weight
        
        # Calculate overall score
        overall_score = weighted_score / total_weight if total_weight > 0 else 0
        
        return {
            'client_id': client2.get('id'),
            'client_name': client2.get('name', ''),
            'customer_code': client2.get('customer_code', ''),
            'score': round(overall_score, 3),
            'field_scores': field_scores
        }
    
    def _exact_similarity(self, str1, str2):
        """Check for exact match (case-insensitive for emails, normalized for phones)"""
        # Normalize
        if '@' in str1 or '@' in str2:  # Email
            str1 = str1.lower().strip()
            str2 = str2.lower().strip()
        else:  # Phone
            str1 = self._normalize_phone(str1)
            str2 = self._normalize_phone(str2)
        
        return 1.0 if str1 == str2 else 0.0
    
    def _name_similarity(self, name1, name2):
        """
        Calculate name similarity using multiple techniques.
        
        Combines:
        - String similarity (overall structure)
        - Token similarity (word-by-word matching)
        """
        if not name1 or not name2:
            return 0.0
        
        # Normalize
        name1 = name1.lower().strip()
        name2 = name2.lower().strip()
        
        # Check exact match
        if name1 == name2:
            return 1.0
        
        # String similarity
        string_sim = self._string_similarity(name1, name2)
        
        # Token similarity (handles word order differences)
        token_sim = self._token_similarity(name1, name2)
        
        # Use higher of the two
        return max(string_sim, token_sim)
    
    def _string_similarity(self, str1, str2):
        """Calculate similarity using SequenceMatcher (0.0 to 1.0)"""
        if not str1 or not str2:
            return 0.0
        
        str1 = str1.lower().strip()
        str2 = str2.lower().strip()
        
        return SequenceMatcher(None, str1, str2).ratio()
    
    def _token_similarity(self, str1, str2):
        """
        Calculate Jaccard similarity on tokens (words).
        
        Example:
            'John Smith' vs 'Smith John' -> high similarity
            'John Smith Inc' vs 'John Smith' -> medium similarity
        """
        tokens1 = set(self._tokenize(str1))
        tokens2 = set(self._tokenize(str2))
        
        if not tokens1 or not tokens2:
            return 0.0
        
        intersection = tokens1 & tokens2
        union = tokens1 | tokens2
        
        return len(intersection) / len(union)
    
    def _tokenize(self, text):
        """Split text into tokens (words), removing punctuation"""
        # Remove punctuation and split
        text = re.sub(r'[^\w\s]', ' ', text.lower())
        return [t for t in text.split() if len(t) > 1]
    
    def _normalize_phone(self, phone):
        """Normalize phone number to digits only"""
        return re.sub(r'\D', '', phone)


def find_duplicate_clients(new_client_data, model_class, fields=None, threshold=0.75):
    """
    Find potential duplicate clients in the database.
    
    Args:
        new_client_data: Dict with client data to check
        model_class: Client model class
        fields: List of fields to compare
        threshold: Minimum similarity score to return
    
    Returns:
        List of potential duplicates with similarity scores
    """
    detector = DuplicateDetector()
    
    # Get existing clients from database
    existing_clients = []
    for client in model_class.query.all():
        existing_clients.append({
            'id': client.id,
            'name': client.name or '',
            'customer_code': client.customer_code or '',
            'email': client.email or '',
            'phone': client.phone or '',
            'company_name': client.company_name or '',
            'first_name': client.first_name or '',
            'last_name': client.last_name or '',
        })
    
    # Check for duplicates
    result = detector.check_client_duplicate(new_client_data, existing_clients, fields)
    
    # Filter by threshold
    if threshold > 0:
        result['matches'] = [m for m in result['matches'] if m['score'] >= threshold]
        result['is_duplicate'] = len(result['matches']) > 0 and result['matches'][0]['score'] >= 0.75
    
    return result
