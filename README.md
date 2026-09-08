# AC Black Flag Resynced — standalone patch_02 localization kit

Tools and a clean starter shell for making **standalone `DataPC_boot_patch_02.forge`
localization mods** for *Assassin's Creed IV: Black Flag Resynced*, **without repacking
the ~20 GB base file**.

Made by [G14VVH5](https://github.com/G14VVH5) — author of the Greek localization
([Nexus Mods #241](https://www.nexusmods.com/assassinscreedblackflagresynced/mods/241)).

## What's here

| File | What it is |
|---|---|
| `DataPC_boot_patch_02.forge` | Clean starter shell — **only original Ubisoft resources** (English UI + dialogue, original font atlases) with the 5 boot metadata resources refreshed to the current game update, so an override loads instead of black-screening after the logos. |
| `patch02_toolkit.py` | Python 3, no dependencies. `dump` the text to TSV and `pack` your translated text back into the shell. The text inside the shell is stored **uncompressed**, so you don't need the ResHax tool or any Oodle decoder. |

## Why a standalone patch_02?

The game loads `DataPC_boot_patch_02.forge` as an override on top of its boot data.
A ~8.5 MB standalone forge replaces the text without touching the multi-GB originals,
so your mod is a tiny download and easy to update.

## Latin-alphabet languages

You do **not** need to touch the font atlases — the base game font (AvenirNextWorld)
already covers Latin characters. Only the two text resources get translated.

## Workflow (Python 3 only)

```
# 1) dump English text to TSV
python patch02_toolkit.py dump DataPC_boot_patch_02.forge --fd8 -o ui_en.tsv
python patch02_toolkit.py dump DataPC_boot_patch_02.forge --fd9 -o dlg_en.tsv

# 2) translate the "text" column, keep the "key" column (hash:delta) unchanged

# 3) rebuild each translated TSV into a .bin
#    needs a LocalizationPackage builder that rebuilds the grammar dictionary
#    (Re-Pair) so long lines stay under the 65535-byte block limit.
#    Accented Latin usually needs this — open an issue / ask G14VVH5 for the script.

# 4) pack your translated bins back into the shell (atlases + metadata untouched)
python patch02_toolkit.py pack DataPC_boot_patch_02.forge \
       --fd8 ui_xx.bin --fd9 dlg_xx.bin -o MyLanguage_patch_02.forge

# 5) rename to DataPC_boot_patch_02.forge and drop it in the game root
```

After a game update, the 5 metadata resources need refreshing from the new version
(that's what breaks after an update, not the text). Open an issue and I can post a
fresh shell.

## Resource IDs (reference)

```
0x0000020446537FD8   UI text        (LocalizationPackage)
0x0000020446537FD9   dialogue       (LocalizationPackage)
0x0000021788C2952A   font atlas A
0x0000021788C2952B   font atlas B
0x0000021788C2952C   font atlas C
```

## Credit

If you release a translation built on this, a credit for **G14VVH5** is appreciated.
Font atlases and injection tooling for non-Latin scripts are a separate, harder problem —
ask if you need them.

## License

The code (`patch02_toolkit.py`) and docs are MIT — see `LICENSE`. The included
`DataPC_boot_patch_02.forge` contains unmodified Ubisoft game resources, which are
**not** covered by the MIT license and are provided only to assist non-commercial fan
localization of a game you already own.
