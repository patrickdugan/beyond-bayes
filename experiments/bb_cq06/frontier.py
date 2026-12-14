"""BB-CQ-06: exact partition risk and finite-memory certificates."""
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
from itertools import combinations, product
from math import comb, prod
from pathlib import Path
import argparse
import json

PRIORS = (9, 7, 4)
CHANNEL = (19, 13, 3)
PROTOCOL_COMMIT = "35e033e5986f7739f1bf22a3cc127ddb47dce0de"
ROOT = Path(__file__).resolve().parent


def choose(n, k):
    return comb(n, k) if 0 <= k <= n else 0


def convolution(a, b):
    result = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x:
            for j, y in enumerate(b):
                result[i + j] += x * y
    return tuple(result)


def integer_partitions(n, first=1):
    if n == 0:
        yield ()
    for i in range(first, n + 1):
        for rest in integer_partitions(n-i, i):
            yield (i,) + rest


def bins(size, labels):
    """Contiguous, uniformly indexed count bins; all nonempty."""
    labels = min(labels, size+1)
    return tuple(tuple(c for c in range(size+1) if c*labels//(size+1) == i)
                 for i in range(labels))


def block(size, labels):
    return size, bins(size, labels)


def number(value):
    value = Q(value)
    with localcontext() as ctx:
        ctx.prec = 60
        decimal = format(Decimal(value.numerator)/Decimal(value.denominator), ".15f")
    exact = f"{value.numerator:x}/{value.denominator:x}"
    return {"decimal": decimal, "fraction_sha256": sha256(exact.encode()).hexdigest()}


class Model:
    def __init__(self, n, j):
        if type(n) is not int or type(j) is not int or not 2 <= n <= 12 or not 1 <= j < n:
            raise ValueError("require 2 <= n <= 12 and 1 <= j < n")
        self.n, self.j, self.r = n, j, n-j
        self.m = 1 << n
        self.full = (1 << self.m)-1
        self.schedules = tuple(sum(1 << i for i in s) for s in combinations(range(n), self.r))
        self.weights = tuple(tuple(a * t**c * (20-t)**(n-c)
                                   for a, t in zip(PRIORS, CHANNEL)) for c in range(n+1))
        self.norm = tuple(Q(sum(v*v for v in w), sum(w)) for w in self.weights)
        self.normalizer = 20**(n+1) * 2**j * len(self.schedules)
        assert sum(comb(n,c)*sum(w) for c,w in enumerate(self.weights)) == 20**(n+1)
        self.full_brier = 1-sum(comb(n,c)*v for c,v in enumerate(self.norm))/20**(n+1)

    @lru_cache(maxsize=None)
    def histogram_cost(self, hist):
        """Risk contribution for one code cell and one named schedule.

        hist[u] counts old vectors with u surviving ones; q is sufficient for
        the new reports. All weights have the same exact integer denominator.
        """
        if sum(hist) <= 1 or sum(v > 0 for v in hist) <= 1:
            return Q(0)
        loss = Q(0)
        for q in range(self.j+1):
            w = tuple(sum(h*self.weights[u+q][k] for u,h in enumerate(hist))
                      for k in range(3))
            fine = sum(h*self.norm[u+q] for u,h in enumerate(hist))
            coarse = Q(sum(x*x for x in w), sum(w))
            loss += comb(self.j,q)*(fine-coarse)
        assert loss >= 0
        return loss/self.normalizer

    @lru_cache(maxsize=None)
    def cell_cost(self, cell):
        """An arbitrary set of histories encoded as a bitset, small n only."""
        if not 0 <= cell <= self.full:
            raise ValueError("invalid history set")
        if cell.bit_count() <= 1:
            return Q(0)
        members = tuple(x for x in range(self.m) if (cell >> x) & 1)
        histogram_counts = Counter()
        for s in self.schedules:
            hist = [0]*(self.r+1)
            for x in members:
                hist[(x&s).bit_count()] += 1
            histogram_counts[tuple(hist)] += 1
        return sum((c*self.histogram_cost(h) for h,c in histogram_counts.items()), Q(0))

    def partition_cost(self, cells):
        seen = 0
        for c in cells:
            if not c or c & seen or c & ~self.full:
                raise ValueError("partition cells must be nonempty, disjoint and in range")
            seen |= c
        if seen != self.full:
            raise ValueError("incomplete partition")
        return sum((self.cell_cost(c) for c in cells), Q(0))

    @lru_cache(maxsize=None)
    def optimum_cells(self, cell, k):
        """Exactly k nonempty cells; anchor removes label permutation."""
        if not 1 <= k <= cell.bit_count():
            raise ValueError("impossible partition size")
        if k == 1:
            return self.cell_cost(cell), (cell,)
        if k == cell.bit_count():
            return Q(0), tuple(1<<x for x in range(self.m) if (cell>>x)&1)
        anchor = cell & -cell
        other = cell ^ anchor
        subset = other
        best = None
        while True:
            left = subset | anchor
            right = cell ^ left
            if right.bit_count() >= k-1:
                cost, witness = self.optimum_cells(right,k-1)
                candidate = (self.cell_cost(left)+cost,(left,)+witness)
                if best is None or candidate < best:
                    best = candidate
            if subset == 0:
                break
            subset = (subset-1)&other
        assert best is not None
        return best

    def block_cost(self, blocks):
        """Exact aggregation across code cells and schedules by convolution.

        A block's count bin induces a histogram over retained ones. A named
        schedule with r_i retained positions has multiplicity C(size_i,r_i).
        The DP pools identical histograms, not posterior observations.
        """
        if sum(size for size,_ in blocks) != self.n:
            raise ValueError("blocks must cover the old vector")
        states = Counter({(0,(1,)):1})
        for size, groups in blocks:
            options = Counter()
            for r in range(size+1):
                for group in groups:
                    h = tuple(comb(r,u)*sum(choose(size-r,c-u) for c in group)
                              for u in range(r+1))
                    if any(h):
                        options[(r,h)] += comb(size,r)
            next_states = Counter()
            for (r,h),c in states.items():
                for (s,g),d in options.items():
                    if r+s <= self.r:
                        next_states[(r+s,convolution(h,g))] += c*d
            states = next_states
        cells = Counter({h:c for (r,h),c in states.items() if r == self.r})
        assert sum(sum(h)*c for h,c in cells.items()) == self.m*len(self.schedules)
        assert sum(c for h,c in cells.items()) == prod(len(groups) for _,groups in blocks)*len(self.schedules)
        return sum((c*self.histogram_cost(h) for h,c in cells.items()), Q(0))

    def pair_minimum(self):
        """All pair orbits under coordinate permutation, up to swap of pair."""
        pair_cost = {}
        for u in range(self.r+1):
            for v in range(self.r+1):
                h = [0]*(self.r+1)
                h[u] += 1
                h[v] += 1
                pair_cost[u,v] = self.histogram_cost(tuple(h))
        best = None
        orbits = 0
        for a in range(self.n+1):
            for b in range(self.n-a+1):
                for c in range(b,self.n-a-b+1):
                    d = self.n-a-b-c
                    if b+c == 0:
                        continue
                    categories = (a,b,c,d)
                    counts = Counter()
                    for x,y,z,w in product(*(range(i+1) for i in categories)):
                        if x+y+z+w == self.r:
                            counts[z+w,y+w] += prod(comb(i,h) for i,h in zip(categories,(x,y,z,w)))
                    assert sum(counts.values()) == len(self.schedules)
                    risk = sum((m*pair_cost[u,v] for (u,v),m in counts.items()), Q(0))
                    assert risk > 0
                    candidate = (risk,categories)
                    if best is None or candidate < best:
                        best = candidate
                    orbits += 1
        assert best is not None
        return best[0],best[1],orbits

    def structured_candidates(self):
        """Evaluate all declared structured candidate families once."""
        candidates = []
        cache = {}
        def add(family, blocks, detail):
            key = tuple(sorted(blocks))
            if key not in cache:
                cache[key] = self.block_cost(key)
            labels = prod(len(groups) for _,groups in blocks)
            candidates.append((cache[key], labels, family, detail))
        for b in range(self.n+1):
            blocks = (block(1,2),)*b
            if b < self.n:
                blocks += (block(self.n-b,1),)
            add("prefix",blocks,[b])
            add("quantized_count",(block(self.n,1<<b),),[min(1<<b,self.n+1)])
        for sizes in integer_partitions(self.n):
            add("block_counts",tuple(block(s,s+1) for s in sizes),list(sizes))
        if self.n <= 4:
            for b in range(self.n+1):
                cells = {}
                for x in range(self.m):
                    h = sha256(f"20261214:{self.n}:{x}".encode()).digest()
                    label = int.from_bytes(h[:8],"big") % (1<<b)
                    cells[label] = cells.get(label,0) | (1<<x)
                candidates.append((self.partition_cost(tuple(cells.values())),len(cells),
                                   "fixed_hash",[b,20261214]))
        return candidates


def study(n,j):
    model = Model(n,j)
    min_pair,categories,orbits = model.pair_minimum()
    candidates = model.structured_candidates()
    one_cell = min(c[0] for c in candidates if c[1] == 1)
    rows = []
    prev = None
    for b in range(n+1):
        capacity = 1<<b
        eligible = [c for c in candidates if c[1] <= capacity]
        best = min(eligible)
        upper = best[0]
        lower = ((model.m-capacity+1)//2)*min_pair
        witness = None
        if n <= 3 or (n == 4 and b == 1):
            optimum,witness = model.optimum_cells(model.full,capacity)
            assert model.partition_cost(witness) == optimum
            assert lower <= optimum <= upper
            lower = upper = optimum
        elif b == 0:
            lower = upper = one_cell
        elif b == n:
            lower = upper = Q(0)
        assert 0 <= lower <= upper
        if prev is not None:
            assert upper <= prev
        prev = upper
        families = {}
        for c in eligible:
            if c[2] not in families or c < families[c[2]]:
                families[c[2]] = c
        rows.append({
            "bits":b, "lower":number(lower), "upper":number(upper),
            "status":"EXACT" if lower == upper else "CERTIFIED_INTERVAL",
            "best_structured": {"family":best[2],"detail":best[3],"labels":best[1],
                                "risk":number(best[0])},
            "family_best": {name:{"risk":number(c[0]),"labels":c[1],"detail":c[3]}
                            for name,c in sorted(families.items())},
            "optimal_partition_hex":None if witness is None else [f"{x:x}" for x in witness],
        })
    # At n=12 the exact total count baseline has 13 labels.
    count = model.block_cost((block(n,n+1),))
    if (n,j) == (12,6):
        assert number(count)["decimal"] == "0.064462690844785"
    assert rows[-1]["upper"]["decimal"] == "0.000000000000000"
    return {
        "n":n,"j":j,"full_brier":number(model.full_brier),"count_only_regret":number(count),
        "minimum_pair_cost":number(min_pair),"minimizing_pair_categories":list(categories),
        "pair_orbits":orbits,"structured_candidates":len(candidates),
        "early_initial_count_bits":(n-j).bit_length(),
        "archive_local_count_bits":n.bit_length(),"archive_message_bits":j.bit_length(),
        "rows":rows,
    }


def run():
    return {"schema":"bb-cq06-frontier-v1","protocol_commit":PROTOCOL_COMMIT,
            "source_sha256":{name:sha256((ROOT/name).read_bytes()).hexdigest()
                             for name in ("PROTOCOL.md","frontier.py","test_frontier.py")},
            "status":"FINITE_DEVELOPMENT","cq04_authorization":"HEADROOM_BLOCKED",
            "source_only":True,"new_neural_roots":0,
            "cases":[study(n,j) for n,j in ((2,1),(3,1),(3,2),(4,2),(12,6))]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--output",type=Path)
    group.add_argument("--check",type=Path)
    args = parser.parse_args()
    payload = json.dumps(run(),sort_keys=True,indent=2)+"\n"
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(payload,encoding="utf-8")
    elif args.check.read_text(encoding="utf-8") != payload:
        raise SystemExit("FAIL: CQ06 exact receipt differs")
    else:
        print("PASS: CQ06 exact receipt replay")


if __name__ == "__main__":
    main()
