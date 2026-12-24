# Vendored code

`viz-global.js` = `dist/viz-global.js` of [@viz-js/viz](https://www.npmjs.com/package/@viz-js/viz) 3.32.0, unmodified (sha256 b38fbaae1712eb5bf52e3e34da8f85d0b8cedff55f81bd4e2905f8e1ec77eb96). It lays out the diagrams inside the page, so a filter redraws without a server.

- Viz.js: MIT License, Copyright (c) Michael Daines, https://github.com/mdaines/viz-js
- It contains, in object form, [Graphviz](https://www.graphviz.org) (Eclipse Public License, see https://graphviz.org/license/) and [Expat](https://libexpat.github.io) (MIT License).

To update: `npm pack @viz-js/viz@<version>`, copy the file, update the version and the sum here, then run `bash tests/run.sh` and open a page.
