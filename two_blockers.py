"""Find or refute a blocker of size at most two in a finite set of triples."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

Edge = tuple[int, int, int]


def _vertex(value: object) -> bool:
    # bool is an int subclass but not a vertex label in this format.
    return type(value) is int and value >= 0


def _edge(raw: Iterable[int]) -> Edge:
    if isinstance(raw, (str, bytes, bytearray, dict)):
        raise ValueError("expected a triple of distinct non-negative integers")
    try:
        a, b, c = raw
    except (TypeError, ValueError) as exc:
        raise ValueError("expected a triple of distinct non-negative integers") from exc
    if not all(map(_vertex, (a, b, c))) or a == b or a == c or b == c:
        raise ValueError("expected a triple of distinct non-negative integers")
    a, b, c = sorted((a, b, c))
    return a, b, c


def _edges(triples: Iterable[Iterable[int]]) -> Iterator[Edge]:
    for number, raw in enumerate(triples, 1):
        try:
            yield _edge(raw)
        except ValueError as exc:
            raise ValueError(f"edge {number}: {exc}") from exc


@dataclass
class _Branch:
    avoid_first: Edge | None = None
    misses: dict[int, Edge] = field(default_factory=dict)


def solve(triples: Iterable[Iterable[int]]) -> dict:
    """Return a JSON-compatible blocker or impossibility certificate.

    An empty input gives an empty blocker. Vertices in every edge are sorted,
    the edge sequence breaks ties, and duplicated edges do not alter validity.
    The input iterable is consumed once, including validation of its last edge.
    """
    edges = _edges(triples)
    root = next(edges, None)
    if root is None:
        return {"kind": "blocker", "vertices": []}
    states = [_Branch() for _ in root]
    for edge in edges:
        for x, state in zip(root, states):
            if x in edge:
                continue
            if state.avoid_first is None:
                state.avoid_first = edge
            elif len(state.misses) < 3:
                for y in state.avoid_first:
                    if y not in edge and y not in state.misses:
                        state.misses[y] = edge

    winners = []
    for x, state in zip(root, states):
        if state.avoid_first is None:
            winners.append((x,))
        else:
            winners.extend(
                tuple(sorted((x, y)))
                for y in state.avoid_first
                if y not in state.misses
            )
    if winners:
        best = min(winners, key=lambda vertices: (len(vertices), vertices))
        return {"kind": "blocker", "vertices": list(best)}
    return {
        "kind": "impossible",
        "root": list(root),
        "branches": [
            {
                "edge": list(state.avoid_first),
                "misses": [list(state.misses[y]) for y in state.avoid_first],
            }
            for state in states
        ],
    }


def _ordered_edge(raw: object) -> Edge:
    if not isinstance(raw, list):
        raise ValueError("certificate triple must be a JSON-style list")
    edge = _edge(raw)
    if raw != list(edge):
        raise ValueError("certificate triple must be in ascending order")
    return edge


def _required_edges(certificate: dict) -> set[Edge]:
    if set(certificate) != {"kind", "root", "branches"}:
        raise ValueError("unexpected fields")
    root = _ordered_edge(certificate["root"])
    branches = certificate["branches"]
    if not isinstance(branches, list) or len(branches) != 3:
        raise ValueError("expected exactly three branches")
    required = {root}
    for x, branch in zip(root, branches):
        if not isinstance(branch, dict) or set(branch) != {"edge", "misses"}:
            raise ValueError("invalid branch record")
        second = _ordered_edge(branch["edge"])
        misses = branch["misses"]
        if x in second or not isinstance(misses, list) or len(misses) != 3:
            raise ValueError("invalid second edge or branch size")
        required.add(second)
        for y, raw in zip(second, misses):
            third = _ordered_edge(raw)
            if x in third or y in third:
                raise ValueError("leaf edge must avoid both branch vertices")
            required.add(third)
    return required


def verify(triples: Iterable[Iterable[int]], certificate: object) -> bool:
    """Check a certificate directly without calling solve.

    Malformed or incorrect certificates return False. Malformed input edges
    raise ValueError when encountered, just as in solve.
    """
    if not isinstance(certificate, dict):
        return False
    kind = certificate.get("kind")
    if kind == "blocker":
        vertices = certificate.get("vertices")
        if (
            set(certificate) != {"kind", "vertices"}
            or not isinstance(vertices, list)
            or len(vertices) > 2
            or not all(map(_vertex, vertices))
            or vertices != sorted(set(vertices))
        ):
            return False
        valid = True
        for edge in _edges(triples):
            if not any(x in edge for x in vertices):
                valid = False
        return valid
    if kind == "impossible":
        try:
            missing = _required_edges(certificate)
        except ValueError:
            return False
        for edge in _edges(triples):
            missing.discard(edge)
        return not missing
    return False


def _read_json(path: str) -> object:
    if path == "-":
        return json.load(sys.stdin)
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    solve_command = commands.add_parser("solve", help="produce a certificate")
    verify_command = commands.add_parser("verify", help="check a certificate")
    for command in (solve_command, verify_command):
        command.add_argument("input", help="JSON array of triples; '-' reads stdin")
    verify_command.add_argument("certificate", help="JSON certificate; '-' reads stdin")
    args = parser.parse_args(argv)
    try:
        if args.command == "verify" and args.input == args.certificate == "-":
            raise ValueError("input and certificate cannot both come from stdin")
        triples = _read_json(args.input)
        if not isinstance(triples, list) or any(not isinstance(row, list) for row in triples):
            raise ValueError("input must be a JSON array of three-element arrays")
        if args.command == "solve":
            print(json.dumps(solve(triples), indent=2))
            return 0
        valid = verify(triples, _read_json(args.certificate))
        print("VALID" if valid else "INVALID")
        return 0 if valid else 1
    except (OSError, ValueError, RecursionError) as exc:
        parser.exit(2, f"error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
