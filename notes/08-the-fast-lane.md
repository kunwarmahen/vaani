# 08. The fast lane

Every question to the puck took the agent 35 to 60 seconds, whatever it
was. "New conversation" took none, because Vaani answers that itself. So
now do timers, the time, the date, "say that again" and the temperature
outside (`quick.py`).

**ONLY THE WHOLE OF WHAT WAS SAID.** "Set a timer for ten minutes" is a
timer. "Set a timer for ten minutes and turn off the oven" is not: a fast
answer there would do half and sound like all. Each pattern covers the
sentence from end to end, and anything else goes to the agent as before.
Missing one costs the usual wait. Taking one wrongly costs more.

**THE LENGTH IS SAID BACK**, because Whisper can hear fifteen as fifty.

**THE PUCK RINGS, VAANI KEEPS THE TIME.** The puck has timers of its own:
it shows them on its ring, and rings until its button or "stop". Vaani
tells it, and says which timer first when it has a name or others are
running. They are kept in `timers.json` by the clock on the wall, so a
rebuild in the middle of cooking loses none. A puck out of reach when one
ends rings when it's back and says how late it is.

**NOT LISTENED AFTER.** A puck that follows up would listen to the room
after "Timer set", with nothing to follow. It doesn't.

**"SAY THAT AGAIN" IS FOR FIVE MINUTES, AND FOR THE SAME PERSON.** An
answer may be somebody's mail.

**THE TEMPERATURE IS THE LAST READING, WITH ITS AGE.** "What is the
temperature outside?" took over a minute. Prahari already keeps
`outside-temp` up to date for the house's watches, and its last value
comes back in a third of a second; a new one takes seven. So the puck
says the last: "It's 29 degrees outside", or, when it's older than
fifteen minutes, "It was 29 degrees outside 40 minutes ago." With no
reading by that name, a paused one, or one over two hours old, the
question goes to the agent.

**ASKED THROUGH DVARA** (`GET /reading`), as the person asking. Prahari's
own key would let a puck make and delete watches. Dvara's answer leaves
out what the reading looks at: a weather address is where the house is.

## What it doesn't do

* **Your agent doesn't know.** It can't see these timers, and "the one I
  just set" means nothing to it.
* **English only.** Other languages go to the agent.
* **Reminders and alarms** ("remind me at seven") are still the agent's:
  they are schedules, and reach your phone.
