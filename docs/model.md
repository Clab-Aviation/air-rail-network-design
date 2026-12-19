# Scenario and model reference

Start from [the synthetic case](../examples/demo.json). Use a consistent currency and a weekly time basis.

| Field | Meaning |
| --- | --- |
| `seats` | Seats per aircraft, in the same order as each cost vector |
| `max_frequency`, `beta` | Integer flight bound and utility gain per weekly departure |
| `levels` | Pairs of weekly transfer capacity and weekly fixed cost |
| `legs` | Directed `arc`, binary `candidate` flag and per-departure `cost` vector |
| `paths` | One focal airline product per ordered `od` with one or two ordered flight legs in `air` |
| `candidate` on a path | Whether itinerary activation is a decision |
| `demand`, `revenue` | Weekly market size before scaling and airline receipts per carried passenger |
| `utility`, `outside` | Focal utility before frequency and a nonempty array of fixed competing utilities |

Rail legs enter the fare and travel time used to compute utility. They have no aircraft variables. For an air–rail path, list only its flight in `air` and retain the full trip endpoints in `od`. The converter excludes rail receipts from airline revenue.

## Equation map

| Manuscript | Implementation |
| --- | --- |
| (1)–(8) | [model.build](../airrail/model.py) selects one service level at each active transfer airport, links candidate itineraries and flights, and marks markets covered |
| (9)–(17) | Fleet balance by type, activation, minimum leg frequency and frequency bounds |
| (18)–(19), (37)–(39) | [choice.offset and share_cap](../airrail/choice.py) or the native exponential formulation in [solve.gurobi](../airrail/solve.py) |
| (23)–(24) | Per-leg load limits and profit coefficients in the shared model |
| Section 5 | [choice.envelope](../airrail/choice.py) constructs tangent and secant bounds for both logarithms |

Let `v` be the smallest frequency across the itinerary's flight legs. Set `d = utility + beta * v - logsumexp(outside)`. The MNL cap is `expit(d)`. In native Gurobi, impose `e = exp(d)` and `share * (1 + e) <= e`. Normalizing by the outside attraction avoids multiplying tiny exponentials by large passenger counts.

The default MILP evaluates the cap at each possible positive integer frequency. At most one indicator is active per itinerary. The weighted sum of these indicators gives the frequency and their weighted share caps bound the passenger share. All indicators are zero when service is absent. This is exact for M under the bounded integer frequency assumption. More frequency levels increase model size.

For MC and MR, split the logit into `log(a) - log(1-a)`. MC uses tangents for the first term and secants for the second. MR reverses the roles. Merge the breakpoints, invert the monotone piecewise linear function, then evaluate at each feasible frequency. The finite domain starts at 1e-6 and ends at 1−1e-6. Outside it, one-sided caps preserve the bound direction. This projection avoids the original interpolation binaries for every segment. Model sizes and timing differ from the manuscript.

The solver checks matrix residuals, integer decisions, path frequencies, share bounds, leg capacity and objective accounting. Revenue uses shares clipped to the selected method's cap after checking feasibility. The JSON records the numerical adjustment. An MR solution may exceed the exact MNL cap by design.
