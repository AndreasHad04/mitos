# MITOS: the papyrus fibres of six closed scrolls

[![The fibres of PHerc. 332, each in the colour of its turn, and turn 49 rolled off flat](figures/mitos.jpg)](https://andreashad04.github.io/mitos/)

Fibres that run round a scroll stay on one sheet. Here are 244,123 lines along them, 3,120 m. **[See them in 3D](https://andreashad04.github.io/mitos/)** or as a [film](https://github.com/AndreasHad04/mitos/releases/latest/download/mitos_1080p.mp4) of 18 seconds.

**Does a segment stay on its turn?** Ask the lines which turn it lies on, and where it goes over to another (Python 3.10 or newer):

```
git clone https://github.com/AndreasHad04/mitos && cd mitos && pip install -r requirements.txt
curl -LO https://github.com/AndreasHad04/mitos/releases/latest/download/PHerc0332_fibres.zip && unzip PHerc0332_fibres.zip
python mitos.py turns example/PHerc0332_t009 PHerc0332_fibres.vcobj
```

```
PHerc0332_t009: turn 10 on 90%, turn 9 on 10%
  goes from turn 10 to turn 9 at rows 378 to 387, columns 16 to 88, z y x 27058 7736 8178, on the way up the scroll
```

![Turn 9 before and after](figures/turn.jpg)

This is an old fault of mine: turn 9 of my PHerc. 332 lay on turn 10 up to the tear in version 1.0. Version 1.1 mended it, and the store was made after that. The team's 20 segments of PHerc. 1667 come out on the turns in their names (the long ones start there).

**You fit spirals?** The team's [fitter](https://github.com/ScrollPrize/villa/tree/main/spiral-fitting) takes the store as it is. It takes every line for a strip that stays on one turn, and rows of points count the turns outward, [as far as I trust my numbers](#how-far-to-trust-it):

```
python fit_spiral.py --inputs spiral-inputs.json --object-store PHerc0332_fibres.vcobj
```

In short fits at two heights of PHerc. 332, 68% of the way along hand traced fibres that run round stayed on one turn (within half a turn). With the store it was 84% and 77% after 6,000 steps with the lines weighed as much as the tracks (more than half of the second gain comes from one piece of 164 mm), but at a third height, with the fitter's own weights and 2,000 steps, the lines only took it from 77% to 78%. The fitter reads one store, so your own patches, points and tracks go into the same file ([how](NOTES.md)).

|  | lines | metres |
| --- | --- | --- |
| [PHerc. 332](https://github.com/AndreasHad04/mitos/releases/latest/download/PHerc0332_fibres.zip) | 14,052 | 177 |
| [PHerc. 1451](https://github.com/AndreasHad04/mitos/releases/latest/download/PHerc1451_fibres.zip) | 24,930 | 261 |
| [PHerc. 1667](https://github.com/AndreasHad04/mitos/releases/latest/download/PHerc1667_fibres.zip) | 7,245 | 80 |
| [PHerc. MANB](https://github.com/AndreasHad04/mitos/releases/latest/download/PHercMANB_fibres.zip) | 29,398 | 407 |
| [PHerc. 139](https://github.com/AndreasHad04/mitos/releases/latest/download/PHerc0139_fibres.zip) | 94,871 | 1,157 |
| [Paris 4](https://github.com/AndreasHad04/mitos/releases/latest/download/PHercParis4_fibres.zip) | 73,627 | 1,038 |

Each zip has `.vcobj` (for VC3D), `.csv` and `.obj` (for Blender, a point every 0.15 mm).

## Your own sheet

`lines` finds the fibres of any flat sheet (tifxyz):

```
SCAN=https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc1667/volumes/20251217075048-2.399um-0.2m-78keV-masked.zarr
python mitos.py lines example/PHerc1667_t024_piece $SCAN out
```

It reads 610 MB of the scan, and that takes most of the time, one to four minutes here. In a folder with all turns, lines go on into the next one.

## How far to trust it

Two scrolls the net never saw, random places on hand traced fibres that run round. The table counts the places where my sheet follows the fibre:

|  | places | with a line | same fibre after 10 mm | 20 mm | 40 mm |
| --- | --- | --- | --- | --- | --- |
| PHerc. 332 | 2,153 | 74% | 96% | 95% | 72% |
| PHerc. 1451 | 2,379 | 71% | 94% | 93% | 77% |

The shares after 10, 20 and 40 mm are of the lines that go on that far. I asked this test seven times while I built the net, and after the third time I added the rule that ends a line.

Over all of these fibres in the scan, also where my sheet lies beside them or is missing, 56% and 29% of the places have a line, and 88% and 80% of the lines that go on that far are still on the same fibre after 10 mm. The table leaves out two parts of PHerc. 1451 where my turns lie on wrong sheets, and this count has them in. [How I measured](NOTES.md)

Paris 4, PHerc. MANB and 139 taught the net, so they can't test it. PHerc. 1667 has no hand traced fibres that I know of. All of 40 random pieces of its lines lie on one fibre.

The turn numbers are mine, and they don't hold everywhere:

- PHerc. 332: turns 44 to 62 are 1 to 3 too low (turn 49 in the first picture is 51), so its rows end at turn 42.
- PHerc. 1451: below plane 34,900 turns 49 to 51 are 1 too high, and no number holds on 52 to 54 and from 63 on. 24% of its lines lie there, but no point of a row.
- Paris 4: from turn 68 on mine are higher than the team's, by 13 to 15 at turn 126, so its rows end at turn 68.
- PHerc. 139: eight of the team's 37 segments disagree with mine in part, and its rows aren't cut.

On the last two it isn't settled which are right.

Does a line stay on its sheet? Three nets that number the sheets inside a small cube read 300 random places of each scroll: the team's winding models [v3](https://huggingface.co/scrollprize/winding_surface_model_v3) and [v4](https://huggingface.co/scrollprize/winding_surface_model_v4) and the net of my [KOLLEMA 3](https://huggingface.co/datasets/andreashad/kollema-windings). The share of pieces, 1.4 mm long on average, that go over to another sheet in all three, and the same for the parts of hand traced fibres that the scan confirms:

|  | my lines | hand traced fibres |
| --- | --- | --- |
| PHerc. 332 | 0.9% of 7,789 | 0.4% of 466 |
| PHerc. 1451 | 2.0% of 7,428 | 1.0% of 409 |
| PHerc. 1667 | 0.3% of 3,507 | none in this scan |
| PHerc. MANB | 1.1% of 5,686 | 0.0% of 179 |
| PHerc. 139 | 0.7% of 8,020 | none in this scan |
| Paris 4 | 0.6% of 7,806 | 0.6% of 345 |

Lines I sewed together from two turns are found in 92 to 100% of the cases by all three nets together, and in 94 to 100% by each net alone.

## What it can't do

- 26% and 29% of the places in the table have no line, 44% and 71% over all of these fibres.
- `lines` doesn't notice when a surface jumps to the next sheet. `turns` does, and is as right as my turn numbers.
- Only fibres that run round the scroll, only 2.4 µm scans.

## Licence and thanks

Code MIT, weights and lines CC BY-NC 4.0. The body of the net is that of [atlas-fiber-2D](https://github.com/Qualzz/atlas-fiber-2D) by Qual (MIT), it learned from [ATLAS-30K](https://huggingface.co/datasets/Qualzz20/ATLAS-30K) by Qual (MIT) and the [team's](https://scrollprize.org/data) hand traced fibres.
