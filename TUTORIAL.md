# Vaani, step by step

This takes a Home Assistant Voice puck and makes it talk to your own
agents. You say the wake word, ask your question, and the answer comes
back out of the puck, worked out by the agent that knows your mail,
calendar and accounts. It all happens on your computer.

You need:

* **The puck** (Home Assistant Voice Preview Edition), set up on your
  Wi-Fi once, the usual way. It may still be in Home Assistant for now.
* **Dvara** running, with you in its people list (Sarathi sets this up).
* **Whisper** and **Piper**, the programs that turn speech into words and
  words into speech. If your Home Assistant does voice on this computer,
  you probably have both already.
* A USB-C cable, once, for the backup.

## Step 1 · Install

```
cd ~/Documents/ai/agent
git clone https://github.com/kunwarmahen/vaani
cd vaani && uv sync
```

Check Whisper and Piper are there:

```
curl -s http://127.0.0.1:11435/v1/models | head -c 80     # Whisper
nc -z 127.0.0.1 10200 && echo piper is there              # Piper
```

No Whisper? `podman run -d --name whisper -p 11435:8000
docker.io/fedirz/faster-whisper-server:latest-cpu` (`-cuda` with an
NVIDIA card). No Piper? `podman run -d --name piper -p 10200:10200
docker.io/rhasspy/wyoming-piper --voice en_US-lessac-medium`.

## Step 2 · Back up the puck

Before anything else, keep a copy of everything on the puck. It's how
you'd put it back exactly as it was, and it's also where its key comes
from.

Plug the puck into this computer with USB-C. It shows up as
`/dev/ttyACM0` (`ls /dev/ttyACM*` while it's plugged in; unplug it and
the name goes away). Ordinary users aren't allowed to open it, so
first give yourself permission, one of two ways:

```
sudo setfacl -m u:$USER:rw /dev/ttyACM0     # for now: until you unplug it
sudo usermod -aG dialout $USER              # for good: from your next log-in
```

The first works straight away, but only for this time plugged in. The
second puts you in the group that may use serial ports (`dialout`), so
you never need to do it again, but it only takes effect after you log
out and back in (or restart). Doing both is fine. Without either,
`vaani backup` stops and tells you which line to run.

Then:

```
uv run vaani backup
```

It reads the puck twice (a minute or two each; the puck restarts) and
keeps the copy only if both reads match:

```
kept /home/you/puck-backup/puck-flash.bin (sha256 9e8f861f…); both reads matched.
It holds the puck's Wi-Fi password: keep it private.
```

## Step 3 · Tell Vaani about the puck

