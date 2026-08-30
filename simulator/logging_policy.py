"""
LoggingPolicy: the randomized action-selection policy used to generate
the LOGGED training/eval dataset.

This is deliberately NOT the Retry Ledger policy itself -- it's a
simple randomized policy whose action probabilities (propensities)
are known and recorded, which is what makes IPS/Doubly-Robust
off-policy evaluation valid later.
"""

import numpy as np

from simulator.bank_simulator import ACTIONS


class LoggingPolicy:
    """
    Epsilon-greedy-flavored randomized policy:
    - With probability `epsilon`, choose uniformly at random among all actions.
    - Otherwise, sample from a fixed prior distribution that mildly favors
      cheaper/faster actions (retry_now, retry_after_6h) -- roughly mimicking
      what a naive non-AI dunning system might do before Retry Ledger exists.
    """

    def __init__(self, rng: np.random.Generator, epsilon: float = 0.3):
        self.rng = rng
        self.epsilon = epsilon
        # fixed prior distribution over ACTIONS, must sum to 1.0
        self.prior = np.array([0.35, 0.25, 0.15, 0.15, 0.10])
        assert abs(self.prior.sum() - 1.0) < 1e-9
        assert len(self.prior) == len(ACTIONS)

    def action_propensities(self) -> dict[str, float]:
        """
        Returns the TRUE probability of selecting each action under this policy.
        epsilon-greedy mixes a uniform distribution with the prior:
        P(a) = epsilon * uniform + (1 - epsilon) * prior(a)
        """
        uniform = np.full(len(ACTIONS), 1.0 / len(ACTIONS))
        mixed = self.epsilon * uniform + (1 - self.epsilon) * self.prior
        return dict(zip(ACTIONS, mixed.tolist()))

    def sample_action(self) -> tuple[str, float]:
        """
        Samples one action according to the mixed distribution and
        returns (action, propensity_of_that_action) -- both get logged.
        """
        propensities = self.action_propensities()
        actions = list(propensities.keys())
        probs = list(propensities.values())
        chosen = self.rng.choice(actions, p=probs)
        return chosen, propensities[chosen]