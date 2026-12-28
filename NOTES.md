# How it was made, measured and what failed

## How it works

1. The sheet is laid flat out of the scan, a pixel is 9.6 µm, at twelve depths from 0.17 mm inside to 0.17 mm outside the surface. Every 8 pixels along the sheet there is a line of pixels up the scroll (a profile). Slow changes of the grey are taken away.
2. A net with 3.5 million weights sees 3.7 mm of the way behind (straightened) and 3.6 mm ahead, eight of the twelve depths, moved so that the fibre lies in their middle. For every profile it says how likely the fibre runs at each row, and how deep it lies.
3. The best way ahead has a price on every change of slope. The first 1.2 mm of it are kept, then the net looks again.
4. For all fibres of a sheet the net is asked at every sixth row in columns 5 to 15 mm apart. Places where it is sure are starts, and every start is followed both ways. A line stays where the fibre stands out from what is beside it, and ends where the mean chance over 1.5 mm falls under .85.
5. Where a turn ends, the next one is laid behind it, and a line that goes on there is joined. The points go back into the scan with the depth of the fibre.

The net learned from hand traced fibres of two scrolls: 14.5 m of Paris 4 and 6.4 m of PHerc. MANB, 13 minutes on one card. A stretch of a fibre is shown with gaps, noise and wrong slopes, and it has to say where the fibre goes.

## Judge A: one start, does it stay

Starts by lot on hand traced fibres, one every 4 mm of fibre, way by lot. The net goes on along my surface and never stops. After 5, 10, 20 and 40 mm the line has to lie within 40 µm of the same hand fibre. Counted are the starts where my turn is still on the sheet of the fibre there. In the last two columns the others count as lost.

|  | 5 mm | 10 mm | 20 mm | 40 mm | 10 mm, all | 20 mm, all |
| --- | --- | --- | --- | --- | --- | --- |
| PHerc. 332 | 0.916 | 0.888 | 0.850 | 0.796 | 0.732 | 0.684 |
| PHerc. 1451 | 0.890 | 0.844 | 0.770 | 0.674 | 0.569 | 0.500 |
| straight on, PHerc. 332 | 0.150 | 0.101 | 0.050 | 0.034 | 0.083 | 0.040 |
| straight on, PHerc. 1451 | 0.086 | 0.048 | 0.030 | 0.017 | 0.032 | 0.020 |
| PHerc. 332 on the picture of the turn outside | 0.303 | 0.204 | 0.116 | 0.062 | 0.158 | 0.086 |

The error of the first row (fibres drawn again) is 0.011, 0.017, 0.020, 0.032, that of the second 0.009, 0.013, 0.021, 0.037. Starts that count at 10 mm: 1,556 and 1,966, there my turn had left the sheet at 331 and 952 more.

Bars set before: .85 at 10 mm and .70 at 20 mm. PHerc. 332 passes both, PHerc. 1451 the second, the first is missed by .006. PHerc. 332 was looked at three times on the way (without a net, with a net from PHerc. MANB alone, with this one), PHerc. 1451 once. Its turns are the released ones, their surface lies further from the fibres than that of PHerc. 332.

Lines know how sure they are. Counted by the lowest chance over 1.5 mm of the way:

| lowest chance over .85 | 10 mm | 20 mm | 40 mm | share of the starts at 10 mm |
| --- | --- | --- | --- | --- |
| PHerc. 332 | 0.971 | 0.964 | 0.968 | 0.725 |
| PHerc. 1451 | 0.960 | 0.958 | 0.964 | 0.621 |

The limit of .85 was read from PHerc. 332, PHerc. 1451 had no say in it.

## Judge B: the finished lines

Places by lot on hand traced fibres. Does a finished line (cut at .85, 5 mm and more) run within 40 µm there, and is it still on the same fibre further on? Nothing was started at these places.

PHerc. 332: a line at 1,080 of 2,153 places (0.502).

|  | still on it | on another | ended before | share of those that go on |
| --- | --- | --- | --- | --- |
| PHerc. 332, 5 mm | 659 | 33 | 291 | 0.952 |
| PHerc. 332, 10 mm | 396 | 20 | 510 | 0.952 |
| PHerc. 332, 20 mm | 193 | 14 | 600 | 0.932 |
| PHerc. 332, 40 mm | 56 | 14 | 528 | 0.800 |

## A stricter check in the scan

?

## A look at PHerc. 1667

Lines of 10 mm and more, a place on them by lot, 40 pieces of 10 mm. Each was shown as bare flat papyrus and with the line as thin dots, twice enlarged. Mixed among them were ten pieces of the same kind with the dots moved aside by 0.15 mm. A general image model answered for all fifty whether the dots lie on the body of one fibre all the way, before the key was opened. Right pieces: 39 yes, 0 no, 1 couldn't be told. Moved pieces: 0 yes, 10 no. No person has looked at them.

## The program against the first version of it

?

## The command `follow`

?

## The files in VC3D

?

## Time

?

## What failed

- Following without a net (ridge of the picture, the fibre's own cross section carried along) held 64 of 100 fibres after 10 mm on PHerc. 332. It loses them at thin places, forks and kinks.
- Finding jumps of a surface to the next sheet by broken fibres: at 5 of 100 sound places it finds 11 to 31 of 100 counted jumps on three scrolls (bar was 60). It finds 79 of 100 jumps that I made on purpose. At most counted places the fibres simply run through.
- Finding glued joints the same way: nothing.
- More hand fibres (24.8 m of Paris 4 in place of 14.5) and a newer surface left the number at 10 mm where it was.
- What is lost is mostly the surface: where the hand fibre lies within 30 µm of it on nearly the whole way, 96 of 100 stay after 10 mm, where the surface is off for more than half of the way, 48.
- The net always answers, also where no fibre is. The rule that a fibre has to stand out cuts that away, and with it about half of the places on hand traced fibres.
- My first store files could be read by the team's Python reader, but VC3D refused them. Two rows with the identity of the store and the tables of control points were missing. Fixed before anything went out.
