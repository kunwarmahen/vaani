"""A puck the router moved is found again, by its key."""

import asyncio
import logging

import pytest

from vaani import finding, satellite
from vaani.config import Puck, parse, with_puck


@pytest.fixture
def puck(tmp_path):
    key = tmp_path / "kitchen.key"
    key.write_text("the-kitchen-key\n")
    key.chmod(0o600)
    return Puck("kitchen", "192.168.1.55", str(key), "owner")


def test_only_a_home_network_is_searched():
    near = finding.beside("192.168.1.55")
    assert len(near) == 253 and "192.168.1.58" in near and "192.168.1.55" not in near
    for host in ("8.8.8.8", "kitchen.local", "127.0.0.1", "169.254.3.4", "fe80::1", ""):
        assert finding.beside(host) == []


def house(monkeypatch, devices: dict[str, str]):
    """A network where ``devices`` (address: key) answer the puck port."""
    tried = []

    async def knocks(host, _port, _turn):
        return host in devices

    class Client:
        def __init__(self, host, _port, _password, *, noise_psk=None, **_k):
            self.host, self.psk = host, noise_psk

        async def connect(self, **_k):
            tried.append(self.host)
            if devices.get(self.host) != self.psk:
                raise finding.APIConnectionError("invalid encryption key")

        async def disconnect(self):
            pass

    monkeypatch.setattr(finding, "_knocks", knocks)
    monkeypatch.setattr(finding, "APIClient", Client)
    return tried


def test_it_is_the_one_that_takes_its_key(puck, monkeypatch):
    tried = house(monkeypatch, {"192.168.1.20": "the-study-key", "192.168.1.30": "",
                                "192.168.1.58": "the-kitchen-key"})
    assert asyncio.run(finding.find(puck)) == "192.168.1.58"
    assert tried == ["192.168.1.20", "192.168.1.30", "192.168.1.58"]


def test_others_are_never_taken_for_it(puck, monkeypatch):
    house(monkeypatch, {"192.168.1.20": "the-study-key", "192.168.1.30": ""})
    assert asyncio.run(finding.find(puck)) == ""


def test_a_knock_is_a_real_connection():
    async def go():
        server = await asyncio.start_server(lambda _r, w: w.close(), "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        turn = asyncio.Semaphore(1)
        open_ = await finding._knocks("127.0.0.1", port, turn)
        server.close()
        await server.wait_closed()
        return open_, await finding._knocks("127.0.0.1", port, turn)
    assert asyncio.run(go()) == (True, False)


def test_it_is_looked_for_after_a_minute_and_then_held_there(puck, monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    clock, looks, moves, tries = [1000.0], [], [], []

    async def find(p):
        looks.append(clock[0])
        return "192.168.1.58" if len(looks) == 2 else ""

    async def nap(seconds):
        clock[0] += seconds

    sat = satellite.Satellite(puck, hear=None, answer=None, speak=None,
                              moved=lambda *a: moves.append(a))

    async def connect(_lost):
        tries.append(sat.puck.host)
        if sat.puck.host == "192.168.1.58":
            raise asyncio.CancelledError      # there: enough
        raise OSError("no answer")

    monkeypatch.setattr(satellite.finding, "find", find)
    monkeypatch.setattr(satellite.asyncio, "sleep", nap)
    monkeypatch.setattr(satellite.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(sat, "_connect", connect)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(sat.keep())
    assert looks == [1060.0, 1360.0]          # a minute, then every five
    assert moves == [("kitchen", "192.168.1.58")] and tries[-1] == "192.168.1.58"
    assert "it moved from 192.168.1.55 to 192.168.1.58" in caplog.text


def test_the_new_address_is_written_in_place(puck):
    text = (f'[[puck]]\nname = "kitchen"\nhost = "192.168.1.55"\n'
            f'key_file = "{puck.key_file}"\nperson = "owner"  # me\n')
    after = with_puck(text, "kitchen", {"host": "192.168.1.58"})
    assert parse(after).puck("kitchen").host == "192.168.1.58" and "# me" in after
