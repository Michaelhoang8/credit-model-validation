"""Four standard ways to estimate unpaid claims, plus a blend of them.

Each takes only the known part of a table and returns the estimated final cost
per accident year. Nothing here can see the future: `mask` blanks it out first.
"""

import numpy as np

from .data import KNOWN, latest


def mask(table):
    return np.where(KNOWN, table, np.nan)


def factors(table):
    """Volume-weighted growth from each age to the next, and the money behind each."""
    t = mask(table)
    out, weight = np.ones(9), np.zeros(9)
    for j in range(9):
        rows = 9 - j  # years that have reached age j + 2
        base = t[:rows, j].sum()
        weight[j] = max(base, 0)
        out[j] = t[:rows, j + 1].sum() / base if base > 0 else np.nan
    return out, weight


def to_final(f, tail):
    """Multiplier from each age to the final cost."""
    return np.append(np.cumprod(f[::-1])[::-1], 1.0) * tail


def industry(books, kind):
    """The pattern of every insurer in a line added together.

    `tail` carries the oldest year from its last seen value to the insurers' own
    final estimate, because ten years is not always long enough to finish paying.
    """
    total = sum(np.where(KNOWN, getattr(b, kind), 0) for b in books)
    booked = sum(b.booked[0, 9] for b in books)
    return factors(total)[0], booked / total[0, 9]


def chain_ladder(book, kind, market):
    """Assume this year's claims will grow the way older years did."""
    f, _ = factors(getattr(book, kind))
    f = np.where(np.isfinite(f) & (f > 0), f, market[0])
    now = latest(getattr(book, kind))
    return now * to_final(f, market[1])[9 - np.arange(10)]


def pattern(book, kind, market, k):
    """Trust the insurer's own growth pattern only as far as its size allows."""
    f, weight = factors(getattr(book, kind))
    z = weight / (weight + k)
    f = np.where(np.isfinite(f) & (f > 0), f, market[0])
    return np.clip(z * f + (1 - z) * market[0], 0.2, None)


def cape_cod(book, kind, market, k=None):
    """Assume every year costs the same share of premium, then add what is still to come."""
    f = pattern(book, kind, market, 0.0 if k is None else k)
    seen = 1 / to_final(f, market[1])[9 - np.arange(10)]
    now = latest(getattr(book, kind))
    ratio = now.sum() / (book.premium * seen).sum()
    return now + book.premium * ratio * (1 - seen)


def blend(book, kind, market, k):
    """Benktander: lean on premium when a year is young and on its claims as it ages."""
    f = pattern(book, kind, market, k)
    seen = 1 / to_final(f, market[1])[9 - np.arange(10)]
    now = latest(getattr(book, kind))
    prior = cape_cod(book, kind, market, k)
    return now + (1 - seen) * prior


def mack_error(table, tail=1.0):
    """Mack's 1993 standard error of the total still to be paid.

    The textbook formula, checked in the tests against the published example.
    """
    t = mask(table)
    f, weight = factors(table)
    f = np.where(np.isfinite(f) & (f > 0), f, 1.0)
    s2 = np.zeros(9)
    for j in range(8):
        rows = 9 - j
        base, nxt = t[:rows, j], t[:rows, j + 1]
        ok = base > 0
        s2[j] = (base[ok] * (nxt[ok] / base[ok] - f[j]) ** 2).sum() / max(rows - 1, 1)
    # The last step has one observation, so Mack extrapolates its spread.
    s2[8] = min(s2[7] ** 2 / s2[6], s2[6], s2[7]) if s2[6] > 0 else 0.0
    final = np.array([latest_cell(t, i) * f[9 - i :].prod() for i in range(10)])
    total = 0.0
    for i in range(1, 10):
        own = both = 0.0
        value = latest_cell(t, i)
        for j in range(9 - i, 9):
            if value > 0:
                own += s2[j] / f[j] ** 2 / value
            if weight[j] > 0:
                both += s2[j] / f[j] ** 2 / weight[j]
            value *= f[j]
        total += final[i] ** 2 * (own + both)
        total += final[i] * final[i + 1 :].sum() * 2 * both
    return float(np.sqrt(max(total, 0))) * tail


def latest_cell(t, i):
    return t[i, 9 - i]
