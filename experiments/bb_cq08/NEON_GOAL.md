# Neon bounded goal: CQ08-THETA-01

Work from the committed Beyond Bayes CQ08 result branch. Read AGENTS.md, PROTOCOL.md, THETA_GYM.md and the CPU result before any run. Use a separate research branch and report commit-pinned URIs. Do not launch until a local GPU lease is available. This is a finite development gym, no protected ECA04 roots.

Phase A: run CPU tests, replay the frozen pilot, export b=4 and b=8 adaptive and learned codebooks. Verify every context cache against its manifest. Use Qwen3-Embedding-0.6B to generate unique contexts embeddings; preserve exact row IDs, model revision and pooling. Fit cached adapters, retain results and report A by split plus exact D. Run a typed numeric feature control.

Phase B: use the existing BPD Theta-200M anchored weight-space integration (locate the actual pinned native code, verify tensor ordering and LAPE cache; do not guess the API). Target a 256-wide decoder feature adapter; cache metadata conditions, use CPU encoder offload and separate processes for context embeddings and Theta. A 4GB RTX 3050 run should target <=3 GiB allocated lease, stop on OOM or nonfinite values, and use CPU fallback for small tests. 5080 is optional for expanded arms. Verify anchor, FD/VJP, shape, device, and exact frozen-layer equality before optimization.

Phase C: matched head-only, direct rank8/16, Theta native condition, translated condition, shuffled/mean controls, two fixed seeds 101/202, 512 steps each (reduce only as a separately labeled smoke). No hidden history in decoder inputs. Use train schedules only for training, dev for any registered model selection, test once at frozen checkpoints. Preserve negative results, parameter and runtime budgets, cache and weight hashes, and source/receipt hashes. Trainable-parameter and compute matching must be explicit.

Deliver a small shareable code/receipt bundle to a dedicated research branch and draft PR. Keep external checkpoints and protected data out of Git. Record exact blockers if native weights or LAPE are unavailable. Do not describe CQ08 CPU surrogate as Theta. Authorization verdict remains HEADROOM_BLOCKED.
