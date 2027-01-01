# 07. A puck that moved

On 31 December 2026 the kitchen puck came back on the Wi-Fi after weeks
away. Its router gave it 192.168.1.58. Vaani's file said 192.168.1.55,
so Vaani knocked at .55 every few seconds and would have gone on doing so.

**AFTER A MINUTE OUT OF REACH, IT IS LOOKED FOR.** Vaani tries the puck's
port at every address beside the old one, then again every five minutes
until the puck is back. A look takes about five seconds (`finding.py`).

**ITS KEY SAYS WHICH ONE IT IS.** Every device that answers is tried with
this puck's key. Only the puck takes it. Another puck or another ESPHome
device refuses, and nothing is sent to it. A device with no key is never
given one here.

**THE NEW ADDRESS IS WRITTEN DOWN** in `vaani.toml` (the file before it is
`vaani.toml.bak`), so the next start goes straight there.

**WHY NOT LISTEN FOR ITS NAME.** Pucks announce themselves on the network,
but the announcements don't reach into a container, where Vaani runs.

**WHAT IT DOESN'T DO.** It searches only a home network, and only the 254
addresses around the old one. A puck moved to another network (a guest
Wi-Fi) has to be told: change `host` in `vaani.toml` and restart Vaani.
