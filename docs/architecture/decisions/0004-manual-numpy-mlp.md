# ADR 0004: Implement the MLP with NumPy operations

- Status: Accepted
- Date: 2026-12-04

## Context

The project is intended to investigate and teach the internal mechanics of supervised neural-network training, including forward propagation, gradients, optimization, and evaluation.

## Decision

Implement the initial MLP, loss, backpropagation, mini-batch updates, and baselines directly with NumPy. Do not use a deep-learning framework or Scikit-learn to train the model.

## Consequences

The calculations remain inspectable and receive numerical unit tests, including gradient checks. This implementation is an empirical baseline and is not an orbital propagator or an operational collision-avoidance system.
