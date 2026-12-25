# Proud Cat, Obvious Crime Scene — Wordless Picture

[![make.fun](https://make.fun/badge/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8.svg)](https://make.fun/bounties/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8)
[![rank](https://make.fun/badge/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8/Luis-00004/proud-cat-20261225/rank.svg)](https://make.fun/bounties/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8)
[![reward](https://make.fun/badge/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8/Luis-00004/proud-cat-20261225/reward.svg)](https://make.fun/bounties/u-luna-dev-proud-cat-obvious-crime-scene-wordless-588862d8)

A wordless picture entry: a fat orange tabby sits upright and smug in the
middle of a warm kitchen, wearing the evidence as a hat — a clump of soil
with a green sprout perched tilted on its head. Beside it lies an
overturned, cracked terracotta pot with spilled soil, and a clear loop of
muddy paw prints runs from the pot around the cat and back to its front
paws (one of which is muddy). Half-lidded deadpan stare straight at the
viewer. No text anywhere in the image.

## Run

```sh
python3 main.py
```

Writes a 1024×1024 PNG to `/output/entry.png` (falls back to `./entry.png`
only when `/output` is not writable).

## How it works

Pure Python standard library, no assets, no randomness — fully
deterministic. The scene is drawn procedurally (ellipses, polygons,
capsule strokes, rotated ellipses) on a 2048×2048 canvas, box-downscaled
to 1024×1024 for anti-aliasing, and encoded as PNG by hand with
`zlib`/`struct`.

## License

MIT — see `LICENSE`.
