# How it was made and measured, and what failed

## How `lines` works

1. The sheet is laid flat out of the scan, a pixel is 9.6 µm, in 17 layers that lie 9.6 µm apart. The surface is the middle one.
2. The net sees all 17 layers at once. For every pixel it says how likely the middle of a fibre runs there, which way it goes, how wide it is and how deep it lies. It has 6.9 million weights. The body is that of [atlas-fiber-2D](https://github.com/Qualzz/atlas-fiber-2D) by Qual, with a new entry (17 layers in place of one) and one more answer (the depth). It started from random numbers, because the public weights were taught with pieces of both scrolls I test on.
3. The line drawer of atlas-fiber-2D (`splines.py`) goes along the ridges of that answer. I keep the lines that run round the scroll and are 5 mm or longer. A line ends where the answer, the mean over 1.5 mm, falls under 0.80. A gap of up to 1.9 mm is closed where both ends point at each other and the net sees a little of a fibre between them.
4. Lines that meet where one turn ends and the next begins become one. Then the points go back into the scan, at the depth of the fibre.

`lowest_chance` and `mean_chance` in the table are that answer along the line. It says how sure the net is, from 0 to 1. It isn't the measured share of right lines.

The program has to know which side of the sheet is the outside of the scroll. A turn that goes round tells it by itself. A small piece alone takes the direction away from the middle of the scan, and where it doesn't face that middle, the way it bends. On 9,600 random pieces of three scrolls this was right for 96 to 99% of the pieces of 3 mm and for all of 10 and 20 mm.

## What the net learned from

14,408 patches of [ATLAS-30K](https://huggingface.co/datasets/Qualzz20/ATLAS-30K) by Qual from 34 papyri with their fibre lines, cut anew out of the scans in 17 layers. And 5,284 squares of my own flat turns with the team's hand traced fibres of Paris 4 (turns 48 to 87), PHerc. MANB and PHerc. 139.

Every patch of PHerc. 332 (97) and PHerc. 1451 (140) was left out, and the training stops when one turns up. Those two scrolls taught nothing. They're the test. Training took 69 minutes on one V100.

The settings of the drawer come from other turns of Paris 4. The rule was written down first: the most places with a line, among the settings whose lines stay on their fibre at least as often as those of atlas-fiber-2D and that hit a wrong place by luck at most one time in ten.

## The test

Random places on hand traced fibres, about one for every 4 mm of fibre. Is there a line within 40 µm of the place on the flat sheet? If so I go 5, 10, 20 and 40 mm on along the hand traced fibre. Is the line still within 40 µm of it, is it on something else, or has it ended? The shares count the lines that go on that far.

These are the files of the release, read back out of the archives:

{{table_release}}

By luck means the same places moved up or down by 0.25 to 1 mm. {{cut1451}}

How many ways stand behind the shares:

{{table_ways}}

I asked this test seven times while I built the net. The rule that ends a line came after the third time. Its value of 0.80 comes from Paris 4, where ways that stay over it are right at 96 to 99% and the others at 75 to 92%. A second net, taught the same way from another random start, has a line at 0.789 and 0.667 of the places, 0.978 and 0.959 of them still right after 10 mm.

## A stricter count in the scan

Random places by length on all hand traced fibres that run round, also those no turn of mine comes near. The line has to lie within 40 µm in all three directions, so every fault of my surface counts against it.

{{table_strict}}

## Other nets on the same places

|  | small net | atlas-fiber-2D | flat net |
| --- | --- | --- | --- |
| PHerc. 332, with a line | 0.502 | 0.657 | 0.785 |
| PHerc. 332, right after 10 mm | 0.952 | 0.953 | 0.974 |
| PHerc. 332, right after 20 mm | 0.932 | 0.932 | 0.955 |
| PHerc. 332, right after 40 mm | 0.800 | 0.846 | 0.903 |
| PHerc. 332, with a line, stricter count | 0.417 | 0.525 | 0.602 |
| PHerc. 1451, with a line | 0.353 | 0.162 | 0.678 |
| PHerc. 1451, right after 10 mm | 0.922 | 0.901 | 0.953 |
| PHerc. 1451, right after 20 mm | 0.843 | 0.833 (of 6) | 0.912 |
| PHerc. 1451, right after 40 mm | 0.750 (of 24) | 0.000 (of 3) | 0.814 |
| PHerc. 1451, with a line, stricter count | 0.264 | 0.087 | 0.368 |

This table was measured on flat pictures that reach 1 to 3 mm above and below the hand traced fibres, the release on whole turns. That's why the last column differs a little from the first table.

- The small net is the one `follow` uses, asked for all fibres of the sheet.
- atlas-fiber-2D ran as it comes, on one picture of each turn. On PHerc. 332 that was the surface itself, on PHerc. 1451 the layer 19 µm outside of it, where it finds the most lines. It learned from pieces of both papyri, MITOS from neither. It's made for the broad fibres of a flat picture and also finds the ones that run up.
- Asked at five depths with its loosest setting, atlas-fiber-2D has a line at 0.782 and 0.446 of the places, 0.927 and 0.888 right after 10 mm. That's my way to use it, not how it comes.

## Where there is no fibre

29 pieces of flat papyrus with their phases mixed keep their grain and brightness and lose their fibres. On these an earlier net of the same kind drew 12 lines with 0.09 m, on the pieces as they are 404 lines with 5.47 m.

`tests/test_lines.py` rolls a small scroll with seven fibres by itself. All seven get a line over both turns, at the right depth, and the same scroll without fibres gets none. Such made up fibres have to be about 0.08 mm wide. At 0.04 mm there's no line.

## PHerc. 1667

I know of no hand traced fibres of this scroll. So 40 random pieces of 10 mm were drawn from its lines, on the flat picture, bare and with the line as dots. Mixed among them were 20 more whose dots were moved sideways by 0.3 mm. For all 60 it was written down whether the dots lie on one fibre all the way, before the key was opened. {{look_long}}

## The lines of six scrolls

|  | turns | cm² | lines | metres | middle | longest | over 50 mm | over the end of a turn |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |

- PHerc. 332: version 1.1 of [its turns](https://github.com/AndreasHad04/voluta-pherc0332).
- PHerc. 1451: [its turns](https://github.com/AndreasHad04/voluta-pherc1451) without 20 to 48 below plane 34,900 and 49 to 61 below plane 31,500. There they lie on wrong sheets. Those parts come out with version 1.2.
- PHerc. 1667 and PHerc. MANB: [these](https://github.com/AndreasHad04/voluta-pherc1667) and [these](https://github.com/AndreasHad04/voluta-phercmanb) turns.
- PHerc. 139: [its turns](https://github.com/AndreasHad04/pherc139-unrolled) lie in the 9.4 µm scan 20250728140407. I moved them into the 2.4 µm scan 20260102150214 with the published transform, and the lines lie there.
- Paris 4: version 1.2 of [its turns](https://github.com/AndreasHad04/voluta-paris4).

For these lines the scans were read from [compressed copies](https://dl.ash2txt.org/community-uploads/forrest/volcomp/) that lose a little. {{raw_copy}}

The hand traced fibres of Paris 4, PHerc. MANB and PHerc. 139 taught the net, so I give no share for these three.

## The command `follow`

It has its own small net with 3.5 million weights that sees 3.7 mm of the way behind and 3.6 mm ahead. It learned from hand traced fibres of Paris 4 (14.5 m) and PHerc. MANB (6.4 m). The first 1.2 mm of the best way ahead are kept, then it looks again. It stops where the mean chance over 1.5 mm falls under 0.85.

Random places on hand traced fibres, both ways. Is the line within 40 µm of the same hand traced fibre in the scan?

|  | ways that long | goes on that far | and is still on the fibre |
| --- | --- | --- | --- |
| PHerc. 332, 40 places, 5 mm | 77 | 41 | 33 |
| PHerc. 332, 40 places, 10 mm | 72 | 31 | 23 |
| PHerc. 332, 40 places, 20 mm | 63 | 22 | 19 |
| PHerc. 1451, 40 places, 5 mm | 76 | 35 | 26 |
| PHerc. 1451, 40 places, 10 mm | 69 | 19 | 15 |
| PHerc. 1451, 40 places, 20 mm | 62 | 11 | 9 |

It takes the fibre nearest to the place, and that can be the one beside it. On half of the ways it says before 5 mm that it isn't sure any more. Then a place further on is the way out.

## The files in VC3D

{{vc3d}}

## Time

{{time}}

The scan is read from the disk or from the bucket. `--cache FOLDER` keeps what was read. Apple's graphics cards aren't tried, a Mac takes the processor. `--tile 512` needs less memory and is slower.

## Other tools

VC3D has its own follower in the volume that goes on from one place. [Automated Fiber Volumes](https://github.com/Qualzz/AVF_SPLINE_GENERATOR) by Qual and [fibrs](https://github.com/praveenperera/fibrs) by Praveen Perera trace whole scans in the volume. They need no surface, `lines` and `follow` do.

## What failed

- Joining the lines of the small net with those of atlas-fiber-2D and taking the doubles out: a line at 0.725 of the places on PHerc. 332 and 0.418 on PHerc. 1451. One net finds more.
- Without the rule that ends a line, the net has one at 0.852 and 0.794 of the places. After 10 mm 0.947 of them are right on PHerc. 332, my limit was 0.95.
- Longer bridges over gaps and looser joins: 0.856 and 0.798 of the places, but only 0.939 and 0.906 right after 10 mm.
- One layer in place of 17 loses fibres that lie deeper or higher than the surface. From five layers on it made no difference on Paris 4. I kept 17, because on PHerc. 1451 the fibres lie from 33 µm inside to 52 µm outside of my surface.
- The mean of two nets is no better than one.
- Finding jumps of a surface to the next sheet by broken fibres: at 5% false alarms it finds 11 to 31% of the counted jumps on three scrolls. At most of those places the fibres simply run through.
- Following without a net, along the ridge of the picture, held 64% of the fibres after 10 mm on PHerc. 332.
- VC3D refused my first store files, because two rows with the identity of the store and the tables of control points were missing. The spiral fitter takes the same kind of store, I haven't tried it with these.

This work was supported by computing time awarded on the Aphroditi infrastructure of the High Performance Computing and AI Facility of The Cyprus Institute under project ID 423. Computational resources were provided by the High Performance Computing facility of the University of Cyprus (UCY HPC), https://hpc.ucy.ac.cy.
