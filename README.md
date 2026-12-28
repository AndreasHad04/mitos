# The page of MITOS

https://andreashad04.github.io/mitos/ shows the fibres of three closed scrolls in 3D, and one turn of each laid flat with its lines on and off.

- `index.html`, `style.css`, `viewer.js`: the page, no build step. Any static server shows it, for example `python -m http.server`.
- `data/NAME.json` and `data/NAME.bin.gz`: the lines of a scroll in the scan, thinned to 15 µm. `NAME`: the lines of MITOS, `NAME_atlas`: those of [atlas-fiber-2D](https://github.com/Qualzz/atlas-fiber-2D) by Qual on the same sheets, `kept` marks the lines of the joined set. The full lines are in the [release](https://github.com/AndreasHad04/mitos/releases).
- `data/NAME_flat.webp`: one turn flat, a pixel is 19.2 µm. `NAME_atlas_flat.webp`: the same turn at the depth where atlas-fiber-2D looked.
- `three.module.min.js`, `OrbitControls.js`: [three.js](https://threejs.org) r170, MIT License.

The page itself is under the MIT License. The lines and pictures come from the scans of the Vesuvius Challenge and are under CC BY-NC 4.0.
