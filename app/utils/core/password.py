"""
Password hashing utilities using Argon2
"""
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

# Initialize Argon2 password hasher with secure defaults
ph = PasswordHasher()


def hash_password(password):
    """
    Hash a password using Argon2.
    
    Args:
        password (str): Plain text password to hash
        
    Returns:
        str: Hashed password
    """
    return ph.hash(password)


def verify_password(password, password_hash):
    """
    Verify a password against its hash.
    
    Args:
        password (str): Plain text password to verify
        password_hash (str): Hashed password to check against
        
    Returns:
        bool: True if password matches, False otherwise
    """
    try:
        ph.verify(password_hash, password)
        return True
    except (VerifyMismatchError, Exception):
        return False


def check_needs_rehash(password_hash: str) -> bool:
    """Return True if an Argon2 hash should be transparently upgraded on login."""
    try:
        return bool(ph.check_needs_rehash(password_hash))
    except Exception:
        return False
