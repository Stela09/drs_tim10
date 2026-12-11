"""
Podaci za PDF izveštaj.

TRENUTNO su podaci LAŽNI (demo), jer modeli Lokacija, Ocena i Ulov
(Osobe 2 i 3) još ne postoje. Kad stignu, menja se SAMO funkcija
collect_report_data(): treba da vrati isti oblik rečnika, sa
"is_demo": False. PDF i ostatak workera se ne diraju.

Oblik rečnika:
    {
        "is_demo": bool,
        "top_authors": [{"name": str, "avg_rating": float, "locations": int}, ...],  # do 5
        "most_caught_fish": {"species": str, "count": int},
        "total_catches": int,
    }

Savet za prave upite (kad modeli postoje), pošto worker nema Flask app:
    from app import app
    with app.app_context():
        ... db.session.execute(...) ...
"""


def collect_report_data():
    return {
        "is_demo": True,
        "top_authors": [
            {"name": "Marko Petrović", "avg_rating": 4.8, "locations": 6},
            {"name": "Jelena Jovanović", "avg_rating": 4.6, "locations": 4},
            {"name": "Nikola Đorđević", "avg_rating": 4.5, "locations": 9},
            {"name": "Ana Šćepanović", "avg_rating": 4.3, "locations": 3},
            {"name": "Stefan Ćirić", "avg_rating": 4.1, "locations": 5},
        ],
        "most_caught_fish": {"species": "Šaran", "count": 87},
        "total_catches": 312,
    }
