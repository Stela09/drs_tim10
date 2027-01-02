"""Ručni test: stavlja jedan imejl u red. Worker treba da ga obradi.

    python send_test_email.py                   (izmišljena adresa, samo ispis)
    python send_test_email.py tvoj@gmail.com    (prava adresa, provera SMTP-a)
"""
import sys

from app import app
from workers.email_queue import send_email_async

recipient = sys.argv[1] if len(sys.argv) > 1 else "test@example.invalid"

with app.app_context():
    ok = send_email_async(recipient, "Test naslov", "Zdravo iz reda!")
    print("Stavljeno u red:", ok, "->", recipient)