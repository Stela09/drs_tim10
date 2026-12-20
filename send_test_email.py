"""Ručni test: stavlja jedan imejl u red. Worker treba da ga obradi.

    python send_test_email.py
"""
from app import app
from workers.email_queue import send_email_async

with app.app_context():
    ok = send_email_async("milanovicstela@gmail.com", "Test naslov", "Zdravo iz reda!")
    print("Stavljeno u red:", ok)