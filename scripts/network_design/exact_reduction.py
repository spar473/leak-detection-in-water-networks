"""Analytically exact hydraulic reduction of the canonical parent network.

This module implements only reduction operations that leave the steady-state
solution of the retained nodes *mathematically unchanged* under the project's
passive Hazen-Williams model

    dh = r * |Q|**n * sign(Q),      n = 1.852

There is deliberately no skeletonisation, no representative-diameter averaging
and no engineering approximation anywhere in this file.

Four exact operations are implemented:

``prune_dead_end``
    An unprotected junction with exactly one incident edge and zero
    experimental consumption demand must, by continuity, carry zero flow in
    that edge. The node and the edge can be deleted without changing any
    other head or flow.

``contract_series``
    An unprotected, zero-demand junction ``X`` with exactly two incident
    edges carries the same flow in both (continuity). The two head losses add,
    so ``A - e1 - X - e2 - B`` is exactly reproduced by one edge with
    ``r_eq = r1 + r2``.

``merge_parallel``
    Two or more edges sharing the same retained endpoint pair see a common
    head difference, so their flows add at a common ``|dh|``:
    ``r_eq = (sum_j r_j ** (-1/n)) ** (-n)``.

    NOTE: this handles parallelism *created by the reduction framework*. It is
    a different concept from the three original GIS parallel record bundles in
    the canonical parent, which stay collapsed to one solver-facing
    representative each and are never activated here. See
    ``REDUCTION_CREATED_PARALLEL_NOTE``.

``remove_inert_self_loop``
    A closed branch that contracts back onto the node it left has zero
    endpoint head difference. Because every interior node is unprotected and
    zero-demand and every member is a passive resistance, the unique
    steady-state branch flow is zero, so the loop can be deleted exactly.

All four are applied to a fixed point under a deterministic ordering, and
every operation is logged with the reason that made it valid.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from typing import Iterable, Sequence

#: Hazen-Williams exponent. Kept equal to ``core.hydraulics.HeadLossModel.ALPHA``;
#: :func:`assert_matches_solver_exponent` enforces that at runtime.
HAZEN_WILLIAMS_N = 1.852

REDUCTION_CREATED_PARALLEL_NOTE = (
    "reduction_created_parallel: two or more hydraulic edges came to share one "
    "retained endpoint pair as a RESULT of exact series contraction in a loopy "
    "graph. The solver-facing canonical parent is a simple graph, so any such "
    "pair is provably created by this framework. This is NOT the original GIS "
    "parallel-record semantics: the three original parallel bundles remain "
    "collapsed to a single hydraulic representative each and are never "
    "activated by exact reduction."
)

ELIGIBILITY_PROTECTED = "protected"
ELIGIBILITY_DEGREE_1 = "zero_demand_degree_1_candidate"
ELIGIBILITY_DEGREE_2 = "zero_demand_degree_2_candidate"
ELIGIBILITY_DEGREE_3_PLUS = "junction_degree_3_plus"
ELIGIBILITY_OTHER = "other_not_eligible"

OP_PRUNE_DEAD_END = "prune_dead_end"
OP_CONTRACT_SERIES = "contract_series"
OP_MERGE_PARALLEL = "merge_parallel"
OP_REMOVE_INERT_SELF_LOOP = "remove_inert_self_loop"
OP_RETAIN_UNCERTAIN_SELF_LOOP = "retain_uncertain_self_loop"


def assert_matches_solver_exponent() -> None:
    """Fail loudly if the solver's Hazen-Williams exponent ever moves."""
    from core.hydraulics import HeadLossModel  # imported lazily; solver path

    if float(HeadLossModel.ALPHA) != HAZEN_WILLIAMS_N:
        raise AssertionError(
            "exact reduction assumes n = "
            f"{HAZEN_WILLIAMS_N} but the solver uses {HeadLossModel.ALPHA}"
        )


