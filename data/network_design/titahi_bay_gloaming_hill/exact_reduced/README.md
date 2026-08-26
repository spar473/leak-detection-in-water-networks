# exact_reduced (placeholder - not generated)

Reserved for the analytically safe hydraulic simplification of `../parent/`:
degree-2 series contraction (`r_eq = sum r_j`), true parallel equivalence
(`r_eq = (sum r_j^(-1/n))^(-n)`, `n = 1.852`) and trivial hydraulically inactive
dead-end removal.

Nothing has been generated here, and none of those operations is implemented.
They require parent demand, sensor and leak-candidate roles to be designed
first, because a node cannot be declared exact-reduction eligible on
`degree == 2` alone. `../parent/parent_node_roles.csv` currently records every
node as `hydraulic_reduction_eligibility = undetermined_parent_roles_not_yet_defined`.
