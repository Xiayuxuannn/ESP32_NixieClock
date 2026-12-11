#!/usr/bin/env python3
"""8-tube nixie display simulator (no third-party dependencies).

Usage:
    python3 -I tools/display_sim.py "2026.11.21"
    python3 -I tools/display_sim.py "1.8392907"
    python3 -I tools/display_sim.py "12.34.56" --align center
    python3 -I tools/display_sim.py "2026.11.21" --mapping docs/mapping.json

Input rules (see docs/display-spec.md):
    0-9      -> next tube
    . or :   -> decimal point on the previous tube
    space/_  -> explicit blank tube

The optional mapping JSON has this shape:
    {"tube_bits": [[d0, d1, ..., d9, dp], ...]}   # 8 rows, values 0..95 or null
where the number is the *send order* index: 0 is the first bit shifted into
the 595 chain.  With a mapping, the tool also prints the 12-byte (96-bit)
frame in send order.
"""

import argparse
import json
import sys

TUBES = 8

FONT = {
    "0": ("###", "#.#", "#.#", "#.#", "###"),
    "1": ("..#", "..#", "..#", "..#", "..#"),
    "2": ("###", "..#", "###", "#..", "###"),
    "3": ("###", "..#", "###", "..#", "###"),
    "4": ("#.#", "#.#", "###", "..#", "..#"),
    "5": ("###", "#..", "###", "..#", "###"),
    "6": ("###", "#..", "###", "#.#", "###"),
    "7": ("###", "..#", "..#", "..#", "..#"),
    "8": ("###", "#.#", "###", "#.#", "###"),
    "9": ("###", "#.#", "###", "..#", "###"),
    "-": ("   ", "   ", "###", "   ", "   "),
}
BLANK = ("   ", "   ", "   ", "   ", "   ")
DOT = "•"


def parse_text(text):
    """Return (cells, dots). cells: list of int|None; dots: bit mask."""
    cells = []
    dots = 0
    for ch in text:
        if ch.isdigit():
            if len(cells) >= TUBES:
                raise ValueError("too many digits: max 8")
            cells.append(int(ch))
        elif ch in ".:":
            if not cells or cells[-1] is None:
                raise ValueError("decimal point must follow a digit")
            dots |= 1 << (len(cells) - 1)
        elif ch in " _":
            if len(cells) >= TUBES:
                raise ValueError("too many positions: max 8")
            cells.append(None)
        else:
            raise ValueError(f"unsupported character: {ch!r}")
    return cells, dots


def apply_alignment(cells, dots, mode):
    if len(cells) > TUBES:
        raise ValueError("too many positions")
    pad = TUBES - len(cells)
    if mode == "left":
        left = 0
    elif mode == "right":
        left = pad
    else:  # center
        left = pad // 2
    right = pad - left
    return [None] * left + cells + [None] * right, dots << left


def render(cells, dots):
    lines = []
    for row in range(5):
        line = []
        for i, cell in enumerate(cells):
            glyph = FONT["-" if cell is None else str(cell)][row]
            line.append(glyph)
            line.append(DOT if (row == 4 and (dots >> i) & 1) else " ")
        lines.append("".join(line).rstrip())
    lines.append("".join(f"{i:<4}" for i in range(TUBES)).rstrip())
    return "\n".join(lines)


def c_frame(cells, dots):
    values = ", ".join("0xFF" if c is None else str(c) for c in cells)
    return f"display_frame_t f = {{{{{values}}}, 0x{dots:02X}}};"


def pack_96(cells, dots, mapping):
    tube_bits = mapping.get("tube_bits")
    if not isinstance(tube_bits, list) or len(tube_bits) != TUBES:
        raise ValueError("mapping JSON must contain tube_bits with 8 rows")
    bits = [0] * 96
    for t, cell in enumerate(cells):
        row = tube_bits[t]
        if not isinstance(row, list) or len(row) != 11:
            raise ValueError(f"tube_bits[{t}] must have 11 entries")
        if cell is not None:
            idx = row[cell]
            if idx is not None:
                if not (0 <= int(idx) < 96):
                    raise ValueError(f"bit index out of range: {idx}")
                bits[int(idx)] = 1
        if (dots >> t) & 1:
            idx = row[10]
            if idx is not None:
                if not (0 <= int(idx) < 96):
                    raise ValueError(f"bit index out of range: {idx}")
                bits[int(idx)] = 1
    out = []
    for b in range(12):
        value = 0
        for k in range(8):
            if bits[b * 8 + k]:
                value |= 1 << k
        out.append(value)
    return out


def main():
    parser = argparse.ArgumentParser(description="8-tube nixie display simulator")
    parser.add_argument("text", help='e.g. "2026.11.21", "1.8392907", "12.34.56"')
    parser.add_argument("--align", choices=("left", "right", "center"), default="left")
    parser.add_argument("--mapping", help="optional bit mapping JSON")
    args = parser.parse_args()

    try:
        cells, dots = parse_text(args.text)
        cells, dots = apply_alignment(cells, dots, args.align)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(render(cells, dots))
    print()
    print("digit = {" + ", ".join("0xFF" if c is None else str(c) for c in cells) + "}")
    print(f"dots  = 0x{dots:02X}  // bits: " +
          ", ".join(str(i) for i in range(TUBES) if (dots >> i) & 1))
    print(c_frame(cells, dots))

    if args.mapping:
        try:
            with open(args.mapping, "r", encoding="utf-8") as fh:
                mapping = json.load(fh)
            frame = pack_96(cells, dots, mapping)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        print()
        print("96-bit frame (send order, bit 0 first):")
        print("  " + " ".join(f"0x{b:02X}" for b in frame))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
