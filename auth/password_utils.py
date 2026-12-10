
from werkzeug.security import generate_password_hash, check_password_hash


def hash_password(password: str) -> str:
    """
    Pretvara originalnu lozinku u bezbedan hash.
    """
    return generate_password_hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """
    Proverava da li uneta lozinka odgovara sacuvanom hash-u.
    """
    return check_password_hash(password_hash, password)