# ---------------------------------------------------------------------------
# provenance tree
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Provenance:
    """Lossless record of which parent pipes an exact-reduced edge represents.

    The tree is oriented: it describes the edge traversed from endpoint ``a``
    to endpoint ``b``. ``orient`` on a leaf says whether that parent pipe is
    traversed along (+1) or against (-1) its own ``from -> to`` direction, so
    parent pipe flows can be reconstructed with the correct sign.
    """

    op: str  # "parent_pipe" | "series" | "parallel"
    r: float
    parent_pipe_id: str | None = None
    orient: int = 1
    via_parent_node_ids: tuple[str, ...] = ()
    members: tuple["Provenance", ...] = ()
    length_m: float = 0.0

    # -- construction -------------------------------------------------------

    @staticmethod
    def leaf(parent_pipe_id: str, r: float, length_m: float, orient: int = 1) -> "Provenance":
        return Provenance(
            op="parent_pipe",
            r=float(r),
            parent_pipe_id=str(parent_pipe_id),
            orient=int(orient),
            length_m=float(length_m),
        )

    @staticmethod
    def series(members: Sequence["Provenance"], via_parent_node_ids: Sequence[str]) -> "Provenance":
        # Flatten nested series so a long chain stays one ordered path.
        flat: list[Provenance] = []
        for member in members:
            if member.op == "series":
                flat.extend(member.members)
            else:
                flat.append(member)
        # ``via_parent_node_ids`` holds the joining node(s) between the supplied
        # members; interior nodes of nested series are spliced back in order.
        ordered_via = _series_via_order(members, via_parent_node_ids)
        return Provenance(
            op="series",
            r=sum(m.r for m in flat),
            members=tuple(flat),
            via_parent_node_ids=tuple(ordered_via),
            length_m=sum(m.length_m for m in flat),
        )

    @staticmethod
    def parallel(members: Sequence["Provenance"]) -> "Provenance":
        flat: list[Provenance] = []
        for member in members:
            if member.op == "parallel":
                flat.extend(member.members)
            else:
                flat.append(member)
        flat = sorted(flat, key=lambda m: m.sort_key())
        return Provenance(
            op="parallel",
            r=parallel_resistance([m.r for m in flat]),
            members=tuple(flat),
            length_m=sum(m.length_m for m in flat),
        )

    # -- orientation --------------------------------------------------------

    def reversed_(self) -> "Provenance":
        """Return this provenance traversed from ``b`` to ``a``."""
        if self.op == "parent_pipe":
            return replace(self, orient=-self.orient)
        if self.op == "series":
            return replace(
                self,
                members=tuple(m.reversed_() for m in reversed(self.members)),
                via_parent_node_ids=tuple(reversed(self.via_parent_node_ids)),
            )
        return replace(self, members=tuple(m.reversed_() for m in self.members))

    # -- queries ------------------------------------------------------------

    def leaves(self) -> list["Provenance"]:
        if self.op == "parent_pipe":
            return [self]
        out: list[Provenance] = []
        for member in self.members:
            out.extend(member.leaves())
        return out

    def parent_pipe_ids(self) -> list[str]:
        return [leaf.parent_pipe_id for leaf in self.leaves() if leaf.parent_pipe_id]

    def interior_parent_node_ids(self) -> list[str]:
        """Parent nodes eliminated *inside* this edge, sorted and de-duplicated."""
        seen: set[str] = set()
        stack = [self]
        while stack:
            node = stack.pop()
            seen.update(node.via_parent_node_ids)
            stack.extend(node.members)
        return sorted(seen)

    def operations(self) -> list[str]:
        ops: set[str] = set()
        stack = [self]
        while stack:
            node = stack.pop()
            if node.op in ("series", "parallel"):
                ops.add(node.op)
            stack.extend(node.members)
        return sorted(ops)

    def involves_parallel(self) -> bool:
        return "parallel" in self.operations()

    def branch_length_bounds(self) -> tuple[float, float]:
        """(shortest, longest) physical path length through this edge.

        For a pure series or single-pipe edge both values equal the summed
        physical path length. For a parallel equivalent they bracket the
        contributing branches.
        """
        if self.op == "parent_pipe":
            return (self.length_m, self.length_m)
        bounds = [m.branch_length_bounds() for m in self.members]
        if self.op == "series":
            return (sum(b[0] for b in bounds), sum(b[1] for b in bounds))
        return (min(b[0] for b in bounds), max(b[1] for b in bounds))

    def expression(self) -> str:
        """Compact lossless structure string, e.g. ``(PP1|PP2)+PP3``."""
        if self.op == "parent_pipe":
            return str(self.parent_pipe_id)
        parts = []
        for member in self.members:
            text = member.expression()
            if member.op in ("series", "parallel") and member.op != self.op:
                text = f"({text})"
            parts.append(text)
        return ("|" if self.op == "series" else "+").join(parts)

    def sort_key(self) -> tuple:
        return (self.op, tuple(sorted(self.parent_pipe_ids())), round(self.r, 12))

    def to_dict(self) -> dict:
        out: dict = {"op": self.op, "r": self.r, "length_m": self.length_m}
        if self.op == "parent_pipe":
            out["parent_pipe_id"] = self.parent_pipe_id
            out["orient"] = self.orient
        else:
            if self.via_parent_node_ids:
                out["via_parent_node_ids"] = list(self.via_parent_node_ids)
            out["members"] = [m.to_dict() for m in self.members]
        return out


