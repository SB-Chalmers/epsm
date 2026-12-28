# README artwork

The light and dark header icons are unchanged 256 px exports from the
[canonical Pocket CAD icon pack](https://github.com/SB-Chalmers/epsm_studio/tree/main/design/pocket-cad/icons).
They use its MIT license; the local notice remains in [the brand directory](../brand/LICENSE).
The 64 px copies in `../brand/` remain available for compact documentation.

`logos.png` is the footer supplied by the project lead from
`renovation_catalogue/WP1A/figures/logos.png`. Organisation names and logos retain
their respective owners' rights; the software's MIT grant does not relicense them.

The two figures are drawn by the scripts in `scripts/figures/`, at 240 × 160 mm with
text no smaller than 7.5 pt. They carry no title or caption, so a document can set its
own. To redraw one, run its script from the repository root, export the SVG to PNG at
300 dpi, and update the hashes in the manifest:

```sh
python scripts/figures/draw_platform.py docs/assets/welcome/Figure_03a_epsm_simulation_platform.svg
python scripts/figures/draw_data_model.py docs/assets/welcome/Figure_03_epsm_data_model.svg
```

The comparison bars in the platform figure are results for the sample dataset's
`multi-family-1950s` building, and the wall and U-values in the data model figure are
the `mf_se02` archetype in epsm_data. The values are typed into the scripts: update
them when a release changes the results. The [platform guide](../../platform.md)
states the settings and limits to repeat in a caption.

[manifest.json](manifest.json) records the source and SHA-256 of each copied
asset. Preserve these sources when replacing or redistributing the artwork.
