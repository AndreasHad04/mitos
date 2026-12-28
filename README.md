# MITOS: follow papyrus fibres on a flat sheet

![A piece of PHerc. 332, bare and with the lines](figures/fibres.jpg)

On the inner face of a scroll the fibres run round it, so one fibre keeps you on one sheet. By hand that's a click every few millimetres. This program follows fibres on a flat sheet (tifxyz) and writes them in scan coordinates as a store that VC3D opens.

To trace the broad fibres of a flat piece, with widths and links over gaps, take [atlas-fiber-2D](https://github.com/Qualzz/atlas-fiber-2D) by Qual. MITOS goes on from a place you pick, over the end of a turn into the next.

**[The fibres of three scrolls in 3D](https://andreashad04.github.io/mitos/)**

```
git clone https://github.com/AndreasHad04/mitos && cd mitos
pip install -r requirements.txt
SCAN=https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc1667/volumes/20251217075048-2.399um-0.2m-78keV-masked.zarr
python mitos.py follow example/PHerc1667_t024 $SCAN 15785 2910 6977 --out one
python mitos.py lines example/PHerc1667_t024 $SCAN all
```

`follow` is for tracing by hand: from one place (z y x, voxels of level 0) it goes both ways, says how sure it is and where it stops. The example gives 43.6 mm. `lines` takes every fibre of a sheet. Both write `.vcobj` (in VC3D: attach as object store), `.csv` and `.obj`.

A segment is one tifxyz folder or a folder with one for every turn, then fibres go on from turn to turn. The scan is a zarr or its public address. 10 cm² take 10 seconds on a fast graphics card, 11 minutes on a laptop's processor. Apple GPUs only with `--device mps`, barely tested.

## Does it stay on the fibre?

Asked at 2,132 and 3,373 random places on hand traced fibres of two scrolls the net never saw:

| of 100 still on the fibre | after 10 mm | 20 mm | 40 mm |
| --- | --- | --- | --- |
| PHerc. 332 | 89 | 85 | 80 |
| PHerc. 1451 | 84 | 77 | 67 |
| PHerc. 332, chance over .85 | 97 | 96 | 97 |
| PHerc. 1451, chance over .85 | 96 | 96 | 96 |
| PHerc. 332, straight on | 10 | 5 | 3 |

That is counted along the sheet. A stricter count in the scan, with every fault of my surface against the lines: 86 of 100 finished lines on PHerc. 332 and 78 on PHerc. 1451 stay on the fibre for 10 mm ([why they differ](NOTES.md)).

## Lines of three scrolls

|  | lines | metres | middle | longest | on two turns |
| --- | --- | --- | --- | --- | --- |
| PHerc. 332 | 10,915 | 138.09 | 8.7 mm | 182.3 mm | 1,502 |
| PHerc. 1451 | 31,105 | 315.16 | 8.0 mm | 99.9 mm | 2,341 |
| PHerc. 1667 | 5,404 | 63.51 | 8.7 mm | 104.6 mm | 637 |

They are in the [release](https://github.com/AndreasHad04/mitos/releases), cut where the chance falls under .85. I know of no hand traced fibres in PHerc. 1667. A general image model looked at 40 random pieces of 10 mm there: 39 stay on one fibre, one it couldn't tell. It turned down all ten pieces moved aside by 0.15 mm.

## What it can't do

- It doesn't notice when a surface jumps to the next sheet (my best try found 11 to 31 of 100 counted jumps) or runs over a glued joint. Where the surface leaves the sheet, the line goes with it.
- It takes only fibres that run round the scroll, not all: 50 of 100 places on hand traced fibres of PHerc. 332 have a line, 35 on PHerc. 1451. From such places `follow` gets 10 mm or further on 43 and 28 of 100 ways.
- It learned from hand traced fibres of Paris 4 and PHerc. MANB, so those two test nothing.
- Only tried on 2.4 µm scans. A surface on the fibre side of the sheet works better than one in its middle.

## Other tools

VC3D has its own follower in the volume. [Automated Fiber Volumes](https://github.com/Qualzz/AVF_SPLINE_GENERATOR) by Qual and [fibrs](https://github.com/praveenperera/fibrs) by Praveen Perera trace whole scans. The release also has the lines of atlas-fiber-2D on PHerc. 332, put into the scan ([numbers](NOTES.md)).

## Licence and thanks

Code MIT, weights and lines CC BY-NC 4.0. They come from scans and hand traced fibres of the [Vesuvius Challenge](https://scrollprize.org/data), thanks to everybody who traced them. What failed: [NOTES.md](NOTES.md).
