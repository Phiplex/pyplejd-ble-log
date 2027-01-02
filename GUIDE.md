# Plejd BLE log: guide

How the **Plejd BLE** page works, as of version 3.2.1. Examples with names and numbers come from one Plejd installation; yours will differ.

## 1. What it is

A Home Assistant integration ([pyplejd-ble-log](https://github.com/Phiplex/pyplejd-ble-log), installed with HACS) with its own **Plejd BLE** page in the sidebar. It shows the Bluetooth mesh messages that Home Assistant's Plejd connection receives and sends. It only reads: it opens no connection of its own and sends nothing.

It needs an integration that connects with pyplejd, such as [hass-plejd](https://github.com/thomasloven/hass-plejd).

Something the Plejd app reads directly from a device may never appear here.

## 2. The page

### How the filters work

Think of each row passing through a series of sieves. **A row is shown only if it passes all of them.** The page remembers your choices until you change them.

| Sieve | Question it asks | Controls |
|---|---|---|
| 1. Dot | **How did the row get here?** | The colored check boxes at the top |
| 2. Address | **Which output, room, button or sensor?** | Addresses list |
| 3. Message kind | **What is the message about?** | Message kinds list |
| 4. Scene | **Which scene or schedule?** | Scene list |
| 5. Content | **Is it interesting?** | Search, Only unknown, Only changes |
| 6. Time | **When?** | From / To, Live |

Your own notes are not hidden by sieves 2 to 5.

The exceptions are a **time view** (see "Looking at a moment" below) and a device's messages opened from the Overview. They set your filters aside for a while: the filters are shown greyed out and can't be changed until you tap **Back**.

### Each control

| Control | What it does |
|---|---|
| **Received** | Messages Home Assistant picked up from the mesh |
| **Sent by HA** | Messages Home Assistant sent |
| **State check answers** | The answers to Home Assistant's own state check (off at first). The question itself is at most a debug line |
| **Debug lines** | Other technical lines from pyplejd, stored only if turned on in the settings |
| **Notes** | Your notes |
| **Addresses** | Nothing ticked shows all. Tick to show only those |
| **Message kinds** | All are ticked. **Untick to hide** a kind, such as clock. **Select all** and **Deselect all** tick or untick everything |
| **Scenes** | Tick to show only those scenes or schedules, optionally with their outputs' reports within 5 s |
| **Search** | Find words or hex |
| **Only unknown** | Show only messages that aren't understood |
| **Only changes** | Hide repeats and clock messages (details below) |
| **Fold repeats** | Merge identical rows. This only tidies what is shown |
| **Live** | On: new rows arrive every 3 seconds. Off: the list stays as it was ("Paused at …") |
| **Reset filters** | All the filters of the message list back to how a new install starts. The Overview keeps its own choices |
| **From / To, Clear** | Limit to a time window, or remove the limit |
| **Note now** | Adds your own note at the moment you tap |
| **Export** | Save the time window as text: everything, or only what the filters show. Line count, **Download**, **Copy** |
| **Tap a message** | Byte drawing, **Note here** (a note at that message's time, shown right after it), and **Export** ±5 s, ±20 s or ±2 min |
| **Tap a note** | **Show next 2 min**, **Show ±20 s**, **Edit note** (the text; the time stays), **Delete note** |
| **Load older** | 200 more rows, or searches further back |

- The **Export** buttons on a message fill in **From / To**, which are remembered too. Tap **Clear** when you are done.
- While Live is on, the list also waits while you search, use Only unknown, have a row open or have loaded older rows.
- **Search** looks through 20,000 rows at a time. If that does not fill the list, it says **Searched back to …**. Tap **Load older** to search further. **Only unknown** looks through the whole log.

### What Only changes hides

| Message | Hidden? |
|---|---|
| `level` report saying the same as the previous one from that output | Yes |
| State check answer saying the same as the previous one | Yes |
| Clock message, received or sent | Yes, always |
| `level` report with a new state or level | No |
| Button press, order, scene, sensor data, unknown message, note | No |

- It never hides a change. It doesn't untick itself.
- If an order changes nothing, the report that follows it is a repeat and is hidden.
- To study the clock, untick Only changes and keep `clock` ticked in the message kinds.

### Looking at a moment

A **time view** shows the messages around one moment. It opens from a note, or from the Plejd panel.

| Opened by | What you see first |
|---|---|
| **Show next 2 min** on a note | The note, then the 2 minutes after it |
| **Show ±20 s** on a note | 20 seconds before the note to 20 seconds after it |
| **Show in Plejd BLE log** on an "Outside Home Assistant" row of the [Plejd panel](https://github.com/Phiplex/hass-plejd-panel) | 20 seconds before and after the lamp's own report. The top names the lamp and the change |

- **Show … before and … after** widens or narrows the view: each side from 0 s to 10 minutes.
- **Back** brings your own list and filters, as they were.

In a time view:

- Rows are **oldest first**, so you read downwards. The normal list is newest first.
- You see received and sent messages and notes, **without repeats and clock messages**.
- Your filters are set aside, including hidden kinds. State check answers and debug lines are not shown. Fold repeats is not used.
- If the time isn't over yet, new rows appear by themselves. This waits while a message is open.
- Tap a message for its byte drawing.
- **Export** saves this time. With "Everything in the window" ticked, it includes all rows of that time, repeats too.
- Tap a message, then **Note here**, to write down what it means or what caused it.
- The filters above are greyed out and can't be changed. **Back** is the way out.

## 3. Overview

Tap **Overview** at the top. There is one row per message kind, unknown ones first.

| Column | Meaning |
|---|---|
| **Count** | How many messages |
| **Different** | How many different contents (address not counted) |
| **Devices** | How many addresses are involved |
| **Last seen** | The latest one |

- **Time** chooses last hour, today or everything kept. **Refresh** counts again.
- Tap a row to see its addresses. **Messages** shows them (tap **Back** to return). **Compare** shows the latest different contents, at most 20. It needs at least 2.
- Only received and sent messages are counted, not state check answers, debug lines or notes.

## 4. Compare

1. In **Messages**, tap **Compare…** above the list.
2. Tap 2 to 20 messages.
3. Tap **Show**.

- One line per message, **oldest first**, byte under byte.
- **Yellow** means the byte differs from the line above.
- **^^** under a column means the byte changed at least once.
- Below: what each line says, and what the bytes are (taken from the longest message).
- A red **Take care** text appears if you mixed devices or message kinds.
- Filters work as usual while you tick. A folded row counts as its newest message.

## 5. Not understood

**Only unknown** and the top of the overview mean unknown **kinds**. A known kind can also hold things nobody understands.

| Mark | Meaning |
|---|---|
| Orange, solid line | Not understood: unknown bytes, or a value without explanation |
| Dotted line | Explained only by a guess, not confirmed |

- The marks show in **Messages** (on the hex line) and in **Compare**.
- In **Overview**, **Not understood** counts the different contents with unexplained bytes. A dash means none.
- **Only with something not understood** hides rows where everything is explained. Rows with guesses stay.
- Explained source numbers: 1 manual, 3 motion, 8 app. Light level: 1 below the limit, 2 above it.
- Level reports end in `00`. It is not explained, but is marked only if it ever differs.
- The list is only as good as what the logger knows. A wrong explanation is not flagged.

## 6. Colors and labels

| Sign | Meaning |
|---|---|
| Green dot | Received |
| Blue dot | Sent by Home Assistant |
| Grey dot, grey text | State check answer |
| Purple dot | Debug line |
| Yellow dot, yellow background | Note |
| Bold text | Unknown message |
| Colored label | Message kind (button, clock, order, level, …) |

**Dot and label answer different questions.** A green dot with the label `level` is a report that arrived as a normal message. A grey dot is an answer to the state check. State check answers and debug lines have no message kind, so the kinds list doesn't affect them.

## 7. Fold repeats and "× N since"

- "× 2" means the exact same message arrived twice. It is shown as one row with the newest time.
- Each repeat must be within 5 minutes of the next.
- Only reports, clock, sensor data and state checks are folded. Button presses and orders are always shown one by one.
- The other copy can be much further down the list.
- The count covers only the rows loaded on the page (200, plus 200 per **Load older**). If it says **or earlier**, the count goes on in rows that are not loaded.
- Export is never folded.

## 8. Addresses

### The idea

Every message on the mesh starts with a number, the **address**. Think of it as the number on a mailbox. A message is not sent over a private line to one unit. It goes out on the mesh, and each unit reacts to the numbers it listens to.

- It is Plejd's own numbering. It is not the unit's Bluetooth (MAC) address.
- It is one byte, so it can be 0 to 255. The site data can set a lower limit (240 in the example installation).
- In the raw hex it is written in hexadecimal: 11 is `0b`, 14 is `0e`, 185 is `b9`.

### What the number means depends on the message

| In this kind of message | The address says |
|---|---|
| Order (on/off, level) | Who should obey |
| Report (state and level) | Which output is talking |
| State check answer | Which output the answer is about |
| Sensor data | Which sensor input it comes from |
| Button press | Nothing about the button. It is 0, and the button is named further into the message |
| Scene | Nothing about the outputs. It is 2 (input or schedule) or 0 (app) |

### Kinds of numbers

| Number belongs to | What it is used for | Example |
|---|---|---|
| A **device** (the physical unit) | Saying which unit a button press came from | 199, a wireless button |
| An **output** | Switching that output, and its reports | 11, BänkSpotten |
| An **input** (its group number) | What the input sends to | 17, input 1 of Vitrin V |
| A **room** | All outputs in the room | 10, ArbetsRummet |
| Special | 0 is everyone. 1 is used by the regular clock message. 2 is used by scene messages | |

**Output** means whatever is connected to it: a lamp, a curtain or another unit.

### One device can have several numbers

A device has its own number. Each output has a number, and so can each input. On a device with one output, the device and output numbers are usually the same (BänkSpotten, 11). The input can share it too, or have its own: input 1 of BänkSpotten uses 11, input 1 of Vitrin V uses 17.

### One output listens to several numbers

Vitrin V listens to three:

| Number | Meaning | So Vitrin V reacts when |
|---|---|---|
| 14 | Itself | Something orders only Vitrin V |
| 12 | Room Köket | The whole kitchen is ordered |
| 17 | The group of its input 1 | That input is used |

This is how one message can switch many outputs: they all listen to the same number.

### A button press, step by step

The hex below is built to show the format, not copied from a real log.

| Step | Message | Meaning |
|---|---|---|
| 1 | `00 0110 0016 0e 00 01` | Button message (address 0): device 14, first input, pressed |
| 2 | `11 0110 0097 01` | Order to 17 (`11` in hex): on |
| 3 | `0e 0110 0098 01 24 25 00` | Vitrin V (14, `0e`) reports: on, 15% |

Reading step 2: `11` is the address, `0110` is the message version and type, `0097` is the on/off order, and `01` means on.

Inputs are counted from 0 inside the message, so `00` is the input the app calls 1.

### Weather sensors

| Address | What it is |
|---|---|
| 185 | Sol/Vind Ute (WSW-01): both the device's number and its input's group number |
| 186 | Sol/Vind Bak (WSW-01), in the same way |

BalkongGardinen listens to 188 (itself), 44 (a room) and 185. That is how Sol/Vind Ute can control it. SovrumsGardinen listens to 189, 34 and 186.

The sensors have no outputs. They only send.

### Wireless buttons

| Address | What it is |
|---|---|
| 199 | A wireless button (WPH-01-LC). Its inputs 2 and 4 send to group 200 |
| 196 | A wireless button (WPH-01-LC). Its inputs control nothing according to the site data |

### Names on the page

The page looks the number up in the site data, in this order: an input group, an output, a room, an input, a device. If nothing fits, it shows "unknown, not in site data". A device without any name is shown by its model.

The list of addresses contains only numbers that appear in stored messages. It is grouped as Outputs, Rooms, Input groups, Buttons and sensors, and Other.

### What is not known

- In the example installation, **190 and 191** were heard on the mesh but are not in its site data.
- **1** appears in the clock message about every 5 minutes. Nothing more is known about it.
- The numbering has unused numbers. They may belong to removed items, but that is a guess.

## 9. Scenes and schedules

### How they relate

- A **scene** is a set of outputs with their levels. It has a number.
- A **schedule** says when something happens: a clock time, or sunset and sunrise. What it does is start a scene.
- A schedule made in the app gets a scene of its own, hidden from the scene list. Schedules and ordinary scenes therefore share one series of numbers.

So the scene number in a message does point to the schedule, when the schedule has its own scene.

**In the example installation's site data**

| Type of scene | How many | Scene numbers |
|---|---|---|
| Made by you | 47 | Various |
| Belongs to a clock-time schedule | 6 | 33, 34, 39, 46, 54, 58 |
| Belongs to a sunset/sunrise schedule | 3 | 35, 52, 59 |

The schedule scenes have names starting with "Auto", such as "Auto Dag-On". The scene list on the page shows them under **Schedules**.

### What the message says

`02 0110 0021 22 00 00 02`

| Part | Meaning |
|---|---|
| `02` | Address 2: started by an input or a schedule |
| `0110` | Message version and type |
| `0021` | Scene command |
| `22` | Scene number 34 (`22` in hex). If the highest bit is set, it means off |
| `00 00` | Not known |
| `02` | Started by: 1 = an input, 2 = a schedule |

The example is built to show the format.

The last byte tells **what started** the scene. The scene number tells **which** one. A scene started from the app has address 0 instead of 2.

The message only carries the number. The name, and the outputs in the scene, come from the site data. An opened scene row lists those outputs.

The 5-second option shows what the scene's outputs reported just afterwards. A report in that time could also have another cause. To see all scene messages, pick **scene** under message kinds.

## 10. Example: the clock

Home Assistant asks a device (in the example, BänkSpotten) for the time, gets an answer, and if needed sends the correct time to everyone. In one case the device was about 4 seconds behind.

## 11. A good way to test something

Everything is logged all the time, whether the page is open or not. A note is only a **bookmark**, so you don't have to be fast.

1. Tap **Note now**, write what you are about to do (for example "flip hall switch") and tap OK. The note gets the time of your first tap.
2. Tap the note, then **Show next 2 min**.
3. Flip the switch. The messages appear under the note within a few seconds.
4. To save them, open **Export** and tap **Download** or **Copy**.
5. Tap **Back** when you're done.

You can flip first and look later, too. To find an old note in a long list, leave only **Notes** ticked at the top, tap the note and choose a button. After **Back**, tick **Received** and **Sent by HA** again.

If you flipped more than 2 minutes after the note, widen the view with **after**.

Found the reason for something afterwards? Tap the message it is about and **Note here**. The note gets that message's time.

## 12. Storage

| | Plejd BLE log | [Plejd panel](https://github.com/Phiplex/hass-plejd-panel) log |
|---|---|---|
| **File** | `/config/.storage/pyplejd_ble.db` | `/config/.storage/plejd_panel.activity.<entry id>` |
| **Format** | SQLite database | JSON text file |
| **Holds** | All captured messages and your notes | Log rows, with nearby messages for "Outside" rows |
| **Kept for** | 7 days (1–30) | 30 days, at most 50,000 rows |

- SQLite is used because this log is large: it adds one row at a time instead of rewriting the whole file.
- `pyplejd_ble.db-wal` and `-shm` are SQLite's working files. Leave them alone while logging runs.
- The plain words and byte drawings are worked out when shown, so a better decoder also applies to older rows.
- Old version 1 log files stay in `/config` until you delete them.

## 13. Settings

Logging on/off, debug lines (off by default) and days to keep (7).

The log uses pyplejd's debug messages behind the scenes. You don't have to set anything, and they don't flood Home Assistant's own log.

## 14. Shared with the Plejd panel

What a message means is written in one file, `plejd_words.py`. The identical file is used by the
[Plejd panel](https://github.com/Phiplex/hass-plejd-panel), whose Log shows the mesh messages around an
"Outside Home Assistant" row. So both explain a message the same way, and something newly understood is added to both.

The panel sees fewer messages: only what is received, and not read requests. It keeps them for 60 seconds, and saves
at most 30 with each "Outside Home Assistant" row. This log keeps everything, also what Home Assistant sends and the
state check answers, for days.

## 15. Install or update

1. HACS > menu > Custom repositories: add `https://github.com/Phiplex/pyplejd-ble-log`, type Integration (first time only).
2. Download or update **pyplejd BLE log** in HACS.
3. Restart Home Assistant.
4. First time: Settings > Devices & services > Add integration > **pyplejd BLE log**.
5. Open **Plejd BLE** in the sidebar and check that logging is on. Reload the browser page after an update.

## 16. Versions and ideas

| Version | What it added |
|---|---|
| 1.x | A text file of pyplejd's messages (replaced by the page in 2.0.0) |
| 2.0.0 | Message list, byte drawings, Mark now, export |
| 2.1.0 | Colored dots, several message kinds with labels, "since" on folded rows |
| 2.2.0 | Device names, several addresses, scene filter, clearer "since" |
| 2.3.0 | Schedules listed apart from scenes |
| 2.4.0 | Filters remembered, hide message kinds, Only changes, pause without Live |
| 2.5.0 | Note view, Only changes also hides clock, Select all / Deselect all |
| 2.5.1 | Only unknown looks through the whole log; a word search says how far back it got |
| 2.6.0 | Overview of message kinds; compare messages byte by byte |
| 2.7.0 | Bytes that are not understood are marked and counted |
| 3.0.0 | Same page, tidier code; message explanations shared with the Plejd panel; Export box fix |
| 3.2.1 | Filters greyed out while a view is open |
| 3.2.0 | Reset filters |
| 3.1.0 | Note here, Edit note, "Note now" (was Mark now), time views that widen and narrow, opening from the Plejd panel |

Ideas, not planned: your own labels for unknown messages; an experiment helper (start, do one thing, stop); a closer look at the weather sensors' messages.
