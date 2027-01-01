"""A puck that moved, found again.

A router may give a puck another address after a power cut or a week in
a drawer, and Vaani went on knocking at the old one for as long as it
was left to. So when a puck hasn't answered for a while, Vaani looks for
it: every address beside the old one (its /24, a home network's size) is
tried for the port pucks answer on, and each that answers is tried with
THIS puck's key.

THE KEY IS WHAT SAYS IT'S THE PUCK. Each has its own, so another puck, or
any other ESPHome device in the house, refuses the connection and is left
alone. One that has no key at all is left alone too: only a puck at the
address you wrote is ever given one.

ASKED BY ADDRESS, NOT BY NAME. Pucks also announce themselves (mDNS), but
those announcements don't cross into a container's network, where Vaani
usually runs; an ordinary connection does.

ONLY AT HOME. An old address that isn't a private one, or is a name, is
not searched around.
"""

from __future__ import annotations

import asyncio
import ipaddress
from dataclasses import replace

from aioesphomeapi import APIClient, APIConnectionError

from vaani.config import Puck

#: Seconds a puck is out of reach before it is looked for.
LOOK_AFTER = 60.0
#: Seconds between looks while it still isn't found.
LOOK_EVERY = 300.0
#: Seconds an address has to take a connection, and how many at once.
KNOCK = 1.0
AT_ONCE = 64
#: Seconds a device has to accept the key.
GREET = 10.0


def beside(host: str) -> list[str]:
    """The other addresses of ``host``'s home network; none when ``host``
    isn't a private IPv4 address."""
    try:
        at = ipaddress.IPv4Address(host)
    except ValueError:
        return []
    if not at.is_private or at.is_loopback or at.is_link_local:
        return []
    net = ipaddress.ip_network(f"{at}/24", strict=False)
    return [str(a) for a in net.hosts() if a != at]


async def _knocks(host: str, port: int, turn: asyncio.Semaphore) -> bool:
    async with turn:
        try:
            _, writer = await asyncio.wait_for(asyncio.open_connection(host, port), KNOCK)
        except (OSError, TimeoutError):
            return False
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass
        return True


async def _takes_its_key(puck: Puck) -> bool:
    client = APIClient(puck.host, puck.port, None, noise_psk=puck.key(), client_info="vaani")
    try:
        await asyncio.wait_for(client.connect(login=True), GREET)
        return True
    except (APIConnectionError, OSError, TimeoutError):
        return False
    finally:
        try:
            await client.disconnect()
        except (APIConnectionError, OSError, TimeoutError):
            pass


async def find(puck: Puck) -> str:
    """The address ``puck`` answers at now, or ""."""
    if not puck.key():                 # no key, nothing to know it by
        return ""
    hosts = beside(puck.host)
    turn = asyncio.Semaphore(AT_ONCE)
    there = await asyncio.gather(*(_knocks(h, puck.port, turn) for h in hosts))
    for host, answers in zip(hosts, there, strict=True):
        if answers and await _takes_its_key(replace(puck, host=host)):
            return host
    return ""
