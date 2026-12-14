"""Independent raw-world oracle and finite combinatorial regression."""
import unittest
from collections import defaultdict
from fractions import Fraction as Q
from functools import lru_cache
from itertools import combinations, product
from math import comb, prod

from frontier import Model, block, bins, integer_partitions, number


@lru_cache(maxsize=None)
def raw_worlds(n,j):
    priors = (Q(9,20),Q(7,20),Q(1,5))
    channel = (Q(19,20),Q(13,20),Q(3,20))
    result = []
    for s in combinations(range(n),j):
        for x in range(1<<n):
            old = tuple((x>>i)&1 for i in range(n))
            for y in product((0,1),repeat=j):
                final = tuple(old[i] for i in range(n) if i not in s)+y
                w = tuple(a*Q(1,comb(n,j))*Q(1,2)**j*
                          prod(t if v else 1-t for v in final)
                          for a,t in zip(priors,channel))
                result.append((s,x,y,w))
    assert sum(sum(w) for _,_,_,w in result)==1
    return tuple(result)


def norm(w):
    return sum(v*v for v in w)/sum(w)


@lru_cache(maxsize=None)
def raw_cell(n,j,cell):
    groups = defaultdict(lambda:[Q(0)]*3)
    fine = Q(0)
    for s,x,y,w in raw_worlds(n,j):
        if not (cell>>x)&1:
            continue
        fine += norm(w)
        g = groups[s,y]
        for k in range(3):
            g[k] += w[k]
    return fine-sum((norm(w) for w in groups.values()),Q(0))


def partitions(m,k):
    """Restricted-growth labels, independent of anchored-subset solver."""
    def rec(labels,used):
        if len(labels)==m:
            if used==k:
                yield tuple(sum(1<<i for i,v in enumerate(labels) if v==c)
                            for c in range(k))
            return
        for label in range(min(used+1,k)):
            yield from rec(labels+[label],max(used,label+1))
    yield from rec([0],1)


class FrontierTests(unittest.TestCase):
    def test_all_small_cell_costs_against_raw_worlds(self):
        for n,j in ((2,1),(3,1),(3,2)):
            model = Model(n,j)
            for cell in range(1,model.full+1):
                self.assertEqual(model.cell_cost(cell),raw_cell(n,j,cell),(n,j,cell))

    def test_global_optima_against_independent_partition_oracle(self):
        for n,j in ((2,1),(3,1),(3,2)):
            model = Model(n,j)
            for b in range(n+1):
                k = 1<<b
                independent = min(sum(raw_cell(n,j,c) for c in p)
                                  for p in partitions(model.m,k))
                actual,witness = model.optimum_cells(model.full,k)
                self.assertEqual(actual,independent)
                self.assertEqual(model.partition_cost(witness),actual)

    def test_pair_orbits_against_all_named_pairs(self):
        for n,j in ((2,1),(3,1),(3,2),(4,2)):
            model = Model(n,j)
            exact = min(model.cell_cost((1<<x)|(1<<y))
                        for x,y in combinations(range(model.m),2))
            self.assertEqual(model.pair_minimum()[0],exact)
            self.assertGreater(exact,0)

    def test_block_aggregation_against_named_partition(self):
        for n,j in ((2,1),(3,1),(3,2),(4,2)):
            model = Model(n,j)
            for sizes in integer_partitions(n):
                blocks = tuple(block(s,s+1) for s in sizes)
                cells = defaultdict(int)
                for x in range(model.m):
                    start = 0
                    key = []
                    for size in sizes:
                        key.append(((x>>start)&((1<<size)-1)).bit_count())
                        start += size
                    cells[tuple(key)] |= 1<<x
                self.assertEqual(model.block_cost(blocks),model.partition_cost(tuple(cells.values())))
            for l in range(1,n+2):
                cells = defaultdict(int)
                for x in range(model.m):
                    cells[x.bit_count()*l//(n+1)] |= 1<<x
                self.assertEqual(model.block_cost((block(n,l),)),
                                 model.partition_cost(tuple(cells.values())))

    def test_superadditivity_and_positive_pair_bound(self):
        model=Model(3,1)
        minimum=model.pair_minimum()[0]
        for cell in range(1,model.full+1):
            self.assertGreaterEqual(model.cell_cost(cell),cell.bit_count()//2*minimum)
            anchor=cell&-cell
            self.assertGreaterEqual(model.cell_cost(cell),
                                    model.cell_cost(anchor)+model.cell_cost(cell^anchor))

    def test_twelve_slot_cq05_count_control_and_full_state(self):
        model=Model(12,6)
        self.assertEqual(number(model.block_cost((block(12,13),)))["decimal"],
                         "0.064462690844785")
        self.assertEqual(number(model.full_brier)["decimal"],"0.106036369270665")
        self.assertEqual(model.block_cost((block(1,2),)*12),0)

    def test_invalid_contract_and_partition(self):
        for n,j in ((1,1),(3,0),(3,3),(True,1),(13,6)):
            with self.assertRaises(ValueError):
                Model(n,j)
        m=Model(3,1)
        for cells in ((1,), (m.full,1), (0,m.full)):
            with self.assertRaises(ValueError):
                m.partition_cost(cells)


if __name__ == "__main__":
    unittest.main()
