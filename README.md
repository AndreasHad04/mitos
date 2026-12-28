# MITOS: follow papyrus fibres on a flat sheet

![A piece of PHerc. 332, bare and with the lines](figures/fibres.jpg)

Mitos is Greek for thread. On the inner face of a scroll the fibres run round it, so following one keeps you on one sheet. By hand that takes a click every few millimetres. This program follows fibres on a flat sheet (tifxyz) and writes them in scan coordinates, in the store that VC3D reads.

**[Fibres of three closed scrolls in 3D](https://andreashad04.github.io/mitos/)**

```
git clone https://github.com/AndreasHad04/mitos && cd mitos
pip install -r requirements.txt
python mitos.py follow SEGMENT SCAN Z Y X --out fibre
python mitos.py lines SEGMENT SCAN OUT
```

`follow` is for tracing by hand: from one place you get the fibre both ways, how sure it is and where it stops. `lines` takes every fibre of a sheet. Both write `.vcobj` (attach it in VC3D as an object store), `.csv` and `.obj`.

SEGMENT is a folder with x.tif, y.tif and z.tif, or a folder of such folders, one a turn, then fibres go on from turn to turn. SCAN is a zarr or its address in the public bucket. Places are voxels of level 0. 10 cm² take ? on a fast graphics card and 11 minutes on a laptop's processor. An Apple GPU is used where there is one, I haven't tried that.

## Does it stay on the fibre?

Asked at 2,132 and 3,373 random places on hand traced fibres of two scrolls the net never saw:

| of 100 still on the same fibre | after 10 mm | 20 mm | 40 mm |
| --- | --- | --- | --- |
| PHerc. 332 | 89 | 85 | 80 |
| PHerc. 1451 | 84 | 77 | 67 |
| PHerc. 332, chance never under .85 | 97 | 96 | 97 |
| PHerc. 1451, chance never under .85 | 96 | 96 | 96 |
| PHerc. 332, straight on | 10 | 5 | 3 |

That is counted along the sheet. A stricter count in the scan charges the lines for every fault of my surface: 86 of 100 finished lines on PHerc. 332 and 0 on PHerc. 1451 are still on the fibre after 10 mm ([why they differ](NOTES.md)).

## Lines of three scrolls

|  | lines | metres | middle | longest | on two turns |
| --- | --- | --- | --- | --- | --- |
| PHerc. 332 | 10,915 | 138.09 | 8.7 mm | 182.3 mm | 1,502 |
| PHerc. 1667 | 5,324 | 61.51 | 8.7 mm | 105.2 mm | 603 |

They are in the [release](https://github.com/AndreasHad04/mitos/releases), cut where the chance falls under .85. I know of no hand traced fibres in PHerc. 1667. A general image model looked at 40 random pieces of 10 mm there: 39 stay on one fibre, one couldn't be told. It turned down all ten pieces that I had moved aside by 0.15 mm.

## What it can't do

- It doesn't notice when a surface jumps to the next sheet (it finds 11 to 31 of 100 counted jumps) or runs over a glued joint. Where the surface leaves the sheet, the line goes with it.
- It takes only fibres that run round the scroll, and not all of them: 50 of 100 places on hand traced fibres of PHerc. 332 have a line, 0 on PHerc. 1451.
- It learned from hand traced fibres of Paris 4 and PHerc. MANB, so those two test nothing. I tested on PHerc. 332 three times on the way.
- It was only tried on 2.4 µm scans. A surface on the fibre side of the sheet works better than one in its middle.

## Other tools

VC3D has a follower of its own that goes through the volume. [Automated Fiber Volumes](https://github.com/Qualzz/AVF_SPLINE_GENERATOR) by Qual traces whole scans, [fibrs](https://github.com/praveenperera/fibrs) by Praveen Perera does it fast. Qual's [atlas-fiber-2D](https://github.com/Qualzz/atlas-fiber-2D) came out while I was finishing this. It finds broad fibres in one flat picture, and on a good surface it finds more of them than mine. New here: twelve depths round the surface, lines in the scan, fibres that go on into the next turn.

## Licence and thanks

Code MIT, weights and lines CC BY-NC 4.0. They come from scans and hand traced fibres of the [Vesuvius Challenge](https://scrollprize.org/data), thanks to everybody who traced them. How it was made and what failed: [NOTES.md](NOTES.md).
