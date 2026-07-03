"""
One-off utility: generate a Fernet key for FERNET_KEY in .env.

Usage:
    python scripts/generate_fernet_key.py
"""

from cryptography.fernet import Fernet

if __name__ == "__main__":
    print(Fernet.generate_key().decode())
