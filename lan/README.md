# Pokretanje na tri računara

Svi koriste istu verziju projekta, Docker Desktop u režimu Linux kontejnera i
PowerShell u korenu projekta. Za demonstraciju koristi privatnu mrežu i test
podatke. HTTP saobraćaj nije šifrovan. Ne prosleđuj portove na internet.

| Računar | Primer IPv4 | Servisi | Potreban dolazni TCP |
|---|---|---|---|
| 1 | 192.168.1.11 | React i Nginx | 15173 sa računara 2 za proveru |
| 2 | 192.168.1.12 | Engine, Redis, tri workera | 15000 sa računara 1 |
| 3 | 192.168.1.13 | PostgreSQL | 15433 samo sa računara 2 |

Na svakom računaru pokreni `ipconfig`. Koristi IPv4 aktivnog Wi-Fi ili Ethernet
adaptera. Zameni primer adrese u svakoj ulozi odgovarajućom stvarnom adresom.
`DRS_BIND_IP` je adresa samog računara. Dozvoli samo potrebne dolazne veze na
privatnoj mreži u firewall-u. Redis nema objavljen port. Pregledač je na računaru 1.

Na svakom računaru prvi put kopiraj samo primer za svoju ulogu. Svi parametri
za tu ulogu ostaju u `lan/.env`, koji Git ignoriše kao i korenski `.env`.
Pri ponovnom pokretanju preskoči kopiranje. Korenski `.env` ostaje nepromenjen.

## 1. Prvo pokreni bazu na računaru 3

```powershell
Copy-Item lan/db.example lan/.env
```

Uredi `lan/.env`. Postavi novu nasumičnu lozinku od 64 heksadecimalna znaka
za ovu demo bazu. Možeš je generisati komandom
`python -c "import secrets; print(secrets.token_hex(32))"` ili menadžerom lozinki.
Privatno dostavi samo tu lozinku osobi na računaru 2. Sačuvaj fajl.

```powershell
docker compose --env-file lan/.env -f compose.db.yml up -d --wait
```

Baza ima poseban volumen. Promena lozinke u fajlu ne menja lozinku već
inicijalizovane baze. Sačuvaj prvobitnu vrednost.

## 2. Pokreni Engine na računaru 2

```powershell
Copy-Item lan/engine.example lan/.env
Test-NetConnection 192.168.1.13 -Port 15433
```

Upiši stvarnu adresu baze i u komandu iznad. Ako je `TcpTestSucceeded` jednak
`False`, proveri adresu, firewall i izolaciju klijenata na Wi-Fi mreži.
U `lan/.env` upiši sve tri adrese, lozinku sa računara 3 i zaseban nasumičan
JWT ključ. Za isporuku mejlova podesi SMTP. Prazan SMTP_HOST uključuje lokalni
ispis. Koristi samo test podatke.

```powershell
docker compose --env-file lan/.env -f compose.engine.yml up -d --build --wait
docker compose --env-file lan/.env -f compose.engine.yml exec engine python seed.py
```

Engine pokreće migracije. Sačuvaj generisane lozinke za prijavu na računaru 1.
Ponovljeni seed preskače postojeće naloge. PDF worker i Engine dele volumen na
računaru 2. Nove slike se čuvaju u PostgreSQL-u na računaru 3.

## 3. Pokreni klijent na računaru 1

```powershell
Copy-Item lan/client.example lan/.env
Test-NetConnection 192.168.1.12 -Port 15000
```

U komandi koristi stvarnu adresu Engine-a. Uredi obe adrese u `lan/.env`.
Ovom računaru ne treba lozinka baze. Pri promeni adrese Engine-a ponovi build.

```powershell
docker compose --env-file lan/.env -f compose.client.yml up -d --build --wait
```

Otvori `http://192.168.1.11:15173/login` sa stvarnom adresom računara 1.
Koristi njegovu IPv4 adresu i kad otvaraš stranicu na njemu, zbog CORS-a.
Prijavi se i proveri da li vidiš lokacije iz seed skripte.

## 4. Provera na računaru 2 kada su sva tri uključena

```powershell
docker compose --env-file lan/.env -f compose.engine.yml exec engine python -m tests.docker_check
docker compose --env-file lan/.env -f compose.engine.yml logs --tail 20 score-worker
```

Za proveru Socket.IO prijavi administratora i ribolovca u odvojenim prozorima
(običnom i privatnom). Otvori Zahteve kao administrator. Pošalji zahtev za autora
kao ribolovac i proveri da se pojavio bez osvežavanja stranice. Isporuka mejla se
proverava odvojeno na stvarnoj test adresi. Seed adrese ne primaju poštu.

Za pregled servisa na bilo kom računaru ponovi njegovu komandu za pokretanje
i zameni deo od `up` do kraja sa `ps`. Za gašenje koristi `stop` na isti način,
redosledom klijent, Engine, baza. Ne briši volumene.
