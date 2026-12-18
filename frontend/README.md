# Na vodi – frontend tima 10

Koristiti Node.js 22.12+ ili 24.
Iz korena projekta pokrenuti:

    cd frontend
    npm ci
    npm run dev

Otvoriti http://localhost:5173 (isti URL kao CLIENT_URL na Flask serveru).
Za proveru TypeScripta i pravljenje produkcijske verzije pokrenuti npm run build.

Prijava koristi postojeći nalog u bazi. Prvo pokrenuti PostgreSQL, Redis, migracije i Flask po glavnom README-u.
Za stvarne mejlove pokrenuti i email worker. Podrazumevana adresa API-ja je http://127.0.0.1:5000.
Za drugu adresu kopirati .env.example u frontend/.env, promeniti VITE_API_URL i ponovo pokrenuti Vite.
U frontend ne stavljati lozinke ni serverske ključeve.

## Dodavanje stranice

- Lokacije su u src/pages/locations/Locations.tsx. GET /locations vraća objekat sa items, page, per_page i total.
- Iz foldera src/pages/locations koristiti sledeće u komponenti:

    import apiClient from "../../api/apiClient"
    import { useAuth } from "../../context/AuthContext"

    // u komponenti
    const { user } = useAuth()
    // u asinhronoj funkciji
    const response = await apiClient.get("/locations", { params: { q: "Dunav" } })

- JWT se automatski šalje. Nakon izmene profila pozvati refreshUser() iz useAuth().
- Rute dodati u src/routes/AppRoutes.tsx. Za stranicu samo za autore koristiti ProtectedRoute sa roles={["author"]} i unutar nje Route. Backend mora proveravati ovlašćenja.
- Linkove dodati u src/components/Navbar.tsx. Tu je i new_catch za /notifications.
- src/pages/admin/Requests.tsx sluša author_request_created na /admin dok je stranica otvorena. Odluke se šalju pravom serveru i menjaju podatke.
- Za registraciju i izmene profila dodati stranice u pages/auth, za ulove u pages/catches.

Skelet sadrži prijavu, odjavu, listanje lokacija i zahteve za autora. Ostale funkcije KT1 se dodaju zasebno.
