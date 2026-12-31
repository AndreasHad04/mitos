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

Random places on hand traced fibres that run round, about one for every 4 mm of fibre. A place counts where my sheet follows the fibre: the fibre lies on the same turn 1 mm before and 1 mm after, at most 60 µm beside the surface (the mean over 1 mm), and runs along the turn within 18 degrees. All other places are only in the count after this one. Is there a line within 40 µm of the place on the flat sheet? If so I go 5, 10, 20 and 40 mm on along the hand traced fibre. Is the line still within 40 µm of it, is it on something else, or has it ended? The shares count the lines that go on that far.

These are the files of the release, read back out of the archives:

|  | places | with a line | by luck | 5 mm | 10 mm | 20 mm | 40 mm |
| --- | --- | --- | --- | --- | --- | --- | --- |
| PHerc. 332 | 2,153 | 0.741 | 0.087 | 0.972 | 0.955 | 0.953 | 0.719 |
| PHerc. 1451, on the turns of the release | 2,379 | 0.710 | 0.071 | 0.948 | 0.937 | 0.927 | 0.769 |
| PHerc. 1451, all places | 3,449 | 0.490 | 0.049 | 0.948 | 0.937 | 0.927 | 0.769 |

By luck means the same places moved up or down by 0.25 to 1 mm. 1,070 of the 3,449 places on PHerc. 1451 lie on the parts of its turns that I left out of the release, so they have no line. On PHerc. 332 53 places have no turn in version 1.1, they count as places without a line.

How many ways stand behind the shares:

|  | 5 mm | 10 mm | 20 mm | 40 mm |
| --- | --- | --- | --- | --- |
| PHerc. 332 | 969 | 559 | 211 | 64 |
| PHerc. 1451, on the turns of the release | 934 | 478 | 137 | 26 |

I asked this test seven times while I built the net. The rule that ends a line came after the third time. Its value of 0.80 comes from Paris 4, where ways that stay over it are right at 96 to 99% and the others at 75 to 92%. A second net, taught the same way from another random start, has a line at 0.789 and 0.667 of the places, 0.978 and 0.959 of them still right after 10 mm.

## Over all of these fibres in the scan

Random places by length on all hand traced fibres that run round, also those no turn of mine comes near. The line has to lie within 40 µm in all three directions, so every fault of my surface counts against it.

|  | places | with a line | 5 mm | 10 mm | 20 mm | 40 mm |
| --- | --- | --- | --- | --- | --- | --- |
| PHerc. 332 | 2,638 | 0.559 | 0.900 (of 1,862) | 0.879 (of 1,071) | 0.912 (of 441) | 0.936 (of 94) |
| PHerc. 1451, on the turns of the release | 1,763 | 0.387 | 0.821 (of 778) | 0.795 (of 376) | 0.879 (of 91) | 0.833 (of 12) |
| PHerc. 1451, all places | 2,348 | 0.290 | 0.821 (of 778) | 0.795 (of 376) | 0.879 (of 91) | 0.833 (of 12) |

I wrote a second program for this count, with random places of its own. It has a line at 0.567 of 2,303 places on PHerc. 332 and at 0.360 of 3,626 on PHerc. 1451, on the turns of the release, and 0.882 and 0.818 of them still right after 10 mm. With the parts I left out it is 0.272 of all 4,799 places on PHerc. 1451.

## Do the lines stay on their sheet?

The test above follows hand traced fibres. This one asks the lines themselves, on all six scrolls. I drew 300 places by length on the lines of each scroll and cut a cube of 192 voxels of 9.6 µm (1.8 mm) around each. The team's winding models [v3](https://huggingface.co/scrollprize/winding_surface_model_v3) and [v4](https://huggingface.co/scrollprize/winding_surface_model_v4) and the net of [KOLLEMA 3](https://huggingface.co/datasets/andreashad/kollema-windings) give every voxel a sheet number. Along a line that stays on its sheet the number stays the same. A piece is what runs through the cube, at least 0.6 mm of it. It counts as gone over when the number changes by 0.75 or more along it in all three nets. The hand traced fibres are those of KOLLEMA 3 (the pieces the scan confirms) in the same cubes.

