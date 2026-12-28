"""
Ocena povoljnosti dana za ribolov (0-100). Čista funkcija, bez Flask-a i Redis-a,
da je isti kod moguće pokrenuti u worker procesu (workers/score_worker.py).

Formula: ocena = zbir (težina * podocena), gde svaka podocena ide od 0 do 100.
Pritisak je sveden na nivo mora, pa opseg 1010-1025 hPa važi za sve nadmorske visine.

    parametar      težina   podocena
    vetar          0.30     100 do 10 km/h, 0 od 40 km/h, linearno između
    pritisak       0.25     0.6 * nivo + 0.4 * stabilnost
                              nivo:       100 u opsegu 1010-1025 hPa, -4 boda po hPa van opsega
                              stabilnost: 100 ako se pritisak za 24h promeni najviše 3 hPa,
                                          -8 bodova po svakom hPa preko toga
    padavine       0.25     100 - 12 * mm - 0.3 * verovatnoća(%), najmanje 0
    temperatura    0.20     100 u opsegu 12-24 C, -6 bodova po stepenu van opsega

Zašto ove težine: vetar najviše utiče na to da li se uopšte može pecati (bacanje,
kontrola mamca, bezbednost), pa ima najveću težinu. Pritisak i padavine utiču na
aktivnost ribe i na udobnost, a temperatura vazduha ima najmanji direktan uticaj,
jer riba reaguje na temperaturu vode koja se sporije menja.

Kategorije (iz specifikacije): 0-39 nepovoljni, 40-69 umereni, 70-100 povoljni.
"""

WEIGHTS = {"wind": 0.30, "pressure": 0.25, "rain": 0.25, "temp": 0.20}

CATEGORY_UNFAVORABLE = "nepovoljni"
CATEGORY_MODERATE = "umereni"
CATEGORY_FAVORABLE = "povoljni"

RECOMMENDATIONS = {
    CATEGORY_FAVORABLE: "Odlični uslovi za ribolov. Iskoristite dan!",
    CATEGORY_MODERATE: "Uslovi su prihvatljivi, ali budite spremni na otežane okolnosti.",
    CATEGORY_UNFAVORABLE: "Uslovi nisu povoljni. Razmislite o odlaganju izleta.",
}

PROBLEM_LABELS = {
    "wind": "jak vetar",
    "pressure": "nestabilan atmosferski pritisak",
    "rain": "padavine",
    "temp": "temperatura van idealnog opsega",
}

# Ako je najlošija podocena ispod ove vrednosti, navodi se kao glavni problem.
PROBLEM_THRESHOLD = 50


def _clamp(value):
    return max(0.0, min(100.0, value))


def wind_score(speed_kmh):
    if speed_kmh <= 10:
        return 100.0
    if speed_kmh >= 40:
        return 0.0
    return 100.0 * (40 - speed_kmh) / 30


def pressure_score(pressure_hpa, trend_hpa):
    if 1010 <= pressure_hpa <= 1025:
        level = 100.0
    else:
        distance = 1010 - pressure_hpa if pressure_hpa < 1010 else pressure_hpa - 1025
        level = _clamp(100 - 4 * distance)

    stability = _clamp(100 - 8 * max(0.0, abs(trend_hpa) - 3))

    return 0.6 * level + 0.4 * stability


def rain_score(precip_mm, precip_probability):
    return _clamp(100 - 12 * precip_mm - 0.3 * precip_probability)


def temp_score(temp_c):
    if 12 <= temp_c <= 24:
        return 100.0
    distance = 12 - temp_c if temp_c < 12 else temp_c - 24
    return _clamp(100 - 6 * distance)


def category_for(score):
    if score >= 70:
        return CATEGORY_FAVORABLE
    if score >= 40:
        return CATEGORY_MODERATE
    return CATEGORY_UNFAVORABLE


def score_day(day):
    """day: rečnik sa temp_avg_c, wind_max_kmh, pressure_hpa, pressure_trend_hpa,
    precip_mm i precip_probability. Vraća rečnik sa ocenom, kategorijom i preporukom."""
    parts = {
        "wind": wind_score(day["wind_max_kmh"]),
        "pressure": pressure_score(day["pressure_hpa"], day["pressure_trend_hpa"]),
        "rain": rain_score(day["precip_mm"], day["precip_probability"]),
        "temp": temp_score(day["temp_avg_c"]),
    }

    score = round(sum(WEIGHTS[name] * value for name, value in parts.items()))
    category = category_for(score)

    recommendation = RECOMMENDATIONS[category]
    worst = min(parts, key=parts.get)
    if category != CATEGORY_FAVORABLE and parts[worst] < PROBLEM_THRESHOLD:
        recommendation += f" Glavni problem: {PROBLEM_LABELS[worst]}."

    return {
        "score": score,
        "category": category,
        "recommendation": recommendation,
        "breakdown": {name: round(value) for name, value in parts.items()},
    }


def score_days(days):
    """Ocenjuje listu dana. Ovo je funkcija koju poziva worker proces."""
    return [score_day(day) for day in days]
