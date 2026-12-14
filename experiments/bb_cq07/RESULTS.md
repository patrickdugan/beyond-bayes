# BB-CQ-07: continuation-aware rate distortion

14 December 2026. The finite CQ05 generative law, delayed disclosure and fixed bit budget remain unchanged.

[Protocol freeze](https://github.com/patrickdugan/beyond-bayes/blob/6ee585987aa153eb0deaf1a5834adff51d68bc33/experiments/bb_cq07/PROTOCOL.md) · [Source freeze](https://github.com/patrickdugan/beyond-bayes/tree/44bcb4105382df4ac0db6d2bfc7905a35bf77ed0/experiments/bb_cq07) · [First CI execution](https://github.com/patrickdugan/beyond-bayes/actions/runs/49204588824/job/151369791395) · [Exact receipt](results/frontier_v1.json).

Eight new tests passed. CQ07 improves 13 lower bounds and 10 upper bounds across the five registered cases. At twelve slots it improves every nontrivial lower bound and ten of eleven nontrivial upper bounds. The known exact optima and endpoints remain unchanged. The intermediate twelve-slot optima are still unresolved.

## Twelve slots, six replacements

All entries are excess unhalved three-regime Brier risk over full-history Bayes. The latter has risk 0.106036369270665. Displayed numbers are rounded; comparisons use exact rational arithmetic.

| Local bits | CQ06 lower | CQ07 lower | CQ07 feasible upper | CQ06 upper | New best restricted family |
| ---: | ---: | ---: | ---: | ---: | --- |
| 0 | 0.128937177157161 | 0.128937177157161 | 0.128937177157161 | 0.128937177157161 | cq06_structured |
| 1 | 0.003694267693433 | 0.014762007720858 | 0.086742944183047 | 0.086742944183047 | cq06_structured |
| 2 | 0.003692462970573 | 0.012929224389534 | 0.070704683742007 | 0.076364223291868 | optimized_contiguous_count |
| 3 | 0.003688853524854 | 0.011526403929982 | 0.064777563499745 | 0.069030326734010 | optimized_contiguous_count |
| 4 | 0.003681634633416 | 0.010415725288959 | 0.059408252522372 | 0.064462690844785 | weight_adaptive_prefix |
| 5 | 0.003667196850540 | 0.009553634020719 | 0.049658207906872 | 0.056911479998937 | weight_adaptive_prefix |
| 6 | 0.003638321284787 | 0.008382961533606 | 0.041992859425733 | 0.048703741761238 | weight_adaptive_prefix |
| 7 | 0.003580570153283 | 0.007078503984853 | 0.035092778380306 | 0.040653046973617 | weight_adaptive_prefix |
| 8 | 0.003465067890274 | 0.006089374949218 | 0.028225241740972 | 0.030263964966722 | weight_adaptive_prefix |
| 9 | 0.003234063364256 | 0.004987250776428 | 0.020814129672209 | 0.022661929386296 | weight_adaptive_prefix |
| 10 | 0.002772054312219 | 0.003712277839455 | 0.013035847309402 | 0.014598600240911 | weight_adaptive_prefix |
| 11 | 0.001848036208146 | 0.002157411967642 | 0.005892100946345 | 0.007071677140068 | weight_adaptive_prefix |
| 12 | 0.000000000000000 | 0.000000000000000 | 0.000000000000000 | 0.000000000000000 | cq06_structured |

At one bit the lower bound increases by a factor of 3.996. At five bits the feasible risk falls by 12.74%; at seven bits it falls by 13.68%; at eleven bits by 16.68%. These are comparisons to CQ06's certified bounds, not measured neural gains.

## Lower certificate

Write C(A) for a cell's excess risk using its conditional Bayes decoder, and d(x,y)=C({x,y}). Fix a disclosed schedule and replacement vector. If p_A is the pooled posterior of the cell, the sum of the two individual squared posterior deviations from p_A, weighted by their joint context masses, is an admissible pair prediction loss. Optimizing the pair posterior can only reduce this loss. Summing over pairs counts every history's deviation from p_A exactly s-1 times, where s=|A|. Integrating all contexts gives

```
sum_{x<y in A} d(x,y) <= (s-1) C(A).
```

The sum of the pair costs incident to each x is at least the sum of its s-1 cheapest incident costs over the full history universe. Therefore C(A) is at least the sum over its vertices of half the mean of their s-1 cheapest pair costs. CQ07 rounds these quantities down, in integer units of 10^-21, to A_w(s); exchangeability makes them depend only on Hamming weight w. The singleton value is zero.

For exactly K nonempty cells, every cell has size at most M-K+1. With a nonnegative price lambda, choose

```
v_w = min_{1 <= s <= M-K+1} (A_w(s) + lambda/s).
```

Summing v_w across a cell yields at most its scaled cost plus lambda. Summing across the partition and dividing by the scale gives

```
D_b >= (sum_w binom(n,w) v_w - K lambda) / 10^21.
```

The affine lower envelopes are optimized by a finite breakpoint search. The receipt carries lambda and all v_w as exact hexadecimal rationals, and every size inequality is checked independently of the envelope construction. The final lower envelope also retains the CQ06 bound and uses monotonicity in the budget. Exact K suffices because refinement cannot increase Bayes risk. This is a finite partition relaxation, with no metric assumption and no claim of tightness.

## Upper certificate

**Optimized contiguous count bins.** The encoder chooses intervals of the old total count. A dynamic program over inclusive bin endpoints certifies the minimum risk in that restricted family. At n=4,j=2,b=1 it discovers the threshold w<=1, matching the globally optimal CQ06 split exactly. The earlier result beat the registered *uniformly quantized* count family; this new optimum shows that the threshold itself needs no irregular code. The n=3,j=1,b=2 irregular partition remains below the new restricted envelope.

**Weight-adaptive prefix.** An encoder emits the old weight w and the first p_w named bits. The number of possible messages is the sum of feasible prefix-pattern counts over all weights. The complete message is charged against the label budget. For each weight and prefix length the code evaluates the risk exactly by retained/erased position multiplicities. Multiple-choice knapsack, implemented using an exact common denominator, certifies the best code in this family.

For n=12,j=6,b=8, the optimum within this family uses 256 labels out of 256 and prefix lengths indexed by weight 0 through 12:

```
[0,0,0,3,4,4,5,6,6,6,5,1,0]
```

The risk is 0.028225241740972. At eleven bits it uses 2048 labels and prefix lengths [0,0,6,8,7,8,8,10,11,11,11,11,0]. This allocates revision capacity differently across observed histories while respecting a single fixed-width state budget. For the twelve-slot problem the contiguous family wins at two and three bits; weight-adaptive prefixes win at four through eleven. CQ06 remains the fallback at one bit.

## Verification and limits

The independent tests enumerate named pair multisets through n=4; verify the pair-average inequality and dual-price constraints on every small cell through n=3; check the affine hull against direct minimization; construct every small contiguous interval and weight/prefix cell explicitly; brute-force the small prefix-allocation problem; and verify twelve-slot controls. The runner also reconstructs and checks the CQ06 exact rational commitments.

The first numerical receipt was generated from the source freeze and recovered from the machine-readable CI log. The committed receipt is subject to byte-for-byte replay. The CQ06 source and receipt hashes are included in the new receipt. No model checkpoint, protected cohort or action authority enters the calculation; CQ04 remains HEADROOM_BLOCKED. No new Lean theorem or production-security claim is made.

## Next research

The new certificates supply usable brackets for learned memory. A further purely mathematical improvement would allow arbitrary split decisions inside each weight shell, or use cell-level branch-and-price certificates beyond the nearest-neighbor relaxation. A learned encoder study should enforce the same finite message alphabet and delayed schedule; measure the learned partition with an exact Bayes decoder first, and separately measure the learned decoder's approximation error. The present intervals do not determine the global intermediate optimum.