|  | pieces | v3 | v4 | KOLLEMA 3 | all three | hand traced pieces | all three |
| --- | --- | --- | --- | --- | --- | --- | --- |
| PHerc. 332 | 7,789 | 0.0229 | 0.0327 | 0.0196 | 0.0090 | 466 | 0.0043 |
| PHerc. 1451 | 7,428 | 0.0373 | 0.0688 | 0.0419 | 0.0201 | 409 | 0.0098 |
| PHerc. 1667 | 3,507 | 0.0051 | 0.0088 | 0.0074 | 0.0026 |  |  |
| PHerc. MANB | 5,686 | 0.0171 | 0.0222 | 0.0179 | 0.0109 | 179 | 0.0000 |
| PHerc. 139 | 8,020 | 0.0163 | 0.0353 | 0.0175 | 0.0075 |  |  |
| Paris 4 | 7,806 | 0.0132 | 0.0292 | 0.0143 | 0.0064 | 345 | 0.0058 |

I laid the scan out straight along 36 of these pieces, drawn at random and mixed: from each scroll four that v3 and KOLLEMA 3 both call gone over and two where both changed by less than 0.3. Of the 24 that were called, 8 leave their sheet in the scan, 7 stay on it and 9 can't be told. Of the other 12, 11 stay and 1 leaves. v4 calls 8 of the 8 that leave, 4 of the 7 that stay and 9 of the 9 others too. So a call of all three nets is a place to look at, and the shares above aren't a count of faults.

The same cubes tell whether the turn numbers fit. Two lines of one turn lie on one sheet, two lines of neighbouring turns one sheet apart (KOLLEMA 3, cubes across the seam left out):

|  | same turn | pairs | next turn | pairs | sewn lines all three find |
| --- | --- | --- | --- | --- | --- |
| PHerc. 332 | 0.984 | 3,016 | 0.935 | 7,547 | 0.941 of 409 |
| PHerc. 1451 | 0.985 | 4,565 | 0.912 | 11,208 | 0.918 of 660 |
| PHerc. 1667 | 0.999 | 1,855 | 0.981 | 4,573 | 0.998 of 646 |
| PHerc. MANB | 0.996 | 3,672 | 0.964 | 9,019 | 0.978 of 777 |
| PHerc. 139 | 0.992 | 6,921 | 0.933 | 16,224 | 0.927 of 851 |
| Paris 4 | 0.987 | 5,544 | 0.929 | 13,926 | 0.948 of 785 |

A sewn line is the first half of one line and the second half of a line on the next turn. Each net alone finds 94.1 to 99.8% of them. v3 is no independent judge here, my turn numbers were made with it. The net of KOLLEMA 3 learned from hand traced fibres of PHerc. 332, 1451, 139 and Paris 4, never from PHerc. MANB. PHerc. 139 has no hand traced fibres in this scan, PHerc. 1667 has none that I know of.

## In a spiral fit

The team's [spiral fitter](https://github.com/ScrollPrize/villa/tree/main/spiral-fitting) reads `PHerc0332_fibres.vcobj` as it is: 14,052 lines, all of them running round the scroll (H), in the voxels of the scan. It takes a fibre as a strip that stays on one turn. The 552 rows of points it takes as relative winding numbers. They go outward from line to line, every 3 mm of height and every 15 degrees, and each point has the turn number of its line. They end at turn 42. On PHerc. 332 the numbers of turns 44 to 62 are too low, by 1 on 44 to 46, by 2 on 47 to 53 and by 3 on 54 to 62. The lines there are fine as strips, only their numbers are not. The other stores have rows too: 972 in PHerc. 1451, where none of their points lies below plane 34,900 on turns 49 to 54 or from 63 on, 621 in PHerc. 1667, 1,216 in PHerc. MANB, 1,356 in PHerc. 139 and 927 in Paris 4, where they end at turn 68. For a fit at 9.6 µm set `fit_volume_level` to 2, every other default stays. It reads one store, so your own patches, tracks and points have to go into the same one. The team's `vc_object_ingest --db PHerc0332_fibres.vcobj` with your files is made for that, their readme shows it. For my test I put the tracks beside the lines with the team's Python library, not with that command.

