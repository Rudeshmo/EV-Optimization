# Mathematical Formulation

## Classical station placement objective

Let `D` be the demand points and `C` the candidate station sites. Demand point `i` has weight `w_i`; candidate `j` has installation cost `c_j`. Let `d_ij` be the shortest directed road distance in metres from demand node `i` to station node `j`, `R` the coverage radius, `α` the access-distance penalty, and `β` the installation-cost penalty.

The service score is:

```text
u_ij = w_i * max(0, 1 - α * d_ij / R)    if d_ij <= R
u_ij = 0                                  otherwise
```

For a selected site set `S`, the objective is:

```text
maximize  Σ_i max(0, max_{j in S} u_ij) - β * Σ_{j in S} c_j
subject to |S| <= K
           Σ_{j in S} c_j <= B            (only when a cost ceiling B is supplied)
```

Each demand point contributes its best service score once, even when multiple selected stations cover it. The station budget is an upper bound, so a solver may select fewer than `K` stations when no remaining station has positive net marginal value.

The implementation computes `d_ij` on the directed road network in the demand-to-station direction. It runs Dijkstra searches from candidate sites over the reversed graph and cuts off paths beyond `R`.

## Reported placement metrics

- Weighted coverage fraction: demand weight within `R` of at least one selected station, divided by total demand weight.
- Average access distance: demand-weighted nearest road distance among covered demand points; `null` when none are covered.
- Total installation cost and selected station count.
- Objective value as defined above.

## Classical methods

- Greedy repeatedly adds the feasible station with greatest positive marginal objective gain.
- Exact enumerates every feasible subset, and refuses instances above a configurable subset limit.
- OR-Tools CP-SAT uses binary station variables `x_j` and assignment variables `y_ij`, with `y_ij <= x_j` and `Σ_j y_ij <= 1` for each demand point. The same service scores, penalties, and budgets are used as in the other methods; floating objective terms are scaled to integers for CP-SAT.

## Candidate generation

Candidates are road graph nodes selected by deterministic farthest-point sampling. A seeded first point is followed by nodes maximizing minimum geographic separation, using a local equirectangular approximation suitable for city-scale extents.

All demand in the sample run is synthetic. The objective weights and penalty parameters are demonstration settings, not calibrated Chennai charging behavior.
