# BB-CQ-07

Continuation-aware rate distortion: Hamming-weight-specific dual certificates and exact restricted code optimization.

See [protocol](PROTOCOL.md). Run from this directory:

~~~sh
python -m unittest test_rate_distortion -v
python rate_distortion.py --output /tmp/cq07-frontier-v1.json
~~~

The experiment uses standard-library exact arithmetic and the frozen sibling CQ06 evaluator. The protocol and source freeze precede the first numerical readout.
