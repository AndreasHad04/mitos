# How it was made, measured and what failed

## How it works

1. The sheet is laid flat out of the scan, a pixel is 9.6 µm, at twelve depths from 0.17 mm inside to 0.17 mm outside the surface. Every 8 pixels along the sheet there is a line of pixels up the scroll (a profile). Slow changes of the grey are taken away.
2. A net with 3.5 million weights sees 3.7 mm of the way behind (straightened) and 3.6 mm ahead, eight of the twelve depths, moved so that the fibre lies in their middle. For every profile it says how likely the fibre runs at each row, and how deep it lies.
3. The best way ahead has a price on every change of slope. The first 1.2 mm of it are kept, then the net looks again.
4. For all fibres of a sheet the net is asked at every sixth row in columns 5 to 15 mm apart. Places where it is sure are starts, and every start is followed both ways. A line stays where the fibre stands out from what is beside it, and ends where the mean chance over 1.5 mm falls under .85.
5. Where a turn ends, the next one is laid behind it, and a line that goes on there is joined. The points go back into the scan with the depth of the fibre.

The program has to know which side of the sheet is the outside of the scroll. A turn that goes round tells it by itself. A small piece alone takes the direction away from the middle of the scan, and where it doesn't face that middle, the way it bends. On 9,600 pieces by lot of three scrolls this was right for 96 to 99% of the pieces of 3 mm and for all of 10 and 20 mm. A wrong side does little harm: on the six turns of PHerc. 332 used below, with the depths upside down, there are 1,405 lines in place of 1,306, and 80% of the first lines' way still has one within 20 µm.

The net learned from hand traced fibres of two scrolls: 14.5 m of Paris 4 and 6.4 m of PHerc. MANB, 13 minutes on one card. So those two test nothing. A stretch of a fibre is shown with gaps, noise and wrong slopes, and it has to say where the fibre goes.

## Judge A: one start, does it stay

Starts by lot on hand traced fibres, one every 4 mm of fibre, way by lot. The net goes on along my surface and never stops. After 5, 10, 20 and 40 mm the line has to lie within 40 µm of the same hand fibre. Counted are the starts where my turn is still on the sheet of the fibre there. In the last two columns the others count as lost.

|  | 5 mm | 10 mm | 20 mm | 40 mm | 10 mm, all | 20 mm, all |
| --- | --- | --- | --- | --- | --- | --- |
| PHerc. 332 | 0.916 | 0.888 | 0.850 | 0.796 | 0.732 | 0.684 |
| PHerc. 1451 | 0.890 | 0.844 | 0.770 | 0.674 | 0.569 | 0.500 |
| straight on, PHerc. 332 | 0.150 | 0.101 | 0.050 | 0.034 | 0.083 | 0.040 |
| straight on, PHerc. 1451 | 0.086 | 0.048 | 0.030 | 0.017 | 0.032 | 0.020 |
| PHerc. 332 on the picture of the turn outside | 0.303 | 0.204 | 0.116 | 0.062 | 0.158 | 0.086 |

The error of the first row (fibres drawn again) is 0.011, 0.017, 0.020, 0.032, that of the second 0.009, 0.013, 0.021, 0.037. Starts that count at 10 mm: 1,556 and 1,966, there my turn had left the sheet at 331 and 952 more. On the six outermost turns of PHerc. 1451, where only shreds are left, the depths were upside down in this run. With them put right it is 0.852 at 10 mm and 0.791 at 20 mm.

