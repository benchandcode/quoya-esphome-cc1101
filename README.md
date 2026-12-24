# Quoya drapes and Somfy RTS blinds with ESPHome + CC1101

Control Quoya 433 MHz motorised drapes (and Somfy RTS blinds) from Home Assistant
with an ESP32 and a CC1101 radio. The Quoya side works by emulating your existing
rolling-code remote; the Somfy side acts as new virtual RTS remotes that you pair
with each blind.

Companion write-up: Bench and Code, "Quoya Drapes and Somfy Blinds on One ESP32 + CC1101".

## What's in this repo

| File | Purpose |
|---|---|
| `quoya-cc1101.yaml` | Quoya only: Open/Close/Stop buttons, a `cover` and a counter. Start here if you only have Quoya. |
| `master-bed-rf.yaml` | Combined bridge: Quoya drapes plus three Somfy RTS blinds on the same ESP32 + CC1101. |
| `tools/capture-snippet.yaml` | `remote_receiver` block to add while capturing your remote. |
| `tools/quoya_decode.py` | Decodes ESPHome "Received Pronto" logs into remote ID, command, counter N, mask K and T. |
| `PROTOCOL.md` | Reverse-engineered notes on the Quoya RF protocol. |
| `secrets.yaml.example` | Template for your `secrets.yaml`. |

## Hardware

- ESP32 dev board (`esp32dev`)
- CC1101 433 MHz module (make sure it is the 433 MHz variant) with antenna

## Wiring

| CC1101 | ESP32 |
|---|---|
| VCC | 3V3 (not 5 V!) |
| GND | GND |
| SCK | GPIO18 |
| MOSI (SI) | GPIO23 |
| MISO (SO) | GPIO19 |
| CSN | GPIO5 |
| GDO0 | GPIO13 (TX data) |
| GDO2 | GPIO4 (RX, only needed for capturing) |

All pins are substitutions at the top of `quoya-cc1101.yaml`.

## Setup (Quoya)

1. Copy `quoya-cc1101.yaml` (or `master-bed-rf.yaml`) into your ESPHome config
   folder and copy `secrets.yaml.example` to `secrets.yaml`, then fill in your
   own values.
2. **Capture your remote** (next section) to get your ID, T values and current counter.
3. Fill in the remote ID bytes (`remote_id0..2`, or `quoya_id0..2` in
   `master-bed-rf.yaml`), `t_open/t_close/t_stop`, and set the start counter a
   few above the last N you saw.
4. Flash. Press Open and check the log line `TX cmd=97 N=... K=...`.

The ID bytes in both YAML files (`0x12 0x34 0x56` and `0xAA 0xBB 0xCC`) are
placeholders.

## Finding your remote ID

1. Add `tools/capture-snippet.yaml`'s `remote_receiver` block (or use the
   receiver already in `master-bed-rf.yaml`), flash, and open the logs.
2. Press each button (Open, Close, Stop) 2 or 3 times, a few seconds apart.
3. Save the log and run `python3 tools/quoya_decode.py my.log`. You get lines like
   `ID=AA BB CC cmd=97(open) N=0x2A K=.. T=2D`.
4. Use the ID, the T per button (same every press), and N+1 or higher as the start counter.

The example T constants (0x2D/0x9A/0x18) come from **one** remote; yours will
very likely differ. If a button does nothing, T or the ID is wrong.

## Somfy RTS blinds (`master-bed-rf.yaml`)

- Somfy RTS is sent at 433.42 MHz, Quoya at 433.92 MHz. The radio retunes before
  each Somfy transmission and returns to 433.92 MHz afterwards to listen.
- Each blind gets its own 24-bit virtual remote address (`somfy_address`,
  `somfy_address_2`, `somfy_address_3`) and its own rolling code stored in flash.
- To pair: put the blind into pairing mode with the Prog button on an existing
  paired Somfy remote (see your Somfy manual), then press that blind's
  **Prog** button in Home Assistant.
- Each blind gets Up / My / Down / Prog buttons and a `cover`; **Somfy All**
  buttons send the command to all three blinds in turn, 300 ms apart.

## Home Assistant

`quoya-cc1101.yaml` gives you `cover.<device>_shade` plus Open/Close/Stop
buttons and a `Counter` number. `master-bed-rf.yaml` gives you a
`cover` for the Quoya drapes (`device_class: curtain`) and one for each Somfy blind.

```yaml
automation:
  - alias: Close drapes at sunset
    trigger: { platform: sun, event: sunset }
    action:
      - action: cover.close_cover
        target: { entity_id: cover.quoya_shade_shade }
```

The Quoya cover is `assumed_state` with no position: HA doesn't know where the drapes are.

## Limitations

- Clones your existing Quoya remote's ID; pairing a brand-new virtual Quoya remote is not solved.
- Quoya T derivation per remote unknown; must be captured.
- One Quoya remote ID per config (duplicate the script for more).
- Quoya counter rollover at 0xFF untested. Using both the real remote and HA moves
  the same counter; if one stops working, press it a couple more times or raise the
  `Counter` number.
- No position feedback.
- Tested on one Quoya motor/remote and one set of Somfy RTS blinds.

## Disclaimer

Unofficial, not affiliated with Quoya or Somfy. Reverse-engineered for interoperability
with equipment you own. Only transmit on frequencies and power levels permitted in your
country. Use at your own risk.

## License

MIT. See [LICENSE](LICENSE).

See [PROTOCOL.md](PROTOCOL.md) for the protocol details.
