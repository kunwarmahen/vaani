"""The fast lane: what the puck answers itself, with no model.

"Set a timer for ten minutes" went to the agent like any question, and
any question takes the agent half a minute or more. These few have one
right answer and need nobody to think:

    set a timer for ten minutes         a ten minute pasta timer
    how long is left?                   add five minutes to the timer
    cancel the pasta timer              cancel all timers
    what time is it?                    what's the date?
    say that again                      what's the temperature outside?

ONLY THE WHOLE OF WHAT WAS SAID. Each pattern covers the sentence from
its first word to its last, and the length must be one it can read.
"Set a timer for ten minutes and turn off the oven" or "what time is it
in Tokyo" matches nothing here, and goes to the agent as before. A miss
costs the usual wait; a wrong match would do half of what was asked and
say it was done.

THE TEMPERATURE IS PRAHARI'S LAST READING. It keeps one up to date for
the house's watches, so the last is a moment away where a new one takes
seconds, and how old it is is said. No reading, or one too old to mean
anything: the agent's question after all.

WHAT WAS HEARD IS SAID BACK. Fifteen and fifty sound alike through
Whisper, so a timer is confirmed by its length.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

from vaani.runs import HERE as HOW  # noqa: F401 -- said of a run answered here
from vaani.timers import Timer, Timers

HOW_LONG = "For how long?"
#: A reply to "For how long?" is one for this many seconds.
WANTED_WITHIN = 60.0
#: How long "say that again" says it again. Later, whoever is in the room
#: may not be who it was said to.
AGAIN_WITHIN = 300.0
#: Prahari's reading for outside, by the name its template gives it.
OUTSIDE = "outside-temp"
#: A reading this new is "now"; one older than STALE answers nothing.
RECENT = 15 * 60
STALE = 2 * 3600
#: The longest timer: past a day it is a schedule, and the agent's.
LONGEST = 24 * 3600

_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
         "fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = {w: 10 * n for n, w in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
_UNITS = {"hour": 3600, "hr": 3600, "minute": 60, "min": 60, "second": 1, "sec": 1}

_BEFORE = re.compile(r"^(?:(?:ok|okay|hey|please|now|so|and|can you|could you|would you|will you"
                     r"|can i get|can i have|i need|i want|i'd like|let's)\s+)+")
_AFTER = re.compile(r"(?:\s+(?:please|thanks|thank you|for me|now|right now))+$")
#: Words that make a "name" something else: a second request, or a time.
_NOT_A_NAME = frozenset(
    "and then when if to tell turn remind at every tomorrow today tonight morning evening "
    "afternoon noon midnight am pm hour hours minute minutes second seconds on off a an my "
    "timer timers time alarm schedule the what what's how is was did does do no not never set "
    "start said cancel stop pause resume delete clear remove end kill add give check reset "
    "restart extend change make why ago from in".split())

_MAKE = (r"(?:(?:set|start|said|create|make|begin|give me|put on|add|run)(?: up)? )?"
         r"(?:an? |another |the |one )?")
_SET = (
    re.compile(rf"^{_MAKE}(?:(?P<name>.+?) )?timer (?:for )?(?P<long>.+)$"),
    re.compile(rf"^{_MAKE}(?P<long>.+?) timer(?: (?:for|called|named) (?P<name>.+))?$"),
    # as Whisper sometimes writes it
    re.compile(r"^(?:set|start|said) (?:a|the) (?P<name>)time for (?P<long>.+)$"),
)
_BARE = re.compile(r"^(?:set|start|create|make|give me)(?: up)? (?:an? |another )"
                   r"(?:(?P<name>.+) )?timer$")
_LEFT = re.compile(
    r"^(?:how (?:much time|long|much longer)(?: is| do i have| have i got)?(?: left| remaining)?"
    r"|what(?:'s| is) left|check)(?P<on> (?:on|for|in) (?:the |my )?(?:(?P<name>.+) )?timers?"
    r"| (?:the |my )(?:(?P<name2>.+) )?timers?)?$")
_LIST = re.compile(r"^(?:what timers (?:do i have|are (?:there|running|on|set))"
                   r"|(?:do i have|are there|is there) (?:any |a )?timers?(?: running| on| set)?"
                   r"|how(?:'s| is) (?:the |my )?timer(?: doing)?)$")
_CANCEL = re.compile(r"^(?:cancel|stop|delete|clear|remove|end|kill|turn off)"
                     r"(?P<all> (?:all|both|every|all of)(?: of)?)?(?: the| my)?"
                     r"(?: (?P<name>.+?))? timers?$")
_ADD = re.compile(r"^(?:add|give)(?: another)? (?P<long>.+?)(?: more)? (?:to|on) "
                  r"(?:the |my )?(?:(?P<name>.+) )?timer$")
_TIME = re.compile(r"^(?:what time is it|what(?:'s| is) the time|tell me the time"
                   r"|(?:do you )?know what time it is|tell me what time it is)$")
_DATE = re.compile(r"^(?:what(?:'s| is) (?:the date|today's date|the date today|today)"
                   r"|what (?:day|date) is it|what day is (?:today|it today)"
                   r"|tell me (?:the date|today's date))(?: today)?$")
_OUTSIDE = re.compile(r"^(?:tell me )?(?:what(?:'s| is) )?"
                      r"(?:the temperature (?:like )?(?:outside|outdoors)"
                      r"|(?:the )?(?:outside|outdoor) temperature"
                      r"|how (?:cold|hot|warm|cool) is it (?:outside|outdoors|out there|out))$")
_AGAIN = re.compile(r"^(?:say (?:that|it) again|repeat (?:that|it)|what did you (?:just )?say"
                    r"|come again|pardon(?: me)?|(?:sorry )?what was that)$")


def plain(text: str) -> str:
    """What was said, lower case, no punctuation, no "please"."""
    words = text.lower().replace("’", "'")
    words = re.sub(r"(?<!\d)[.]|[.](?!\d)|[^\w' .]", " ", words)
    words = " ".join(words.split())
    return _AFTER.sub("", _BEFORE.sub("", words))


def asks_outside(text: str) -> bool:
    """"What's the temperature outside?" Inside, tomorrow, or in another
    town is the agent's."""
    return bool(_OUTSIDE.match(plain(text)))


