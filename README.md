# AC Black Flag Resynced — standalone patch_02 localization kit

Tools and a clean starter shell for making **standalone `DataPC_boot_patch_02.forge`
localization mods** for *Assassin's Creed IV: Black Flag Resynced*, **without repacking
the multi-GB base files**.

Made by [G14VVH5](https://github.com/G14VVH5) — author of the Greek localization
([Nexus Mods #241](https://www.nexusmods.com/assassinscreedblackflagresynced/mods/241)).

## Game version

The shell matches the **December, 2026 game update** (`DataPC_boot_patch_01.forge` =
3,022,094,336 bytes; UI text: **12,063** strings, dialogue: **8,950** strings).

| Game update | UI strings | Shell |
|---|---|---|
| September 2026 | 11,939 | not provided |
| October 28, 2026 | 12,057 | previous release |
| December 14, 2026 | 12,063 | **this one** |

Your existing translations carry over, because the keys did not change. The December update
added 6 UI strings (Brotherhood Compass, Creed 20 Outfit and their descriptions, "Press any button",
"Game will return to Memories") and fixed a typo in 1. Dialogue and font atlases are unchanged.

## What's here

| File | What it is |
|---|---|
| `DataPC_boot_patch_02.forge` | Clean starter shell: original Ubisoft resources only (English UI and dialogue, original font atlases), with the 5 boot metadata resources rebuilt for the current game build. |
| `patch02_toolkit.py` | `dump` the text to TSV and `pack` your translated `.bin` files back into the shell. |
| `locpkg_build.py` | Rebuilds a LocalizationPackage from your translated TSV. It **rebuilds the grammar dictionary (Re-Pair)** so your language fits the 65535-byte block limit, and it verifies every build with a full round-trip decode. |

Requires Python 3 only (no dependencies, no Oodle, no ResHax). The text inside the shell is stored
uncompressed.

## Workflow

```
# 1) dump English text to TSV
python patch02_toolkit.py dump DataPC_boot_patch_02.forge --fd8 -o ui_en.tsv
python patch02_toolkit.py dump DataPC_boot_patch_02.forge --fd9 -o dlg_en.tsv

# 2) translate the "text" column, and keep the "key" column (hash:delta) unchanged.
#    Keep the tags exactly as they are: [CT_...], [BOLD_BEGIN], <silence:..>, {0}, \n ...
#    Any key you leave out of the TSV stays in English.

# 3) rebuild each translated TSV into a .bin (dictionary rebuilt + verified)
python locpkg_build.py build DataPC_boot_patch_02.forge ui_xx.tsv  --fd8 -o ui_xx.bin
python locpkg_build.py build DataPC_boot_patch_02.forge dlg_xx.tsv --fd9 -o dlg_xx.bin

# 4) pack your bins into the shell (atlases and metadata stay untouched)
python patch02_toolkit.py pack DataPC_boot_patch_02.forge \
       --fd8 ui_xx.bin --fd9 dlg_xx.bin -o MyLanguage_patch_02.forge

# 5) rename it to DataPC_boot_patch_02.forge and put it in the game root
```

## Latin-alphabet languages

You do **not** need to touch the font atlases. The base game font (AvenirNextWorld, all three
weights) already contains extended Latin. For example, Romanian **ă â î ș ț Ă Â Î Ș Ț** (and the
cedilla forms ş ţ) are all present. Only the two text resources need translating.

## After a game update

If your mod suddenly black-screens, never reaches the menu, or the game won't start, a game
update has replaced `DataPC_boot_patch_01.forge`. Your text is fine. The problem is the
5 metadata resources in patch_02, which have to match the new build:

| rid | resource | how it must be built for patch_02 |
|---|---|---|
| `0x10` | GlobalMetaFile | copy of the new patch_01's |
| `0x91` | PrefetchingFileInfos | copy of the new patch_01's |
| `0xFF8` | PrefetchInfoOverrides | dependency list **[patch_01, boot]**: patch_01's 0x91 as the patch_01 entry, then the boot entry taken from patch_01's 0xFF8 |
| `0xFFA` | DeletedFilesManifest | dependency list **[patch_01 (empty), boot]**: the boot deletion list taken from patch_01's 0xFFA |
| `0xC1` | PrefetchingManifest | unchanged |

⚠️ Do **not** copy patch_01's metadata verbatim into patch_02: that declares the wrong
dependency chain and the game will not start at all. Easiest route: open an issue and I'll post
a fresh shell. After that you only need to re-run step 4 with your existing `.bin` files
(and step 3 too, if the update added strings).

## Resource IDs (reference)

```
0x0000020446537FD8   UI text        (LocalizationPackage, "FD8")
0x0000020446537FD9   dialogue       (LocalizationPackage, "FD9")
0x0000021788C2952A   font atlas A   (AvenirNextWorld Demi)
0x0000021788C2952B   font atlas B   (AvenirNextWorld Light)
0x0000021788C2952C   font atlas C   (AvenirNextWorld Regular)
```

## Credit

If you release a translation built on this, a credit for **G14VVH5** is appreciated.
Non-Latin scripts (Greek, etc.) also need glyphs injected into the font atlases. That is a
separate and harder problem, so ask if you need it.

## License

The code (`patch02_toolkit.py`, `locpkg_build.py`) and the docs are MIT-licensed (see `LICENSE`).
The included `DataPC_boot_patch_02.forge` contains unmodified Ubisoft game resources. Those are
**not** covered by the MIT license and are provided only to assist non-commercial fan
localization of a game you already own.
