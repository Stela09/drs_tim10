"""Paralelno računanje ocena bez pristupa Redis konekciji roditelja."""
import multiprocessing
import os

from weather.scoring import score_day


def create_pool():
    # Isti način pokretanja na Windows-u i u Linux kontejneru.
    return multiprocessing.get_context("spawn").Pool(processes=2)


def _calculate(day):
    return os.getpid(), score_day(day)


def calculate_days(pool, days):
    # map_async čuva redosled dana. Ako proces prestane da odgovara,
    # prekidamo čekanje da se worker može ponovo pokrenuti.
    results = pool.map_async(_calculate, days, chunksize=1).get(timeout=10)
    scores = [score for _, score in results]
    pids = sorted({pid for pid, _ in results})
    return scores, pids