def outside(card: dict, now: float | None = None) -> str | None:
    """The reading said aloud, or None when it has none worth saying."""
    try:
        degrees = round(float(card.get("value") or ""))
        read = datetime.fromisoformat(str(card.get("read_at"))).timestamp()
    except (ValueError, OverflowError):
        return None
    old = (time.time() if now is None else now) - read
    if card.get("state") != "active" or old > STALE:
        return None
    said = f"{'minus ' if degrees < 0 else ''}{abs(degrees)} degree{'s' * (abs(degrees) != 1)}"
    if old < RECENT:
        return f"It's {said} outside."
    return f"It was {said} outside {length(60 * round(old / 60))} ago."


def _number(words: list[str]) -> float | None:
    if len(words) == 1:
        word = words[0]
        if re.fullmatch(r"\d{1,5}(?:\.\d+)?", word):
            return float(word)
        if word in ("a", "an"):
            return 1
        if word in _ONES:
            return _ONES.index(word)
        return _TENS.get(word)
    if len(words) == 2 and words[0] in _TENS and words[1] in _ONES[1:10]:
        return _TENS[words[0]] + _ONES.index(words[1])
    if words in (["a", "couple"], ["a", "couple", "of"]):
        return 2
    return None


def seconds(text: str) -> int | None:
    """"Ten minutes", "an hour and a half", "1 hour 30 minutes", "half an
    hour", "two and a half minutes", "90 seconds"; None for anything that
    isn't wholly a length of time."""
    words = text.split()
    total, number, last = 0.0, [], 0
    at = 0
    while at < len(words):
        word = words[at]
        unit = _UNITS.get(word) or _UNITS.get(word.removesuffix("s"))
        if words[at:at + 3] == ["and", "a", "half"]:
            following = words[at + 3] if at + 3 < len(words) else ""
            after = _UNITS.get(following) or _UNITS.get(following.removesuffix("s"))
            if number and after:                    # two and a half minutes
                value = _number(number)
                if value is None:
                    return None
                total, number, last = total + (value + 0.5) * after, [], after
                at += 4
                continue
            if last and not number and at + 3 == len(words):     # an hour and a half
                total += last / 2
                at += 3
                continue
            return None
        if unit:
            value = 0.5 if number in (["half", "a"], ["half", "an"], ["half"]) else _number(number)
            if value is None or (last and unit >= last):
                return None
            total, number, last = total + value * unit, [], unit
        elif word == "and" and last and not number and at + 1 < len(words):
            pass
        else:
            number.append(word)
        at += 1
    whole = round(total)
    return whole if last and not number and 1 <= whole <= LONGEST else None