def _series_via_order(members: Sequence[Provenance], joins: Sequence[str]) -> list[str]:
    """Interior nodes of a series path, in traversal order."""
    ordered: list[str] = []
    for position, member in enumerate(members):
        if member.op == "series":
            ordered.extend(member.via_parent_node_ids)
        if position < len(joins):
            ordered.append(joins[position])
    return ordered


# ---------------------------------------------------------------------------
# resistance algebra
# ---------------------------------------------------------------------------


def series_resistance(resistances: Iterable[float]) -> float:
    """Exact series equivalent: ``r_eq = sum(r_i)``."""
    return float(sum(float(r) for r in resistances))


def parallel_resistance(resistances: Iterable[float], n: float = HAZEN_WILLIAMS_N) -> float:
    """Exact parallel equivalent: ``r_eq = (sum_j r_j ** (-1/n)) ** (-n)``."""
    values = [float(r) for r in resistances]
    if not values:
        raise ValueError("parallel_resistance requires at least one resistance")
    if any(r <= 0.0 for r in values):
        raise ValueError("parallel_resistance requires strictly positive resistances")
    if len(values) == 1:
        return values[0]
    total = sum(r ** (-1.0 / n) for r in values)
    return float(total ** (-n))


def head_loss(q: float, r: float, n: float = HAZEN_WILLIAMS_N) -> float:
    """``dh = r * |q|**n * sign(q)``."""
    sign = 0.0 if q == 0 else (1.0 if q > 0 else -1.0)
    return float(r * abs(q) ** n * sign)


def flow_from_head_loss(dh: float, r: float, n: float = HAZEN_WILLIAMS_N) -> float:
    """Inverse of :func:`head_loss`."""
    sign = 0.0 if dh == 0 else (1.0 if dh > 0 else -1.0)
    return float(sign * (abs(dh) / r) ** (1.0 / n))


def expand_flows(prov: Provenance, q: float, n: float = HAZEN_WILLIAMS_N) -> dict[str, float]:
    """Distribute a reduced-edge flow back onto its contributing parent pipes.

    Returns ``{parent_pipe_id: signed flow in that pipe's own from->to sense}``.

    Series members all carry ``q``; parallel branches split at a common head
    difference. This is the reconstruction used to validate flow equivalence
    against the parent solution.
    """
    if prov.op == "parent_pipe":
        return {str(prov.parent_pipe_id): q * prov.orient}
    out: dict[str, float] = {}
    if prov.op == "series":
        for member in prov.members:
            out.update(expand_flows(member, q, n=n))
        return out
    dh = head_loss(q, prov.r, n=n)
    for member in prov.members:
        out.update(expand_flows(member, flow_from_head_loss(dh, member.r, n=n), n=n))
    return out


# ---------------------------------------------------------------------------
# working graph
# ---------------------------------------------------------------------------


