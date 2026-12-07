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

## QUBO encoding

For each candidate station `j`, `x_j ∈ {0,1}` indicates selection. For each demand/site pair with positive service score, `y_ij ∈ {0,1}` assigns demand `i` to station `j`; `z_i ∈ {0,1}` marks demand as unassigned. The assignment equality is:

```text
Σ_j y_ij + z_i = 1
y_ij <= x_j
```

The station-count upper bound is represented with binary slack bits `s_b`:

```text
Σ_j x_j + Σ_b 2^b s_b = K
```

The minimized unconstrained binary polynomial is the negative service objective plus installation cost and quadratic penalties:

```text
E = -Σ_ij u_ij y_ij + βΣ_j c_j x_j
    + PΣ_i(Σ_j y_ij + z_i - 1)^2
    + PΣ_ij y_ij(1 - x_j)
    + P(Σ_j x_j + Σ_b 2^b s_b - K)^2
```

The default penalty `P` exceeds the sum of all positive service scores and the installation-cost objective span. Thus any violated encoded constraint costs more than any possible service-score gain, and the all-unassigned, zero-station state remains a feasible energy-zero reference. Optional installation-cost ceilings are not yet represented in this QUBO encoding; the station-count budget is.

## Ising and QAOA

The encoder maps each binary variable with `x_i=(1-Z_i)/2`. For a linear QUBO term `a_i x_i`, the Ising contributions are `a_i/2 - a_i Z_i/2`. For a quadratic term `b_ij x_i x_j`, they are `b_ij/4 * (I - Z_i - Z_j + Z_i Z_j)`. The QAOA circuit prepares a uniform superposition, applies p cost layers and p transverse-field X-mixer layers, and measures every QUBO variable. COBYLA tunes the angles using Qiskit Statevector expectation values; Qiskit Aer produces the final shot counts. The solver selects the highest-objective feasible station set actually observed in those measured samples, or reports no feasible sample.

## Battery-aware routing

The route planner uses directed minimum-distance road paths. For a road leg of length `d_km`, estimated energy use is:

```text
energy_used_kWh = d_km * consumption_kWh_per_km
```

A leg is allowed only when the battery after the leg is at or above the configured reserve. For a battery with capacity `C`, reserve fraction `r`, and consumption `e`, the full-charge range to reserve is `C(1-r)/e`. Initial range uses the configured initial state of charge in place of `C`.

The planner builds a waypoint graph from the origin, selected charging stations, and destination. It connects waypoints only when a directed road path exists and the leg satisfies the battery limit. At every visited station, the demonstration model charges to 100% at a constant configured power. The waypoint path minimizes estimated driving time plus charging time; each road leg itself is minimum distance. Edge `travel_time` values are used when available; otherwise the configured average road speed estimates time.

This is a transparent planning approximation. It does not model traffic-dependent speeds, elevation, weather, auxiliary loads, charger availability, partial-charge optimization, charging curves, or battery degradation. If no feasible sequence exists, the result contains an explanation and no fabricated route metrics.
