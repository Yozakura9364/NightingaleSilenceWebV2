# Site shell icons

The homepage and title bar always resolve by feature ID in registry.ts. Do not add separate maps in components.

For source artwork covering all variants: name.svg is the original artwork at its native viewBox; name-64.svg displays the color icon; name-mono.svg is the monochrome title icon. If an independent original is unavailable, retain the supplied viewBox in the 64px SVG instead of inventing or stretching artwork. Supporting interface pictograms come from the existing pixelarticons library.

Raster originals live in local-assets/site-icons/ and are ignored by Git. This source directory contains only the production SVGs and the registry; the shell imports SVG only. preview/ holds unpublished assets, is ignored by Git, and is referenced only in Vite development mode. Do not publish or commit those assets without the owner's authorization.