@dataclass
class WorkEdge:
    uid: int
    a: str
    b: str
    prov: Provenance

    @property
    def r(self) -> float:
        return self.prov.r

    def key(self) -> tuple[str, str]:
        return (self.a, self.b) if self.a <= self.b else (self.b, self.a)

    def oriented_from(self, node: str) -> Provenance:
        """Provenance traversed starting at ``node``."""
        if node == self.a:
            return self.prov
        if node == self.b:
            return self.prov.reversed_()
        raise ValueError(f"{node} is not an endpoint of edge {self.uid}")

    def other(self, node: str) -> str:
        if node == self.a:
            return self.b
        if node == self.b:
            return self.a
        raise ValueError(f"{node} is not an endpoint of edge {self.uid}")


@dataclass
class ExactReductionResult:
    nodes: list[str]
    edges: list[WorkEdge]
    operations: list[dict]
    removed_nodes: dict[str, str]  # parent_node_id -> operation that removed it
    removed_parent_pipe_ids: dict[str, str]  # parent_pipe_id -> removal reason
    initial_eligibility: dict[str, str]
    final_node_status: dict[str, str]
    counts: dict = field(default_factory=dict)


class ExactReducer:
    """Deterministic fixed-point application of the four exact operations."""

    def __init__(
        self,
        node_ids: Sequence[str],
        pipes: Sequence[dict],
        protected: set[str],
        demand_m3s: dict[str, float],
        n: float = HAZEN_WILLIAMS_N,
    ) -> None:
        """
        Args:
            node_ids: every canonical parent node id.
            pipes: dicts with ``parent_pipe_id``, ``from_parent_node_id``,
                ``to_parent_node_id``, ``r`` and ``length_m``.
            protected: parent node ids that may never be removed or merged.
            demand_m3s: experimental consumption demand per node. Any node with
                a nonzero value is treated as demand-bearing regardless of its
                protection flags.
        """
        self.n = float(n)
        self.protected = set(protected)
        self.demand = {str(k): float(v) for k, v in demand_m3s.items()}
        self.alive_nodes: set[str] = set(node_ids)
        self.edges: dict[int, WorkEdge] = {}
        self.incident: dict[str, set[int]] = {node: set() for node in node_ids}
        self._next_uid = 0
        self.retained_self_loop_uids: set[int] = set()

        for pipe in sorted(pipes, key=lambda p: str(p["parent_pipe_id"])):
            a = str(pipe["from_parent_node_id"])
            b = str(pipe["to_parent_node_id"])
            if a == b:
                raise ValueError(
                    f"{pipe['parent_pipe_id']}: the solver-facing parent must be simple; "
                    "a self-loop in the input would break the reduction-created-loop proof"
                )
            prov = Provenance.leaf(
                str(pipe["parent_pipe_id"]), float(pipe["r"]), float(pipe["length_m"])
            )
            self._add_edge(a, b, prov)

        seen_pairs: dict[tuple[str, str], str] = {}
        for edge in self.edges.values():
            if edge.key() in seen_pairs:
                raise ValueError(
                    f"the solver-facing parent must be simple, but {edge.key()} carries "
                    "more than one hydraulic pipe; reduction-created parallelism could no "
                    "longer be distinguished from original GIS parallel bundles"
                )
            seen_pairs[edge.key()] = edge.prov.expression()

        self.operations: list[dict] = []
        self.removed_nodes: dict[str, str] = {}
        self.removed_parent_pipe_ids: dict[str, str] = {}
        self.initial_eligibility = self._classify_all()

    # -- graph primitives ---------------------------------------------------

    def _add_edge(self, a: str, b: str, prov: Provenance) -> WorkEdge:
        uid = self._next_uid
        self._next_uid += 1
        edge = WorkEdge(uid=uid, a=a, b=b, prov=prov)
        self.edges[uid] = edge
        self.incident[a].add(uid)
        self.incident[b].add(uid)
        return edge

    def _drop_edge(self, uid: int) -> WorkEdge:
        edge = self.edges.pop(uid)
        self.incident[edge.a].discard(uid)
        self.incident[edge.b].discard(uid)
        return edge

    def degree(self, node: str) -> int:
        """Edge-endpoint count. A self-loop contributes 2."""
        total = 0
        for uid in self.incident[node]:
            edge = self.edges[uid]
            total += 2 if edge.a == edge.b else 1
        return total

    def consumption_demand(self, node: str) -> float:
        return self.demand.get(node, 0.0)

    def is_removable(self, node: str) -> bool:
        """Never infer removability from degree alone."""
        if node in self.protected:
            return False
        return self.consumption_demand(node) == 0.0

    # -- eligibility --------------------------------------------------------

    def _classify_all(self) -> dict[str, str]:
        return {node: self.classify(node) for node in sorted(self.alive_nodes)}

    def classify(self, node: str) -> str:
        if node in self.protected:
            return ELIGIBILITY_PROTECTED
        if self.consumption_demand(node) != 0.0:
            # Defence in depth: an unprotected demand node would still be
            # ineligible, even though the controlled design has none.
            return ELIGIBILITY_OTHER
        degree = self.degree(node)
        if degree == 1:
            return ELIGIBILITY_DEGREE_1
        if degree == 2:
            return ELIGIBILITY_DEGREE_2
        if degree >= 3:
            return ELIGIBILITY_DEGREE_3_PLUS
        return ELIGIBILITY_OTHER

    # -- operations ---------------------------------------------------------

    def _log(self, **entry) -> None:
        entry["sequence"] = len(self.operations) + 1
        self.operations.append(entry)

    def _find_inert_self_loop(self) -> int | None:
        candidates = [
            uid
            for uid, e in self.edges.items()
            if e.a == e.b and uid not in self.retained_self_loop_uids
        ]
        if not candidates:
            return None
        return min(candidates, key=lambda uid: (self.edges[uid].a, self.edges[uid].prov.expression()))

    def _self_loop_is_provably_inert(self, edge: WorkEdge) -> list[str]:
        """Return the interior nodes that block an inert-loop proof (empty = safe)."""
        return [
            node
            for node in edge.prov.interior_parent_node_ids()
            if node in self.protected or self.consumption_demand(node) != 0.0
        ]

    def _find_dead_end(self) -> str | None:
        best = None
        for node in self.alive_nodes:
            if not self.is_removable(node):
                continue
            uids = self.incident[node]
            if len(uids) != 1:
                continue
            uid = next(iter(uids))
            if self.edges[uid].a == self.edges[uid].b:
                continue  # a self-loop, handled by its own operation
            if best is None or node < best:
                best = node
        return best

    def _find_parallel_group(self) -> tuple[tuple[str, str], list[int]] | None:
        groups: dict[tuple[str, str], list[int]] = {}
        for uid, edge in self.edges.items():
            if edge.a == edge.b:
                continue
            groups.setdefault(edge.key(), []).append(uid)
        multi = {k: sorted(v) for k, v in groups.items() if len(v) > 1}
        if not multi:
            return None
        key = min(multi)
        return key, multi[key]

    def _find_series(self) -> str | None:
        best = None
        for node in self.alive_nodes:
            if not self.is_removable(node):
                continue
            uids = self.incident[node]
            if len(uids) != 2:
                continue
            if any(self.edges[uid].a == self.edges[uid].b for uid in uids):
                continue
            if best is None or node < best:
                best = node
        return best

    def _apply_inert_self_loop(self, uid: int) -> None:
        edge = self.edges[uid]
        interior = edge.prov.interior_parent_node_ids()
        # The loop can only have been built from removable interior nodes and
        # passive resistances; re-establish that explicitly before deleting.
        # Exactness beats size reduction: if the proof cannot be established the
        # loop is kept, not discarded.
        unsafe = self._self_loop_is_provably_inert(edge)
        if unsafe:
            self.retained_self_loop_uids.add(uid)
            self._log(
                operation=OP_RETAIN_UNCERTAIN_SELF_LOOP,
                endpoint_parent_node_id=edge.a,
                blocking_interior_parent_node_ids=unsafe,
                retained_parent_pipe_ids=sorted(edge.prov.parent_pipe_ids()),
                r_retained=edge.r,
                reason=(
                    "self-returning branch could not be proven inert because the listed "
                    "interior nodes are protected or demand-bearing; the loop is retained "
                    "rather than removed"
                ),
            )
            return
        self._drop_edge(uid)
        for pipe_id in edge.prov.parent_pipe_ids():
            self.removed_parent_pipe_ids[pipe_id] = OP_REMOVE_INERT_SELF_LOOP
        self._log(
            operation=OP_REMOVE_INERT_SELF_LOOP,
            endpoint_parent_node_id=edge.a,
            removed_parent_pipe_ids=sorted(edge.prov.parent_pipe_ids()),
            interior_parent_node_ids=interior,
            r_removed=edge.r,
            reason=(
                "closed branch returns to its own endpoint, so its endpoint head "
                "difference is identically zero; every interior node is unprotected "
                "with zero experimental demand and every member is a passive "
                "Hazen-Williams resistance, so the unique steady-state branch flow "
                "is zero and deletion is exact"
            ),
        )

    def _apply_dead_end(self, node: str) -> None:
        uid = next(iter(self.incident[node]))
        edge = self._drop_edge(uid)
        neighbour = edge.other(node)
        self.alive_nodes.discard(node)
        self.incident.pop(node, None)
        self.removed_nodes[node] = OP_PRUNE_DEAD_END
        for pipe_id in edge.prov.parent_pipe_ids():
            self.removed_parent_pipe_ids[pipe_id] = OP_PRUNE_DEAD_END
        self._log(
            operation=OP_PRUNE_DEAD_END,
            removed_parent_node_id=node,
            retained_neighbour_parent_node_id=neighbour,
            removed_parent_pipe_ids=sorted(edge.prov.parent_pipe_ids()),
            interior_parent_node_ids=edge.prov.interior_parent_node_ids(),
            r_removed=edge.r,
            reason=(
                "unprotected degree-1 junction with zero experimental consumption "
                "demand: continuity forces zero steady-state flow in its only "
                "incident edge under the passive model, so the leaf carries no flow "
                "and its removal changes no retained head"
            ),
        )

    def _apply_parallel(self, key: tuple[str, str], uids: list[int]) -> None:
        a, b = key
        members = []
        contributing = []
        for uid in uids:
            edge = self.edges[uid]
            members.append(edge.oriented_from(a))
            contributing.append(
                {
                    "r": edge.r,
                    "parent_pipe_ids": sorted(edge.prov.parent_pipe_ids()),
                    "structure": edge.prov.expression(),
                }
            )
        for uid in uids:
            self._drop_edge(uid)
        prov = Provenance.parallel(members)
        new_edge = self._add_edge(a, b, prov)
        self._log(
            operation=OP_MERGE_PARALLEL,
            endpoint_parent_node_ids=[a, b],
            branch_count=len(uids),
            branch_resistances=[m["r"] for m in contributing],
            contributing_branches=contributing,
            r_eq=prov.r,
            formula="r_eq = (sum_j r_j ** (-1/n)) ** (-n)",
            n=self.n,
            created_edge_uid=new_edge.uid,
            classification="reduction_created_parallel",
            note=REDUCTION_CREATED_PARALLEL_NOTE,
            reason=(
                "two or more hydraulic edges share one retained endpoint pair and "
                "therefore see a common head difference; their flows add at that "
                "common dh, which is exactly the parallel resistance law"
            ),
        )

    def _apply_series(self, node: str) -> None:
        uid1, uid2 = sorted(self.incident[node])
        edge1, edge2 = self.edges[uid1], self.edges[uid2]
        a = edge1.other(node)
        b = edge2.other(node)
        # Traverse a -> node -> b.
        prov_a = edge1.oriented_from(a)
        prov_b = edge2.oriented_from(node)
        merged = Provenance.series([prov_a, prov_b], [node])
        self._drop_edge(uid1)
        self._drop_edge(uid2)
        self.alive_nodes.discard(node)
        self.incident.pop(node, None)
        self.removed_nodes[node] = OP_CONTRACT_SERIES
        new_edge = self._add_edge(a, b, merged)
        self._log(
            operation=OP_CONTRACT_SERIES,
            removed_parent_node_id=node,
            endpoint_parent_node_ids=[a, b],
            r_inputs=[edge1.r, edge2.r],
            r_eq=merged.r,
            formula="r_eq = r1 + r2",
            n=self.n,
            created_edge_uid=new_edge.uid,
            creates_self_loop=bool(a == b),
            contributing_parent_pipe_ids=sorted(merged.parent_pipe_ids()),
            reason=(
                "unprotected degree-2 junction with zero experimental consumption "
                "demand: continuity forces the same flow in both incident edges, so "
                "the two passive head losses add and one edge with r1 + r2 reproduces "
                "the endpoint head difference exactly for every flow"
            ),
        )

    # -- driver -------------------------------------------------------------

    def run(
        self, max_operations: int = 100_000, stop_after_operations: int | None = None
    ) -> ExactReductionResult:
        """Apply exact operations until no further one is available.

        ``stop_after_operations``, if given, stops after that many operations
        have been applied (for inspecting an intermediate checkpoint) instead
        of running to the fixed point. It does not change what a fixed-point
        run produces: it only adds an earlier exit from the same loop, which
        falls through to the same finalisation below.
        """
        for _ in range(max_operations):
            if stop_after_operations is not None and len(self.operations) >= stop_after_operations:
                break
            uid = self._find_inert_self_loop()
            if uid is not None:
                self._apply_inert_self_loop(uid)
                continue
            node = self._find_dead_end()
            if node is not None:
                self._apply_dead_end(node)
                continue
            group = self._find_parallel_group()
            if group is not None:
                self._apply_parallel(*group)
                continue
            node = self._find_series()
            if node is not None:
                self._apply_series(node)
                continue
            break
        else:  # pragma: no cover - runaway guard
            raise RuntimeError("exact reduction did not reach a fixed point")

        return ExactReductionResult(
            nodes=sorted(self.alive_nodes),
            edges=self._canonical_edges(),
            operations=self.operations,
            removed_nodes=self.removed_nodes,
            removed_parent_pipe_ids=self.removed_parent_pipe_ids,
            initial_eligibility=self.initial_eligibility,
            final_node_status=self.final_node_status(),
            counts=self.counts(),
        )

    def _canonical_edges(self) -> list[WorkEdge]:
        """Orient every surviving edge as ``a <= b`` and sort deterministically."""
        canonical: list[WorkEdge] = []
        for edge in self.edges.values():
            if edge.a <= edge.b:
                canonical.append(edge)
            else:
                canonical.append(
                    WorkEdge(uid=edge.uid, a=edge.b, b=edge.a, prov=edge.prov.reversed_())
                )
        return sorted(canonical, key=lambda e: (e.a, e.b, e.prov.expression()))

    def final_node_status(self) -> dict[str, str]:
        """Why each parent node was, or was not, removed."""
        status: dict[str, str] = {}
        for node, operation in self.removed_nodes.items():
            status[node] = f"removed_by_{operation}"
        for node in sorted(self.alive_nodes):
            if node in self.protected:
                status[node] = "retained_protected"
            elif self.consumption_demand(node) != 0.0:
                status[node] = "retained_demand_bearing"
            else:
                degree = self.degree(node)
                if degree >= 3:
                    status[node] = "retained_unprotected_junction_degree_3_plus"
                else:
                    status[node] = f"retained_unprotected_degree_{degree}_not_reducible"
        return status

    def counts(self) -> dict:
        by_operation: dict[str, int] = {}
        for entry in self.operations:
            by_operation[entry["operation"]] = by_operation.get(entry["operation"], 0) + 1
        return {
            "total_exact_operations": len(self.operations),
            "operations_by_type": dict(sorted(by_operation.items())),
            "nodes_retained": len(self.alive_nodes),
            "edges_retained": len(self.edges),
        }


