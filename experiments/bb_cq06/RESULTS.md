# BB-CQ-06 result: approximate continuation-memory frontier

14 December 2026. Mathematical development on the CQ05 delayed-schedule model.

- [Frozen protocol](https://github.com/patrickdugan/beyond-bayes/blob/35e033e5986f7739f1bf22a3cc127ddb47dce0de/experiments/bb_cq06/PROTOCOL.md)
- [Source freeze](https://github.com/patrickdugan/beyond-bayes/tree/8374237261c785e67ce90aafb7183e7d6f14bf55/experiments/bb_cq06)
- [First execution, CQ06 job](https://github.com/patrickdugan/beyond-bayes/actions/runs/49203827193/job/151367316808)
- [Exact machine-readable receipt](results/frontier_v1.json)

Seven independent/regression tests passed. The runner computes 16 exact frontier points (including trivial endpoints) and 13 nontrivial certified intervals across the five declared cases; see the receipt's individual statuses for the authoritative count. All risk comparisons use Fraction arithmetic and the receipt commits to normalized exact rational values via SHA-256 of lowercase hexadecimal numerator/denominator.

## Exact small-domain optima

| n | j | b=0 | b=1 | b=2 | b=3 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 1 | 0.088124668143050 | 0.044062334071525 | 0.000000000000000 | — |
| 3 | 1 | 0.150689053230086 | 0.062564385087036 | 0.035431740206692 | 0.000000000000000 |
| 3 | 2 | 0.062564385087036 | 0.041709590058024 | 0.020854795029012 | 0.000000000000000 |

The optimum can require an unstructured encoder. For n=3,j=1,b=2 the globally optimal excess Brier is 0.035431740206692, versus 0.041709590058024 for the best registered structured/hash candidate. An attaining partition of old vectors (represented as integers 0..7 in little-endian bit order) is {0,1,2,4}, {3}, {5}, {6,7}. The registered one-bit n=4,j=2 exhaustive split optimum is 0.076322491450713, versus 0.082428286423638 for the best structured/hash candidate. Its minimizing cells are {0,1,2,4,8} and the remaining eleven histories. The comparison is against the finite declared candidate family; it is not a general lower bound on all structured encoders.

The exact small optima follow by enumerating unlabeled partitions via an anchored-subset recurrence. Refining a cell can only reduce Bayes risk, so optimizing over exactly the budgeted number of nonempty cells suffices. The n<=3 cases agree with a separate restricted-growth enumeration and raw named-schedule/old/new-world likelihood oracle.

## Twelve-slot six-replacement frontier

| Local bits | Certified lower bound | Feasible upper bound | Best registered candidate |
| ---: | ---: | ---: | --- |
| 0 | 0.128937177157161 | 0.128937177157161 | prefix 0 |
| 1 | 0.003694267693433 | 0.086742944183047 | quantized_count 2 |
| 2 | 0.003692462970573 | 0.076364223291868 | quantized_count 4 |
| 3 | 0.003688853524854 | 0.069030326734010 | quantized_count 8 |
| 4 | 0.003681634633416 | 0.064462690844785 | block_counts 12 |
| 5 | 0.003667196850540 | 0.056911479998937 | block_counts 1,11 |
| 6 | 0.003638321284787 | 0.048703741761238 | block_counts 1,2,9 |
| 7 | 0.003580570153283 | 0.040653046973617 | prefix 7 |
| 8 | 0.003465067890274 | 0.030263964966722 | block_counts 1,1,1,1,1,7 |
| 9 | 0.003234063364256 | 0.022661929386296 | prefix 9 |
| 10 | 0.002772054312219 | 0.014598600240911 | prefix 10 |
| 11 | 0.001848036208146 | 0.007071677140068 | prefix 11 |
| 12 | 0.000000000000000 | 0.000000000000000 | block_counts 1,1,1,1,1,1,1,1,1,1,1,1 |

Full-history Brier risk is 0.106036369270665. Add any displayed excess risk to this reference to obtain the corresponding optimal-decoder Brier risk. The count-only baseline reproduces CQ05's excess 0.064462690844785 at displayed precision, with 13 possible count labels (four fixed-width bits). The eight-bit block-count encoder using five singleton counts and a seven-bit block count has excess 0.030263964966722. Eleven raw retained bits yield 0.007071677140068. All intermediate twelve-slot rows are bounds, not global optima.

The 239 pair orbits give a strictly positive minimum two-history cell risk of 0.000001804722860 (rounded). For any partition into at most 2^b nonempty cells, disjoint pairs within cells give at least ceil((4096-2^b)/2) pair contributions. Superadditivity follows from the variance identity under cell refinement; therefore the lower bound is rigorous under the finite generative law. The lower bounds are loose away from the endpoints. They cannot identify the optimal twelve-slot code or establish neural memory capacity.

The block-count upper bounds enumerate all integer partitions of 12 into count blocks. The implementation groups identical retained-count histograms across schedules by exact combinatorial multiplicity and convolves block histograms. This avoids enumerating all large partitions and retains exact arithmetic. The independent small-domain check compares these histograms with explicit named partitions.

The early-schedule contract needs three bits to represent the seven possible informative old counts at initialization. The archive-assisted contract can store the old total in four bits and receive a three-bit corrected-slot total from an external trusted archive. These alternatives have different information interfaces and are excluded from the self-contained delayed ranking. Archive storage, message authentication and validation are additional costs.

## Reproduction

From this folder:

~~~sh
python -m unittest test_frontier -v
python frontier.py --check results/frontier_v1.json
~~~

The first CI readout was generated from the source freeze before this receipt was committed. The new receipt is reconstructed from the job's machine-readable JSON line; subsequent CI checks exact byte equality. The scientific source and protocol remain unchanged.

## Next problem

The approximate frontier already separates the information-theoretic loss from neural approximation. It also demonstrates a finite case in which the best registered structured code misses the globally optimal partition. The next mathematical target is a stronger certificate at n=12: use per-history pair-cost minima by Hamming weight or a certified relaxation of the partition objective, and search for better codes without assigning global optimality to a heuristic. A separately registered learned encoder can then be measured against the exact decoder and these bounds. The current result loads no neural weights, measures no learned mechanism, and leaves CQ04 HEADROOM_BLOCKED.
