"""Experiment-selection policies against the exact Bayes-optimal policy, on the physics models.

    python scripts/policy_benchmark.py                 # all platforms, scene grid, summary table
    python scripts/policy_benchmark.py --csv out.csv

Objective (Bayes risk): expected experiment cost in seconds plus ``lam`` times the probability
that the final MAP label is wrong. Each experiment runs at most once and the outcomes are
conditionally independent given the surface, so the posterior depends only on the *set* of
(experiment, outcome) pairs seen. With E experiments of K outcomes there are (K + 1)^E belief
states (3125 for 5 experiments, 4 outcomes), so the optimal adaptive policy, including when to
stop, is computed exactly by dynamic programming: no sampling, no asymptotics.

Policies, each stopping when max posterior >= t (t swept, best t kept per lam, which favours the
heuristics) or when nothing is left:

    optimal     exact dynamic program (choice and stopping)
    eq1         expected entropy reduction per unit cost, the proposal's Eq. (1)
    chernoff    cost-aware Chernoff rule: max over e of min over h != MAP of
                KL(L_e[MAP] || L_e[h]) / c_e. Our implementation of the ratio-of-expectations idea
                the reviewers point to, not a specific paper's algorithm.
    info        expected entropy reduction, cost ignored
    cheapest    fixed order, cheapest first
    random      uniformly random among the remaining experiments

Likelihoods come from interventional_perception.physics with placeholder constants, mixed with
``eps`` uniform mass (an outcome can always be uninformative), so the numbers rank policies; they
are not predictions of robot performance.
"""

from __future__ import annotations

import argparse
from functools import lru_cache

import numpy as np

from interventional_perception.hypotheses import SURFACES
from interventional_perception.physics import Scene, likelihood
from interventional_perception.platforms import PLATFORMS
from interventional_perception.sequential_test import entropy

POLICIES = ("optimal", "eq1", "chernoff", "info", "cheapest", "random")
THRESHOLDS = (0.6, 0.7, 0.8, 0.9, 0.95, 0.98, 0.99, 0.995, 0.999)
LAMS = (1, 3, 10, 30, 100, 300, 1000)        # seconds a wrong label is worth


def _kl(a: np.ndarray, b: np.ndarray) -> float:
    return float((a * np.log(a / b)).sum())


class Problem:
    def __init__(self, Ls: list[np.ndarray], costs: list[float], prior: np.ndarray):
        self.L, self.c, self.prior = Ls, costs, prior
        self.E = len(Ls)

    def posterior(self, seen: frozenset) -> np.ndarray:
        p = self.prior.copy()
        for e, y in seen:
            p = p * self.L[e][:, y]
        return p / p.sum()

    def predictive(self, p: np.ndarray, e: int) -> np.ndarray:
        return p @ self.L[e]

    def remaining(self, seen: frozenset) -> list[int]:
        done = {e for e, _ in seen}
        return [e for e in range(self.E) if e not in done]

    def gain(self, p, e) -> float:
        py = self.predictive(p, e)
        after = sum(q * entropy(p * self.L[e][:, y] / q) for y, q in enumerate(py) if q > 0)
        return entropy(p) - after

    def chernoff(self, p, e) -> float:
        m = int(np.argmax(p))
        return min(_kl(self.L[e][m], self.L[e][h]) for h in range(len(p)) if h != m)


def optimal(prob: Problem, lam: float) -> tuple[float, float, float]:
    """(risk, expected cost, error) of the Bayes-optimal policy."""

    @lru_cache(maxsize=None)
    def V(seen: frozenset) -> tuple[float, float, float]:
        p = prob.posterior(seen)
        err = 1 - p.max()
        best = (lam * err, 0.0, err)                                    # stop now
        for e in prob.remaining(seen):
            py = prob.predictive(p, e)
            r = c = er = 0.0
            for y, q in enumerate(py):
                if q > 1e-12:
                    rr, cc, ee = V(seen | {(e, y)})
                    r, c, er = r + q * rr, c + q * cc, er + q * ee
            cand = (prob.c[e] + r, prob.c[e] + c, er)
            if cand[0] < best[0] - 1e-12:
                best = cand
        return best

    return V(frozenset())


def _choices(prob: Problem, name: str, p: np.ndarray, rem: list[int]) -> list[tuple[float, int]]:
    """(probability of choosing, experiment) under a selection rule."""
    if name == "random":
        return [(1 / len(rem), e) for e in rem]
    if name == "cheapest":
        return [(1.0, min(rem, key=lambda e: prob.c[e]))]
    score = {"eq1": lambda e: prob.gain(p, e) / prob.c[e], "info": lambda e: prob.gain(p, e),
             "chernoff": lambda e: prob.chernoff(p, e) / prob.c[e]}[name]
    return [(1.0, max(rem, key=score))]


