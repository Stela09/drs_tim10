# drs_tim10

Platforma za razmenu ribolovnih lokacija i ulova.

## Engine: autentifikacija, admin, imejl i izveštaji

### Pokretanje

1. Virtuelno okruženje i paketi:

   ```
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Kopiraj `.env.example` u `.env` i popuni vrednosti (`JWT_SECRET_KEY`,
   `POSTGRES_PASSWORD`, `DATABASE_URL`). SMTP podaci su iz Mailtrap-a
   (Sandbox, pa SMTP Settings), upisani bez znakova `<` i `>`.

3. Baza i Redis (Docker Desktop mora da radi):

   ```
   docker compose up -d
   ```

4. Tabele u bazi i server:

   ```
   flask --app app db upgrade
   flask --app app run
   ```

   Engine radi na http://127.0.0.1:5000.

### Worker procesi (svaki u svom terminalu)

```
python -m workers.email_worker
python -m workers.pdf_worker
```

- `email_worker` šalje imejlove iz Redis reda (poziva se preko `send_email_async`).
- `pdf_worker` pravi PDF izveštaje (admin ih traži preko `POST /admin/reports`).

### Admin nalog

Admin se ne može registrovati. Registruj običan nalog, pa ga promoveši:

```
docker exec -it drs_tim10_postgres psql -U drs_user -d drs_tim10 -c "UPDATE users SET role='admin' WHERE email='admin@test.com';"
```

### Testovi (iz korena projekta, uz pokrenut docker compose)

```
python -B -m tests.test_flow
python -B -m tests.test_report
python -B -m tests.test_socket
python -B -m tests.test_image
```

### WebSocket za admina

Namespace `/admin`, token se šalje kao `auth: { access_token: "..." }`.
Događaj `author_request_created` stiže kad ribolovac pošalje zahtev za autora.

## Dnevnik ulova (Osoba 3)

| Metoda | Putanja | Opis |
|---|---|---|
| POST | `/locations/<id>/catches` | zabeleži ulov (JSON: `species`, `weight_kg`, `length_cm`, `caught_on`), pratioci lokacije dobijaju `new_catch` |
| GET | `/locations/<id>/catches` | lista ulova sa lokacije (`?page=&per_page=`) |
| GET | `/locations/<id>/catches/record` | rekordni ulov (najteža riba), `{"record": null}` ako ulova nema |
| GET | `/catches/mine` | moji zapisi |
| GET / PATCH / DELETE | `/catches/<id>` | pregled, izmena, brisanje (samo vlasnik) |
| POST | `/catches/<id>/image` | slika ulova (polje `image`, opciono) |

Test: `python -B -m tests.test_catches`
