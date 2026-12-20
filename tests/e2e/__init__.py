"""The browser harness: headless Chrome driven over the DevTools protocol (`cdp.py`) by an automatic person
(`person.py`). A test here is marked `browser` and is collected only with `--e2e`.

`test_empty_window.py` opens the fake app and starts no session. The end-to-end checks on real sessions
start sessions of their own, in a throwaway folder, on a go, under the dialog rules of
`dialogs.py` (rules a to e).
"""
