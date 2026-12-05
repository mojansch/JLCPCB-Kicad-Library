# JLCPCB-KiCad-Library

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)
[![Update Library](https://github.com/mojansch/JLCPCB-Kicad-Library/actions/workflows/update-library.yml/badge.svg)](https://github.com/mojansch/JLCPCB-Kicad-Library/actions/workflows/update-library.yml)

> **Fork of [CDFER/JLCPCB-Kicad-Library](https://github.com/CDFER/JLCPCB-Kicad-Library)** with a working daily update.
> Upstream's update action has failed since 2026-08 (the parts feed changed format), and its KiCad repository
> still serves 2025.07.18. This fork:
>
> * reads the current parts feed (tiered prices, `attributes` column, renamed categories, missing descriptions),
>   which brings back the ~600 diode/TVS and ~40 transistor symbols that silently went missing in 2026,
> * restores the libraries that the bad run of 2026-09-21 emptied, and refuses to publish if a feed would
>   shrink a library again,
> * fixes broken footprint references (upstream #49),
> * checks every release with KiCad 9.0, 10.0 and the KiCad nightly (11.0 development): all symbol
>   libraries and footprints must load and every 3D model must resolve from the package install location,
> * publishes its own KiCad package repository, so KiCad offers the daily updates.

A full KiCad library containing matched schematic symbols and PCB footprints, complete with 3D STEP models. This Library is focused on components from JLCPCB's **basic and preferred** parts list, ensuring no extra setup costs.  I’m not affiliated or sponsored by jlcpcb, just another customer.

## Screenshots

| KiCad | Fusion 360 |
|:-------------------------:|:-------------------------:|
|![3D Component Sample](images/3D_Sample.avif)|![3D Component Sample in Fusion 360](images/3D_Sample_Fusion360.avif)|

| | |
|:-------------------------:|:-------------------------:|
|<img width="400" alt="Diode Symbol Selection" src="images/Choose_Symbol_SS54.avif">|<img width="400" alt="Buck Converter Symbol Selection" src="images/Choose_Symbol_Buck.avif">|

![Schematic Buck](images/Schematic_Buck.avif)

## Features

* Daily updated stock and pricing information (uses Github Actions)
* Minimum order quantity and attrition quantity provided for every component
* Utilizes .step files for seamless SolidWorks and Fusion 360 integration
* 99% of components include 3D models
* Datasheet links
* Supports Bouni's [JLCPCB Tools Plugin](https://github.com/Bouni/kicad-jlcpcb-tools)
* Works with KiCad 8.0 and newer; every release is tested with KiCad 9.0, 10.0 and nightly (11.0 development)
* Allows you to export price to BOM

## Install using the package manager

Add this repository to the Plugin and Content Manager (**Manage** → **+**), the URL is:

```
https://raw.githubusercontent.com/mojansch/JLCPCB-Kicad-Library/main/pcm/repository.json
```

If you added CD_FER's repository before, remove it first and uninstall the old package. The package keeps the same
identifier and library names (`PCM_JLCPCB-*`), so existing projects keep working.

![Add My Custom Kicad Package Repo](images/Add_Custom_Repo.avif)

![Select My Custom Kicad Package Repo and press install](images/Select_Custom_Repo.avif)

After adding the repository link, press Save. Then, select the "JLCPCB KiCad Library" repository from the dropdown menu and click on the JLCPCB KiCad Library. Finally, click the Install button and apply the pending changes.

### Install Guide Video

Thanks to Rob Frohne for putting the time in to make a video to guide you through how to install the library

[**▶️ Watch the Install Guide Video**](https://www.youtube.com/watch?v=Bf6XzcvVBs4)

### Updating the Library

KiCad currently doesn't support fully automatic updates but it does notify you and you then have to manually navigate the installed libraries, click to update it and apply pending changes (yeah it's a bit annoying).

![Package Update Warning](images/Update_Package_Warning.avif)

![Add My Custom Kicad Package Repo](images/Update_Package.avif)

### 3D models missing?

Footprints reference their models as `${KICAD8_3RD_PARTY}/3dmodels/com_github_CDFER_JLCPCB-Kicad-Library/...`.
KiCad 9, 10 and nightly map that variable to their own 3rd-party folder automatically, **unless `KICAD8_3RD_PARTY`
is defined** under Preferences → Configure Paths (for example left over from an older KiCad, or added as a
workaround). Then that path wins and points at an old folder. Delete the `KICAD8_3RD_PARTY` entry and restart KiCad.

## Notes

* Even though I have tested this library a number of times on pcb orders now, be careful and always check the output footprint and symbol.
* If you notice that anything is wrong or that an important feature is missing, please open an issue or pull request so it can be fixed.

### What is Attrition Quantity?

**Attrition Quantity** is the number of parts that get wasted when setting up the machine (like during adjustments or errors).  

When you order parts, you need to buy **either**:  

1. The **minimum amount** the supplier allows (**JLCPCB’s minimum order quantity**), *or*

2. **Enough for your product** (total parts needed) **+ extra** to cover wasted parts during setup.  

**Example**:  
If you’re making 5 circuit boards, and each needs 10 resistors, you’d need 50 resistors. But if you expect 2 parts to be wasted (attrition), order **52 resistors total** (or the JLCPCB minimum, if it’s higher).  

## How the daily update works

[`.github/workflows/update-library.yml`](.github/workflows/update-library.yml) runs every day at 06:30 UTC:

1. **Generate**: `libraryCreatorScript.py` downloads the basic/preferred parts feed from
   [jlcpcb-parts-database](https://github.com/CDFER/jlcpcb-parts-database), rebuilds the resistor, capacitor, diode,
   transistor and inductor libraries, updates stock/price on the hand-drawn symbols and builds the package zip.
   It stops without writing anything when the feed looks broken (too few rows, unparseable prices) or when a library
   would lose more than 25% of its symbols.
2. **Check**: `scripts/kicad_validate.py` installs the zip the way the Plugin and Content Manager does and loads it
   with `kicad-cli` from KiCad 9.0, 10.0 (Docker images) and nightly (Fedora COPR).
3. **Publish**: commits the result, creates a release and updates `pcm/` (the KiCad package repository).

Run it by hand from the Actions tab (**Update Library** → **Run workflow**). To check a package locally:

```
python3 scripts/kicad_validate.py --kicad-cli kicad-cli JLCPCB-KiCad-Library-<version>.zip
```

## Editing this Library (for Pull Requests)

1. Clone this repo to your own machine
2. Install python
3. Setup Python 3.13 .venv with the packages in `requirements.txt` [venv setup guide](venv_setup.md)
4. Run ```libraryCreatorScript.py``` (use the run button in the top right hand corner), then `python -m unittest discover -s tests`
5. Don't commit changes to ```metadata.json``` (release metadata is handled by github actions)
6. Avoid committing changes to automatically generated symbol libraries (avoids conflicts if you just commit changes to the python code)

## License

This library is released under the MIT license

© 2024 Chris Dirks
