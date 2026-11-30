#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
locpkg_build.py — rebuild a LocalizationPackage (FD8 UI / FD9 dialogue) from a translated TSV
==============================================================================================
Assassin's Creed IV: Black Flag Resynced stores its text in a LocalizationPackage that is
compressed with a grammar dictionary built for ENGLISH. Re-encoding a translation with that
dictionary blows up the size (every accented / non-English character costs several bytes),
so long blocks overflow the 16-bit (65535-byte) block limit and the game data breaks.

This script REBUILDS the dictionary with Re-Pair grammar compression over YOUR final text,
so common sequences in your language become tokens and the text packs as tightly as English.
The decoding format the game uses is unchanged — only the dictionary content changes, and
the game reads the dictionary from the resource itself. Any Unicode text works (accented
Latin like Romanian ă â î ș ț, Greek, Cyrillic...) as long as the font has the glyphs.

Every build is verified with a full round-trip decode before anything is written.

Usage (Python 3, no dependencies):
  python locpkg_build.py build DataPC_boot_patch_02.forge ui_ro.tsv  --fd8 -o ui_ro.bin
  python locpkg_build.py build DataPC_boot_patch_02.forge dlg_ro.tsv --fd9 -o dlg_ro.bin

Keys missing from your TSV keep the original English text. A full rebuild of the dialogue
file takes seconds (Re-Pair runs in pure Python).

