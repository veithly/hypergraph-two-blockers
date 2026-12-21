# Two blockers for triples

Given a finite collection of three-element sets, find a set of at most two
vertices that meets every triple. If there is no such set, return a small
certificate that you can verify independently. This is a standalone Python
3.9+ example. No installation, packages, or network access are needed.

## Run

From this directory:

```sh
python3 two_blockers.py solve examples/blocker.json
python3 two_blockers.py solve examples/impossible.json > certificate.json
python3 two_blockers.py verify examples/impossible.json certificate.json
python3 -B -m unittest discover -s tests -v
```

Inputs are JSON arrays of triples, such as `[[0,1,2],[2,3,4],[0,3,5]]`.
Labels are non-negative integers, and each triple must have three distinct
labels. Triple labels may appear in any order; repeated triples are allowed.
Use `-` for standard input. Both arguments to `verify` cannot be `-` at once.
Verification prints `VALID` or `INVALID` and exits 0 or 1 respectively.
Usage or unreadable/malformed input errors exit 2. Finding an impossibility
certificate is a successful computation, so `solve` exits 0 in either case.

## Output and why it works

* A blocker certificate has `"kind": "blocker"` and an ascending
  `"vertices"` array of length 0, 1, or 2. Zero is the optimum size for an
  empty input. The solver otherwise returns the smallest valid size, breaking
  ties lexicographically among equal-size sorted blockers.
* An impossibility certificate has `"kind": "impossible"`, the sorted first
  triple `"root"`, and three entries in `"branches"`, one for each
  root vertex in ascending order. For root vertex `x`, the entry's sorted
  `"edge"` is a triple avoiding `x`. Its three `"misses"` are sorted
  triples avoiding both `x` and the corresponding vertex of `"edge"`.
  All certificate triples must occur in the input. The certificate refers to
  at most 13 distinct triples (one root, three branches and nine leaves).

A nonempty instance forces every blocker to pick some `x` from the first
triple. If all triples contain `x`, it alone works. Otherwise consider the
first triple avoiding `x`. Any second vertex must be one of that triple's
three vertices. A triple avoiding a candidate pair disproves that pair. If
all nine pairs are disproved and no root vertex works alone, no allowed
blocker remains. A possible pair is never missed: it has a member in the
root, and, for that choice of first member, the other member must be in the
first avoiding triple. No earlier triple can disprove this pair because all
earlier triples contain the first member.

The Python APIs `solve(iterable_of_triples)` and
`verify(iterable_of_triples, certificate)` each take a single pass, with
constant numbers of vertex comparisons per edge and constant auxiliary
storage in vertex labels. This is linear time in the number of triples
apart from reading and comparing their integer labels. The CLI's ordinary
JSON parser loads the full input into memory; pass an iterator directly to
the Python functions for streaming. Output is deterministic for an ordered
edge input. Reordering edges may change a valid impossibility certificate,
but not the classification or selected optimal blocker.

The tests use an independent brute-force reference for all 1,024
hypergraphs on five labeled vertices, plus 2,000 seeded random cases.
They also check all branches independently, verify malformed and altered
certificates, and exercise both CLI commands.

MIT licensed. See [LICENSE](LICENSE).
