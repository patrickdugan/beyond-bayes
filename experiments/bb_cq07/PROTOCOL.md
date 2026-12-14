# BB-CQ-07: continuation-aware rate distortion certificates

14 December 2026. Finite mathematical development on the unchanged BB-CQ-05/CQ-06 delayed schedule law. Baseline: [CQ06 results](https://github.com/patrickdugan/beyond-bayes/blob/4471e557833e3edb1e4520036819c0a622bd8d42/experiments/bb_cq06/RESULTS.md). Freeze this protocol before evaluating new bounds. No neural training, checkpoint, external archive, scientific roots or authorization.

## Target

For n old bits, j uniformly chosen hidden correction slots, a deterministic encoder with K=2^b labels, and a decoder given the subsequently disclosed schedule and accepted replacements, minimize excess unhalved three-regime Brier risk D_b. The exact cell cost C(A) is the contribution of histories in A to that risk with the optimal decoder. It is additive over the encoder partition, nonnegative and superadditive under union of disjoint cells. Refining a partition cannot increase risk; for K<=M=2^n it suffices to study exactly K nonempty cells.

## Lower certificates

For distinct histories x,y let d(x,y)=C({x,y}). For a cell A of size s>=2, for each disclosed context the optimal posterior on A is an admissible prediction for every pair in A. Therefore summing the pair-optimal costs over all unordered pairs yields

    sum_{x<y in A} d(x,y) <= (s-1) C(A).

For history x let d_x(i) be its ith smallest pair cost among the M-1 other histories. It follows that

    C(A) >= sum_{x in A} a_x(s),
    a_x(s) = (sum_{i=1}^{s-1} d_x(i))/(2(s-1)),
    a_x(1)=0.

Coordinate exchangeability makes a_x(s) depend only on Hamming weight w of x. Compute its sorted neighbor costs and multiplicities by enumerating (00,01,10,11) pair orbits and retained-category counts. Floor each pair cost to integer units of 10^-21, then floor the average above in the same units; both roundings are downward. Let A_w(s) denote the resulting integer. For a partition into K cells, s<=M-K+1. For any nonnegative rational price lambda in these units define

    v_w = min_{1<=s<=M-K+1} (A_w(s)+lambda/s).
    D_b >= (sum_w C(n,w) v_w - K lambda)/10^21.

The affine lower envelope in lambda admits a finite breakpoint search. Optimize it and independently verify all price inequalities for every permitted size. Take the maximum with the CQ06 global pair-minimum bound and zero. Endpoints are exact; the previously computed small optima remain controls. Report the new dual certificate, floor precision, and its independent small-domain check. No assumption that a metric or a k-means triangle inequality holds is allowed.

## Upper certificates

Evaluate two additional restricted encoder families exactly, retaining the CQ06 structured envelope as a fallback.

1. **Optimal contiguous count bins.** Quantize the total old count into at most K nonempty contiguous intervals, optimizing their boundaries by a finite dynamic program. Evaluate each interval as a cell using the conditional retained-count histogram and exact combinatorial multiplicities. This is a certified optimum within the specified family.
2. **Weight-adaptive prefix.** The message identifies the total Hamming weight w and the first p_w raw bits. Different weights can have different prefix lengths 0<=p_w<=n. Count every distinct feasible message, including the weight label; no free metadata. Evaluate each weight's cell costs by grouping schedules and prefix patterns by retained and erased ones. Use a multiple-choice knapsack to allocate prefixes under a single total label budget K. The DP uses an exact common integer denominator. It certifies the best encoder in this family and reports its weight-indexed prefix lengths and total labels. It is ineligible below n+1 labels.

Registered domains: (n,j)=(2,1),(3,1),(3,2),(4,2),(12,6), all b=0..n. At n<=3 compare against exhaustive partition optima; at n=4,j=2 compare against the CQ06 one-bit optimum. Do not infer global optimality of any other row from a restricted family.

## Gates

- Independently enumerate named pair costs and sorted neighbor multiplicities for n<=4; check the price certificate against every small cell for n<=3 and all registered budgets.
- Independently construct actual encoder partitions for all small-domain weight/prefix options and contiguous-bin candidates; verify risk and message counts against the CQ06 cell oracle. Brute-force the multiple-choice allocation for n<=3 and contiguous cuts for n<=4.
- Reproduce CQ06 risk references using exact arithmetic or its recorded rational commitments; preserve all CQ06 sources and receipts byte-for-byte.
- Require lower<=upper, nonincreasing envelopes, exact zero at b=n, improvement statistics versus CQ06 at n=12, and report any failures or gaps. Source freeze before first new numerical readout. Retain a machine-readable exact rational receipt (decimal for display, SHA-256 normalized hex fraction commitments for objective values; exact rational dual price with integer units).
- A stronger certificate is a development result. CQ04 remains HEADROOM_BLOCKED. Any downstream learned encoder or protected evaluation needs its own protocol.
