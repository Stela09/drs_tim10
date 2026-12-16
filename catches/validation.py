"""
Validacija podataka o ulovu na serveru (obavezno uz validaciju na klijentu).

    cleaned, error = validate_catch(data)                 # kreiranje, sva polja obavezna
    cleaned, error = validate_catch(data, partial=True)   # izmena, samo poslata polja

Ako je error različit od None, to je poruka spremna za prikaz korisniku.
"""
import math
from datetime import date

MAX_WEIGHT_KG = 500
MAX_LENGTH_CM = 500


def _species(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Polje vrsta ribe je obavezno.")

    value = value.strip()
    if len(value) > 100:
        raise ValueError("Polje vrsta ribe je predugačko (najviše 100 znakova).")

    return value


def _positive_number(label, maximum):
    def check(value):
        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
        ):
            raise ValueError(f"Polje {label} mora biti broj.")
        if not 0 < value <= maximum:
            raise ValueError(f"Polje {label} mora biti veće od 0 i najviše {maximum}.")

        return float(value)

    return check


def _caught_on(value):
    if not isinstance(value, str):
        raise ValueError("Polje datum ulova mora biti u formatu GGGG-MM-DD.")

    try:
        parsed = date.fromisoformat(value.strip())
    except ValueError:
        raise ValueError("Polje datum ulova mora biti u formatu GGGG-MM-DD.")

    if parsed > date.today():
        raise ValueError("Datum ulova ne može biti u budućnosti.")

    return parsed


FIELDS = {
    "species": _species,
    "weight_kg": _positive_number("težina (kg)", MAX_WEIGHT_KG),
    "length_cm": _positive_number("dužina (cm)", MAX_LENGTH_CM),
    "caught_on": _caught_on,
}


def validate_catch(data, partial=False):
    """Vraća (očišćeni podaci, None) ili (None, poruka greške)."""
    if not isinstance(data, dict):
        return None, "Telo zahteva mora biti JSON objekat."

    cleaned = {}
    for field, check in FIELDS.items():
        if field not in data:
            if not partial:
                return None, f"Polje {field} je obavezno."
            continue

        try:
            cleaned[field] = check(data[field])
        except ValueError as error:
            return None, str(error)

    if partial and not cleaned:
        return None, "Nije poslato nijedno polje za izmenu."

    return cleaned, None
