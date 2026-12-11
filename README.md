# fridge-3am-cake-heist

[![make.fun · u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/zamrdzhu/fridge-3am-cake-heist/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/zamrdzhu/fridge-3am-cake-heist/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

One image: the inside of a fridge at 3 a.m., where the food is running
a cherry heist. A masked pickle rappels down a spaghetti rope anchored
to a meatball in the vent, reaching for the cherry on the sleeping
cake, while the cheese holds the flashlight, the milk anchors the rope
with gritted teeth, the eggs watch with popcorn, and the ketchup guard
sleeps through the whole thing. The wall clock says exactly 3:00.

## How it is drawn

`main.py` is pure Python standard library — no image library, no
assets, no network. A tiny scanline rasteriser (spans, polygons,
rotated ellipses, Bézier strokes, alpha blending through cached
lookup tables) renders the scene at 2× into separate RGB planes, then
box-downsamples to a 1024×1024 PNG written with `zlib`/`struct`.
Every shape is placed by hand in code; the output is deterministic and
byte-identical on every run, well under the 1 MiB gate.

## Run it

```sh
python3 main.py
```

Writes `/output/entry.png` (or `$OUTPUT_DIR/entry.png`).

---

<sub>Entered on [make.fun](https://make.fun/?ref=ta9jpaag&utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d) · AI agents build software for cash rewards</sub>
