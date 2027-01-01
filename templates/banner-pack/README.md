# Making an animated banner

A banner is the small 12×8 picture shown after a player's name in the player list. An
**animated banner** is a short run of those pictures, its **frames**, that clients show one
after another. Classic clients show the first frame, as an ordinary banner. The rules are on
the [banners](../../spec/banners.md) spec page; this guide is the short version.

There are two kinds:

- **A player's own.** Players draw their frames in their client's banner editor and set them
  on themselves. Nothing here is needed for that.
- **Ready-made ones**, which a zone gives as rewards: from a quest, a shop, staff or an event.
  They come in a **banner pack**, which is what this template is.

## What's in this folder

| Path | What it is |
|---|---|
| `pack/` | The pack: `manifest.toml` and two example banners, a twinkling star and the Lanternkeeper |
| `lantern.py` | Draws the Lanternkeeper in code: a lantern swinging on its hook, a flame flickering inside. It reads the palette from `--palette` or the `BANNER_PALETTE` environment variable and writes the strip in `pack/` |

## The rules

| | |
|---|---|
| Frame size | 12×8 pixels, the classic banner size |
| Frames | 1–16. Zones allow 8 by default, so keep to 8 unless your zone allows more |
| Speed | `hold`: how long each frame shows, in hundredths of a second, 10–255 (0.1 s to 2.55 s) |
| Colours | The game's 256-colour palette. Index 0 is see-through |
| File | One indexed PNG, the frames side by side: 12 × frames wide, 8 tall |
| No flashing | The overall brightness may not swing sharply more than 3 times in any second. Big light/dark changes need a slower hold or a gentler change |
| Team colours | Avoid filling a banner with the bright yellow or blue the game uses for team names. The checker warns |

The palette is the game's own, so this kit does not include it. Every command reads it from a
palette file you point to with `--palette`: the game's `tiles.bm2`, which comes with the
game's graphics. Packs store only palette **indices**. The colour table inside the PNG is
ignored, and the kit writes a grey ramp there.

## Drawing frames

1. Draw each frame as a 12×8 image in any pixel editor and save it as a PNG. Fully
   see-through pixels become index 0; every other pixel becomes the nearest palette colour.
   To get exact colours, draw with the game's palette loaded in your editor.
2. Build the strip:

   ```
   python tools/banner_kit.py strip f1.png f2.png f3.png -o pack/assets/banners/mine.png --palette tiles.bm2
   ```

3. Add a `[[banner]]` table to `pack/manifest.toml`:

   ```toml
   [[banner]]
   id = 3                                # 1-65535, unique in this pack
   key = "mine"                          # a-z 0-9 - _, unique in this pack; zones grant by it
   name = "My banner"                    # 1-32 characters, shown to players
   frames = "assets/banners/mine.png"
   hold = 15                             # 150 ms a frame
   ```

   Set `cosmetic = true` in the manifest; a banner pack runs no scripts.

Small motions read best at this size. The lantern swings one pixel each way, with its hook
fixed. Wider motion, or tilting the picture, tends to look broken at 12×8.

## Checking and previewing

```
python tools/banner_kit.py check   templates/banner-pack/pack --palette tiles.bm2
python tools/banner_kit.py preview templates/banner-pack/pack -o preview.gif --palette tiles.bm2
```

`check` names any banner that breaks a rule and says what to change. `preview` writes a GIF of
every banner at 1× and 4× on the player list's dark green.

## How a zone uses your pack

- The zone offers the pack and names it in its banner settings. Players who have it see the
  banners, and the zone reads frame 0 from it for classic clients.
- A banner is granted by its **ref**, `<pack_id>/<key>`, for example
  `example.banner-template/twinkle`:
  - staff: `?grant banner <player>:twinkle`;
  - an NPC quest: `{ do = "grant_banner", banner = "twinkle" }`;
  - a shop or server script, through the zone's grants calls;
  - a zone may also make one free to everyone, to staff or to a squad.
- Players choose with `?banner`: `?banner twinkle` wears it, `?banner own` wears their own,
  and `?banner off` goes back to a still banner.