def _name(text: str | None) -> str | None:
    """A timer's name, "" for none, None when those words aren't one."""
    words = (text or "").split()
    while words and words[0] in ("the", "my", "a", "an", "some"):
        words = words[1:]
    if len(words) > 3 or any(w in _NOT_A_NAME or not w.replace("'", "").isalpha() for w in words):
        return None
    return " ".join(words)


def length(total: float, rough: bool = False) -> str:
    """A length as it is said. ``rough``: what is left, where seconds past
    ten minutes are noise."""
    left = max(0, round(total))
    if rough and left >= 600:
        left = 60 * round(left / 60)
    parts = [(left // 3600, "hour"), (left % 3600 // 60, "minute"), (left % 60, "second")]
    said = [f"{n} {unit}{'s' * (n != 1)}" for n, unit in parts if n]
    return " and ".join([", ".join(said[:-1]), said[-1]] if len(said) > 1 else said) or "no time"


def called(timer: Timer) -> str:
    """"Pasta timer", or "10 minute timer"."""
    if timer.name:
        return f"{timer.name} timer"
    return re.sub(r"(hour|minute|second)s\b", r"\1", length(timer.total)) + " timer"


@dataclass
class Quick:
    """One serve's fast lane. ``answer`` is None when it isn't for here."""
    timers: Timers
    now: Callable[[], datetime] = lambda: datetime.now().astimezone()
    #: puck -> (a timer's name, when its length was asked for)
    _wanted: dict[str, tuple[str, float]] = field(default_factory=dict)
    #: puck -> (the last answer, to whom, when)
    _last: dict[str, tuple[str, str, float]] = field(default_factory=dict)

    def remember(self, puck: str, person: str, words: str) -> None:
        self._last[puck] = (words, person, time.monotonic())

    def answer(self, puck: str, text: str, person: str = "", reply: bool = False) -> str | None:
        """``reply``: the puck was listening for this, no wake word."""
        words = plain(text)
        wanted = self._wanted.pop(puck, None)
        if wanted and reply and time.monotonic() - wanted[1] < WANTED_WITHIN:
            long = seconds(words.removeprefix("for ").removeprefix("make it "))
            if long:
                return self._set(puck, long, wanted[0])
        for step in (self._cancel, self._add, self._new, self._left):
            said = step(puck, words)
            if said is not None:
                return said
        if _TIME.match(words):
            at = self.now()
            return f"It's {at.hour % 12 or 12}:{at:%M} {'AM' if at.hour < 12 else 'PM'}."
        if _DATE.match(words):
            at = self.now()
            th = "th" if at.day in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(
                at.day % 10, "th")
            return f"It's {at:%A}, {at:%B} {at.day}{th}."
        if _AGAIN.match(words):
            kept = self._last.get(puck)
            if kept and kept[1] == person and time.monotonic() - kept[2] < AGAIN_WITHIN:
                return kept[0]
        return None

    def _set(self, puck: str, long: int, name: str) -> str:
        self.timers.add(puck, long, name)
        return f"{name.capitalize()} timer set for {length(long)}." if name else \
            f"Timer set for {length(long)}."

    def _new(self, puck: str, words: str) -> str | None:
        bare = _BARE.match(words)
        if bare and seconds(bare["name"] or "") is None:
            name = _name(bare["name"])
            if name is not None:
                self._wanted[puck] = (name, time.monotonic())
                return HOW_LONG
        for pattern in _SET:
            found = pattern.match(words)
            if not found:
                continue
            long, name = found["long"], _name(found["name"])
            whole = seconds(long)
            if whole is None and not found["name"]:
                # "timer for 10 minutes for the pasta", "timer for pasta for 10 minutes"
                first, _, rest = long.partition(" for ")
                called_ = re.split(r" (?:called|named) ", long)
                if len(called_) == 2:
                    first, rest = called_
                whole, name = seconds(first), _name(rest)
                if whole is None:
                    whole, name = seconds(rest), _name(first)
                if whole is None:               # "a 9 minute pasta timer"
                    parts = long.split()
                    for cut in range(len(parts) - 1, 0, -1):
                        if (whole := seconds(" ".join(parts[:cut]))) is not None:
                            name = _name(" ".join(parts[cut:]))
                            break
            if whole is not None and name is not None:
                return self._set(puck, whole, name)
        return None

    def _pick(self, puck: str, name: str | None) -> list[Timer]:
        """The running timers ``name`` means: its name, or its length."""
        running = self.timers.at(puck)
        if not name:
            return running
        long = seconds(name)
        return [t for t in running if t.name == name or (long and t.total == long)]

    def _told(self, running: list[Timer]) -> str:
        return ". ".join(f"{called(t).capitalize()}: {length(t.left(), rough=True)} left"
                         for t in running) + "."

    def _left(self, puck: str, words: str) -> str | None:
        listed, found = _LIST.match(words), _LEFT.match(words)
        running = self.timers.at(puck)
        if listed:
            return self._told(running) if running else "There's no timer running."
        if not found or words in ("how long", "how much time", "how long is"):
            return None
        on = found["on"] or words.endswith(("timer", "timers"))
        if not on and words.startswith(("what", "check")):
            return None                         # "what's left" of something else
        if not running:
            # with no timer, "how long is left" may be about anything
            return "There's no timer running." if on else None
        name = found["name"] or found["name2"]
        picked = self._pick(puck, name)
        if picked:
            return self._told(picked)
        return f"There's no {name} timer. {self._told(running)}"

    def _add(self, puck: str, words: str) -> str | None:
        found = _ADD.match(words)
        long = seconds(found["long"]) if found else None
        if not found or not long:
            return None
        picked = self._pick(puck, found["name"])
        if len(picked) != 1:
            return self._which(puck, picked, f"add {length(long)} to")
        self.timers.more(picked[0], long)
        return f"Added. {self._told(picked)}"

    def _cancel(self, puck: str, words: str) -> str | None:
        found = _CANCEL.match(words)
        if not found:
            return None
        name = found["name"] if found["name"] not in ("that", "this", "current") else None
        if name and _name(name) is None and seconds(name) is None:
            return None                         # "turn off the light and the timer"
        picked = self._pick(puck, name)
        if name and not self.timers.at(puck):
            return None                         # a timer somewhere else: the sprinklers'
        if len(picked) != 1 and not (picked and (found["all"] or words.endswith("timers"))):
            return self._which(puck, picked, "cancel")
        for timer in picked:
            self.timers.cancel(timer)
        if len(picked) > 1:
            return f"{len(picked)} timers cancelled."
        return f"{called(picked[0]).capitalize()} cancelled."

    def _which(self, puck: str, picked: list[Timer], what: str) -> str:
        running = picked or self.timers.at(puck)
        if not running:
            return "There's no timer running."
        few = "There's no timer like that" if not picked else f"There are {len(running)} timers"
        return f"{few}. {self._told(running)} Say: {what} the {called(running[0])}."