Author: G14VVH5 — MIT license (see LICENSE).
"""
import argparse, struct, sys, time, heapq
from collections import Counter

MARK = bytes.fromhex("b58983d2")


# ───────────────────────── parse / decode ─────────────────────────────────
def parse(data):
    m = data.find(MARK)
    if m < 0:
        raise SystemExit("LocalizationPackage marker not found")
    p = m + 8
    u16 = lambda o: struct.unpack_from(">H", data, o)[0]
    u32 = lambda o: struct.unpack_from(">I", data, o)[0]
    i = p
    A = u16(i); i += 2
    B = u16(i); i += 2
    ent = [(u16(i + k * 4), u16(i + k * 4 + 2)) for k in range(B)]
    i += B * 4
    C = u16(i); i += 2
    recs = []
    for k in range(C):
        o = i + k * 16
        recs.append((struct.unpack_from(">Q", data, o)[0], u32(o + 8), u32(o + 12)))
    blocks = []
    for (h, offA, offB) in recs:
        bo = p + offB
        N = u16(bo); bo += 2
        lim = [u16(bo)]; bo += 2
        dl = [0]
        for _ in range(N):
            dl.append(u16(bo)); bo += 2
            lim.append(u16(bo)); bo += 2
        blocks.append((dl, lim))
    return {"wrapper": data[:m + 4], "mark": m, "p": p, "A": A, "B": B, "ent": ent,
            "C": C, "recs": recs, "blocks": blocks, "data": data}


def expander(ent):
    cache = {}
    sys.setrecursionlimit(1000000)
    def ex(k, d=0):
        if k in cache:
            return cache[k]
        if d > 400 or not (0 <= k < len(ent)):
            return ""
        a, b = ent[k]
        s = "" if (a == 0 and b == 0) else (chr(a) if b == 0 else ex(b, d + 1) + ex(a, d + 1))
        cache[k] = s
        return s
    return ex


def read_strings(s):
    data, p, A = s["data"], s["p"], s["A"]
    K = A * 255
    ex = expander(s["ent"])
    out = []
    for (h, offA, offB), (dl, lim) in zip(s["recs"], s["blocks"]):
        q = p + offA
        cnt = 0
        for j, dlt in enumerate(dl):
            frag = []
            while cnt < lim[j] and q < len(data):
                b = data[q]; q += 1; cnt += 1
                if b < A:
                    idx = b
                elif b == 0xFF:
                    idx = struct.unpack_from(">H", data, q)[0]; q += 2; cnt += 2
                else:
                    b2 = data[q]; q += 1; cnt += 1
                    idx = ((b << 8) | b2) - K
                frag.append(ex(idx + 1))
            out.append((h, dlt, "".join(frag)))
    return out


# ───────────────────────── Re-Pair (incremental) ──────────────────────────
def repair(sequences, max_symbols=60000, min_count=2, time_budget=600):
    base = max((x for seq in sequences for x in seq), default=-1) + 1
    sym = []; starts = []
    for seq in sequences:
        starts.append(len(sym))
        sym.extend(seq); sym.append(-1)
    n = len(sym)
    nxt = list(range(1, n + 1)); prv = list(range(-1, n - 1))
    alive = [True] * n
    pc = Counter(); locs = {}

    def addpair(i):
        a = sym[i]; j = nxt[i]
        if a == -1 or j >= n:
            return
        b = sym[j]
        if b == -1:
            return
        p = (a, b); pc[p] += 1; locs.setdefault(p, set()).add(i)

    def delpair(i):
        a = sym[i]; j = nxt[i]
        if a == -1 or j >= n:
            return
        b = sym[j]
        if b == -1:
            return
        p = (a, b)
        if p in pc:
            pc[p] -= 1
            st = locs.get(p)
            if st is not None:
                st.discard(i)

    for i in range(n - 1):
        if sym[i] != -1 and sym[i + 1] != -1:
            p = (sym[i], sym[i + 1]); pc[p] += 1; locs.setdefault(p, set()).add(i)
    heap = [(-c, p) for p, c in pc.items()]
    heapq.heapify(heap)
    nodes = []
    t0 = time.time()
    while heap:
        if time.time() - t0 > time_budget:
            print(f"  [repair] time budget reached at {len(nodes)} nodes", file=sys.stderr)
            break
        negc, p = heapq.heappop(heap)
        c = -negc
        cur = pc.get(p, 0)
        if cur != c:
            if cur > 0:
                heapq.heappush(heap, (-cur, p))
            continue
        if c < min_count or base + len(nodes) >= max_symbols:
            break
        a, b = p; Z = base + len(nodes); nodes.append((a, b))
        touched = set()
        for i in sorted(locs.get(p, set())):
            if not alive[i]:
                continue
            j = nxt[i]
            if j >= n or not alive[j] or sym[i] != a or sym[j] != b:
                continue
            pp = prv[i]; nj = nxt[j]
            if pp >= 0:
                delpair(pp)
            delpair(i)
            if nj < n:
                delpair(j)
            sym[i] = Z; alive[j] = False; nxt[i] = nj
            if nj < n:
                prv[nj] = i
            if pp >= 0:
                addpair(pp); touched.add((sym[pp], Z))
            addpair(i); touched.add((Z, sym[nj] if nj < n else -1))
        for tp in touched:
            if tp in pc and pc[tp] > 0:
                heapq.heappush(heap, (-pc[tp], tp))
    out = []
    for st in starts:
        i = st; seq = []
        while i < n and sym[i] != -1:
            if alive[i]:
                seq.append(sym[i])
            i = nxt[i]
        out.append(seq)
    return base, nodes, out


# ───────────────────────── build ──────────────────────────────────────────
def load_source(a):
    raw = open(a.orig, "rb").read()
    if raw[:8] != b"scimitar":
        return raw                      # already a decoded LocalizationPackage .bin
    if not (a.fd8 or a.fd9):
        raise SystemExit("source is a .forge: add --fd8 (UI) or --fd9 (dialogue)")
    import patch02_toolkit as T
    _, _, rows = T.parse_forge(raw)
    rid = T.FD8 if a.fd8 else T.FD9
    row = next(r for r in rows if r["rid"] == rid)
    return T.decoded_payload(raw, row["off"])


def cmd_build(a):
    s = parse(load_source(a))
    rows = read_strings(s)
    A = s["A"]; K = A * 255

    # final text per (hash, delta)
    new = {}
    with open(a.tsv, encoding="utf-8") as f:
        first = True
        for line in f:
            line = line.rstrip("\n").rstrip("\r")
            if first:
                first = False
                if line.lower().startswith("key\t"):
                    continue
            if "\t" not in line:
                continue
            k, t = line.split("\t", 1)
            t = t.replace("\\n", "\n").replace("\\r", "\r").replace("\\t", "\t").replace("\\\\", "\\")
            if ":" in k:
                hs, ds = k.rsplit(":", 1)
                try:
                    new[(int(hs, 16), int(ds))] = t
                except ValueError:
                    pass

    # per-record groups of strings (record order)
    groups = []          # one list[str] per record
    ridx = 0
    it = iter(rows)
    for (h, offA, offB), (dl, lim) in zip(s["recs"], s["blocks"]):
        g = []
        for _ in dl:
            hh, dd, ot = next(it)
            g.append(new.get((hh, dd), ot))
        groups.append(g)

    all_strings = [t for g in groups for t in g]
    total_chars = sum(len(t) for t in all_strings)
    print(f"strings={len(all_strings):,}  chars={total_chars:,}")

    # terminals + sequences
    chars = sorted({ord(c) for t in all_strings for c in t})
    id_of = {cp: i for i, cp in enumerate(chars)}
    nchars = len(chars)
    seqs = [[id_of[ord(c)] for c in t] for t in all_strings]

    print("Re-Pair...")
    t0 = time.time()
    base, nodes, fseqs = repair(seqs, max_symbols=a.max_symbols,
                                min_count=a.min_count, time_budget=a.time_budget)
    print(f"  {len(nodes):,} nonterminals, {nchars} terminals ({time.time()-t0:.0f}s)")

    # index assignment: most frequent emitted symbols first (so they get 1/2-byte tokens)
    emitted = Counter()
    for seq in fseqs:
        emitted.update(seq)
    # transitive closure of the symbols we need
    needed = set(emitted)
    stack = list(emitted)
    while stack:
        sym = stack.pop()
        if sym >= base:
            for ch in nodes[sym - base]:
                if ch not in needed:
                    needed.add(ch); stack.append(ch)
    order = [x for x, _ in emitted.most_common()]
    seen = set(order)
    for x in needed:
        if x not in seen:
            order.append(x)
    index_of = {x: i + 1 for i, x in enumerate(order)}   # 1-based (0 reserved)

    # ent table: [ (0,0) ] + entries by index
    ent = [(0, 0)]
    for x in order:
        if x < base:                      # terminal
            ent.append((chars[x], 0))
        else:                             # nonterminal (a then b): entry=(idx_b, idx_a)
            av, bv = nodes[x - base]
            ent.append((index_of[bv], index_of[av]))
    B = len(ent)
    if B > 0xFFFF:
        raise SystemExit(f"dictionary too large: {B} > 65535 (try --max-symbols lower)")

    def tok(idx):
        v = idx - 1
        if v < A:
            return bytes([v])
        w = v + K
        if w <= 0xFEFF:
            return bytes([(w >> 8) & 0xFF, w & 0xFF])
        return b"\xff" + struct.pack(">H", v)

    # encode each record -> streams + limits
    ptr = 0
    blocks_out = []   # (dl, limits)
    streams = []
    over = []
    for ri, ((h, offA, offB), (dl, lim)) in enumerate(zip(s["recs"], s["blocks"])):
        buf = bytearray(); limits = []; run = 0
        for _ in dl:
            enc = b"".join(tok(index_of[sym]) for sym in fseqs[ptr]); ptr += 1
            buf += enc; run += len(enc); limits.append(run)
        if run > 65535:
            over.append((h, run))
        blocks_out.append((dl, limits))
        streams.append(bytes(buf))
    if over:
        print("WARNING: blocks still above 65535 bytes:")
        for h, r in over:
            print(f"  {h:016X}: {r:,}")
        raise SystemExit("failed — try a smaller --min-count or shorten those lines")

    # ───── write payload (same layout as the original) ─────
    C = s["C"]
    blk_base = 4 + B * 4 + 2 + C * 16
    blk_offs, acc = [], blk_base
    for (dl, _) in blocks_out:
        blk_offs.append(acc); acc += 4 + (len(dl) - 1) * 4
    stream_base = acc
    str_offs, acc2 = [], stream_base
    for st in streams:
        str_offs.append(acc2); acc2 += len(st)

    out = bytearray()
    out += struct.pack(">HH", A, B)
    for x, y in ent:
        out += struct.pack(">HH", x, y)
    out += struct.pack(">H", C)
    for k, (h, _, _) in enumerate(s["recs"]):
        out += struct.pack(">Q", h) + struct.pack(">I", str_offs[k]) + struct.pack(">I", blk_offs[k])
    for (dl, limits) in blocks_out:
        out += struct.pack(">HH", len(dl) - 1, limits[0])
        for j in range(1, len(dl)):
            out += struct.pack(">HH", dl[j], limits[j])
    for st in streams:
        out += st

    payload = bytes(out)
    full = bytearray(s["wrapper"]) + struct.pack("<I", len(payload)) + payload
    struct.pack_into("<I", full, 4, len(full) - (s["mark"] - 33))
    full = bytes(full)

    # ───── round-trip verify ─────
    print("round-trip verify...")
    s2 = parse(full)
    rows2 = read_strings(s2)
    got = {(h, d): t for h, d, t in rows2}
    want = {(h, d): t for (h, d, t) in ((hh, dd, new.get((hh, dd), ot))
            for hh, dd, ot in rows)}
    mism = [k for k in want if got.get(k) != want[k]]
    if mism:
        print(f"  FAILED: {len(mism)} strings do not match, e.g.:")
        for k in mism[:5]:
            print(f"    {k[0]:016X}:{k[1]}")
            print(f"      want: {want[k][:60]!r}")
            print(f"      got : {got.get(k,'')[:60]!r}")
        raise SystemExit("round-trip failed — no file written")
    print(f"  OK — all {len(want):,} strings decode back byte-exact")

    open(a.out, "wb").write(full)
    orig = len(s["data"])
    big = max(len(st) for st in streams)
    print(f"dictionary: {B:,} entries  (was {s['B']:,})")
    print(f"largest block: {big:,} bytes / 65535")
    print(f"size: {orig:,} -> {len(full):,} ({len(full)/orig:.2f}x)")
    print(f"-> {a.out}")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="c", required=True)
    b = sp.add_parser("build")
    b.add_argument("orig", help="the shell DataPC_boot_patch_02.forge (with --fd8/--fd9) or an original decoded .bin")
    b.add_argument("tsv", help="your translated TSV (key<TAB>text), as written by patch02_toolkit.py dump")
    g = b.add_mutually_exclusive_group()
    g.add_argument("--fd8", action="store_true", help="UI text (when the source is a .forge)")
    g.add_argument("--fd9", action="store_true", help="dialogue/subtitles (when the source is a .forge)")
    b.add_argument("-o", "--out", required=True)
    b.add_argument("--min-count", type=int, default=2, dest="min_count",
                   help="min occurrences of a pair to merge (smaller = tighter compression)")
    b.add_argument("--max-symbols", type=int, default=40000, dest="max_symbols")
    b.add_argument("--time-budget", type=int, default=600, dest="time_budget")
    a = ap.parse_args()
    cmd_build(a)


if __name__ == "__main__":
    main()
