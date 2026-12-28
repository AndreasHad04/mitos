# MITOS: the papyrus fibres of six closed scrolls

![A piece of PHerc. 332, bare and with its lines](figures/fibres.jpg)

On the inner face of a scroll the fibres run round it, so one fibre keeps you on one sheet. MITOS finds them on a flat sheet (tifxyz) and writes them in scan coordinates, as a store that VC3D opens.

**[See them in 3D](https://andreashad04.github.io/mitos/)**, or take the [files](https://github.com/AndreasHad04/mitos/releases):

|  | turns | lines | metres | longest |
| --- | --- | --- | --- | --- |

## Use it

```
git clone https://github.com/AndreasHad04/mitos && cd mitos
pip install -r requirements.txt
SCAN=https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc1667/volumes/20251217075048-2.399um-0.2m-78keV-masked.zarr
python mitos.py lines example/PHerc1667_t024 $SCAN out
```

{{example}} It writes `out.vcobj` (in VC3D: attach as object store), `out.csv` and `out.obj`. With a folder that has one tifxyz for every turn, lines go on over the ends of the turns.

`follow` is for tracing by hand. From one place (z y x) it goes both ways and says where it isn't sure any more:

```
python mitos.py follow example/PHerc1667_t024 $SCAN 15785 2910 6977
```

## How far to trust it

Random places on hand traced fibres of two scrolls that the net never saw. Is there a line, and is it still on the same fibre further on?

{{table_judge}}

The last three columns count the lines that go that far. {{strict}} ([how](NOTES.md)).

Hand traced fibres of Paris 4, PHerc. MANB and PHerc. 139 taught the net, so they can't test it. PHerc. 1667 has none that I know of. {{look}}

## What it can't do

- {{none332}} and {{none1451}} of those places have no line.
- It doesn't notice when a surface jumps to the next sheet. The line goes with it.
- It only finds fibres that run round the scroll, not the ones that run up.
- I only tried it on 2.4 µm scans.

## Licence and thanks

Code MIT, weights and lines CC BY-NC 4.0. The body of the net is that of [atlas-fiber-2D](https://github.com/Qualzz/atlas-fiber-2D) by Qual (MIT). It learned from [ATLAS-30K](https://huggingface.co/datasets/Qualzz20/ATLAS-30K) by Qual (MIT) and the hand traced fibres of the [Vesuvius Challenge](https://scrollprize.org/data) team. Thanks to all of them.
