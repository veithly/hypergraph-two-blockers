import copy
import itertools
import json
import random
import subprocess
import sys
import unittest
from pathlib import Path

from two_blockers import solve, verify

ROOT = Path(__file__).resolve().parents[1]
SET_OF_TRIPLES = list(itertools.combinations(range(5), 3))


def anywhere_oracle(edges):
    """Independent baseline: enumerate every 0-, 1-, and 2-vertex subset."""
    edge_sets = [set(edge) for edge in edges]
    vertices = sorted({x for e in edge_sets for x in e})
    for size in range(3):
        for candidate in itertools.combinations(vertices, size):
            if all(set(candidate) & e for e in edge_sets):
                return candidate
    return None


def independent_branch_check(edges, certificate):
    actual = {frozenset(e) for e in edges}
    root = certificate["root"]
    nodes = 1
    assert len(root) == len(set(root)) == 3 and frozenset(root) in actual
    assert len(certificate["branches"]) == 3
    for x, branch in zip(root, certificate["branches"]):
        second = branch["edge"]
        nodes += 1
        assert len(second) == len(set(second)) == 3 and frozenset(second) in actual
        assert x not in second and len(branch["misses"]) == 3
        for y, leaf in zip(second, branch["misses"]):
            nodes += 1
            assert len(leaf) == len(set(leaf)) == 3 and frozenset(leaf) in actual
            assert {x, y}.isdisjoint(leaf)
    assert nodes == 13


class CertificateTests(unittest.TestCase):
    def check_oracle(self, edges):
        expected = anywhere_oracle(edges)
        actual = solve(iter(edges))
        self.assertTrue(verify(iter(edges), actual))
        self.assertEqual(actual, solve(edges))
        if expected is None:
            self.assertEqual("impossible", actual["kind"])
            independent_branch_check(edges, actual)
        else:
            self.assertEqual(
                {"kind": "blocker", "vertices": list(expected)}, actual
            )

    def test_exhaustive_1024(self):
        for mask in range(1 << len(SET_OF_TRIPLES)):
            edges = [edge for j, edge in enumerate(SET_OF_TRIPLES) if mask >> j & 1]
            self.check_oracle(edges)

    def test_randomized_2000(self):
        rng = random.Random(487113)
        for turn in range(2000):
            universe = rng.sample(range(10_000), rng.randrange(3, 26))
            first = rng.choice(universe)
            second = rng.choice([x for x in universe if x != first])
            edges = []
            for _ in range(rng.randrange(0, 46)):
                mode = turn % 4
                if edges and rng.randrange(6) == 0:
                    edge = list(rng.choice(edges))
                elif mode in (1, 2):
                    anchor = first if mode == 1 else rng.choice((first, second))
                    edge = [anchor] + rng.sample([x for x in universe if x != anchor], 2)
                else:
                    edge = rng.sample(universe, 3)
                rng.shuffle(edge)
                edges.append(edge)
            rng.shuffle(edges)
            self.check_oracle(edges)

    def test_boundary_cases_and_wide_vertices(self):
        self.assertEqual({"kind": "blocker", "vertices": []}, solve([]))
        self.check_oracle([(3, 2, 1), (2, 3, 1)])
        self.check_oracle([(0, 2, 4), (2, 8, 9), (0, 3, 5)])
        self.check_oracle([(2**300, 11, 10), (2**300, 13, 12)])
        self.check_oracle([(0, 1, 2), (3, 4, 5), (6, 7, 8)])

    def test_bad_certificates(self):
        edges = [(0, 1, 2), (3, 4, 5), (6, 7, 8)]
        cert = solve(edges)
        for bad in (None, [], {}, {"kind": "blocker", "vertices": [False]},
                    {"kind": "blocker", "vertices": [2, 3]}, {"kind": "blocker", "vertices": [0, 0]},
                    {"kind": "blocker", "vertices": [0, 1, 2]}):
            self.assertFalse(verify(edges, bad))
        unknown_edge = copy.deepcopy(cert)
        unknown_edge["branches"][0]["misses"][0] = [60, 70, 80]
        self.assertFalse(verify(edges, unknown_edge))
        wrong_leaf = copy.deepcopy(cert)
        wrong_leaf["branches"][0]["misses"][0] = [0, 1, 2]
        self.assertFalse(verify(edges, wrong_leaf))
        missing_branch = copy.deepcopy(cert)
        missing_branch["branches"].pop()
        self.assertFalse(verify(edges, missing_branch))
        self.assertFalse(verify(edges, dict(cert, undisclosed="field")))
        self.assertFalse(verify(edges[:2], cert))

    def test_one_shot_stream(self):
        class OneShot:
            called = False

            def __iter__(self):
                if self.called:
                    raise AssertionError("iterator reused")
                self.called = True
                yield from ((2, i + 3, i + 4) for i in range(50_000))

        cert = solve(OneShot())
        self.assertEqual({"kind": "blocker", "vertices": [2]}, cert)
        self.assertTrue(verify(OneShot(), cert))

    def test_invalid_edges_are_not_silently_skipped(self):
        for value in ([1, 2], [1, 2, 2], [-1, 2, 3], [False, 2, 3],
                      [None, 2, 3], [1.0, 2, 3], [1, 2, 3, 4],
                      "123", b"123", {1: 0, 2: 0, 3: 0}, 7):
            with self.assertRaisesRegex(ValueError, "edge 4"):
                solve([(0, 1, 2), (3, 4, 5), (6, 7, 8), value])
            with self.assertRaisesRegex(ValueError, "edge 1"):
                verify([value], {"kind": "blocker", "vertices": [1]})


class CLITests(unittest.TestCase):
    def cli(self, *args, stdin=None):
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "two_blockers.py"), *args],
            input=stdin, text=True, capture_output=True, check=False,
        )

    def test_both_documented_examples(self):
        for demo, kind in (("blocker", "blocker"), ("impossible", "impossible")):
            path = str(ROOT / "examples" / (demo + ".json"))
            solved = self.cli("solve", path)
            self.assertEqual(0, solved.returncode, solved.stderr)
            self.assertEqual(kind, json.loads(solved.stdout)["kind"])
            checked = self.cli("verify", path, "-", stdin=solved.stdout)
            self.assertEqual((0, "VALID\n"), (checked.returncode, checked.stdout))

    def test_stdin_invalid_and_exit_codes(self):
        solved = self.cli("solve", "-", stdin="[]")
        self.assertEqual({"kind": "blocker", "vertices": []}, json.loads(solved.stdout))
        invalid = self.cli("verify", str(ROOT / "examples" / "impossible.json"), "-",
                           stdin='{"kind":"blocker","vertices":[0,1]}')
        self.assertEqual((1, "INVALID\n"), (invalid.returncode, invalid.stdout))
        for raw in ("{not json}", "{}", "[[0,1,1]]", "[[0,1,true]]"):
            bad = self.cli("solve", "-", stdin=raw)
            self.assertEqual(2, bad.returncode)
            self.assertTrue(bad.stderr.startswith("error: "), bad.stderr)
        both_stdin = self.cli("verify", "-", "-", stdin="[]")
        self.assertEqual(2, both_stdin.returncode)


if __name__ == "__main__":
    unittest.main()
