"""BB-CQ-07: exact restricted encoders and finite partition dual certificates."""
from bisect import bisect_right
from collections import Counter
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
from itertools import product
from math import comb, lcm, prod
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parent
CQ06 = ROOT.parent / "bb_cq06"
sys.path.insert(0, str(CQ06))
from frontier import Model, choose, number

SCALE = 10**21
PROTOCOL_COMMIT = "6ee585987aa153eb0deaf1a5834adff51d68bc33"
BASELINE_COMMIT = "4471e557833e3edb1e4520036819c0a622bd8d42"


def floor_units(value):
    return value.numerator*SCALE//value.denominator


def rational_hex(value):
    value = Q(value)
    return f"{value.numerator:x}/{value.denominator:x}"


def pair_orbits(model):
    """All unordered coordinate orbits; each cost integrates named schedules."""
    lookup = {}
    for u in range(model.r+1):
        for v in range(model.r+1):
            h = [0]*(model.r+1)
            h[u] += 1
            h[v] += 1
            lookup[u,v] = model.histogram_cost(tuple(h))
    out = {}
    for a in range(model.n+1):
        for b in range(model.n-a+1):
            for c in range(b,model.n-a-b+1):
                d = model.n-a-b-c
                if b+c == 0:
                    continue
                key = (a,b,c,d)
                counts = Counter()
                for x,y,z,w in product(*(range(i+1) for i in key)):
                    if x+y+z+w == model.r:
                        counts[z+w,y+w] += prod(comb(i,h) for i,h in zip(key,(x,y,z,w)))
                assert sum(counts.values()) == len(model.schedules)
                cost = sum((mult*lookup[u,v] for (u,v),mult in counts.items()),Q(0))
                assert cost > 0
                out[key] = cost
    return out


def neighbor_costs(n,w,orbits):
    """Exact multiset, compressed by pair cost, for one fixed history of weight w."""
    counts = Counter()
    for d in range(w+1):
        for b in range(n-w+1):
            c = w-d
            a = n-w-b
            if b+c == 0:
                continue
            key = (a,min(b,c),max(b,c),d)
            counts[orbits[key]] += comb(w,d)*comb(n-w,b)
    assert sum(counts.values()) == (1<<n)-1
    return counts


