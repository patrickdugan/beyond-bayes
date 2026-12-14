# BB-CQ-06

The approximate continuation-memory frontier under delayed correction disclosure.

- [Protocol](PROTOCOL.md): frozen law, candidate families, optimization target and certificate gates.
- [frontier.py](frontier.py): exact finite-risk evaluator, globally optimal small partitions, and certified pair lower bounds.
- [test_frontier.py](test_frontier.py): independent raw-world, restricted-growth and pair-orbit checks.

Run from this folder:

~~~sh
python -m unittest test_frontier -v
python frontier.py --output /tmp/cq06-frontier-v1.json
~~~

The committed receipt will be added only after the source freeze has executed. No neural checkpoint, protected roots, external packages or action authority are required.
