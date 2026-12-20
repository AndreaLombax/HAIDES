"""Outside-world code: one module per outside thing, each one class a test can fake.

Every adapter is built once by `launcher.py` and handed to the use cases; a fake under `tests/fakes/` has the same
public names and signatures (`tests/test_contracts.py`). Adapters import `model` only.
"""
