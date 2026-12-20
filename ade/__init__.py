"""ade — a local window over Claude Code's background sessions.

Layers, imports pointing one way: `model` ← `adapters` ← `usecases` ← `api`, `cli`, `web`; `launcher.py` builds
every object. The contracts of every module are frozen in `tests/contracts.lock` and told in
`docs/development.md`.
"""
