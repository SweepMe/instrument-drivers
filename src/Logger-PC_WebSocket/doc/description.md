# Logger (PC WebSocket)

**Module**: Logger

## Description

Connects to a WebSocket server and returns one received text message per measurement point. Useful for sensors,
microcontrollers or programs that publish their readings through a WebSocket, either on their own or on request.

## Requirements

- A WebSocket server reachable from the PC (`ws://` or `wss://`).
- The websocket-client package (Apache 2.0 license, see `libraries/`) is included with the driver.

## Usage

1. Add the Logger module and select this driver.
2. Enter the address of the WebSocket server into **Port**, e.g. `ws://localhost:8765`.
3. If the server only starts sending after a message, enter it in **Send start message**. If it sends one message per
   request, enter the request in **Send query message**.
4. If the server sends some lines first that are not data (a greeting, a header), set **Discard header lines** to
   their number.

The connection is opened at the start of the run and runs in a thread of its own that collects every received
message. Each measurement point sends the query message (if any) and returns the oldest message not returned yet.

## Parameters

- **Port**: address of the WebSocket server, e.g. `ws://localhost:8765`.
- **Discard header lines**: number of messages received at the start of the run that are discarded. They are written
  to the debug log. A value that is not an integer counts as 0.
- **Send start message**: message sent once when the connection is open. Leave empty if the server sends by itself.
- **Send query message**: message sent at every measurement point to make the server send the next message. Leave
  empty if the server sends by itself.
- **Timeout in s**: how long a measurement point (and each discarded header line) waits for a message. If none
  arrives in time, the run stops with an error. Must be 0 or more.

## Measurement Output

- **Message** (no unit): the received message as text, saved to the data file and not plotted.

## Communication commands

- `send_message(message)`: send a text message to the server.
- `fetch_message(timeout)`: return the oldest received message not returned yet, waiting up to `timeout` seconds;
  raises a `TimeoutError` if none arrives.

## Known limitations

- The connection is opened in the background: the start of a run does not wait for it, and an unreachable server is
  only written to the debug log. The run then stops at the first header line or measurement point with a timeout.
- With a query message and no header lines, the first query can be sent before the connection is open; the run then
  stops with a "socket is already closed" error. Discarding at least one header line, or a start message the server
  answers, avoids it.
- Every received message is kept until a measurement point returns it, without a limit. If the server sends faster
  than the measurement points run, the returned messages lag more and more behind the newest one.
- Binary messages are returned as bytes, not as text.
- The connection is not reopened if the server closes it; the next points then stop with a timeout.
