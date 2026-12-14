# BB-CQ-07

Continuation-aware rate distortion: Hamming-weight-specific dual certificates and exact restricted code optimization.

See [protocol](PROTOCOL.md). Run from this directory:

~~~sh
python -m unittest test_rate_distortion -v
python rate_distortion.py --check results/frontier_v1.json
~~~

The experiment uses standard-library exact arithmetic and the frozen sibling CQ06 evaluator. The protocol and source freeze precede the first numerical readout.

Read [RESULTS.md](RESULTS.md) and the [exact receipt](results/frontier_v1.json). All eleven intermediate twelve-slot lower bounds and ten upper bounds improve over CQ06. No intermediate twelve-slot global optimum is claimed.
