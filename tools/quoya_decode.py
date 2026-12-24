#!/usr/bin/env python3
"""Decode Quoya remote presses from ESPHome 'Received Pronto' log output.

Usage: python3 quoya_decode.py logfile   (or pipe the log on stdin)
Prints per press: raw frame, remote ID, cmd, counter N, mask K and T = K ^ CRC8(N).
"""
import re, sys
H = 360  # half-bit, us

def crc8_31(b):
    c = b
    for _ in range(8):
        c = ((c << 1) ^ 0x31) & 0xFF if c & 0x80 else (c << 1) & 0xFF
    return c

def pronto_to_us(words):
    w = [int(x, 16) for x in words]
    unit = w[1] * 0.241246
    return [(1 if i % 2 == 0 else -1) * round(v * unit) for i, v in enumerate(w[4:])]

def presses(text):
    """Group pronto words per 'Received Pronto' dump (continuation lines join)."""
    cur = None
    for line in text.splitlines():
        if 'Received Pronto' in line:
            if cur: yield cur
            cur = []
            continue
        words = re.findall(r'\b[0-9A-Fa-f]{4}\b', line.split(']:')[-1])
        if not words: continue
        if cur is None or (words[:2] == ['0000', '006D'] and cur): 
            if cur: yield cur
            cur = []
        cur += words
    if cur: yield cur

def frames(t):
    """Half-bit level strings for each frame following a ~5 ms sync gap."""
    out, i = [], 0
    while i < len(t):
        if t[i] < -4000:
            s, j = '', i + 1
            while j < len(t) and abs(t[j]) < 1500:
                s += ('H' if t[j] > 0 else 'L') * max(1, round(abs(t[j]) / H)); j += 1
            out.append(s); i = j
        else:
            i += 1
    return out

def decode(s):
    bits = ''
    for k in range(0, len(s) - 1, 2):
        p = s[k:k + 2]
        bits += '0' if p == 'HL' else '1' if p == 'LH' else '?'
    if len(bits) == 64: bits += '0'   # trailing half merged into gap
    if len(bits) < 65 or '?' in bits[:65] or bits[0] != '0': return None
    return int(bits[1:65], 2).to_bytes(8, 'big')   # skip start bit

def main():
    text = open(sys.argv[1]).read() if len(sys.argv) > 1 else sys.stdin.read()
    names = {0x97: 'open', 0x37: 'close', 0x57: 'stop'}
    for n, words in enumerate(presses(text), 1):
        try: t = pronto_to_us(words)
        except ValueError: continue
        f = next((d for d in map(decode, frames(t)) if d), None)
        if not f:
            print(f'press {n}: no complete frame'); continue
        K = f[7]; u = bytes(b ^ K for b in f[:6]); x = 0
        for b in f[:6]: x ^= b
        N = f[6] ^ x ^ 0x74
        T = K ^ crc8_31(N)
        print(f'press {n}: frame={f.hex()} ID={u[3]:02X} {u[4]:02X} {u[5]:02X} '
              f'cmd={u[2]:02X}({names.get(u[2], "?")}) N=0x{N:02X} K={K:02X} T={T:02X}'
              + ('' if u[:2] == b'\x00\x09' else '  [unexpected header %s]' % u[:2].hex()))

if __name__ == '__main__':
    main()
