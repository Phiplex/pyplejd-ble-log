# pyplejd-ble-log

A Home Assistant integration that keeps the Bluetooth messages of [pyplejd](https://github.com/thomasloven/pyplejd)
and shows them on a page of its own, **Plejd BLE** in the sidebar, to learn what happens in the Plejd mesh.

**[GUIDE.md](GUIDE.md)** explains the page in detail: every filter, the overview, comparing messages, addresses,
scenes and schedules, and a good way to test something.

It needs an integration that connects to the mesh with pyplejd, such as
[hass-plejd](https://github.com/thomasloven/hass-plejd). Without one the log stays empty. It only reads pyplejd's
debug messages: it opens no Bluetooth connection and sends nothing. It shows what pyplejd receives and sends over
that connection, which may not be everything the Plejd app exchanges with a device.

## Install

1. HACS > menu > Custom repositories: add `https://github.com/Phiplex/pyplejd-ble-log`, type Integration.
2. Download **pyplejd BLE log** and restart Home Assistant.
3. Settings > Devices & services > Add integration > **pyplejd BLE log** (not needed when updating).

## The page (administrators only)

- Newest first: time, the message in words with name and room, and the raw hex. Tap a message to see it byte by byte.
- Filters: kind of row (received, sent by Home Assistant, state checks, debug lines, notes), one or more
  addresses, message kinds to hide (**Select all** / **Deselect all**), one or more scenes or schedules (optionally with their outputs' reports within 5 s), search, only unknown, time window. **Only changes** hides reports and state
  check answers that repeat what the output said before, and clock messages. Filters are remembered in the browser until changed, and **Reset filters** brings back the defaults; without Live the list
  stays where it was. **Fold repeats** gathers identical reports that are at most
  5 minutes apart, and shows how many and since when.
- A colored dot tells what kind of row it is (same color as its check box). A colored label names the message kind.
- **Live** adds new messages every few seconds. It pauses while a message is open, and while searching.
- A word search looks through 20,000 rows at a time. If that does not fill the list, it says how far back it got;
  **Load older** goes on. **Only unknown** and the other filters have no such limit.
- **Note now** puts a note of your own in the list, at the moment you tapped. **Note here** on a message puts one at
  that message's time. Tap a note to edit its text, or for **Show next 2 min** or **Show ±20 s**: that time, oldest
  first, without repeats and clock messages, until you tap **Back**. **Show … before and … after** widens or narrows it.
- The [Plejd panel](https://github.com/Phiplex/hass-plejd-panel) opens this page at the time of an "Outside Home
  Assistant" row (page address `/pyplejd-ble-log?at=<seconds since 1970>&about=<text>`).
- **Overview** lists every message kind received or sent (unknown on top): count, how many different contents, how
  many addresses, and last seen, for the last hour, today or everything kept. Tap a kind to see its addresses, then
  **Messages** or **Compare** (the latest different contents, at most 20).
- **Compare…** above the list: tap 2 to 20 messages and **Show**. One line each, oldest first, byte under byte;
  a byte that differs from the line above is highlighted, and `^^` marks the bytes that change.
- Bytes that are **not understood** have an orange line (dotted: explained only by an unconfirmed guess), also when
  the message kind is known. The overview counts the different contents that have such bytes, and can show only those.
  The 00 that ends level reports is left unmarked; any other value there is marked.
- **Export** gives the time window as text: everything in it, or only what the filters show. The line count is
  shown first. **Download**, or **Copy** where a download does not work. At most 50,000 lines.

## Settings (Configure on the integration)

- **Logging on**: also the switch `switch.pyplejd_ble_logging`. The position is remembered after a restart.
- **Also keep pyplejd's debug lines** (off by default): connection events, pyplejd's own comments and the like.
  Warnings are always kept.
- **Days to keep**: 7 by default, 1-30. Never more than a million rows.

The messages are in `/config/.storage/pyplejd_ble.db` (SQLite). While logging is on, pyplejd's debug lines do not appear in
Home Assistant's own log; warnings and errors still do.

## Updating from 1.x

The text file is no longer written; old `pyplejd_ble.log*` files stay until you delete them. The 1.x settings for
file size, "only unknown" and extra addresses are gone: everything is kept, and you filter on the page.

## Words and their certainty

What the messages mean is in `plejd_words.py`. The identical file is used by
[hass-plejd-panel](https://github.com/Phiplex/hass-plejd-panel), so both explain a message the same way: change it
here first, raise its `SHARED_VERSION`, then copy it unchanged to the panel. The tests of both repos check that the
file is the agreed copy. Most of what is known comes from pyplejd. Names marked "from another project, not confirmed"
come from [8408323/ha-plejd](https://github.com/8408323/ha-plejd).

## Version 3.2.1

While a time view or a device's messages are shown, the filters are greyed out and can't be changed; **Back**
returns to them. Before, touching a filter left the view without saying so.

## Version 3.2.0

**Reset filters** puts the message list's filters back to how a new install starts.

## Version 3.1.0

Notes at a message's time (**Note here**), editing a note's text, **Note now** (was Mark now), time views
that widen and narrow, and opening from the Plejd panel.

## Version 3.0.0

The code is tidied without changing what the page shows or stores. Fixed: leaving a device's messages (from the
overview) with **Live**, **Clear** or **Mark now** left the **Export** box hidden. "MAC address" keeps its capitals.
The lists of message kinds are quicker on a large database.

Tests: `pip install -r requirements_test.txt && pytest`
