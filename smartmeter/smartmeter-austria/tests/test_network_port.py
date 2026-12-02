"""Reading over a network port (``socket://host:port``) end to end.

An ESPHome ``stream_server`` on an ESP32 forwards the reading head's UART
to TCP. These tests stand in for it with a local TCP server and run the
real transport (``serial_for_url`` via pyserial-asyncio-fast), the real
reader and the supervisor against it.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

import pytest

from smartmeter_austria.profile import get_profile
from smartmeter_austria.serial import read as serial_read
from smartmeter_austria.serial.transport import PortClosedError
from smartmeter_austria.supervisor import ReaderSilentError, ReaderSupervisor, cancel_and_wait
from tests.fake_port import run_until
from tests.fixtures.bgld_sample_frame import build_sample_telegram
from tests.fixtures.wien_sample_frame import build_telegram

Handler = Callable[[asyncio.StreamReader, asyncio.StreamWriter], Awaitable[None]]


class Bridge:
    """A local TCP server that plays the UART-to-TCP bridge."""

    def __init__(self, handler: Handler) -> None:
        self._handler = handler
        self.connections = 0
        self.url = ""
        self._server: asyncio.Server | None = None
        self._tasks: set[asyncio.Task[None]] = set()

    async def __aenter__(self) -> Bridge:
        self._server = await asyncio.start_server(self._serve, "127.0.0.1", 0)
        port = self._server.sockets[0].getsockname()[1]
        self.url = f"socket://127.0.0.1:{port}"
        return self

    async def __aexit__(self, *exc: object) -> None:
        assert self._server is not None
        self._server.close()
        for task in list(self._tasks):
            await cancel_and_wait(task)
        await self._server.wait_closed()

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.connections += 1
        task = asyncio.current_task()
        assert task is not None
        self._tasks.add(task)
        try:
            await self._handler(reader, writer)
        finally:
            writer.close()
            self._tasks.discard(task)


async def _send(writer: asyncio.StreamWriter, steps: list[bytes | float]) -> None:
    for step in steps:
        if isinstance(step, bytes):
            writer.write(step)
            await writer.drain()
        else:
            await asyncio.sleep(step)


async def test_burgenland_telegram_over_socket_url() -> None:
    sample = build_sample_telegram()

    async def meter(_: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        # Split like a Wi-Fi bridge would, with a spike longer than the
        # local idle gap (0.2 s) but shorter than the network one (0.5 s).
        await _send(writer, [0.05, sample.frame[:30], 0.3, sample.frame[30:], 1.0, sample.frame])
        await asyncio.Event().wait()

    received: list = []
    async with Bridge(meter) as bridge:
        reader = get_profile("burgenland").create_reader(
            {"dlms": {"key": sample.key_hex, "port": bridge.url}}, received.append
        )
        task = await run_until(reader.run, lambda: len(received) >= 2, timeout=5.0)

    assert task.cancelled(), f"reader ended early: {task.exception()!r}"
    assert received[0].to_dict() == received[1].to_dict()
    assert received[0].voltage_l1 == sample.values[0]


async def test_wien_telegram_over_socket_url() -> None:
    sample = build_telegram()

    async def meter(_: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await _send(writer, [0.05, sample.frame, 1.0, sample.frame])
        await asyncio.Event().wait()

    received: list = []
    async with Bridge(meter) as bridge:
        reader = get_profile("wien").create_reader(
            {"dlms": {"key": sample.key_hex, "port": bridge.url}}, received.append
        )
        task = await run_until(reader.run, lambda: len(received) >= 2, timeout=5.0)

    assert task.cancelled(), f"reader ended early: {task.exception()!r}"
    assert len(received) == 2


async def test_bridge_closing_the_connection_ends_the_reader() -> None:
    async def meter(_: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await asyncio.sleep(0.05)

    async with Bridge(meter) as bridge:
        reader = get_profile("burgenland").create_reader(
            {"dlms": {"key": "00" * 16, "port": bridge.url}}, lambda _: None
        )
        task = await run_until(reader.run, lambda: False)

    assert isinstance(task.exception(), PortClosedError)


async def test_unreachable_bridge_fails_to_open() -> None:
    async with Bridge(lambda r, w: asyncio.sleep(0)) as bridge:
        url = bridge.url
    # The server is closed now: connecting is refused.
    reader = get_profile("burgenland").create_reader(
        {"dlms": {"key": "00" * 16, "port": url}}, lambda _: None
    )
    task = await run_until(reader.run, lambda: False, timeout=10.0)

    assert isinstance(task.exception(), OSError)


async def test_half_open_connection_is_reopened_by_the_supervisor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A bridge that rebooted leaves a connection with neither data nor EOF.

    The reader blocks on it forever; only the supervisor's silence
    watchdog (``restart_after``) gets a new connection going.
    """
    monkeypatch.setattr(serial_read, "OPTICAL_IDLE_GAP_SECONDS", 0.05)
    sample = build_sample_telegram()

    async def meter(_: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        if bridge.connections == 1:
            await asyncio.Event().wait()  # half-open: silent, never closes
        await _send(writer, [0.05, sample.frame])
        await asyncio.Event().wait()

    received: list = []
    errors: list[Exception] = []
    async with Bridge(meter) as bridge:
        profile = get_profile("burgenland")
        config = {"dlms": {"key": sample.key_hex, "port": bridge.url}}
        supervisor = ReaderSupervisor(
            lambda callback: profile.create_reader(config, callback),
            on_data=received.append,
            on_error=errors.append,
            retry_seconds=0.05,
            stale_after=0.3,
            restart_after=1.0,  # longer than the network idle gap (0.5 s)
        )
        task = await run_until(supervisor.run, lambda: bool(received), timeout=5.0)

    assert task.cancelled()
    assert bridge.connections == 2
    assert [type(err) for err in errors] == [ReaderSilentError]  # stale, then recovered
    assert received[0].voltage_l1 == sample.values[0]