Bars set before: .85 at 10 mm and .70 at 20 mm. PHerc. 332 passes both, PHerc. 1451 the second, the first is missed by .006. PHerc. 332 was tested three times on the way (without a net, with a net from PHerc. MANB alone, with this one), PHerc. 1451 once. Its turns are the [released ones](https://github.com/AndreasHad04/voluta-pherc1451), as are those of [PHerc. 1667](https://github.com/AndreasHad04/voluta-pherc1667), so both can be repeated. The 65 turns of PHerc. 332 used here lie closer to the fibre side of the sheet. These surfaces come out with version 1.1 of [that scroll](https://github.com/AndreasHad04/voluta-pherc0332).

Lines know how sure they are. Counted by the lowest chance over 1.5 mm of the way:

| lowest chance over .85 | 10 mm | 20 mm | 40 mm | share of the starts at 10 mm |
| --- | --- | --- | --- | --- |
| PHerc. 332 | 0.971 | 0.964 | 0.968 | 0.725 |
| PHerc. 1451 | 0.960 | 0.958 | 0.964 | 0.621 |

The limit of .85 was read from PHerc. 332, PHerc. 1451 had no say in it.

## Judge B: the finished lines of MITOS

Places by lot on hand traced fibres. Does a finished line (cut at .85, 5 mm and more) run within 40 µm there, and is it still on the same fibre further on? Nothing was started at these places.

PHerc. 332: a line at 1,080 of 2,153 places (0.502).
PHerc. 1451: a line at 1,217 of 3,449 places (0.353).

|  | still on it | on another | ended before | share of those that go on |
| --- | --- | --- | --- | --- |
| PHerc. 332, 5 mm | 659 | 33 | 291 | 0.952 |
| PHerc. 332, 10 mm | 396 | 20 | 510 | 0.952 |
| PHerc. 332, 20 mm | 193 | 14 | 600 | 0.932 |
| PHerc. 332, 40 mm | 56 | 14 | 528 | 0.800 |
| PHerc. 1451, 5 mm | 563 | 55 | 398 | 0.911 |
| PHerc. 1451, 10 mm | 261 | 22 | 632 | 0.922 |
| PHerc. 1451, 20 mm | 70 | 13 | 697 | 0.843 |
| PHerc. 1451, 40 mm | 18 | 6 | 530 | 0.750 |

## A stricter check in the scan

Written apart from judge B: places by length on all hand traced fibres that run round, the nearest line within 40 µm in the scan that runs the same way, both ways from there. After so many mm, is the line still within 40 µm of the same fibre?

| share of those that go on | 5 mm | 10 mm | 20 mm | 40 mm | places with a line |
| --- | --- | --- | --- | --- | --- |
| PHerc. 332 | 0.891 | 0.862 | 0.871 | 0.861 | 0.416 |
| PHerc. 1451 | 0.822 | 0.782 | 0.734 | 0.750 | 0.265 |

The two ways differ for two reasons. Judge B asks along the flat sheet and leaves out places where my surface is no longer on the sheet of the fibre, this one counts them as lost. And it measures depth too: of the lines that it calls lost after 10 mm, 36% on PHerc. 332 and 49% on PHerc. 1451 are at the right height and only too deep or too shallow.

## atlas-fiber-2D on the same turns

[atlas-fiber-2D](https://github.com/Qualzz/atlas-fiber-2D) by Qual came out on 28 December (code and weights MIT). Its README says what it is for: "Trace broad papyrus fibers from a single grayscale CT flatten." It also gives widths and proposes links over gaps, and calls those hypotheses. I ran it as it comes on one flat picture of each turn, 9.6 µm a pixel, and put its lines into the scan with `place`, along the same surfaces as mine.

It looks at one layer, so the picture has to show the right one. On PHerc. 332 the surfaces lie on the fibre side of the sheet, there I took the surface itself. Those of PHerc. 1451 and 1667 run nearer to its middle. There the number of its own lines (5 mm and longer, round the scroll) chose the layer, on turns 14, 28, 42, 56 and 70 of PHerc. 1451 and 7, 16, 25 and 34 of PHerc. 1667, named before. The hand traced fibres had no say.

| PHerc. 1451, µm outside of the surface | -77 | -58 | -38 | -19 | 0 | +10 | +19 | +29 | +38 | +58 | +77 | +96 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| lines | 75 | 48 | 23 | 76 | 470 | 624 | **635** | 531 | 357 | 144 | 53 | 47 |

| PHerc. 1667, µm outside of the surface | -77 | -58 | -38 | -19 | 0 | +10 | +19 | +29 | +38 | +58 | +77 | +96 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| lines | 29 | 19 | 7 | 16 | 130 | 208 | **228** | 220 | 170 | 67 | 31 | 15 |

On PHerc. 1451 the layer 19 µm outside of the surface gives the most, taken turn by turn it's +29, +19, +19, +10, +10. On PHerc. 1667 the layer 19 µm outside of the surface gives the most, taken turn by turn it's +19, +38, +10, +29.

I kept the fibres that run round the scroll and are 5 mm and longer:

|  | lines | metres | middle | longest | layer |
| --- | --- | --- | --- | --- | --- |
| PHerc. 332 | 7,934 | 114.76 | 10.6 mm | 72.6 mm | on the surface itself |
| PHerc. 1451 | 8,489 | 74.06 | 7.5 mm | 56.9 mm | 19 µm outside of the surface |
| PHerc. 1667 | 2,581 | 25.82 | 8.3 mm | 48.0 mm | 19 µm outside of the surface |

They are in the release as stores of their own and in the joined ones, every line names its source. A line runs straight across the gaps the net links (1.2 mm at most), the widths are not in the store, and a line ends where its turn ends.

## Both sets joined

`merge` takes two stores that `lines` and `place` wrote for the same turns. Every 0.08 mm along a line it asks whether a line of the other set runs within 0.25 mm on the same turn. Where one other line does so on more than half of the way, both are taken for the same fibre and the longer one stays. The longest lines come first, and a line goes only for one that is kept. Nothing is cut or glued, and lines of one program are never compared with each other.

|  | MITOS | atlas-fiber-2D | left out of each | joined | metres | middle | longest |
| --- | --- | --- | --- | --- | --- | --- | --- |
| PHerc. 332 | 10,915 | 7,934 | 2,987 and 3,291 | 12,571 | 174.11 | 9.4 mm | 182.3 mm |
| PHerc. 1451 | 31,105 | 8,489 | 1,477 and 4,442 | 33,675 | 339.92 | 8.0 mm | 99.9 mm |
| PHerc. 1667 | 5,404 | 2,581 | 520 and 1,418 | 6,047 | 70.78 | 8.8 mm | 104.6 mm |

The same places and the same questions as above, for each set alone and for the joined one:

|  | places with a line | 5 mm | 10 mm | 20 mm | 40 mm |
| --- | --- | --- | --- | --- | --- |
| PHerc. 332, judge B, MITOS | 0.502 | 0.952 | 0.952 | 0.932 | 0.800 |
| PHerc. 332, judge B, atlas-fiber-2D | 0.656 | 0.936 | 0.953 | 0.930 | 0.837 |
| PHerc. 332, judge B, both joined | 0.725 | 0.934 | 0.951 | 0.935 | 0.848 |
| PHerc. 1451, judge B, MITOS | 0.353 | 0.911 | 0.922 | 0.843 | 0.750 (of 24) |
| PHerc. 1451, judge B, atlas-fiber-2D | 0.171 | 0.906 | 0.898 | 0.750 (of 4) | 0.000 (of 3) |
| PHerc. 1451, judge B, both joined | 0.418 | 0.913 | 0.911 | 0.833 | 0.692 (of 26) |
| PHerc. 332, stricter check, MITOS | 0.416 | 0.891 | 0.862 | 0.871 | 0.861 |
| PHerc. 332, stricter check, atlas-fiber-2D | 0.525 | 0.902 | 0.898 | 0.914 | 0.916 |
| PHerc. 332, stricter check, both joined | 0.592 | 0.888 | 0.884 | 0.895 | 0.904 |
| PHerc. 1451, stricter check, MITOS | 0.265 | 0.822 | 0.782 | 0.734 | 0.750 (of 12) |
| PHerc. 1451, stricter check, atlas-fiber-2D | 0.107 | 0.831 | 0.806 | 0.667 (of 3) | - |
| PHerc. 1451, stricter check, both joined | 0.300 | 0.823 | 0.782 | 0.725 | 0.750 (of 12) |

The hand traced fibres of PHerc. 332 set the limit of .85 for the lines of MITOS, atlas-fiber-2D came with its own limits. The net of MITOS learned from two other scrolls, that of atlas-fiber-2D from pieces of 36 papyri, these three among them.

The share is one of the lines that go on, the number behind it stands in brackets where it's under 30.

A limit stood before the numbers: joined sets go into the release where their shares after 10, 20 and 40 mm are nowhere more than 0.01 under the higher one of the two sets, in both checks, shares with fewer than 30 ways behind them left out. PHerc. 332 holds it in judge B and misses it in the stricter check, by 0.014, 0.018 and 0.012 after 10, 20 and 40 mm. PHerc. 1451 misses it in both, in judge B by 0.011 and 0.010 after 10 and 20 mm, in the stricter check by 0.024 after 10 mm (36 ways behind the higher share). So the release has each set alone, and `merge` makes the joined one out of its two files. PHerc. 1667 has no hand traced fibres and follows PHerc. 1451, its surfaces are of the same kind.

Where both sets have a fibre the longer line stays, and it goes on to harder places where the shorter one has ended. That lowers the share. The ways that are still right in the stricter check:

|  | MITOS | atlas-fiber-2D | joined |
| --- | --- | --- | --- |
| PHerc. 332, after 10 mm | 776 | 995 | 1,245 |
| PHerc. 332, after 20 mm | 339 | 434 | 608 |
| PHerc. 1451, after 10 mm | 226 | 29 | 240 |
| PHerc. 1451, after 20 mm | 58 | 2 | 58 |

## The command `place`

It takes the `fibers.json` of atlas-fiber-2D. Its points are pixels of a flat picture, the middle of the first pixel is 0, 0. Where such a pixel lies on the grid of the tifxyz depends on the program that made the picture:

| picture by | size for a grid of C x R nodes | column of pixel x |
| --- | --- | --- |
| `vc_render_tifxyz` | C·P x R·P, rounded | (x + 0.5) / P |
| `predict.py --tifxyz` | 1 + (C - 1)·P x 1 + (R - 1)·P | x / P |
| `mitos.py flat` | the same without the 1 | x / P |

P is the number of pixels from node to node, `--scale` / (scale in meta.json · 2^`--group-idx`) for `vc_render_tifxyz`. The size of the picture tells both. With `--px-per-node P` and `--offset X Y` it's (x + X) / P, with `--made-by vc3d` half a pixel more. Between nodes the surface is straight. A line is cut where a node is missing or the grid tears, pieces under `--least` (5 mm) are left out, and it says how much both take away. `--depth` moves the lines when the picture shows another layer.

With `--picture` it lays the picture over the scan at twelve places on the lines. The official `vc_render_tifxyz` drew a piece of turn 24 of PHerc. 1667 (1,840 x 1,120 pixels): picture and scan agree by 0.99 of 1. Put 3 nodes to the side they agree by 0.11, 1 node by 0.28, mirrored by 0.16 at best. It refuses all of them, and for the first two it names the right offset.

The same with a render that the team has published (surface volume of segment 20251206103305 of PHerc. 1667, 9.6 µm a pixel): its middle layer agrees by 0.98. Of the layers 48 µm to both sides `place` says that they lie 48 µm inside and 48 µm outside.

The whole turn 24, drawn by `vc_render_tifxyz` (5,856 x 9,792 pixels) and by `mitos.py flat`: both are known by their size, picture and scan agree by 0.97 and 1.00. atlas-fiber-2D finds 82 and 68 lines of 5 mm and more on them. 99% of the way of the second set has a line of the first within 40 µm, the middle one 4.5 µm from it. The other way round it's 79%, because at weak places the two pictures give other lines. Said to lie 3 nodes further to the side, the picture would reach beyond the segment, and `place` refuses it.

The 7,746 lines of PHerc. 332 that I had put into the scan with a program of its own came out again: 7,713 are there, the middle one lies 3.18 µm from where it was. 33 fell under 5 mm, because they are cut at missing nodes now. 116 more are in pieces for the same reason. 103 more came in, because a line is now measured to its very ends.

## Pieces of PHerc. 1667 checked

Lines of 10 mm and more, a place on them by lot, 40 pieces of 10 mm. Each was drawn as bare flat papyrus and with the line as thin dots, twice enlarged. Mixed among them were ten pieces of the same kind with the dots moved aside by 0.15 mm. For all fifty it was written down whether the dots lie on the body of one fibre all the way, before the key was opened. Known was that ten are moved and by how much, not which. Right pieces: 39 yes, 0 no, 1 couldn't be told. Moved pieces: 0 yes, 10 no.

## The program against the first version of it

Turns 30 and 49 of PHerc. 332 again with the released program. On the same flat pictures it finds 452 of 452 and 500 of 500 lines of the first version, 99.95% of the points and more within one pixel. With its own flat pictures out of the scan (some values differ by one rounding step) 97% and 98% of the first lines' way has a line of the program within 20 µm.

The same turns with their neighbours, moved outwards by 0.3 mm: the mean chance falls from 0.89 to 0.73, and of 1,306 lines with 19.29 m only 223 with 1.5 m are left. None of them is over 20 mm, 228 were before.

PHerc. 1451 is less steady. Turns 29 to 31 again from the released files: on the same grid 86% of the way of turn 30's lines comes back within 20 µm, on a grid whose rows run up to 1.2 pixels apart 75%. So at weak places it's partly chance which fibres get a line. Nodes that lie 64 voxels apart are halved exactly, so the released surfaces give the grid of the release.

## The command `follow`

Places by lot on hand traced fibres, the command as it is, both ways, stopping where it is no longer sure. Is the line within 40 µm of the same hand fibre in the scan?

|  | ways that long | goes on that far | and is still on the fibre |
| --- | --- | --- | --- |
| PHerc. 332, 40 places, 5 mm | 77 | 41 | 33 |
| PHerc. 332, 40 places, 10 mm | 72 | 31 | 23 |
| PHerc. 332, 40 places, 20 mm | 63 | 22 | 19 |
| PHerc. 1451, 40 places, 5 mm | 76 | 35 | 26 |
| PHerc. 1451, 40 places, 10 mm | 69 | 19 | 15 |
| PHerc. 1451, 40 places, 20 mm | 62 | 11 | 9 |

It takes the fibre nearest to the place, that can be the one beside. On half of the ways it says before 5 mm that it is no longer sure. Then the way out is another place further on.

## The files in VC3D

The official build e875441 of 24 November opened all nine stores on the public scans: each set alone and joined, for the three scrolls. It lists all their fibres with their lengths, takes them by itself for fibres that run round (H), and opens the ones I picked.

## Time

|  | piece | time | 10 cm² |
| --- | --- | --- | --- |
| fast graphics card | 10.3 cm² | 10 s | 10 s |
| laptop processor, four threads | 5.0 cm² | 317 s | 11 min |

The scan lay on the disk. The 986.9 cm² of PHerc. 1667 took 1,008 s on the card beside another program. A whole turn takes 9.6 GB of the card. With less than 13 GB free the program works in smaller pieces and needs 2.9 GB, tried with the memory held down to 11, 7.5 and 5.5 GB: 56, 48, 56 s for a turn of 39 cm², the same lines. `follow` reads what it needs from the bucket: the 43.6 mm of the example took 135 s on the processor for 786 MB of scan, most of that is the download. On a Mac the program takes the processor. With `--device mps` the example gave the same line on an Apple GPU, but it pushed another program off the GPU, so don't run it beside one. `lines` was not tried there.

## Other tools

VC3D has its own follower in the volume, it goes on from one place. [Automated Fiber Volumes](https://github.com/Qualzz/AVF_SPLINE_GENERATOR) by Qual and [fibrs](https://github.com/praveenperera/fibrs) by Praveen Perera trace whole scans in the volume. They need no surface, `follow`, `lines` and `place` do.

## What failed

- Following without a net (ridge of the picture, the fibre's own cross section carried along) held 64% of the fibres after 10 mm on PHerc. 332. It loses them at thin places, forks and kinks.
- Finding jumps of a surface to the next sheet by broken fibres: with a false alarm at 5% of the sound places it finds 11 to 31% of the counted jumps on three scrolls (bar was 60%). It finds 79% of the jumps that I made on purpose. At most counted places the fibres simply run through.
- Finding glued joints the same way: nothing.
- More hand fibres (24.8 m of Paris 4 in place of 14.5) and a newer surface left the number at 10 mm where it was.
- What is lost is mostly the surface: where the hand fibre lies within 30 µm of it on nearly the whole way, 96% stay after 10 mm, where the surface is off for more than half of the way, 48%.
- The lines of MITOS on PHerc. 332 at the depth of the surface, in place of the depth the net gives: the stricter check stays at 0.862 after 10 mm.
- The net always answers, also where no fibre is. The rule that a fibre has to stand out cuts that away, and with it many places on hand traced fibres.
- Asking the net which side of a small piece is the outside (it sees more fibres on one side): right in 3 of 8 tries, so I took it out.
- VC3D refused my first store files: two rows with the identity of the store and the tables of control points were missing. That is mended. The spiral fitter takes the same kind of store, I haven't tried it with these.

This work was supported by computing time awarded on the Aphroditi infrastructure of the High Performance Computing and AI Facility of The Cyprus Institute under project ID 423.
