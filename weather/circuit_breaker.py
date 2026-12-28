"""
Circuit breaker za spoljni vremenski API. Stanje je u Redis-u, pa ga dele svi
Engine procesi (a ne samo jedan Flask proces).

Stanja:
    CLOSED     poziva se normalno
    OPEN       posle FAILURE_THRESHOLD uzastopnih grešaka pozivi se odmah odbijaju
               (ne čeka se timeout) u trajanju RECOVERY_SECONDS
    HALF_OPEN  posle isteka tog vremena pušta se TAČNO JEDAN probni poziv;
               uspeh zatvara kolo (CLOSED), greška ga ponovo otvara (OPEN)

Redis ključevi:
    cb:<name>        hash sa poljima failures i opened_at
    cb:<name>:probe  zaključavanje probnog poziva (SET NX sa TTL-om)

Ako Redis ne radi, kolo propušta pozive (bolje je pozvati API nego blokirati prognozu).
"""
import logging
import time

import redis

log = logging.getLogger(__name__)

CLOSED = "CLOSED"
OPEN = "OPEN"
HALF_OPEN = "HALF_OPEN"

STATE_TTL_SECONDS = 3600


class CircuitBreaker:
    def __init__(self, client, name, failure_threshold=3, recovery_seconds=30):
        self.client = client
        self.key = f"cb:{name}"
        self.probe_key = f"cb:{name}:probe"
        self.failure_threshold = failure_threshold
        self.recovery_seconds = recovery_seconds

    def _read(self):
        data = self.client.hgetall(self.key)
        failures = int(data.get("failures", 0))
        opened_at = float(data["opened_at"]) if "opened_at" in data else None
        return failures, opened_at

    def state(self):
        try:
            _, opened_at = self._read()
        except redis.exceptions.RedisError:
            return CLOSED

        if opened_at is None:
            return CLOSED
        if time.time() - opened_at < self.recovery_seconds:
            return OPEN
        return HALF_OPEN

    def allow_request(self):
        """True ako sme da pozovemo API. U HALF_OPEN stanju samo jedan poziv dobija True."""
        try:
            state = self.state()
            if state == CLOSED:
                return True
            if state == OPEN:
                return False
            return bool(self.client.set(self.probe_key, "1", nx=True, ex=self.recovery_seconds))
        except redis.exceptions.RedisError:
            log.warning("Circuit breaker: Redis nije dostupan, poziv se propušta.")
            return True

    def record_success(self):
        try:
            self.client.delete(self.key, self.probe_key)
        except redis.exceptions.RedisError:
            log.warning("Circuit breaker: uspeh nije upisan, Redis nije dostupan.")

    def record_failure(self):
        try:
            failures = self.client.hincrby(self.key, "failures", 1)
            if failures >= self.failure_threshold:
                # Važi i za neuspeli probni poziv: broj grešaka je već iznad praga,
                # pa se kolo ponovo otvara i odbrojavanje kreće iznova.
                self.client.hset(self.key, "opened_at", time.time())
                self.client.delete(self.probe_key)
            self.client.expire(self.key, STATE_TTL_SECONDS)
        except redis.exceptions.RedisError:
            log.warning("Circuit breaker: greška nije upisana, Redis nije dostupan.")
