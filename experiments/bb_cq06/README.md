# BB-CQ-06

The approximate continuation-memory frontier under delayed correction disclosure.

- [Protocol](PROTOCOL.md): frozen law, candidate families, optimization target and certificate gates.
- [frontier.py](frontier.py): exact finite-risk evaluator, globally optimal small partitions, and certified pair lower bounds.
- [test_frontier.py](test_frontier.py): independent raw-world, restricted-growth and pair-orbit checks.

Run from this folder:

~~~sh
python -m unittest test_frontier -v
python frontier.py --check results/frontier_v1.json
~~~

See [RESULTS.md](RESULTS.md) and the [committed exact receipt](results/frontier_v1.json). The twelve-slot intermediate frontier is bounded rather than globally optimized; n<=3 and the registered n=4 one-bit case have exact optima. No neural checkpoint, protected roots, external packages or action authority are required.
