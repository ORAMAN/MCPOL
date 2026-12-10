import socket

from mcp_runtime import _tcp_probe


def test_tcp_probe_detects_listening_endpoint():
    listener = socket.socket()
    try:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        port = listener.getsockname()[1]

        available, reason = _tcp_probe(f"http://127.0.0.1:{port}/mcp")

        assert available is True
        assert reason == ""
    finally:
        listener.close()


def test_tcp_probe_reports_unavailable_endpoint():
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    listener.close()

    available, reason = _tcp_probe(f"http://127.0.0.1:{port}/mcp", timeout=0.2)

    assert available is False
    assert reason
