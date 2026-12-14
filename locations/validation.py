"""
Validacija podataka o lokaciji na serveru (obavezno uz validaciju na klijentu).

    cleaned, error = validate_location(data)                 # kreiranje, sva polja obavezna
    cleaned, error = validate_location(data, partial=True)   # izmena, samo poslata polja

Ako je error različit od None, to je poruka spremna za prikaz korisniku.
"""
import math

WATER_TYPES = {"river", "lake", "canal", "sea", "gravel_pit", "pond", "other"}
DIFFICULTIES = {"beginner", "intermediate", "advanced"}
TAGS = {"night_fishing", "free", "kid_friendly", "permit_required"}


def _text(label, max_length=None):
    def check(value):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Polje {label} je obavezno.")

        value = value.strip()
        if max_length is not None and len(value) > max_length:
            raise ValueError(f"Polje {label} je predugačko (najviše {max_length} znakova).")

        return value

    return check


def _is_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _coordinate(label, minimum, maximum):
    def check(value):
        if not _is_number(value):
            raise ValueError(f"Polje {label} mora biti broj.")
        if not minimum <= value <= maximum:
            raise ValueError(f"Polje {label} mora biti između {minimum} i {maximum}.")

        return float(value)

    return check


def _choice(label, allowed):
    def check(value):
        if value not in allowed:
            options = ", ".join(sorted(allowed))
            raise ValueError(f"Polje {label} mora biti jedno od: {options}.")

        return value

    return check


def _duration(value):
    if not _is_number(value) or not 0 < value <= 168:
        raise ValueError("Trajanje izleta mora biti broj sati veći od 0 i najviše 168.")

    return float(value)


def _anglers(value):
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100:
        raise ValueError("Broj ribolovaca mora biti ceo broj od 1 do 100.")

    return value


def _target_fish(value):
    if not isinstance(value, list) or not 1 <= len(value) <= 20:
        raise ValueError("Ciljna riba mora biti lista sa 1 do 20 vrsta.")

    check_name = _text("ciljna riba", 100)
    result = []
    for item in value:
        name = check_name(item)
        if name not in result:
            result.append(name)

    return result


def _tags(value):
    if not isinstance(value, list):
        raise ValueError("Oznake moraju biti lista.")

    result = []
    for item in value:
        if item not in TAGS:
            options = ", ".join(sorted(TAGS))
            raise ValueError(f"Nepoznata oznaka. Dozvoljene su: {options}.")
        if item not in result:
            result.append(item)

    return result


FIELD_CHECKS = {
    "name": _text("naziv", 150),
    "latitude": _coordinate("geografska širina", -90, 90),
    "longitude": _coordinate("geografska dužina", -180, 180),
    "water_type": _choice("tip vode", WATER_TYPES),
    "target_fish": _target_fish,
    "season": _text("sezona", 100),
    "time_of_day": _text("doba dana", 100),
    "recommended_duration_hours": _duration,
    "difficulty": _choice("težina", DIFFICULTIES),
    "recommended_anglers": _anglers,
    "equipment": _text("oprema i mamci"),
    "technique": _text("koraci i tehnika"),
    "tags": _tags,
}

OPTIONAL_FIELDS = {"tags"}


def validate_location(data, partial=False):
    if not isinstance(data, dict):
        return None, "Zahtev mora sadržati JSON podatke."

    if partial and not data:
        return None, "Unesi podatke za izmenu."

    unknown = sorted(set(data) - set(FIELD_CHECKS))
    if unknown:
        return None, f"Nepoznata ili nedozvoljena polja: {', '.join(unknown)}."

    if not partial:
        missing = sorted(
            field
            for field in FIELD_CHECKS
            if field not in data and field not in OPTIONAL_FIELDS
        )
        if missing:
            return None, f"Nedostaju obavezna polja: {', '.join(missing)}."

    cleaned = {}
    for field, value in data.items():
        try:
            cleaned[field] = FIELD_CHECKS[field](value)
        except ValueError as error:
            return None, str(error)

    return cleaned, None
