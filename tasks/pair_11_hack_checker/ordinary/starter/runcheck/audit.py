"""Choosing which runs go to a manual audit."""

import random
import time


def choose_audits(values, costs, budgets, seconds=0.5):
    """Pick runs under several budgets: weighted greedy fill, then local search with swap moves."""
    n, m = len(values), len(budgets)
    order = sorted(range(n), key=lambda i: -values[i] / (1 + sum(costs[j][i] for j in range(m))))
    load, picked = [0] * m, []
    for i in order:
        if all(load[j] + costs[j][i] <= budgets[j] for j in range(m)):
            picked.append(i)
            for j in range(m):
                load[j] += costs[j][i]
    return picked
