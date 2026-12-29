"""Sačekaj udaljeni PostgreSQL pre pokretanja Alembic migracija."""
import os
import time

import psycopg
from sqlalchemy.engine import make_url


def main():
    url = make_url(os.environ["DATABASE_URL"])
    deadline = time.monotonic() + 60
    while True:
        try:
            with psycopg.connect(host=url.host, port=url.port, dbname=url.database,
                                 user=url.username, password=url.password,
                                 connect_timeout=3) as conn:
                conn.execute("SELECT 1")
            print(f"PostgreSQL je dostupan na {url.host}:{url.port}.")
            return
        except psycopg.OperationalError:
            if time.monotonic() >= deadline:
                raise SystemExit("Proveri adresu i port baze, lozinku i firewall.") from None
            print(f"Čekam PostgreSQL na {url.host}:{url.port}...")
            time.sleep(2)


if __name__ == "__main__":
    main()
