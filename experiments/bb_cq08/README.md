# BB-CQ-08

Finite learned codebooks and decoder-adapter gym.

- [Protocol](PROTOCOL.md)
- [Theta and embedding gym](THETA_GYM.md)
- [Neon goal](NEON_GOAL.md)
- [gym.py](gym.py) and [theta_bridge.py](theta_bridge.py)

Use Python 3.13 and the pinned NumPy dependency. Set OPENBLAS_NUM_THREADS=1, OMP_NUM_THREADS=1, MKL_NUM_THREADS=1 before execution.

~~~sh
python -m pip install -r requirements.txt
python -m unittest test_gym -v
python gym.py --output /tmp/cq08-pilot.json --weights /tmp/cq08-weights.npz
~~~
