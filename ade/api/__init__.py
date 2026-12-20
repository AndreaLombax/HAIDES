"""The page's HTTP and WebSocket endpoints and the control endpoint. The only package, with the
launcher, that imports aiohttp (guard). Nothing here decides anything about sessions: it checks who asks, then
hands the request to the command table, the view hub or the terminal.
"""
