# 24-tube countertop organizer for Zipfizz

Eight stepped rows hold three tubes each, with the caps angled up and forward. The tower measures 110 × 127 × 236 mm. Each socket is 19 mm wide and 50 mm deep. A 90 mm tube extends about 40 mm beyond the opening.

![Render of the tower filled with 24 tubes](viewer/dist/tower-loaded.webp)

## Print and assemble

1. Print the [one-socket fit test](viewer/dist/files/Zipfizz-Fit-Test.stl) base-down at 100% scale. Slide one of your tubes in bottom-first to check the clearance.
2. Print the [tower](viewer/dist/files/Zipfizz-Tower.stl) with its broad base on the bed. Check that your printer has room for the 236 mm height.
3. Choose the [blank front plate](viewer/dist/files/Zipfizz-Logo-Plate-Blank.stl) or the [raised logo plate](viewer/dist/files/Zipfizz-Logo-Plate.stl). For two colors, print the logo plate flat with its lettering up. Switch filament after the 1.6 mm backing to print the remaining 0.8 mm of lettering.
4. Dry-fit the plate in the recess at the front of the base, then glue it in place.

## Weight and balance

The slicer estimates **384 g** for the empty tower with its logo plate. With 24 filled tubes at 15 g each, the total is **744 g**. The estimate uses PLA at 1.24 g/cm³, 0.2 mm layers, three 0.4 mm walls, and 15% grid infill.

| Load case | Total mass | Center of mass above base | Tilt at first tipping edge |
| --- | ---: | ---: | ---: |
| Empty tower | 384 g | 94.4 mm | 27.1° |
| All 24 sockets filled | 744 g | 112.1 mm | 25.5° |
| Least stable combination (9 tubes) | 519 g | 120.4 mm | 22.9° |

These calculations assume fully seated tubes, a flat surface, and enough friction for the tower to pivot at its base. The small fit test behaves differently. A fully seated 15 g tube puts its combined center of mass 2.8 mm beyond the front edge, so hold the fixture while checking the fit.

The interactive model lets you enter measured masses, change insertion depth, and choose individual sockets. Start the preview server below and open `http://127.0.0.1:8000/balance.html?part=tower`. The [slicer analysis script](analyze_balance.py) and its [reference data](viewer/dist/balance-data.json) are included. An offline copy of the calculator is also in the [Thingiverse upload package](Zipfizz-Tower-Thingiverse.zip).

## Edit or preview

Open the [editable Blender model](viewer/dist/files/Zipfizz-Tower.blend) to modify the tower. To regenerate the print models from the [build script](build_tower.py), run `blender -b --factory-startup --python build_tower.py` from the project directory.

To see the interactive preview, run `python3 -m http.server --bind 127.0.0.1 --directory viewer/dist 8000` and open `http://127.0.0.1:8000`.

## License

The original project materials are licensed under [Creative Commons Attribution 4.0 International (CC BY 4.0)](LICENSE). Please credit [smanley](https://github.com/smanley/zipfizz) when sharing or adapting the design. Third-party components in the [vendor directory](viewer/dist/vendor) have their own license notices.