Find its address: your router's list, or `avahi-browse -rt
_esphomelib._tcp`. Find your name in Dvara: it's the `[actor.NAME]` in
`~/dvara/actors.toml` (often `owner`).

```
uv run vaani init --puck kitchen --host 192.168.1.55 --person owner --agent minder
uv run vaani key ~/puck-backup/puck-flash.bin
```

Give it Dvara's token (Sarathi keeps it):

```
grep '^DVARA_TOKEN=' ~/.config/sarathi/secrets.env | cut -d= -f2- > ~/.config/vaani/dvara.token
chmod 600 ~/.config/vaani/dvara.token
```

Now check:

```
uv run vaani check
```

You should see the puck by name, its firmware, and who it answers as.
*"the key is wrong"* means the backup's key isn't the one the puck uses:
take a new backup.

## Step 4 · Try each part, quietly

None of these makes the puck speak:

```
uv run vaani say "What's on my calendar tomorrow?" --out q.wav
uv run vaani hear q.wav
uv run vaani ask "In one sentence: what day is it?"
```

`say` makes the sound, `hear` turns it back into words, and `ask` gets
your agent's answer as text. If one fails, it says which program didn't
answer.

## Step 5 · Take the puck from Home Assistant

A puck listens to one helper at a time. In Home Assistant: **Settings →
Devices & services → ESPHome → the puck → ⋮ → Delete**. (Adding it back
later gives it back to Home Assistant; your backup isn't needed for
that.)

Deleting it there also wipes the puck's key, so the key you took from
the backup stops working. You don't have to do anything about it: the
first time Vaani reaches the puck, it gives it a brand-new key and
keeps it in the same key file. The log says so once:

```
kitchen: it had no key (let go by Home Assistant?); gave it a new one, kept in …/kitchen.key
```

Open the port the puck fetches answers from:

```
sudo ufw allow from 192.168.1.0/24 to any port 8799
```

## Step 6 · Talk to it

```
uv run vaani serve
```

```
23:40:02 answers served at http://192.168.1.20:8799/clip/
23:40:03 kitchen: listening (home-assistant-voice-091194, Nabu Casa.Home Assistant Voice PE 26.9.0), answering as owner
```

Say the wake word (*"Okay Nabu"* unless you've changed it, see below),
wait for the ring, and ask *"what's on my calendar
tomorrow?"*. The ring spins while your agent works (a local model can
take half a minute), then the puck says the answer. The log says what
it heard and what it answered:

```
23:41:10 kitchen: woken by 'Okay Nabu'
23:41:42 kitchen: speech -- heard "What's on my calendar tomorrow?", answered 'You have the dentist at 10…'
```

The whole answer is also in Dvara's record of what each message did
(`dvara runs`), marked as come by *vaani*.

**What the puck answers itself.** A few things need no agent, and come
back in about a second:

* *"Set a timer for ten minutes"*, *"set a nine minute pasta timer"*. It
  says the length back; listen for it. The ring counts down, and the puck
  rings until you press its button or say *"stop"*.
* *"How long is left?"*, *"add five minutes to the timer"*, *"cancel the
  pasta timer"*, *"cancel all timers"*.
* *"What time is it?"*, *"what's the date?"*
* *"Say that again"*, within five minutes of the answer.
* *"What's the temperature outside?"*, when Prahari keeps a reading
  called `outside-temp` (`prahari indriya install outside-temp --input
  latitude=… --input longitude=… --as <you in Dvara>
  --runner dvara`). Without one, your
  agent finds out as before.

Say it on its own. *"Set a timer for ten minutes and turn off the oven"*
goes to your agent, which doesn't know about these timers. They outlast a
restart of Vaani. English only. Reminders (*"remind me at seven"*) are
your agent's, and reach your phone.

**When your agent needs your yes.** Some things an agent does need
your say-so first: opening a browser, sending something, spending. At
the puck, it asks you: *"Your agent wants to open google.com. Shall I go
ahead?"*, then listens. Say *"yes"* or *"no"* (*"go ahead"*, *"sure"*,
*"don't"* work too). Anything else gets *"was that a yes or a no?"*
once. The same question is on your phone as well, and whichever you
answer first counts.

A watch is asked in one sentence: what it's called, the site it looks
at and how often, and when it tells you — *"Your agent wants to set up a
watch called Phoenix nonstop under $571: it looks at google.com every 6
hours, and tells you when the fare is below 571. It runs until Sat 31 Oct
23:59. Shall I go ahead?"* — a watch about a day says when it ends.

Saying *"yes"* again while it's still working, with no question asked,
doesn't start anything: the puck says *"I'm still working on that. If I
need a yes, I'll ask you here."*

* **Only you can say yes to your question.** Once the puck knows your
  voice (Step 7), it asks you to say *"yes, go ahead"*, which is long
  enough to tell your voice from someone else's. Another person's yes
  isn't counted, and if it can't tell, it asks you once more and then
  leaves the question on your phone. A *"no"* from anyone always counts.
* **The bigger things need your PIN.** Buying, sending, or changing
  something after your agent read a web page or an email: the puck says
  *"…That needs your PIN, said one digit at a time. Shall I?"*. Say it
  like *"four, seven, oh, nine"*. A wrong PIN gets one more try, then
  the question goes to your phone, and five wrong in an hour locks it at
  the puck for the hour. Set a PIN with `uv run vaani pin set mahen`
  (or on Vaani's page, **People**, **Set a PIN**). It's kept only as a scrambled
  hash, never sent to your agent, and never written in the log or on
  the page. Someone in the room can hear you say it, so pick one you
  don't use for your bank card. With no PIN set, those steps are asked
  on your phone. (A web search that types into a page after reading it
  counts as one of these, so a flight search would ask for it a few
  times. When the question is one of those, the puck adds *"Say yes to
  all to stop asking for the rest of this."* Say *"yes to all, four,
  seven, oh, nine"*, and the rest of that search's steps aren't asked,
  unless your agent reads something new. A purchase still asks every
  time.)

**When it takes a while.** After a minute the puck says *"This is
taking a while. I'll tell you here when it's done."* and the ring stops.
When the answer is ready, the puck says it by itself, and if it asks
you something (or the puck is set to follow up) it listens after, just
as it does after any answer. If the agent needs your yes in the
meantime, the puck asks then, and listens. It doesn't listen after
*"I'll tell you here when it's done"* itself: say the wake word if you
want to ask something else while it works.

**The wake word.** The puck knows three: *Okay Nabu*, *Hey Jarvis* and
*Hey Mycroft*, and listens for one. Choose it with `uv run vaani puck
kitchen --wake-word hey_jarvis` (or with Sarathi in **Settings → Vaani**):
the puck switches within a minute, and Vaani sets it again whenever it
reconnects. Vaani's page says which one it's listening for. Something
close to the wake word (*"OK Jarvis"*) can wake it on a *Very sensitive*
puck; the log and the page then say the wake word the puck thought it
heard. On our puck (firmware 26.9.0) *Hey Jarvis* switched on but never
woke it, however clearly it was said, while *Okay Nabu* works every time;
if a word doesn't wake yours, switch back.

**When it asks you something back**, you can just answer. If the
answer asks a question (*"…it's at 79. Want it set to a different
temperature?"*), even with more words after it, the puck lights up again once it has said it and
listens, with no wake word. Say *"make it 75"* and it's answered as you,
in the same conversation. Say nothing and the ring goes out after a few
seconds.

**If the puck writes down your English as another language** (Vaani's
page shows what it heard), Whisper is guessing. Vaani tells it English
unless you say otherwise; a puck where everyone asks in Hindi gets
`uv run vaani puck kitchen --language hi`, or **Language it hears** in
Sarathi's **Settings → Vaani**. *Let Whisper guess* (`--language auto`)
is for a puck where people mix languages.

**To start a new conversation**, say the wake word, then *"new
conversation"* (or *"start over"*, *"start fresh"*). The puck says
*"Starting fresh. What would you like to ask?"* and listens for your
question. It also starts over by itself after 30 minutes with no
questions from you at that puck, so tomorrow's first question isn't
read against today's talk. Change the 30 (or set 0 for never) with
`uv run vaani puck kitchen --fresh-after 60`, or with Sarathi in
**Settings → Vaani**. Until then everything you ask at that puck is one
conversation, so *"and the one before?"* works. The old one isn't lost:
it's in your conversations on Telegram or the home page (`/chats`). Only
those words on their own start over: *"tell me about the new
conversation with Ravi"* is a question like any other.

## When something's off

| You see or hear | Why | What to do |
|---|---|---|
| The ring lights, then nothing, and the log says nothing | Home Assistant still holds the puck | Step 5 |
| `vaani status` says *not listening: …* (Sarathi's Check: *the kitchen puck isn't listening*) | Vaani is running but can't hold the puck; the reason is on the line | the reason says which: the address, the key, or Home Assistant |
| The log says *it moved from … to …* | Your router gave the puck another address. After a minute out of reach, Vaani tried the addresses nearby with the puck's key and found it | nothing: the new address is in `vaani.toml` |
| *"Sorry, I couldn't reach your agent just now."* | Dvara isn't running, or the token is wrong | `vaani ask "hi"` says which |
| *"Sorry, I couldn't make out any words."* | Whisper heard nothing, or isn't running | `vaani hear q.wav` |
| Vaani's page shows your English written in another script (Urdu, Telugu…), and the answer comes back in it | Whisper was left to guess the language | set the puck's language: **Language it hears** in Sarathi's Settings → Vaani, or `vaani puck kitchen --language en` |
| The ring finishes but no sound | The puck can't reach port 8799 | no `answer fetched by …` line in the log: the `ufw` line in Step 5; `[serve] address` if this computer has several |
| *"There's no timer running"*, but you set one | you set it at another puck, or asked your agent for it | ask at that puck; each keeps its own |
| *"What's the temperature outside?"* still takes a minute | there is no `outside-temp` reading you may see, it's paused, or it's over two hours old | `prahari indriya list --as <you>` |
| `… can be read by others; chmod 600 …` | The key file is open to others | run the `chmod` it shows |
| `/dev/ttyACM0 can't be opened` (backup) | you may not open the puck's USB port | the two `sudo` lines in Step 2 |
| The log says *it had no key … gave it a new one* | You deleted the puck from Home Assistant, which wipes its key | nothing: Vaani gave it a new one. The key in your backup's `api-key.txt` is now the old one |
| Vaani's page: a question ends *Not played* | Vaani answered, the puck never came for the sound | the `ufw` line in Step 5 |

