"""Cost-aware active sequential hypothesis test.

Each experiment ``e`` has a discrete observation model ``L_e[h, y] = P(y | h, e)`` over outcomes
``y``. With posterior ``p`` over hypotheses, the next experiment is

    e* = argmax_e  ( H[p] - E_{y ~ p(y|e)} H[p | y] ) / c_e

and the test stops when ``max(p) >= threshold`` or no remaining experiment is informative enough
(the surface is then labelled ``imagined`` in the costmap).

With ``error_cost`` set (seconds a wrong label is worth), choice and stopping instead follow the
exact Bayes-optimal policy for expected cost plus ``error_cost`` times P(wrong label). Because each
experiment runs at most once and outcomes are independent given the hypothesis, the posterior
depends only on the set of (experiment, outcome) pairs, so there are (K + 1)^E belief states
(3125 for five experiments with four outcomes) and dynamic programming solves it exactly. On
the physics models, Eq. above chose experiments within 1% of optimal; its threshold stop is what
cost up to 2x (scripts/policy_benchmark.py).

The update treats outcomes as independent given the hypothesis. That holds across different
experiments but not across repeats of one experiment on a static scene, which share the same
systematic error, so each experiment is run at most ``max_repeats`` times (default once); a driver
should average over frames inside one run rather than feed frames in as separate outcomes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Hashable, Mapping, Sequence

import numpy as np


def entropy(p: np.ndarray) -> float:
    p = p[p > 0]
    return float(-(p * np.log2(p)).sum())


@dataclass
class SequentialTest:
    hypotheses: Sequence[Hashable]
    likelihoods: Mapping[Hashable, np.ndarray]   # experiment -> (n_hyp, n_outcomes), rows sum to 1
    costs: Mapping[Hashable, float]
    threshold: float = 0.95
    min_gain_per_cost: float = 1e-3
    max_repeats: int = 1
    prior: np.ndarray | None = None
    error_cost: float | None = None               # set: Bayes-optimal choice and stopping
    posterior: np.ndarray = field(init=False)
    history: list[tuple[Hashable, int]] = field(init=False, default_factory=list)

    def __post_init__(self) -> None:
        n = len(self.hypotheses)
        for e, L in self.likelihoods.items():
            L = np.asarray(L, dtype=float)
            if L.shape[0] != n or not np.allclose(L.sum(axis=1), 1.0):
                raise ValueError(f"likelihood for {e!r} must be ({n}, k) with rows summing to 1")
        self.posterior = (
            np.full(n, 1.0 / n) if self.prior is None else np.asarray(self.prior, float) / np.sum(self.prior)
        )

    def expected_gain(self, experiment: Hashable) -> float:
        L = np.asarray(self.likelihoods[experiment], float)
        p_y = self.posterior @ L                      # predictive over outcomes
        h_now = entropy(self.posterior)
        h_after = 0.0
        for y, py in enumerate(p_y):
            if py <= 0:
                continue
            post = self.posterior * L[:, y]
            h_after += py * entropy(post / post.sum())
        return h_now - h_after

    def choose(self, available: Sequence[Hashable] | None = None) -> Hashable | None:
        """Return the next experiment, or None if the test should stop."""
        if self.decided:
            return None
        cands = list(available) if available is not None else list(self.likelihoods)
        done = [e for e, _ in self.history]
        cands = [e for e in cands if done.count(e) < self.max_repeats]
        if not cands:
            return None
        if self.error_cost is not None:
            if self.max_repeats != 1:
                raise ValueError("the optimal policy assumes each experiment runs at most once")
            return self.plan(cands)[1]
        scored = [(self.expected_gain(e) / self.costs[e], e) for e in cands]
        best_score, best = max(scored, key=lambda t: t[0])
        return best if best_score >= self.min_gain_per_cost else None

    def plan(self, available: Sequence[Hashable]) -> tuple[float, Hashable | None]:
        """Bayes risk from the current posterior and the optimal next experiment (None = stop),
        by dynamic programming over the remaining ``available`` experiments."""
        lam = float(self.error_cost)
        Ls = {e: np.asarray(self.likelihoods[e], float) for e in available}
        memo: dict[frozenset, tuple[float, Hashable | None]] = {}

        def V(p: np.ndarray, seen: frozenset) -> tuple[float, Hashable | None]:
            if seen in memo:
                return memo[seen]
            best = (lam * (1 - float(p.max())), None)
            done = {e for e, _ in seen}
            for e, L in Ls.items():
                if e in done:
                    continue
                risk = self.costs[e]
                for y, q in enumerate(p @ L):
                    if q > 1e-12:
                        risk += q * V(p * L[:, y] / q, seen | {(e, y)})[0]
                if risk < best[0] - 1e-12:
                    best = (risk, e)
            memo[seen] = best
            return best

        return V(self.posterior, frozenset())

    def update(self, experiment: Hashable, outcome: int) -> np.ndarray:
        L = np.asarray(self.likelihoods[experiment], float)
        post = self.posterior * L[:, outcome]
        if post.sum() == 0:
            raise ValueError("outcome has zero probability under every hypothesis")
        self.posterior = post / post.sum()
        self.history.append((experiment, outcome))
        return self.posterior

    @property
    def decided(self) -> bool:
        if self.error_cost is not None:
            return False          # the optimal policy decides by returning None from choose()
        return float(self.posterior.max()) >= self.threshold

    @property
    def leading(self) -> Hashable:
        return self.hypotheses[int(np.argmax(self.posterior))]
