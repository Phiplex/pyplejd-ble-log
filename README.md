# pyplejd-ble-log

A Home Assistant integration that writes the Bluetooth messages of [pyplejd](https://github.com/thomasloven/pyplejd)
to a file, to find out what happened in the Plejd mesh before a light changed.

It needs an integration that connects to the mesh with pyplejd, such as
[hass-plejd](https://github.com/thomasloven/hass-plejd). Without one the log stays empty. It only reads pyplejd's
debug messages: it opens no Bluetooth connection and sends nothing.

## Install

1. HACS > menu > Custom repositories: add `https://github.com/Phiplex/pyplejd-ble-log`, type Integration.
2. Download **pyplejd BLE log** and restart Home Assistant.
3. Settings > Devices & services > Add integration > **pyplejd BLE log**.

No line in `configuration.yaml` and no debug setting is needed.

## Use

- **Switch** `switch.pyplejd_ble_logging`: on writes to the file; off stops and restores pyplejd's normal logging.
  Files are kept, and the position is remembered after a restart.
- The same on/off is under **Configure** on the integration (**Logging on**, then Submit).
- **Log only unknown messages** (under **Configure**): keeps only received messages whose command number is
  neither named in pyplejd nor the clock (`001b`), one line each, plus warnings. A known command with contents
  that are not decoded yet (for example in a sensor report, `0420`) is not kept.
- **Also log everything from these addresses** (under **Configure**, for example `185, 186`): with "only unknown"
  on, keeps every message from these mesh addresses too. Use it for devices pyplejd cannot read yet, whose
  messages use a known command number.
- **File**: `/config/pyplejd_ble.log`, with older ones `pyplejd_ble.log.1`, `.2` and so on.
- **Size**: 5 MB per file and 5 older files by default (about 30 MB). The oldest is deleted when a new one starts.
  Change it with **Configure** on the integration.
- While logging is on, pyplejd's Bluetooth debug lines do not appear in Home Assistant's own log.
  Warnings and errors still do.

Show one minute:

    grep -h "^2026-12-31 10:44" /config/pyplejd_ble.log* | sort

## Reading a `lastdata` line

The hex string is: address (2 characters), `01`, type (2), command (4), data.

| Command | Meaning |
|---|---|
| `0016` | Button: input address, button, ..., state. Last byte `00` = release, otherwise press (wired: `01`) |
| `0021` | Scene or schedule |
| `0097` / `0098` | Output on/off, level |
| `0420` | Sensor report |
| `001b` | Clock |

`Write:` lines are commands sent by Home Assistant.