## Watching it: Vaani's page

While `vaani serve` runs, Vaani has a page of its own. Print its
address (it carries the page's key, so keep it to yourself) and open it:

```
uv run vaani page
http://127.0.0.1:8797/#token=…
```

With Sarathi, it's **Voice** in the menu, already signed in. It opens on **Conversations**: what was asked at each puck
and what your agents said back, like a chat. The list on the left has
one conversation per puck per person (*What's the weather tomorrow?*,
*mahen at kitchen, 4 min ago*); pick one to read it on the right.
**Took 7.4 s** under an answer opens its steps. You can't write there: to
carry a conversation on in writing, open Sarathi's home page, where
it's in that person's list. It shows there without a reload,
within about 20 seconds of the question: the question first, and the
answer once the puck has it.

The other three views:

* **Step by step** is the last fifty questions, newest first, each with
  its steps hanging from its line: *Woken by Okay Nabu*, *Heard 0.8 s*,
  *For owner*, *Agent 47 s*, *Spoken 0.4 s*, *Played*. The longer a step
  took, the further it hangs. A red one is where it stopped. *Not
  played* means Vaani answered but the puck never came for the sound:
  that's the firewall (Step 5). A question still being worked on is on
  top, *Agent working* or *Waiting for a yes*, until the puck says the
  answer.
* **Pucks** is each puck: where it listens, its wake word, who it knows
  and which agent it asks, with its last questions as marks (green
  answered, marigold nothing said, red went wrong). One that isn't
  listening is also said at the top of the page, with the reason (*The
  device is using plaintext protocol*, *not reached yet*).
* **People** is each person: **Learn their voice** and **Forget**
  (Step 7), and **Set a PIN** (Step 6).

A question shows up the moment the puck wakes, and fills in as each
step ends. The page checks every second while a question is going and
every few seconds otherwise.

In a terminal, `uv run vaani runs` lists the same questions, one line
each.

## Step 7 · Everyone in the house, each their own

(With Sarathi: tick the people in **Settings → Vaani**, then press
**Learn their voice** under **People** on Vaani's page. The commands below do the same.)

So far the puck answers as one person. To have it tell people apart,
so each gets their own calendar and mail:

1. **Make a "house" person in Dvara** with only the house's accounts
   (Sarathi's Settings → People → Add, Accounts: *None* or a shared
   one). The puck answers as them when it isn't sure who's asking.
2. **List the people on the puck**: `uv run vaani puck kitchen --people
   owner,asha --person house`. That's the same as editing
   `~/.config/vaani/vaani.toml` like this (the old file is kept as
   `vaani.toml.bak`), and it applies from the next question:

   ```toml
   [[puck]]
   name = "kitchen"
   ...
   person = "house"                   # when it isn't sure
   agent = "minder"                   # who answers, unless someone has their own
   people = ["owner", "asha"]
   ```

   Asha has her own agent? `uv run vaani puck kitchen --agent-for
   asha=helper` adds `agents = { asha = "helper" }`, and her questions
   go to *helper* while yours still go to *minder*. She must be allowed
   *helper* in Dvara, as on Telegram. `uv run vaani ask "hello"
   --person asha` tries her road without the puck.

3. **Get the voice model** (once):

   ```
   uv sync --extra voices
   uv run vaani voices fetch
   ```

4. **Each person teaches it their voice**, with `vaani serve` running.
   On Vaani's page, under **People**, press **Learn their voice** on
   *asha*'s row (pick the puck first if she's told apart at more than one). Or in a terminal:

   ```
   uv run vaani voices enroll asha --at-puck kitchen
   ```

   Asha then says the wake word and any sentence at the puck, three
   times. The puck answers *"Got it. 2 more…"*, *"Got it. 1 more…"*,
   then *"Thanks. I know asha's voice now."*

Now *"what's on my calendar?"* is answered from the calendar of whoever
asked. When the puck isn't sure, it begins *"I'm not sure who's asking,
so I'm answering for house."* Starting with *"This is Asha, …"* always
works. `uv run vaani voices list` shows whose voices it knows;
`uv run vaani voices forget asha` deletes one.

If it often isn't sure about someone, teach them again (more samples
help), or lower `threshold` under `[voices]` a little (0.6 to 0.5).

**Someone else answering.** When the puck asks you something back
(*"Which city should I use?"*) and Asha answers instead, it doesn't take
her words as yours: you should hear *"That sounded like asha, and I was
asking owner. owner, what's your answer?"*, and it listens for you. A
plain *yes* or a number is too short to tell voices apart, so that is
still taken as yours; a *yes* to a change is checked by voice where it
matters.

## What it doesn't do yet

* **Real family voices are untried.** The numbers so far come from
  synthetic voices, which differ more than a family's. If it's often
  unsure, teach voices again or lower `threshold` (Step 7).
* **Hey Jarvis** switches on but never woke our puck. If a wake word
  doesn't work on yours, go back to Okay Nabu.
