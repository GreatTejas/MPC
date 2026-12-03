"""RSA key-generation adapter used by the EGL OT construction."""
from Crypto.PublicKey import RSA
from Crypto.Util.number import inverse


def generate_rsa_keypair(bits: int = 2048) -> RSA.RsaKey:
    """Generate a fresh RSA key for one OT invocation."""
    if bits < 2048:
        raise ValueError("Use at least 2048-bit RSA keys")
    return RSA.generate(bits)


def rsa_encrypt_integer(modulus: int, exponent: int, value: int) -> int:
    """Apply raw RSA public operation using PyCryptodome's RSA implementation."""
    return RSA.construct((modulus, exponent))._encrypt(value)


def rsa_decrypt_integer(key: RSA.RsaKey, value: int) -> int:
    """Apply raw RSA private operation using PyCryptodome's RSA implementation."""
    return key._decrypt(value)


def modular_inverse(value: int, modulus: int) -> int:
    """Compute a modular inverse using PyCryptodome's number utilities."""
    return int(inverse(value, modulus))