I fitted planes 7,600 to 10,000 of PHerc. 332 (5.8 mm of its height) twice. Both fits had the public [surface prediction](https://scrollprize.org/data_browser) as 37,026 tracks, the public normals, and no patch and no shell. 1,453 lines and 46 rows of the release lie in that piece. The only difference is that they're switched off in one of the two. Each fit took 6,000 steps, about an hour on a laptop without its graphics card. I chose the settings on another piece, by how well the tracks and the lines themselves are met.

18 pieces of the team's hand traced fibres run round in there, 1,384 mm in all. No fit has seen them. A fibre stays on one sheet, so its turn (the winding of the fitted spiral, with the angle taken off) has to stay the same:

| along hand traced fibres | within a quarter turn | within half a turn | on the same sheet 10 mm on | 20 mm on | 40 mm on |
| --- | --- | --- | --- | --- | --- |
| without the lines | 0.420 | 0.681 | 0.692 | 0.616 | 0.565 |
| with the lines | 0.619 | 0.844 | 0.767 | 0.733 | 0.730 |

15 of the 18 pieces gained within half a turn, 2 lost. The one that gained most is 183 mm long and goes over 7 turns, without it the share goes from 73% to 83%. Fibres that run up stayed about the same, 88% and 87% within half a turn.

The rows count too. In the second piece below 31 of them lie wholly inside. A point of a row lies within half a turn of its number at 44% of the places without the store and at 99% with it. That's against my own turn numbers, the hand traced fibres know nothing of them.

These were short fits, 6,000 steps in place of 30,000, with the pull to the nearest turn from step 5,000 on (by default it's 25,000), and the lines weighed as much as the tracks (`loss_weight_unattached_pcl_radius` 50, `loss_weight_unattached_pcl_dt` 10, `sample_count_unattached_pcls_per_step` 2000). On the piece where I tried the settings, planes 25,800 to 28,200, it went from 73% to 77% within half a turn, and with the fitter's own weights and 2,000 steps from 77% to 78% with the lines alone and to 77% with the rows as well. Both fits with rows had them out to turn 62, wrong numbers included.

I did it once more, with the same settings, on planes 13,200 to 15,600, where the most hand traced fibres are left, with another random start. 20 pieces run round there, 1,413 mm. Within half a turn it went from 68% to 77%, within a quarter turn from 40% to 51%, and on the same sheet 40 mm on from 50% to 63%. More than half of that comes from one piece of 164 mm, without it it's 72% to 77%. 15 pieces gained and 4 lost. The fibres that run up stayed about the same, 89% and 88%. So the lines help most where a fit would slip over several turns.

## Which turn a segment lies on

`turns` asks the lines of a store. A fibre that lies within 40 µm of the segment for 2 mm or more gives it its turn number, one that only goes through it doesn't. Where a fibre goes on and the segment has left it by more than 80 µm, and the fibres that lie on the segment there carry another number, it says so. At least three fibres have to agree within 2.5 mm, and three of four around each of them. A jump on the way up the scroll, which no fibre crosses, shows as one number below and another above.

All turns of a set begin on one side of the scroll. A segment that goes past that place gets the next number there and is still on the same sheet, so that isn't called. Where the place is comes out of the lines too: it's the only wall from the middle outward that none of them goes through with one number.

In 60 random places of each of PHerc. 332 and PHerc. 1451 I let a turn go over to the next one within 2 mm. `turns` found 60 of 61 jumps on the way round and 58 of 59 on the way up, with the right numbers and within 3 mm. On 144 turns as they are it calls nothing.

The numbers in the names of the team's public segments are a check I had no hand in. 20 of these segments lie in the 2.4 µm scan of PHerc. 1667 (w011 to w041). `turns` finds every one of them on the turn in its name, with up to 55% of it on the turn beside, because mine don't begin at the same place. Three long ones start there and go on over five or six turns, and one that is merged out of several goes from turn 11 to turn 39. On six of the 20 it names eight places where the segment and my turn go on along different sheets. Two sheets touch at every one of them.

The 37 of PHerc. 139 (w023 to w059) agree less. Most lie on the turn in their name and the one below, w050 only on the one below. Eight of them (w033, w034, w041 to w046) have 18 to 45% on other turns, and on all but w050 `turns` names places where the segment and mine go on along different sheets. Which of the two is right there isn't settled.

On Paris 4 the numbers agree up to about turn 68. Further out mine run ahead, by 5 at turn 101 and by 13 to 15 at turn 126. At two places where the sheets lie apart (plane 58,000, turns 113 to 120 and 129 to 135) I compared with the scan, and there every turn of mine has a sheet of its own. I haven't counted the rest of the way, so the rows of points in this store end at turn 68.

It can only be as right as the turn numbers of my lines.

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

This table was measured before the release, on flat pictures of 1 to 3 mm above and below the hand traced fibres. On PHerc. 332 its last column is higher than the first table. The turns of version 1.1 aren't quite the surfaces I had then: at half of the places they lie 8 µm or more apart, at one in twenty more than 42 µm, and the net finds a little less there. The pictures and the program are the same.

- The small net is the one `follow` uses, asked for all fibres of the sheet.
- atlas-fiber-2D ran as it comes, on one picture of each turn. On PHerc. 332 that was the surface itself, on PHerc. 1451 the layer 19 µm outside of it, where it finds the most lines. It learned from pieces of both papyri, MITOS from neither. It's made for the broad fibres of a flat picture and also finds the ones that run up.
- Asked at five depths with its loosest setting, atlas-fiber-2D has a line at 0.782 and 0.446 of the places, 0.927 and 0.888 right after 10 mm. That's my way to use it, not how it comes.

## Where there is no fibre

29 pieces of flat papyrus with their phases mixed keep their grain and brightness and lose their fibres. On these an earlier net of the same kind drew 12 lines with 0.09 m, on the pieces as they are 404 lines with 5.47 m.

`tests/test_lines.py` rolls a small scroll with seven fibres by itself. All seven get a line over both turns, at the right depth, and the same scroll without fibres gets none. Such made up fibres have to be about 0.08 mm wide. At 0.04 mm there's no line.

## PHerc. 1667

I know of no hand traced fibres of this scroll. So 40 random pieces of 10 mm were drawn from its lines, on the flat picture, bare and with the line as dots. Mixed among them were 20 more whose dots were moved sideways by 0.3 mm. For all 60 it was written down whether the dots lie on one fibre all the way, before the key was opened. The lines of the release: 40 yes. The moved ones: 1 yes, 17 no, 2 couldn't be told.

The same on turn 49 of PHerc. 332, the one in the first picture, finer: 20 random pieces of its lines and 10 more moved sideways by 0.15 mm. All 20 lie on one fibre, all 10 moved ones were told. And on 22 turns of PHerc. MANB, whose hand traced fibres taught the net: 40 random pieces and 10 more moved by 0.15 mm. 39 lie on one fibre, 1 couldn't be told. Of the moved ones 9 were told and 1 couldn't be.

## The lines of six scrolls

|  | turns | cm² | lines | metres | middle | longest | over 50 mm | over the end of a turn |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PHerc. 332 | 62 | 1,608 | 14,052 | 177 | 9.3 mm | 135.9 mm | 154 | 378 |
| PHerc. 1451 | 82 | 2,956 | 24,930 | 261 | 8.3 mm | 128.3 mm | 69 | 238 |
| PHerc. 1667 | 41 | 987 | 7,245 | 80 | 8.8 mm | 89.4 mm | 15 | 97 |
| PHerc. MANB | 48 | 4,548 | 29,398 | 407 | 10.2 mm | 97.8 mm | 455 | 78 |
| PHerc. 139 | 118 | 11,784 | 94,871 | 1,157 | 8.9 mm | 120.4 mm | 1,042 | 1 |
| Paris 4 | 133 | 10,017 | 73,627 | 1,038 | 10.1 mm | 130.4 mm | 1,292 | 239 |

- PHerc. 332: version 1.1 of [its turns](https://github.com/AndreasHad04/voluta-pherc0332). The numbers of turns 44 to 62 are too low, by 1 on 44 to 46, by 2 on 47 to 53 and by 3 on 54 to 62.
- PHerc. 1451: [its turns](https://github.com/AndreasHad04/voluta-pherc1451) without 20 to 48 below plane 34,900 and 49 to 61 below plane 31,500. There they lie on wrong sheets. In what is left below plane 34,900 turns 49 to 51 are one too high, and on 52 to 54 and from 63 on I know no number that holds. 5,992 of the 24,930 lines reach into that part, 24%.
- PHerc. 1667 and PHerc. MANB: version 1.0 of [these](https://github.com/AndreasHad04/voluta-pherc1667) and [these](https://github.com/AndreasHad04/voluta-phercmanb) turns.
- PHerc. 139: [its turns](https://github.com/AndreasHad04/pherc139-unrolled) lie in the 9.4 µm scan 20250728140407. I moved them into the 2.4 µm scan 20260102150214 with the published transform, and the lines lie there. Where one of its turns ends there's mostly a gap before the next one begins, so only one line goes over.
- Paris 4: version 1.2 of [its turns](https://github.com/AndreasHad04/voluta-paris4).

For these lines the scans were read from [compressed copies](https://dl.ash2txt.org/community-uploads/forrest/volcomp/) that lose a little. On turn 24 of PHerc. 1667 the scan as it is gave 339 lines and its copy 340, and 99% of the way of each has a line of the other within 40 µm.

The hand traced fibres of Paris 4, PHerc. MANB and PHerc. 139 taught the net, so I give no share for these three.

## The command `follow`

It has its own small net with 3.5 million weights that sees 3.7 mm of the way behind and 3.6 mm ahead. It learned from hand traced fibres of Paris 4 (14.5 m) and PHerc. MANB (6.4 m). It keeps the first 1.2 mm of the likeliest way ahead, then it looks again. It stops where the mean chance over 1.5 mm falls under 0.85.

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

The official build e875441 of 24 November opened the stores of all six archives, on the public scans. It lists all their lines with their lengths and opens the ones I picked, and it takes those by itself for fibres that run round (H). The 94,871 lines of PHerc. 139 take it two to three minutes.

The store has a point every 0.04 mm, the `.obj` one every 0.15 mm. It's there to look at the lines in other programs, its straight pieces lie up to 0.07 mm beside the line of the store. Every number here was measured on the store.

## Time

|  | sheet | laying flat | net | lines |
| --- | --- | --- | --- | --- |
| V100, scan laid flat already | 10 cm² | - | 0.6 s | 2.1 s |
| four cores of a server, scan on its disk | 39 cm² | 64 s | 69 s | 14 s |
| laptop, three threads, scan on its disk | 2.4 cm² | 2.3 s | 4.0 s | 0.4 s |

Most of the time goes into reading the scan when it comes from the bucket. The example reads 610 MB and took 70 s on the laptop. The whole turn it is cut from (39 cm²) reads 10 GB, that took 16 minutes. `follow` read 786 MB for its 43.6 mm and took two minutes. `turns` needs no scan: 4 s and 0.6 GB of memory for turn 9 of PHerc. 332, a minute and 2.9 GB for turn 50 of Paris 4.

The scan is read from the disk or from the bucket. `--cache FOLDER` keeps what was read. Apple's graphics cards aren't tried, a Mac takes the processor. `--tile 512` needs less memory and is slower.

## Other tools

VC3D has its own follower in the volume that goes on from one place. [Automated Fiber Volumes](https://github.com/Qualzz/AVF_SPLINE_GENERATOR) by Qual and [fibrs](https://github.com/praveenperera/fibrs) by Praveen Perera trace whole scans in the volume. They need no surface, `lines` and `follow` do.

## What failed

- Joining the lines of the small net with those of atlas-fiber-2D and taking the doubles out: a line at 0.725 of the places on PHerc. 332 and 0.418 on PHerc. 1451. One net finds more.
- Without the rule that ends a line, the net has one at 0.852 and 0.794 of the places. After 10 mm 0.947 of them are right on PHerc. 332, my limit was 0.95.
- Longer bridges over gaps and looser joins: 0.856 and 0.798 of the places, but only 0.939 and 0.906 right after 10 mm.
- One layer in place of 17 loses fibres that lie deeper or higher than the surface. From five layers on it made no difference on Paris 4. I kept 17, because on PHerc. 1451 the fibres lie from 33 µm inside to 52 µm outside of my surface.
- The mean of two nets finds nothing more than one of them.
- Finding jumps of a surface to the next sheet by broken fibres: at 5% false alarms it finds 11 to 31% of the counted jumps on three scrolls. At most of those places the fibres simply run through.
- Following without a net, along the ridge of the picture, held 64% of the fibres after 10 mm on PHerc. 332.
- VC3D refused my first store files, because two rows with the identity of the store and the tables of control points were missing.

This work was supported by computing time awarded on the Aphroditi infrastructure of the High Performance Computing and AI Facility of The Cyprus Institute under project ID 423. Computational resources were provided by the High Performance Computing facility of the University of Cyprus (UCY HPC), https://hpc.ucy.ac.cy.
