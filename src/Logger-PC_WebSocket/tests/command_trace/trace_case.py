"""Logger-PC_WebSocket is not traced: it receives data through websocket-client (handshake and frames)."""

from case import Case

CASE = Case(not_covered="websocket-client with its HTTP upgrade and frames; no fake")
