# drs_tim10

Platforma za razmenu ribolovnih lokacija i ulova.

## Tri računara i lokalna proba

Za fizičku raspodelu prati [uputstvo za tri računara](lan/README.md).
Lokalna proba spaja ista tri Compose fajla u zaseban projekat `drs-proba`.
Koristi postojeći korenski `.env` sa popunjenim POSTGRES_PASSWORD i JWT_SECRET_KEY.
Parametre DRS_* za mrežu drži isključivo u lan/.env. Proba koristi svoje
volumene i portove 15173, 15000 i 15433. Može da radi uporedo sa profilom full.

Iz PowerShell-a u korenu projekta pokreni:

```powershell
.\proba.ps1
.\proba.ps1 seed
```

Sačuvaj lozinke sa prvog pokretanja i otvori [probnu prijavu](http://127.0.0.1:15173/login).
Komanda `.\proba.ps1 logs` prikazuje logove, a `.\proba.ps1 stop` zaustavlja
samo probu i zadržava podatke. Lokalna proba ne proverava komunikaciju između
fizičkih računara ni pravila firewall-a.

## Cela aplikacija u Docker-u na jednom računaru

Pokreni Docker Desktop sa Linux kontejnerima. Iz korena projekta koristi PowerShell.
Zaustavi ručno pokrenute Flask, Vite i workere pre uključivanja profila `full`.

Ako već koristiš lokalnu bazu, zadrži postojeći `.env` i isti folder projekta.
Pri prvoj instalaciji kopiraj `.env.example` u `.env`. Postavi različite nasumične
vrednosti za `JWT_SECRET_KEY` i `POSTGRES_PASSWORD` (npr. po 64 heksadecimalna
znaka). Lozinka mora da odgovara postojećoj bazi. Za ručno pokretanje upiši je
i u `DATABASE_URL`. Ne dodaj `.env` u Git.

```powershell
docker compose --profile full config --quiet
docker compose --profile full up -d --build --wait
docker compose --profile full ps
docker compose --profile full exec engine python -m tests.docker_check
```

Očekuje se sedam servisa. Engine sačeka PostgreSQL i Redis i izvrši migracije.
Frontend i tri workera čekaju Engine. Provera čita React stranicu, proverava
CORS, bazu i Redis, traži ocenu prognoze i probni PDF. Za slanje pošte
podesi SMTP u `.env` i proveri prijem na pravoj adresi posebno. Ako nemaš
SMTP nalog, ostavi `SMTP_HOST=` prazno za lokalni ispis umesto slanja.
Worker obrađuje i ranije poruke koje su ostale u Redis redu.

Po potrebi dodaj test naloge i lokacije pre prijave. Sačuvaj generisane
lozinke privatno jer se prikazuju samo pri kreiranju naloga.

```powershell
docker compose --profile full exec engine python seed.py
```

Otvori [prijavu](http://localhost:5173/login). Ostaviti `CLIENT_URL=http://localhost:5173`.
Pregledač koristi `http://127.0.0.1:5000` za API i Socket.IO. Ako se menja
`VITE_API_URL`, postavi ga u korenskom `.env` i ponovi build. Unutar Docker
mreže aplikacija koristi `postgres:5432` i `redis:6379`. PDF fajlovi su u
volumenu `reports_data`, nove slike u bazi, a stare slike u lokalnom folderu
`uploads` koji Engine može samo da čita.

Pregled logova i zaustavljanje bez brisanja volumena:

```powershell
docker compose --profile full logs --tail 40
docker compose --profile full stop
```

Bez profila, `docker compose up -d` pokreće samo bazu i Redis za ručni rad opisan ispod.

## Engine: autentifikacija, admin, imejl i izveštaji

### Pokretanje

1. Virtuelno okruženje i paketi (Python 3.11):

   ```
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Kopiraj `.env.example` u `.env` i popuni vrednosti (`JWT_SECRET_KEY`,
   `POSTGRES_PASSWORD`, `DATABASE_URL`). SMTP podaci su za Gmail (lozinka za
   aplikaciju) ili Mailtrap (za razvoj), upisani bez znakova `<` i `>`.

3. Baza i Redis (Docker Desktop mora da radi):

   ```
   docker compose up -d
   ```

4. Tabele u bazi i server:

   ```
   python -m flask --app app db upgrade
   python -m flask --app app run
   ```

   Engine radi na http://127.0.0.1:5000.

5. Worker procesi, svaki u svom terminalu:

   ```
   python -m workers.email_worker
   python -m workers.pdf_worker
   ```

   - `email_worker` šalje imejlove iz Redis reda (poziva se preko `send_email_async`).
   - `pdf_worker` pravi PDF izveštaje (admin ih traži preko `POST /admin/reports`).

6. Frontend:

   ```
   cd frontend
   npm install
   npm run dev
   ```

   Klijent radi na http://localhost:5173.

7. Kreiranje test podataka (Seed):

   Nakon pokretanja baze podataka i izvršavanja migracija,
   u novom terminalu iz korena projekta pokrenuti sledeću komandu:

   ```
   .\.venv\Scripts\python.exe seed.py
   ```

   Glavni demo nalozi za prijavu su sledeći.

   | Imejl | Uloga |
   |---|---|
   | admin@example.invalid | Administrator |
   | autor@example.invalid | Autor |
   | ribolovac@example.invalid | Ribolovac |

   Na praznoj bazi nastaje ukupno 17 naloga (1 administrator, 6 autora
   i 10 ribolovaca). Dodatne adrese su autor2 do autor6 i ribolovac2 do
   ribolovac10 na domenu example.invalid. Na 15 lokacija raspoređeno je
   60 ocena, 36 dodavanja u omiljene, 15 komentara i 30 ulova (8 šarana).
   Podaci su izmišljeni. Seed ne šalje mejlove ni Socket.IO događaje.

   Za nadogradnju postojećeg KT1 skupa pokreni istu komandu. Postojećim
   nalozima ostaju lozinke. Lokacije se prepoznaju po autoru i nazivu,
   komentari po korisniku, lokaciji i naslovu, a ulovi po korisniku,
   lokaciji, vrsti i datumu. Ako promeniš neko od ovih polja ili obrišeš
   primer, seed može ponovo napraviti izvorni zapis.

   Provera odmah nakon unosa u probnoj Docker bazi:

   ```powershell
   docker compose -p drs-proba -f compose.engine.yml exec engine python -m unittest -v tests.test_seed
   ```

   Za profil full koristi `docker compose --profile full exec engine python -m unittest -v tests.test_seed`.
   Test proverava sadržaj i ponavlja upis u transakciji koju na kraju poništava.

   Lozinke se automatski generišu i prikazuju u terminalu samo
   prilikom kreiranja naloga, pa ih je potrebno sačuvati.

   Svaki član tima dobija sopstvene lozinke u svojoj lokalnoj bazi
   podataka. Ponovnim pokretanjem skripte ne dupliraju se podaci
   niti se menjaju postojeće lozinke.

### Autentifikacija i Redis

- JWT važi 1 sat. Pri odjavi se `jti` tokena upisuje u Redis (`jwt:revoked:<jti>`) sa TTL-om jednakim preostalom vremenu tokena, pa odjavljen token više ne važi.
- Neuspešne prijave (pogrešan imejl ili lozinka) broje se u `auth:login-failures:<email>` (TTL 15 min). Posle 3 pokušaja postavlja se `auth:login-lock:<email>` (TTL 15 min), a prijava vraća 429.
- Lozinke se čuvaju hešovane.
- Uloge su `fisherman`, `author` i `admin`. Ribolovac šalje zahtev za ulogu autora, a admin ga odobrava ili odbija (razlog je obavezan pri odbijanju). Admin zahteve vidi u realnom vremenu preko Socket.IO (namespace `/admin`).
- Admin ne može da obriše admin nalog.
- Brisanje naloga (admin, stranica Korisnici): briše se korisnik i sve što je vezano za
  njega, kaskadno u bazi. To znači njegove lokacije (sa ocenama, omiljenima, praćenjima,
  komentarima i tuđim ulovima na tim lokacijama), njegovi sopstveni ulovi, ocene i
  komentari na tuđim lokacijama i njegovi zahtevi za ulogu autora. U zahtevima koje je on
  odlučivao (ako je bio admin) samo se briše podatak ko je odlučio. Posle brisanja se
  osvežava keš popularnih lokacija i top autora. Sistem ostaje konzistentan, bez
  "visećih" zapisa, a admin nalog ne može da se obriše.

#### Obrazloženje odluka

- **JWT traje 1 sat.** Dovoljno dugo da se korisnik ne prijavljuje stalno tokom rada, a
  dovoljno kratko da ukraden token ima ograničen rok. Token se ne može produžiti, već se
  korisnik ponovo prijavljuje.
- **Crna lista tokena (`jwt:revoked:<jti>`) ima TTL jednak preostalom vremenu tokena.** Kad
  token ionako istekne, ključ sam nestaje, pa Redis ne raste i nema potrebe za čišćenjem.
- **Blokada prijave traje 15 minuta (brojač i blokada).** Tri pokušaja sprečavaju
  pogađanje lozinke, a 15 minuta je dovoljno da napad uspori, bez trajnog zaključavanja
  pravog korisnika. Broje se i nepostojeći imejlovi, da se ne bi moglo proveriti koji
  nalozi postoje.
- **Jedan zahtev za autora na čekanju.** Korisnik ne može da pošalje novi dok prethodni
  nije obrađen. Posle odbijanja može da pošalje novi.
- **Imejl se šalje iz posebnog procesa.** HTTP zahtev ne čeka SMTP. Neuspelo slanje se
  ponavlja do tri puta, pa poruka ide u listu neuspelih.

### Imejl

Imejl se šalje iz posebnog procesa (`python -m workers.email_worker`), pa HTTP zahtev ne čeka slanje. Flask samo ubaci poruku u Redis red (`workers.email_queue.send_email_async`), a worker je šalje preko SMTP-a. SMTP podaci su u `.env`. Na odbrani se koristi pravi SMTP (Gmail sa lozinkom za aplikaciju:
`SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_MIN_INTERVAL=0`), jer poruke moraju stvarno
da stignu na adresu korisnika. Mailtrap je samo za razvoj, jer ne isporučuje poruke stvarnim
adresama. Ako je `SMTP_HOST` prazan, worker samo ispisuje poruke u terminalu.

### Admin nalog

Admin se ne može registrovati. Seed skripta (`seed.py`) pravi nalog
`admin@example.invalid`, a lozinka se ispisuje samo pri kreiranju.

### Testovi (iz korena projekta, uz pokrenut docker compose)

Dok se testovi pokreću, zaustavi email worker (testovi šalju imejlove na izmišljene adrese).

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
| GET | `/catches/mine` | moji zapisi (sa `location_name`) |
| GET / PATCH / DELETE | `/catches/<id>` | pregled, izmena, brisanje (samo vlasnik) |
| POST | `/catches/<id>/image` | slika ulova (polje `image`, opciono) |

Test: `python -B -m tests.test_catches`


## Prognoza za ribolov (Osoba 3)

`GET /locations/<id>/forecast` (JWT) vraća prognozu za 5 dana sa Open-Meteo API-ja
(bez ključa) i ocenom povoljnosti 0-100 za svaki dan. Odgovor ima `available`,
`stale`, `notice`, `fetched_at`, `current`, `days[]` i `circuit`. Ako API ne radi,
a nema keša, odgovor je `503` sa `{"available": false, "error": "..."}`.

### Paralelna obrada prognoze

Score worker preuzima zadatak iz Redis reda i koristi Python `multiprocessing`.
Pri pokretanju formira grupu od dva procesa metodom `spawn`. Svaki poziv
`score_day` obrađuje jedan dan. Rezultati ostaju u redosledu poslatih dana.
Samo glavni proces workera čita i upisuje Redis poruke. Kratke zadatke može
obraditi i jedan od dva procesa. Broj kontejnera ostaje sedam.

Provera nakon ponovne izgradnje profila `full`:

```powershell
docker compose --profile full exec score-worker python -m unittest -v tests.test_score_pool
docker compose --profile full exec engine python -m tests.docker_check
docker compose --profile full logs --tail 20 score-worker
```

U logu potraži `multiprocessing`. PID procesa koji računa ocenu razlikuje se
od PID-a glavnog workera. Test proverava i podudaranje sa sekvencijalnim
računanjem, uključujući redosled dana.

Worker za ocenu (poseban terminal): `python -m workers.score_worker`.
Ako nije pokrenut, Engine ocenu izračuna sam, pa prognoza radi i bez njega.

Test (bez interneta, spoljni API je lažiran): `python -B -m tests.test_weather`.
Provera sa pravim API-jem: `python -m weather.client 44.82 20.46`.

### Pouzdanost i keš

| Šta | Vrednost |
|---|---|
| Timeout poziva API-ja | 5 s |
| Circuit breaker | 3 uzastopne greške otvaraju kolo na 30 s, zatim jedan probni poziv; stanje je u Redis-u (`cb:open-meteo`) |
| Greške 4xx | ne otvaraju kolo (greška je u našem zahtevu, ne u API-ju) |
| Keš prognoze | Redis `weather:<lat>:<lon>` (koordinate na 2 decimale), svež 30 min, čuva se 24 h |
| API ne radi | vraća se poslednji keš uz `stale: true` i napomenu "možda nije aktuelno"; ako ga nema, 503 |

### Formula povoljnosti (za odbranu)

Ocena dana = zbir (težina × podocena), svaka podocena je 0-100.

| Parametar | Težina | Podocena |
|---|---|---|
| Vetar (max brzina) | 0.30 | 100 do 10 km/h, 0 od 40 km/h, linearno između |
| Pritisak (sveden na nivo mora) | 0.25 | 0.6 × nivo + 0.4 × stabilnost. Nivo: 100 u opsegu 1010-1025 hPa, -4 po hPa van njega. Stabilnost: 100 ako je promena za 24 h najviše 3 hPa, -8 po hPa preko toga |
| Padavine | 0.25 | 100 - 12 × mm - 0.3 × verovatnoća (%), najmanje 0 |
| Temperatura (prosek max i min) | 0.20 | 100 u opsegu 12-24 °C, -6 po stepenu van opsega |

Kategorije: 0-39 nepovoljni, 40-69 umereni, 70-100 povoljni. Uz ocenu ide kratka
preporuka, a za dan koji nije povoljan navodi se i glavni problem (parametar sa
najlošijom podocenom, ako je ispod 50). Vetar ima najveću težinu jer najviše odlučuje
da li se uopšte može pecati; temperatura vazduha najmanju jer riba reaguje na
temperaturu vode, koja se sporije menja. Formula je u `weather/scoring.py`.
