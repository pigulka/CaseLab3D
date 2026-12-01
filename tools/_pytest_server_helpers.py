from __future__ import annotations

import threading


def start_server_thread(server, *, timeout: float = 2.0):
    """Start ``serve_forever`` and wait until its loop has actually cycled once.

    ``socketserver.BaseServer.shutdown()`` may deadlock when called before
    ``serve_forever()`` is running in another thread.  Test code therefore
    waits for ``service_actions()`` from the server loop before it is allowed
    to continue to request/cleanup logic.
    """
    # R9.12G: obiekty tkinter (Variable/PhotoImage) z wcześniejszych testów UI
    # nie mogą zostać zebrane przez GC w wątku serwera - Variable.__del__
    # woła Tcl z obcego wątku, wątek serwera staje i żądania kończą się
    # TimeoutError (niestabilny test_z137 na świeżej kopii). Zbieramy je tu,
    # w wątku głównym, zanim serwer ruszy.
    import gc
    gc.collect()

    started = threading.Event()
    original_service_actions = server.service_actions

    def service_actions():
        started.set()
        return original_service_actions()

    server.service_actions = service_actions
    thread = threading.Thread(
        target=lambda: server.serve_forever(poll_interval=0.01),
        daemon=True,
    )
    thread.start()
    if not started.wait(timeout):
        server.server_close()
        raise RuntimeError("HTTP test server did not enter serve_forever() in time")
    return thread


def stop_server_thread(server, thread, *, timeout: float = 3.0):
    """Stop an HTTP test server without allowing teardown to block forever.

    ``BaseServer.shutdown()`` is intentionally executed in a daemon helper
    thread because the call waits until ``serve_forever()`` exits.  Tests must
    never be able to wedge the whole pytest process during cleanup.
    """

    shutdown_done = threading.Event()
    shutdown_error = []

    def request_shutdown():
        try:
            server.shutdown()
        except BaseException as exc:  # surfaced in the test thread below
            shutdown_error.append(exc)
        finally:
            shutdown_done.set()

    stopper = threading.Thread(
        target=request_shutdown,
        name="caselab-test-http-shutdown",
        daemon=True,
    )
    stopper.start()

    if not shutdown_done.wait(timeout):
        # Closing the listening socket wakes selectors on platforms where a
        # blocked server loop did not observe the shutdown request promptly.
        sock = getattr(server, "socket", None)
        if sock is not None:
            try:
                import socket as _socket
                sock.shutdown(_socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock.close()
            except OSError:
                pass
        if not shutdown_done.wait(timeout):
            raise RuntimeError("HTTP test server shutdown did not complete in time")

    try:
        server.server_close()
    finally:
        thread.join(timeout=timeout)

    if thread.is_alive():
        raise RuntimeError("HTTP test server thread is still alive after teardown")
    if shutdown_error:
        raise shutdown_error[0]