# ---------------------------------------------------------------------------
# structural diagnostics
# ---------------------------------------------------------------------------


def analyse_inert_appendages(reducer: "ExactReducer") -> dict:
    """Find the parts of the graph that must carry zero flow, before reducing.

    A maximal connected component of *removable* nodes (unprotected, zero
    experimental consumption demand) that touches the rest of the network at a
    single anchor node is an inert appendage: no water can enter or leave it, so
    every pipe inside it and every pipe joining it to the anchor carries exactly
    zero steady-state flow.

    This classification is what distinguishes the two shapes §9 cares about:

    ``dead_end_tree``
        acyclic appendage - removed by iterated :data:`OP_PRUNE_DEAD_END`.

    ``self_returning_loop``
        appendage containing at least one independent cycle, i.e. a degree-2
        chain that returns to the junction it left. Under the deterministic
        ordering used here it is resolved as ``merge_parallel`` followed by
        ``prune_dead_end``, which removes exactly the same pipes as contracting
        it into a self-loop and deleting that loop, and is exact for the same
        reason: zero endpoint head difference across a purely passive branch.

    Components touching two or more anchors are through-paths and are NOT
    inert; they are reported separately and are never pruned.

    NOTE ON SCOPE: this classifies *maximal* components of removable nodes in
    the initial graph. It is therefore a lower bound on the zero-flow pipe set,
    not the whole of it: a component classified ``through_path_not_inert`` can
    still carry dead-end twigs that iterated pruning removes. The authoritative
    zero-flow set is the set of pipes actually removed by
    :data:`OP_PRUNE_DEAD_END` and :data:`OP_REMOVE_INERT_SELF_LOOP`, each of
    which was justified at the moment it was applied. The purpose of this
    function is the dead-end-tree vs self-returning-loop distinction.
    """
    removable = {node for node in reducer.alive_nodes if reducer.is_removable(node)}
    seen: set[str] = set()
    appendages: list[dict] = []
    through: list[dict] = []

    for start in sorted(removable):
        if start in seen:
            continue
        component: set[str] = set()
        stack = [start]
        seen.add(start)
        while stack:
            node = stack.pop()
            component.add(node)
            for uid in reducer.incident[node]:
                other = reducer.edges[uid].other(node)
                if other in removable and other not in seen:
                    seen.add(other)
                    stack.append(other)

        interior_uids: set[int] = set()
        boundary_uids: set[int] = set()
        anchors: set[str] = set()
        for node in component:
            for uid in reducer.incident[node]:
                edge = reducer.edges[uid]
                other = edge.other(node)
                if other in component:
                    interior_uids.add(uid)
                else:
                    boundary_uids.add(uid)
                    anchors.add(other)

        vertices = len(component) + len(anchors)
        edge_count = len(interior_uids) + len(boundary_uids)
        independent_cycles = edge_count - vertices + 1
        pipe_ids = sorted(
            pid
            for uid in interior_uids | boundary_uids
            for pid in reducer.edges[uid].prov.parent_pipe_ids()
        )
        record = {
            "anchor_parent_node_ids": sorted(anchors),
            "member_parent_node_ids": sorted(component),
            "member_count": len(component),
            "pipe_count": edge_count,
            "parent_pipe_ids": pipe_ids,
            "independent_cycles": int(independent_cycles),
        }
        if len(anchors) <= 1:
            record["classification"] = (
                "self_returning_loop" if independent_cycles > 0 else "dead_end_tree"
            )
            record["zero_flow_proof"] = (
                "the component attaches to the rest of the network at "
                f"{len(anchors)} node(s) and contains no experimental demand, so no "
                "water can enter or leave it; every listed pipe carries exactly zero "
                "steady-state flow in every demand state"
            )
            appendages.append(record)
        else:
            record["classification"] = "through_path_not_inert"
            through.append(record)

    return {
        "inert_appendages": appendages,
        "inert_appendage_count": len(appendages),
        "dead_end_tree_count": sum(
            1 for a in appendages if a["classification"] == "dead_end_tree"
        ),
        "self_returning_loop_count": sum(
            1 for a in appendages if a["classification"] == "self_returning_loop"
        ),
        "zero_flow_parent_pipe_ids": sorted(
            {pid for a in appendages for pid in a["parent_pipe_ids"]}
        ),
        "through_path_component_count": len(through),
        "through_path_components": through,
    }


def reduction_summary_json(result: ExactReductionResult) -> str:
    """Deterministic JSON dump of the operation log (used for byte comparison)."""
    return json.dumps(result.operations, indent=2, sort_keys=True)
