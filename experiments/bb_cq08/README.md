# BB-CQ-08

Finite learned codebooks and decoder-adapter gym.

- [Protocol](PROTOCOL.md)
- [Theta and embedding gym](THETA_GYM.md)
- [CPU results](RESULTS.md) and [receipt](results/pilot_v1.json)
- [Native BPD worker handoff](NATIVE_BPD_HANDOFF.md)
- [Neon goal](NEON_GOAL.md)
- [gym.py](gym.py) and [theta_bridge.py](theta_bridge.py)

Use Python 3.13 and the pinned NumPy dependency. Set OPENBLAS_NUM_THREADS=1, OMP_NUM_THREADS=1, MKL_NUM_THREADS=1 before execution.

~~~sh
python -m pip install -r requirements.txt
python -m unittest test_gym test_native_contract -v
python gym.py --check results/pilot_v1.json --weights /tmp/cq08-weights.npz
~~~

The CPU pilot passed its initial CI job. Its 8-bit learned lookup gives exact regret 0.027882283583635; the 4-bit learned lookup regresses relative to the initializer. External Qwen/Theta execution is still pending local checkpoints and a verified lease. Use the native handoff for concrete commands and controls.
