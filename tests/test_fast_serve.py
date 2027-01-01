"""The fast lane as `vaani serve` has it: answered without Dvara, rung at
the puck, and everything else still asked of the agent."""

from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime

from vaani import serving
from vaani.config import Config, Puck
from vaani.run import Said


def test_a_timer_never_reaches_dvara_and_rings_at_the_puck(tmp_path, monkeypatch):
    monkeypatch.setenv("VAANI_STATE", str(tmp_path / "state"))
    monkeypatch.setenv("VAANI_CONFIG", str(tmp_path / "config"))
    monkeypatch.setenv("VAANI_DVARA_TOKEN", "t")
    key = tmp_path / "k"
    key.write_text("x")
    key.chmod(0o600)
    puck = Puck("kitchen", "127.0.0.1", str(key), person="owner", agent="minder",
                follow_up=True)
    conf = Config(pucks=(puck,), host="127.0.0.1", port=0, address="127.0.0.1", page_port=0)
    monkeypatch.setattr(Puck, "key", lambda _s: "x")
    monkeypatch.setattr(serving.settings, "load", lambda *_a: conf)
    asked, events, spoke = [], [], []
    monkeypatch.setattr(serving.dvara, "ask",
                        lambda text, **_k: asked.append(text) or {"text": "Sunny."})
    monkeypatch.setattr(serving.dvara, "asks", lambda *_a, **_k: [])
    monkeypatch.setattr(serving.speaking, "speak", lambda words, **_k: spoke.append(words) or b"")
    monkeypatch.setattr(serving.flac, "from_wav", lambda wav: wav)
    done = {}
    readings = {"outside-temp": {"value": "28.6", "state": "active",
                                 "read_at": datetime.now(UTC).isoformat()}}

    def reading(name, *, person, **_k):
        if name not in readings or person != "owner":
            raise serving.dvara.DvaraError("Dvara said no: no such reading")
        return readings[name]
    monkeypatch.setattr(serving.dvara, "reading", reading)

    class Sat:
        def __init__(self, puck, *, answer, told, **_rest):
            self.puck, self.answer, self.told = puck, answer, told
            self.connected, self.rings, self.run, self.wakes = asyncio.Event(), True, None, {}

        def timer(self, what, timer):
            events.append((what, timer.name))
            return True

        async def announce(self, _url, _words, **_k):
            return True

        async def keep(self):
            self.connected.set()
            self.told("kitchen", "")
            said = Said()
            done["set"] = await self.answer(self.puck, "Set an egg timer for 1 second.", b"",
                                            said)
            done["settled"], done["how"] = said.settled, said.how
            until = time.time() + 5
            while ("finished", "egg") not in events and time.time() < until:
                await asyncio.sleep(0.05)
            said = Said()
            done["asked"] = await self.answer(self.puck, "What's the weather?", b"", said)
            done["asked settled"] = said.settled
            done["again"] = await self.answer(self.puck, "Say that again.", b"", Said())
            done["out"] = await self.answer(self.puck, "How cold is it outside?", b"", Said())
            readings.clear()
            done["no reading"] = await self.answer(self.puck, "How cold is it outside?", b"",
                                                   Said())
            raise asyncio.CancelledError

    monkeypatch.setattr(serving, "Satellite", Sat)
    try:
        asyncio.run(serving.serve(conf))
    except asyncio.CancelledError:
        pass
    assert done == {"set": "Egg timer set for 1 second.", "settled": True,
                    "how": "answered here, no model", "asked": "Sunny.",
                    "asked settled": False, "again": "Sunny.",
                    "out": "It's 29 degrees outside.", "no reading": "Sunny."}
    assert asked == ["What's the weather?", "How cold is it outside?"]
    assert events == [("started", "egg"), ("finished", "egg")]
    assert spoke == ["Your egg timer is done."]
