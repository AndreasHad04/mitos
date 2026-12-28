# MITOS: follow papyrus fibres on a flat sheet

![PHerc. 332, bare and with the lines of both programs](figures/fibres.jpg)

On the inner face of a scroll the fibres run round it, so one fibre keeps you on one sheet. MITOS follows them on a flat sheet (tifxyz) and writes them in scan coordinates as a store that VC3D opens.

**[The fibres of three scrolls in 3D](https://andreashad04.github.io/mitos/)**

```
git clone https://github.com/AndreasHad04/mitos && cd mitos
pip install -r requirements.txt
SCAN=https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc1667/volumes/20251217075048-2.399um-0.2m-78keV-masked.zarr
python mitos.py follow example/PHerc1667_t024 $SCAN 15785 2910 6977 --out one
python mitos.py lines example/PHerc1667_t024 $SCAN mitos
python mitos.py place fibers.json example/PHerc1667_t024 $SCAN atlas
python mitos.py merge mitos.vcobj atlas.vcobj both
```

`follow` is for tracing by hand: from one place (z y x, voxels of level 0) it goes both ways, over the ends of turns, says how sure it is and where it stops. The example gives 43.6 mm.

`lines` takes every fibre of a sheet. 10 cm² take 10 seconds on a fast graphics card, 11 minutes on a laptop's processor. Apple GPUs: `--device mps`, barely tested.

`place` and `merge` bring in a second net. [atlas-fiber-2D](https://github.com/Qualzz/atlas-fiber-2D) by Qual traces the broad fibres of a flat picture. `place` puts the `fibers.json` it writes into the scan. `merge` joins both sets. A fibre that both found is kept once, with the longer line. Nothing is cut or glued, the column `source` names the net of every line.

All write `.vcobj` (in VC3D: attach as object store), `.csv` and `.obj`. A segment is one tifxyz folder, or a folder with one for every turn.

## Do the lines stay on the fibre?

2,153 and 3,449 random places on hand traced fibres of two scrolls:

|  | places with a line | on the same fibre after 10 mm | 20 mm | 40 mm |
| --- | --- | --- | --- | --- |
| PHerc. 332, MITOS | 50% | 95% | 93% | 80% |
| PHerc. 332, atlas-fiber-2D | 66% | 95% | 93% | 84% |
| PHerc. 332, both | 73% | 95% | 94% | 85% |
| PHerc. 1451, MITOS | 35% | 92% | 84% | - |
| PHerc. 1451, atlas-fiber-2D | 17% | 90% | - | - |
| PHerc. 1451, both | 42% | 91% | 83% | - |

The net of MITOS never saw these scrolls, that of atlas-fiber-2D learned from pieces of 36 papyri, these among them. A stricter count in the scan, with every fault of my surface against the lines, gives the joined ones 88% and 78% after 10 mm ([why](NOTES.md)).

## Lines of three scrolls

|  | MITOS | metres | atlas-fiber-2D | metres | joined | metres |
| --- | --- | --- | --- | --- | --- | --- |
| PHerc. 332 | 10,915 | 138 | 7,934 | 115 | 12,571 | 174 |
| PHerc. 1451 | 31,105 | 315 | 8,489 | 74 | 33,675 | 340 |
| PHerc. 1667 | 5,404 | 64 | 2,581 | 26 | 6,047 | 71 |

The [release](https://github.com/AndreasHad04/mitos/releases) has each set alone. Joined, the share that stays on the fibre is up to 0.02 under the higher one of the two, and my limit was 0.01 ([why](NOTES.md)). The surfaces of PHerc. 332 under them come out with version 1.1 of [that scroll](https://github.com/AndreasHad04/voluta-pherc0332). I know of no hand traced fibres of PHerc. 1667. Of 40 random pieces of its MITOS lines 39 lie on one fibre ([how](NOTES.md)).

## The picture for `place`

`vc_render_tifxyz`, the `--tifxyz` of atlas-fiber-2D or `mitos.py flat` can draw it, the size tells which. A cropped one needs `--px-per-node` and `--offset`. With `--picture flat.tif` it checks in the scan that the lines lie right: a picture 3 nodes off agreed by 0.11 of 1, in its place by 0.99.

## What it can't do

- It doesn't notice when a surface jumps to the next sheet or runs over a glued joint.
- It takes only fibres that run round the scroll, not all: 27% of those places on PHerc. 332 have no line of either net, 58% on PHerc. 1451.
- Only tried on 2.4 µm scans, and a surface on the fibre side of the sheet works better.

## Licence and thanks

Code MIT, weights and lines CC BY-NC 4.0. They come from scans and hand traced fibres (Paris 4 and PHerc. MANB) of the [Vesuvius Challenge](https://scrollprize.org/data). Thanks to everybody who traced them, and to Qual for atlas-fiber-2D (code and weights MIT). What failed, and other tools: [NOTES.md](NOTES.md).
