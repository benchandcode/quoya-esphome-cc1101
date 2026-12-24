# Quoya shade RF protocol (reverse-engineered)

Status: **working** - an ESP32 + CC1101 emulating the remote controls the shade
(open/close/stop) using the original remote's ID. Everything below was derived
from ~20 captured presses of a single remote; treat it as community notes, not a spec.

## Physical layer
- 433.92 MHz, ASK/OOK, no sub-carrier.
- Manchester coding, half-bit **H ≈ 360 µs** (bit ≈ 720 µs).
  - `0` = high then low, `1` = low then high. Adjacent equal halves merge
    into ~720 µs pulses.

## Press structure
```
[wake-up] [sync] [start bit] [64 data bits] [gap]   x3 frames
```
- **Wake-up:** 33 high/low pulse pairs of H/H before the first frame, 9 before repeats.
- **Sync:** the low after the last wake-up pulse stretches to ≈ 4.95 to 5.05 ms.
- **Start bit:** one Manchester `0`.
- **Data:** 64 bits, MSB first, bytes f0..f7.
- **Gap:** ≈ 2.9 to 3.3 ms low between frames (frame-to-frame period is constant,
  ~49.7 ms, so the gap looks longer when the last bit is `0`); ~8 ms after the last frame.
- The remote sends 3 frames per press. Our implementation sends the 3-frame
  burst twice, 10 ms apart.

## Frame layout
Plain bytes `t = {0x00, 0x09, cmd, ID0, ID1, ID2}`, counter `N` (8 bit), mask `K`:

| byte | value |
|---|---|
| f0..f5 | `t[i] ^ K` |
| f6 | `(N ^ 0x74) ^ (f0 ^ f1 ^ f2 ^ f3 ^ f4 ^ f5)` |
| f7 | `K` (sent in clear) |

Since six bytes are each XORed with K, K cancels in the XOR, so f6 depends only on N, cmd and ID.

## Mask K (the important part)
K is **not random**:
```
K = CRC8(poly 0x31, init 0x00, no reflection, data = [N]) ^ T[cmd]
```
For the one remote analysed:

| cmd | button | T |
|---|---|---|
| 0x97 | Open  | 0x2D |
| 0x37 | Close | 0x9A |
| 0x57 | Stop  | 0x18 |

All three commands confirmed working on the motor. The model fits every captured
frame (N = 0x03 to 0x13 and 0xF1 to 0xF3, all three buttons). A frame with a valid N
but a random K is ignored by the motor.

## Counter N
- Increments by 1 on every press, shared across all buttons.
- 8 bits wide as far as we can tell.

## Unknown / open questions
- **How T is derived per remote.** T depends on cmd and very likely on the
  remote ID/serial; no simple CRC over ID+cmd reproduced it. So you must
  capture your own remote and read T off with the decoder.
- **Pairing a new (virtual) ID.** Attempts to pair a made-up ID failed,
  probably because T for that ID is unknown. Current approach clones an
  existing paired remote's ID.
- **Counter rollover.** Behaviour at 0xFF → 0x00 is untested.
- **Counter enforcement is loose:** the motor accepted a replayed frame with an
  old counter (N=3 after N had reached 0xF3). It is unclear if there is any
  window at all. Do not rely on this for security; also note this means anyone
  with a capture can replay your remote.
- Byte 0 (0x00) and byte 1 (0x09) meaning unknown (possibly channel/type).

## How it was figured out
1. Captured presses with the CC1101 receiver in ESPHome (`dump: pronto`).
2. Converted Pronto to µs, sliced at the ~5 ms sync, Manchester-decoded.
   An early off-by-one (treating the start bit as data) produced nonsense IDs.
3. Noticed f7 = XOR mask for f0..f5 → constant `00 09 cmd ID ID ID`.
4. Found f6 = (N^0x74)^xor(f0..f5) with N incrementing by 1 per press.
5. Raw replay of a capture moved the shade but generated frames didn't.
   A bit-identical generated frame worked, so the waveform was fine. K then
   turned out to be the problem: flipping N's bit 0 always flipped K by 0x31,
   and other bits by 0x62, 0xC4, 0xB9, … i.e. CRC-8 poly 0x31.

Likely chip: a Binthen BE301-style rolling-code encoder (**unconfirmed**).
Quoya motors are rebranded hardware; other brands using the same receiver may work too.