def heuristic_opt_stop(prob: Problem, name: str, lam: float) -> tuple[float, float, float]:
    """A heuristic's choice of experiment with the optimal decision of when to stop: isolates
    how much of the gap to optimal is selection rather than stopping."""

    @lru_cache(maxsize=None)
    def V(seen: frozenset) -> tuple[float, float, float]:
        p = prob.posterior(seen)
        err = 1 - p.max()
        best = (lam * err, 0.0, err)
        rem = prob.remaining(seen)
        if not rem:
            return best
        r = c = er = 0.0
        for w, e in _choices(prob, name, p, rem):
            r, c = r + w * prob.c[e], c + w * prob.c[e]
            for y, q in enumerate(prob.predictive(p, e)):
                if q > 1e-12:
                    rr, cc, ee = V(seen | {(e, y)})
                    r, c, er = r + w * q * rr, c + w * q * cc, er + w * q * ee
        return (r, c, er) if r < best[0] - 1e-12 else best

    return V(frozenset())


def heuristic(prob: Problem, name: str, t: float) -> tuple[float, float]:
    """(expected cost, error) of a threshold-stopping heuristic."""

    def choices(p, rem):
        return _choices(prob, name, p, rem)

    @lru_cache(maxsize=None)
    def W(seen: frozenset) -> tuple[float, float]:
        p = prob.posterior(seen)
        rem = prob.remaining(seen)
        if p.max() >= t or not rem:
            return 0.0, 1 - p.max()
        c = er = 0.0
        for w, e in choices(p, rem):
            c += w * prob.c[e]
            for y, q in enumerate(prob.predictive(p, e)):
                if q > 1e-12:
                    cc, ee = W(seen | {(e, y)})
                    c, er = c + w * q * cc, er + w * q * ee
        return c, er

    return W(frozenset())


def scenes() -> list[tuple[str, Scene]]:
    out = []
    for d in (1.0, 2.0, 3.0, 4.0):
        for inc in (0.0, 10.0, 30.0):
            for ext, tag in ((np.inf, "large"), (0.2, "small")):
                out.append((f"d{d:.0f}_inc{inc:.0f}_{tag}", Scene(d, 2 * d, inc, ext)))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--eps", type=float, default=0.02, help="uniform outcome mass mixed into each likelihood row")
    ap.add_argument("--csv")
    args = ap.parse_args()

    rows = []
    for pname, plat in PLATFORMS.items():
        exps = plat.experiments
        costs = [plat.costs[e] for e in exps]
        for sname, sc in scenes():
            Ls = [(1 - args.eps) * likelihood(e, sc) + args.eps / len(SURFACES) for e in exps]
            prob = Problem(Ls, costs, np.full(len(SURFACES), 1 / len(SURFACES)))
            heur = {h: [heuristic(prob, h, t) for t in THRESHOLDS] for h in POLICIES[1:]}
            for lam in LAMS:
                r_opt, c_opt, e_opt = optimal(prob, lam)
                rows.append((pname, sname, lam, "optimal", r_opt, c_opt, e_opt))
                for h, curve in heur.items():
                    c, e = min(curve, key=lambda ce: ce[0] + lam * ce[1])
                    rows.append((pname, sname, lam, h, c + lam * e, c, e))
                    rows.append((pname, sname, lam, h + "+optstop", *heuristic_opt_stop(prob, h, lam)))

    # summary: risk relative to optimal, per platform and lam, median and worst over scenes
    for suffix, title in (("", "threshold stopping (best threshold per lam)"),
                          ("+optstop", "same selection rules, optimal stopping (selection gap only)")):
        print(f"\n{title}")
        print(f"{'platform':14s}{'lam':>6s}  " + "".join(f"{h:>18s}" for h in POLICIES[1:]))
        print(f"{'':14s}{'':6s}  " + "".join(f"{'median / worst':>18s}" for _ in POLICIES[1:]))
        for pname in PLATFORMS:
            for lam in LAMS:
                sub = [r for r in rows if r[0] == pname and r[2] == lam]
                opt = {r[1]: r[4] for r in sub if r[3] == "optimal"}
                cells = []
                for h in POLICIES[1:]:
                    ratio = np.array([r[4] / opt[r[1]] for r in sub if r[3] == h + suffix])
                    cells.append(f"{np.median(ratio):8.2f} /{ratio.max():7.2f}")
                print(f"{pname:14s}{lam:6d}  " + "".join(f"{c:>18s}" for c in cells))
    print("\nrisk = expected seconds + lam * P(wrong label); 1.00 = optimal. Placeholder costs and likelihoods.")
    if args.csv:
        with open(args.csv, "w") as f:
            f.write("platform,scene,lam,policy,risk,cost_s,error\n")
            f.writelines(",".join(map(str, r)) + "\n" for r in rows)


if __name__ == "__main__":
    main()
