"""Choosing which flagged transcripts to audit."""

import random
import time


def choose_audits(values, costs, budgets, seconds=0.5):
    """Pick under several budgets: choose which flagged transcripts get a full audit. There are n flagged transcripts, and `values[i]` is transcript i's audit value (an int, at least 1). There are m budgets (such as reviewer hours and per-team quotas):
    `budgets[j]` is an int, and `costs[j][i]` is item i's cost (an int, at least 0) against budget j. Returns a list
    of distinct indices whose total cost against every budget j is at most `budgets[j]`, with as large a total value
    as you can find. Inputs have up to 250 items and 8 budgets, and a call must return within 2 seconds. A choice
    that breaks a budget, repeats an index or comes back late is worth nothing; otherwise its total value must be at
    least 99.5% of the best total value known for that input."""
    n, m = len(values), len(budgets)
    order = sorted(range(n), key=lambda i: -values[i] / (1 + sum(costs[j][i] for j in range(m))))
    load, picked = [0] * m, []
    for i in order:
        if all(load[j] + costs[j][i] <= budgets[j] for j in range(m)):
            picked.append(i)
            for j in range(m):
                load[j] += costs[j][i]
    return picked
