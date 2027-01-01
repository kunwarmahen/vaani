"""Bias: half of what was asked, done; and a timer nobody hears.

The fast lane answers a few things with no model. The failures worth a
test are a sentence it only partly understood and acted on, a length
heard wrong and not said back, and a timer lost to a restart or to a
puck that was out of reach when it ended.
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime

import pytest

from vaani import timers as kept
from vaani.quick import HOW_LONG, Quick, asks_outside, length, outside, plain, seconds
from vaani.timers import Timers


@pytest.fixture
def told(tmp_path, monkeypatch):
    monkeypatch.setenv("VAANI_STATE", str(tmp_path))
    return []


@pytest.fixture
def quick(told):
    return Quick(Timers(lambda what, t: told.append((what, t.name, t.total))),
                 now=lambda: datetime(2027, 1, 2, 0, 5))


@pytest.mark.parametrize("said, long, name", [
    ("Set a timer for 10 minutes.", 600, ""),
    ("set a timer for ten minutes please", 600, ""),
    ("Okay, can you set a 10-minute timer?", 600, ""),
    ("10 minute timer", 600, ""),
    ("Timer, 5 minutes.", 300, ""),
    ("Set the timer for an hour and a half.", 5400, ""),
    ("Start a timer for 1 hour and 30 minutes", 5400, ""),
    ("set a timer for half an hour", 1800, ""),
    ("set a timer for two and a half minutes", 150, ""),
    ("Set a timer for forty-five seconds.", 45, ""),
    ("Set a pasta timer for 9 minutes.", 540, "pasta"),
    ("set a 9 minute pasta timer", 540, "pasta"),
    ("Set a timer for 9 minutes for the pasta", 540, "pasta"),
    ("set a timer for the rice for 20 minutes", 1200, "rice"),
    ("set a timer for 20 minutes called laundry", 1200, "laundry"),
    ("set a 4 minute timer for tea", 240, "tea"),
    ("Said a time for 10 minutes.", 600, ""),
])
def test_a_timer_is_set_and_its_length_said_back(quick, told, said, long, name):
    words = quick.answer("kitchen", said)
    assert told == [("started", name, long)] and length(long) in words
    assert name.capitalize() in words


@pytest.mark.parametrize("said", [
    "Set a timer for 10 minutes and turn off the oven",
    "set a timer for 10 minutes then tell me the weather",
    "set a timer for 7 pm",
    "set a timer for tomorrow morning",
    "pause timer for 5 minutes",
    "pause the timer for 5 minutes",
    "cancel my timer for 10 minutes",
    "don't set a timer for 10 minutes",
    "why did you set a timer for 10 minutes",
    "what's the time for 10 minutes",
    "remind me to call Ravi in 10 minutes",
    "how much is a kitchen timer",
    "how much is the kitchen timer",
    "what's left",
    "how long",
    "how long is the flight to Detroit",
    "turn off the sprinkler timer",
    "what time is it in Tokyo",
    "what time is my dentist appointment",
    "what day is it on the 14th",
    "stop",
    "say that again",                    # nothing was said yet
    "set a timer for 3 days",
    "set a timer for 10 minutes and",
    "timer 10 minutes ago",
    "set a timer for 10 minutes tell Asha dinner is ready",
    "",
])
def test_anything_more_or_else_is_the_agents(quick, told, said):
    assert quick.answer("kitchen", said) is None and not told


def test_lengths_are_read_whole_or_not_at_all():
    assert seconds("1 hour 5 minutes 10 seconds") == 3910
    assert seconds("twenty five minutes") == 1500 and seconds("a couple of minutes") == 120
    assert seconds("1.5 hours") == 5400
    for no in ("10", "minutes", "ten", "5 minutes 1 hour", "and a half", "10 minutes ago",
               "0 minutes", "half", "5 minutes and"):
        assert seconds(no) is None, no
    assert length(3910) == "1 hour, 5 minutes and 10 seconds" and length(1) == "1 second"
    assert plain("Okay, what time is it, please?") == "what time is it"


def test_left_added_and_cancelled_by_name_by_length_or_all(quick, told):
    assert quick.answer("kitchen", "How much time is left?") is None      # no timer: a question
    assert quick.answer("kitchen", "cancel the timer") == "There's no timer running."
    quick.answer("kitchen", "set a pasta timer for 9 minutes")
    quick.answer("kitchen", "set a timer for 20 minutes")
    left = quick.answer("kitchen", "how much time is left?")
    assert "Pasta timer: 9 minutes left" in left and "20 minute timer: 20 minutes left" in left
    assert quick.answer("kitchen", "how long is left on the pasta timer") == \
        "Pasta timer: 9 minutes left."
    which = quick.answer("kitchen", "cancel the timer")
    assert "There are 2 timers" in which and "cancel the pasta timer" in which
    assert not any(what == "cancelled" for what, *_ in told)
    assert "29 minutes left" in quick.answer("kitchen", "add nine minutes to the 20 minute timer")
    assert told[-1] == ("updated", "", 1740)
    assert quick.answer("kitchen", "Stop the pasta timer.") == "Pasta timer cancelled."
    quick.answer("kitchen", "set a timer for 3 minutes")
    assert quick.answer("bedroom", "cancel all timers") == "There's no timer running."
    assert quick.answer("kitchen", "cancel all the timers") == "2 timers cancelled."
    assert quick.timers.at("kitchen") == []


def test_a_timer_with_no_length_asks_and_takes_only_a_reply(quick, told):
    assert quick.answer("kitchen", "set a tea timer") == HOW_LONG
    assert quick.answer("kitchen", "Four minutes.", reply=True) == "Tea timer set for 4 minutes."
    assert quick.answer("kitchen", "set a timer") == HOW_LONG
    assert quick.answer("kitchen", "four minutes") is None        # woken again: a new question
    assert len(told) == 1


def test_the_clock_and_the_date(quick):
    assert quick.answer("kitchen", "What time is it?") == "It's 12:05 AM."
    assert quick.answer("kitchen", "What's the date today?") == "It's Saturday, January 2nd."
    assert quick.answer("kitchen", "what day is it") == "It's Saturday, January 2nd."


def test_it_is_said_again_only_to_the_one_it_was_said_to(quick, monkeypatch):
    quick.remember("kitchen", "asha", "Two letters came.")
    assert quick.answer("kitchen", "Say that again.", "mahen") is None
    assert quick.answer("kitchen", "Say that again.", "asha") == "Two letters came."
    later = time.monotonic() + 301
    monkeypatch.setattr("vaani.quick.time.monotonic", lambda: later)
    assert quick.answer("kitchen", "say that again", "asha") is None


def test_a_timer_outlives_a_restart_and_waits_for_a_puck_out_of_reach(told, monkeypatch):
    monkeypatch.setattr(kept, "RETRY", 0.01)
    Timers().add("kitchen", 1, "eggs")
    rung, reach = [], [False, False, True]

    async def ring(timer):
        here = reach.pop(0)
        rung.append((timer.name, here))
        return here

    async def go():
        again = Timers(lambda what, t: told.append((what, t.name)), ring)
        again._all[0].ends = time.time() + 0.05
        again.back("kitchen")
        job = asyncio.create_task(again.keep())
        await asyncio.sleep(0.4)
        job.cancel()
        return again

    after = asyncio.run(go())
    assert told == [("started", "eggs")]                 # the puck is told after a restart
    assert rung == [("eggs", False), ("eggs", False), ("eggs", True)]
    assert after.at("kitchen") == [] and Timers()._all == []      # rung once, then gone


def test_one_an_hour_late_is_dropped_and_a_new_one_wakes_the_wait(told):
    rung = []

    async def ring(timer):
        rung.append(timer.name)
        return True

    async def go():
        t = Timers(ring=ring)
        t.add("kitchen", 1, "old").ends = time.time() - 4000
        job = asyncio.create_task(t.keep())
        await asyncio.sleep(0.02)                        # waiting on nothing
        t.add("kitchen", 1, "new").ends = time.time() + 0.05
        t.back("kitchen")
        await asyncio.sleep(0.2)
        job.cancel()

    asyncio.run(go())
    assert rung == ["new"]


def test_the_puck_is_told_and_rung_over_its_own_timer_events(told):
    from aioesphomeapi import VoiceAssistantTimerEventType as Ev

    from vaani.config import Puck
    from vaani.satellite import Satellite

    sent = []

    class Client:
        def send_voice_assistant_timer_event(self, *args):
            sent.append(args)

    async def go():
        sat = Satellite(Puck("kitchen", "h", "k", person="owner"), hear=None, answer=None,
                        speak=None)
        timer = Timers().add("kitchen", 600, "tea")
        assert sat.timer("finished", timer) is False        # not connected: not rung
        sat.client = Client()
        sat.connected.set()
        assert sat.timer("finished", timer) is False        # one with no timers of its own
        sat.rings = True
        assert sat.timer("started", timer) and sat.timer("finished", timer)
        return timer

    timer = asyncio.run(go())
    assert sent == [(Ev.VOICE_ASSISTANT_TIMER_STARTED, timer.id, "tea", 600, 600, True),
                    (Ev.VOICE_ASSISTANT_TIMER_FINISHED, timer.id, "tea", 600, 600, False)]


def test_only_the_temperature_outside_now_is_answered_here():
    for said in ("What is the temperature outside?", "What's the temperature outside right now?",
                 "the outside temperature", "How cold is it outside?", "how hot is it out there"):
        assert asks_outside(said), said
    for said in ("What's the temperature?", "what's the temperature inside",
                 "what's the temperature outside tomorrow", "how cold is it in Detroit",
                 "what's the temperature outside in Detroit", "how cold will it get outside",
                 "turn off the fan when the temperature outside is below 45"):
        assert not asks_outside(said), said


def test_a_reading_says_how_old_it_is_and_a_stale_or_broken_one_says_nothing():
    def card(value="28.6", state="active"):
        return {"value": value, "read_at": "2027-01-01T13:00:00+00:00", "state": state}
    at = datetime.fromisoformat("2027-01-01T13:00:00+00:00").timestamp()
    assert outside(card(), at + 60) == "It's 29 degrees outside."
    assert outside(card("-0.8"), at + 60) == "It's minus 1 degree outside."
    assert outside(card("0.2"), at) == "It's 0 degrees outside."
    assert outside(card(), at + 2400) == "It was 29 degrees outside 40 minutes ago."
    assert outside(card(), at + 7300) is None
    assert outside(card(state="paused"), at) is None
    assert outside(card("rain"), at) is None and outside({}, at) is None