def average_tables(n,orbits):
    """A[w][s] is a downward-rounded half mean of the s-1 cheapest edges."""
    tables = []
    for w in range(n+1):
        counts = neighbor_costs(n,w,orbits)
        values = [0,0]  # unused size 0, singleton size 1
        total = k = 0
        for cost,multiplicity in sorted(counts.items()):
            units = floor_units(cost)
            for _ in range(multiplicity):
                k += 1
                total += units
                values.append(total//(2*k))
        assert len(values) == (1<<n)+1
        assert values == sorted(values)
        tables.append(tuple(values))
    return tuple(tables)


def lower_hull(table,cap):
    """Lower envelope of a_s + lambda/s for lambda>=0; slopes descend."""
    hull = []
    for s in range(1,cap+1):
        a = table[s]
        while hull:
            start,t,c = hull[-1]
            cross = Q((a-c)*s*t,s-t)
            if cross <= start:
                hull.pop()
            else:
                break
        if not hull:
            cross = Q(0)
        hull.append((cross,s,a))
    assert hull[0][0] == 0
    return tuple(hull)


def dual_certificate(n,k,tables):
    m = 1<<n
    if not 1 <= k <= m:
        raise ValueError("invalid label budget")
    cap = m-k+1
    hulls = tuple(lower_hull(t,cap) for t in tables)
    starts = tuple(tuple(item[0] for item in hull) for hull in hulls)
    mult = tuple(comb(n,w) for w in range(n+1))
    breaks = sorted({start for group in starts for start in group})

    def active(price):
        return tuple(hull[bisect_right(xs,price)-1] for hull,xs in zip(hulls,starts))

    def slope(price):
        return sum((Q(c,s) for c,(_,s,_) in zip(mult,active(price))),Q(0))-k

    # Concavity: right slope is nonincreasing. The last slope is nonpositive.
    assert slope(breaks[-1]) <= 0
    low,high = 0,len(breaks)-1
    while low < high:
        mid = (low+high)//2
        if slope(breaks[mid]) <= 0:
            high = mid
        else:
            low = mid+1
    price = breaks[low]
    chosen = active(price)
    prices = tuple(Q(a)+price/s for _,s,a in chosen)
    # Independently certify every inequality, not just hull vertices.
    for table,v in zip(tables,prices):
        assert all(v <= table[s]+price/s for s in range(1,cap+1))
    value = (sum((c*v for c,v in zip(mult,prices)),Q(0))-k*price)/SCALE
    assert value >= 0
    return value, {
        "lambda_scaled_hex":rational_hex(price),
        "vertex_prices_scaled_hex":[rational_hex(v) for v in prices],
        "active_sizes":[s for _,s,_ in chosen],
        "max_cell_size":cap,
        "breakpoints":len(breaks),
        "inequalities_checked":cap*(n+1),
    }


def count_interval_cost(model,lo,hi):
    hist = tuple(comb(model.r,u)*sum(choose(model.j,w-u) for w in range(lo,hi+1))
                 for u in range(model.r+1))
    return len(model.schedules)*model.histogram_cost(hist)


def contiguous_frontier(model):
    """Exact optimal contiguous-bin partition for each allowed label count."""
    n = model.n
    costs = {(lo,hi):count_interval_cost(model,lo,hi)
             for lo in range(n+1) for hi in range(lo,n+1)}
    @lru_cache(maxsize=None)
    def rec(end,k):
        if k == 1:
            return costs[0,end],(end,)
        return min((rec(cut,k-1)[0]+costs[cut+1,end],
                    rec(cut,k-1)[1]+(end,)) for cut in range(k-2,end))
    return tuple(rec(n,k) for k in range(1,n+2))


def shell_option(model,w,p):
    """Message: exact weight w and p leading raw bits. No free weight label."""
    n,r = model.n,model.r
    t = n-p
    labels = sum(comb(p,c) for c in range(p+1) if 0 <= w-c <= t)
    histograms = Counter()
    for r1 in range(p+1):
        r2 = r-r1
        if not 0 <= r2 <= t:
            continue
        schedules = comb(p,r1)*comb(t,r2)
        for u in range(r1+1):
            for v in range(p-r1+1):
                c = w-u-v
                if not 0 <= c <= t:
                    continue
                h = [0]*(r+1)
                for q in range(r2+1):
                    h[u+q] = comb(r2,q)*choose(t-r2,c-q)
                mult = schedules*comb(r1,u)*comb(p-r1,v)
                assert sum(h) == comb(t,c)
                histograms[tuple(h)] += mult
    assert sum(histograms.values()) == labels*len(model.schedules)
    assert sum(sum(h)*mult for h,mult in histograms.items()) == comb(n,w)*len(model.schedules)
    value = sum((mult*model.histogram_cost(h) for h,mult in histograms.items()),Q(0))
    return labels,value


def adaptive_shell_frontier(model):
    """Multiple-choice exact integer DP; one option per Hamming-weight shell."""
    options = [tuple(shell_option(model,w,p)+(p,) for p in range(model.n+1))
               for w in range(model.n+1)]
    # Every value is converted to integer units of a common exact denominator.
    denominator = lcm(*(cost.denominator for row in options for _,cost,_ in row))
    states = {0:(0,())}
    for row in options:
        by_labels = {}
        for labels,cost,p in row:
            scaled = cost.numerator*(denominator//cost.denominator)
            cand = (scaled,p)
            if labels not in by_labels or cand < by_labels[labels]:
                by_labels[labels] = cand
        nxt = {}
        for used,(value,ps) in states.items():
            for labels,(cost,p) in by_labels.items():
                total = used+labels
                if total > model.m:
                    continue
                cand = (value+cost,ps+(p,))
                if total not in nxt or cand < nxt[total]:
                    nxt[total] = cand
        states = nxt
    results = []
    for b in range(model.n+1):
        cap = 1<<b
        choices = ((value,used,ps) for used,(value,ps) in states.items() if used <= cap)
        best = min(choices,default=None)
        if best is None:
            results.append(None)
        else:
            value,used,ps = best
            risk = Q(value,denominator)
            assert sum(options[w][p][0] for w,p in enumerate(ps)) == used
            assert sum((options[w][p][1] for w,p in enumerate(ps)),Q(0)) == risk
            results.append((risk,used,ps))
    return tuple(results),denominator.bit_length()


def verify_reference(value,expected):
    assert number(value) == expected,(number(value),expected)


def study(model,baseline):
    n,j,m = model.n,model.j,model.m
    orbits = pair_orbits(model)
    minimum = min(orbits.values())
    verify_reference(minimum,baseline["minimum_pair_cost"])
    assert len(orbits) == baseline["pair_orbits"]
    tables = average_tables(n,orbits)
    counts = contiguous_frontier(model)
    shells,denominator_bits = adaptive_shell_frontier(model)
    old = model.structured_candidates()
    one_cell = min(c[0] for c in old if c[1]==1)
    rows = []
    for b in range(n+1):
        k = 1<<b
        ref = baseline["rows"][b]
        old_candidate = min(c for c in old if c[1] <= k)
        verify_reference(old_candidate[0],ref["best_structured"]["risk"])
        pair = ((m-k+1)//2)*minimum
        dual,cert = dual_certificate(n,k,tables)
        lower = max(pair,dual)
        cb,cuts = counts[min(k,n+1)-1]
        options = [(old_candidate[0],"cq06_structured"),(cb,"optimized_contiguous_count")]
        shell = shells[b]
        if shell:
            options.append((shell[0],"weight_adaptive_prefix"))
        restricted,family = min(options)
        upper = restricted
        exact = n<=3 or (n==4 and b==1) or b in (0,n)
        if exact:
            if b==0:
                opt = one_cell
            elif b==n:
                opt = Q(0)
            else:
                opt,_ = model.optimum_cells(model.full,k)
            verify_reference(opt,ref["lower"])
            verify_reference(opt,ref["upper"])
            assert lower <= opt <= upper
            lower = upper = opt
            old_upper = old_lower = opt
        else:
            verify_reference(pair,ref["lower"])
            verify_reference(old_candidate[0],ref["upper"])
            old_upper,old_lower = old_candidate[0],pair
        assert lower <= upper
        row = {"bits":b,"old_lower":number(old_lower),"old_upper":number(old_upper),
               "pair_lower":number(pair),"dual_lower":number(dual),
               "dual_certificate":cert,
               "contiguous_count":{"risk":number(cb),"inclusive_bin_ends":list(cuts),
                                   "labels":len(cuts)},
               "adaptive_prefix":None if shell is None else {
                   "risk":number(shell[0]),"labels":shell[1],"prefix_by_weight":list(shell[2])},
               "restricted_upper":number(restricted),"best_family":family}
        rows.append((lower,upper,old_lower,old_upper,row))
    # A lower bound for a larger budget also bounds all smaller budgets.
    strongest = Q(0)
    for i in range(len(rows)-1,-1,-1):
        lo,hi,old_lo,old_hi,row = rows[i]
        strongest = max(strongest,lo)
        assert old_lo <= strongest <= hi <= old_hi
        rows[i] = (strongest,hi,old_lo,old_hi,row)
        row.update(lower=number(strongest),upper=number(hi),
                   status="EXACT" if strongest==hi else "CERTIFIED_INTERVAL",
                   lower_gain=number(strongest-old_lo),upper_gain=number(old_hi-hi))
    assert all(a[0]>=b[0] and a[1]>=b[1] for a,b in zip(rows,rows[1:]))
    assert rows[-1][0]==rows[-1][1]==0
    return {
        "n":n,"j":j,"orbits":len(orbits),"shell_dp_denominator_bits":denominator_bits,
        "rows":[r[-1] for r in rows],
        "strict_lower_improvements":sum(lo>old_lo for lo,_,old_lo,_,_ in rows),
        "strict_upper_improvements":sum(hi<old_hi for _,hi,_,old_hi,_ in rows),
    }


def run():
    baseline_file = CQ06/"results/frontier_v1.json"
    previous = json.loads(baseline_file.read_text())
    assert previous["schema"]=="bb-cq06-frontier-v1"
    return {
        "schema":"bb-cq07-rate-distortion-v1","protocol_commit":PROTOCOL_COMMIT,
        "baseline_commit":BASELINE_COMMIT,"floor_units_per_risk":SCALE,
        "source_sha256":{name:sha256((ROOT/name).read_bytes()).hexdigest()
                         for name in ("PROTOCOL.md","rate_distortion.py","test_rate_distortion.py",
                                      "../bb_cq06/frontier.py","../bb_cq06/results/frontier_v1.json")},
        "status":"FINITE_DEVELOPMENT","cq04_authorization":"HEADROOM_BLOCKED",
        "new_neural_roots":0,
        "cases":[study(Model(c["n"],c["j"]),c) for c in previous["cases"]],
    }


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
        raise SystemExit("FAIL: CQ07 receipt differs")
    else:
        print("PASS: CQ07 exact receipt replay")


if __name__=="__main__":
    main()
