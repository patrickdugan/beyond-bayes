"""Independent enumeration of the new bounds and restricted code families."""
import unittest
from collections import Counter,defaultdict
from fractions import Fraction as Q
from itertools import combinations,product
from math import comb

from rate_distortion import (
    Model,SCALE,adaptive_shell_frontier,average_tables,contiguous_frontier,
    count_interval_cost,dual_certificate,floor_units,lower_hull,neighbor_costs,
    pair_orbits,shell_option,
)


class RateDistortionTests(unittest.TestCase):
    def test_all_named_neighbor_multisets(self):
        for n,j in ((2,1),(3,1),(3,2),(4,2)):
            m = Model(n,j)
            orbits = pair_orbits(m)
            self.assertEqual(min(orbits.values()),m.pair_minimum()[0])
            for x in range(m.m):
                costs = Counter(m.cell_cost((1<<x)|(1<<y)) for y in range(m.m) if y!=x)
                self.assertEqual(costs,neighbor_costs(n,x.bit_count(),orbits))
                table = average_tables(n,orbits)[x.bit_count()]
                direct = sorted(floor_units(c) for c in costs.elements())
                for s in range(2,m.m+1):
                    self.assertEqual(table[s],sum(direct[:s-1])//(2*(s-1)))

    def test_pair_average_inequality_all_small_cells(self):
        for n,j in ((2,1),(3,1),(3,2)):
            m = Model(n,j)
            tables = average_tables(n,pair_orbits(m))
            for cell in range(1,m.full+1):
                xs = [x for x in range(m.m) if cell>>x&1]
                s = len(xs)
                cost = m.cell_cost(cell)
                if s>1:
                    total = sum((m.cell_cost((1<<x)|(1<<y)) for x,y in combinations(xs,2)),Q(0))
                    self.assertLessEqual(total,(s-1)*cost)
                self.assertLessEqual(Q(sum(tables[x.bit_count()][s] for x in xs),SCALE),cost)

    def test_dual_price_all_cells_and_exact_optima(self):
        for n,j in ((2,1),(3,1),(3,2)):
            m=Model(n,j)
            tables=average_tables(n,pair_orbits(m))
            for b in range(n+1):
                k=1<<b
                dual,cert=dual_certificate(n,k,tables)
                price=Q(*(int(v,16) for v in cert["lambda_scaled_hex"].split("/")))
                vs=[Q(*(int(v,16) for v in h.split("/"))) for h in cert["vertex_prices_scaled_hex"]]
                self.assertEqual(dual,(sum(comb(n,w)*v for w,v in enumerate(vs))-k*price)/SCALE)
                for cell in range(1,m.full+1):
                    if cell.bit_count()<=m.m-k+1:
                        self.assertLessEqual((sum(vs[x.bit_count()] for x in range(m.m)
                                                  if cell>>x&1)-price)/SCALE,m.cell_cost(cell))
                self.assertLessEqual(dual,m.optimum_cells(m.full,k)[0])

    def test_hull_matches_direct_envelope(self):
        m=Model(4,2)
        for table in average_tables(4,pair_orbits(m)):
            for cap in (1,2,5,16):
                hull=lower_hull(table,cap)
                for price in {Q(0),Q(1),*(start for start,_,_ in hull),
                              *(start+1 for start,_,_ in hull)}:
                    _,s,a=[h for h in hull if h[0]<=price][-1]
                    self.assertEqual(a+price/s,min(table[t]+price/t for t in range(1,cap+1)))

    def test_all_small_count_intervals_against_named_cells(self):
        for n,j in ((2,1),(3,1),(3,2),(4,2)):
            m=Model(n,j)
            for lo in range(n+1):
                for hi in range(lo,n+1):
                    cell=sum(1<<x for x in range(m.m) if lo<=x.bit_count()<=hi)
                    self.assertEqual(count_interval_cost(m,lo,hi),m.cell_cost(cell))
            actual=contiguous_frontier(m)
            for k in range(1,n+2):
                values=[]
                for cuts in combinations(range(n),k-1):
                    ends=cuts+(n,)
                    cells=defaultdict(int)
                    for x in range(m.m):
                        label=next(i for i,hi in enumerate(ends) if x.bit_count()<=hi)
                        cells[label]|=1<<x
                    values.append(m.partition_cost(tuple(cells.values())))
                self.assertEqual(actual[k-1][0],min(values))

    def test_all_small_shell_options_against_named_cells(self):
        for n,j in ((2,1),(3,1),(3,2),(4,2)):
            m=Model(n,j)
            for w in range(n+1):
                for p in range(n+1):
                    cells=defaultdict(int)
                    for x in range(m.m):
                        if x.bit_count()==w:
                            cells[x&((1<<p)-1)]|=1<<x
                    cost=sum((m.cell_cost(c) for c in cells.values()),Q(0))
                    self.assertEqual(shell_option(m,w,p),(len(cells),cost))

    def test_adaptive_shell_dp_against_explicit_encoders(self):
        for n,j in ((2,1),(3,1),(3,2)):
            m=Model(n,j)
            actual,_=adaptive_shell_frontier(m)
            choices=[]
            for ps in product(range(n+1),repeat=n+1):
                cells=defaultdict(int)
                for x in range(m.m):
                    w=x.bit_count()
                    cells[w,x&((1<<ps[w])-1)]|=1<<x
                choices.append((m.partition_cost(tuple(cells.values())),len(cells)))
            for b,row in enumerate(actual):
                expected=min((v for v,k in choices if k<=1<<b),default=None)
                self.assertEqual(None if row is None else row[0],expected)

    def test_twelve_slot_endpoints_and_eligibility(self):
        m=Model(12,6)
        self.assertEqual(shell_option(m,0,0),(1,Q(0)))
        self.assertEqual(shell_option(m,12,12),(1,Q(0)))
        self.assertEqual(sum(shell_option(m,w,12)[0] for w in range(13)),4096)
        self.assertEqual(sum(shell_option(m,w,12)[1] for w in range(13)),0)
        self.assertEqual(contiguous_frontier(m)[-1][0],m.block_cost(((12,tuple((i,) for i in range(13))),)))


if __name__=="__main__":
    unittest.main()
