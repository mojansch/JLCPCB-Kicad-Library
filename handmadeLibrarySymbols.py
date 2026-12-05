# handmadeLibrarySymbols.py
import os
import pandas as pd
import re

from feed import escape_sexpr

# Refuse to archive more than this share of a hand-made library in one run.
# A partial upstream feed must never empty the libraries again (2026-09-21).
MAX_ARCHIVE_FRACTION = float(os.environ.get("JLC_MAX_ARCHIVE_FRACTION", "0.25"))


class LibraryShrinkError(RuntimeError):
    pass


def generate_property(property, value):
    str = f"""\t\t(property "{escape_sexpr(property)}" "{escape_sexpr(value)}"\n\t\t\t(at 0 0 0)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(hide yes)\n\t\t\t)\n\t\t)\n"""
    return str


def update_component_inplace(lcsc, libraryName, properties):
    filename = os.path.join("symbols", f"JLCPCB-{libraryName}.kicad_sym")
    with open(filename, "r", encoding="utf-8") as file:
        lines = file.readlines()

    lcsc_found = False
    properties_found = {prop: False for prop in properties.keys()}

    for i, line in enumerate(lines):
        if lcsc_found == False:
            if f'(property "LCSC" "C{lcsc}"' in line:
                lcsc_found = True
                line_offset = 1
                # print(f"Found {lcsc} on line {i} of {filename}")
                # Work Upwards to find datasheet
                if "datasheet" in properties or "description" in properties:
                    while ("(symbol" not in lines[i - line_offset]) and (line_offset < 30):
                        if '(property "Datasheet"' in lines[i - line_offset] and "datasheet" in properties:
                            lines[i - line_offset] = f'		(property "Datasheet" "{escape_sexpr(properties["datasheet"])}"\n'
                            properties_found["datasheet"] = True
                        elif '(property "Description"' in lines[i - line_offset] and "description" in properties:
                            lines[i - line_offset] = f'		(property "Description" "{escape_sexpr(properties["description"])}"\n'
                            properties_found["description"] = True
                        line_offset += 1

        else:
            if '(property "ki_keywords"' in line:
                keywords_index = i

            elif "(property " in line:
                for prop, found in properties_found.items():
                    if f'(property "{prop.title()}"' in line:
                        if not found and prop != "datasheet" and prop != "description":
                            lines[i] = f'\t\t(property "{escape_sexpr(prop.title())}" "{escape_sexpr(properties[prop])}"\n'
                            properties_found[prop] = True

            elif "(symbol" in line:
                for prop, found in properties_found.items():
                    if not found and prop != "datasheet" and prop != "description":
                        lines.insert(keywords_index, generate_property(prop.title(), properties[prop]))
                break

    if lcsc_found == False:
        archived_symbol_path = os.path.join("Archived-Symbols-Footprints", "JLCPCB-Kicad-Symbols")
        archived_symbols_lcsc = [
            os.path.splitext(filename)[0]
            for filename in os.listdir(archived_symbol_path)
            if filename.endswith(".kicad_sym")
        ]
        if f"{lcsc}" in archived_symbols_lcsc:
            print(
                f"Error: https://jlcpcb.com/parts/componentSearch?searchTxt=c{lcsc} Stock={properties.get("stock")} not found in library {filename} but it was found in the archive"
            )
        else:
            print(
                f"Error: https://jlcpcb.com/parts/componentSearch?searchTxt=c{lcsc} Stock={properties.get("stock")} not found in library {filename}"
            )
        return False
    else:
        with open(filename, "w", encoding="utf-8") as file:
            file.writelines(lines)
            return True


symbol_header_lines = """(kicad_symbol_lib
    (version 20231120)
    (generator "CDFER_Archive_Tool")
    (generator_version "0.0")
 """

symbol_footer_lines = """)
"""


def create_archived_symbol_file(symbol_start_line, symbol_end_line, lines, lcsc):
    archived_symbols_folder = os.path.join("Archived-Symbols-Footprints", "JLCPCB-Kicad-Symbols")
    archived_symbol_lines = lines[symbol_start_line:symbol_end_line]

    # Write archived symbol to file
    archived_filename = os.path.join(archived_symbols_folder, f"{lcsc}.kicad_sym")
    with open(archived_filename, "w", encoding="utf-8") as archived_file:
        archived_file.writelines(symbol_header_lines)
        archived_file.writelines(archived_symbol_lines)
        archived_file.writelines(symbol_footer_lines)
    print(f"Archived symbol as: {archived_filename}")


def library_lcsc_numbers(libraryName):
    """All LCSC numbers (as int) used by the symbols of a library."""
    filename = os.path.join("symbols", f"JLCPCB-{libraryName}.kicad_sym")
    with open(filename, "r", encoding="utf-8") as file:
        return [int(n) for n in re.findall(r'\(property "LCSC" "C(\d+)"', file.read())]


def update_library_stock_inplace(libraryName, df=None):
    if df is None:
        df = pd.read_csv("jlcpcb-components-basic-preferred.csv")
    filename = os.path.join("symbols", f"JLCPCB-{libraryName}.kicad_sym")
    with open(filename, "r", encoding="utf-8") as file:
        lines = file.readlines()

    available = set(int(n) for n in df["lcsc"])
    in_library = library_lcsc_numbers(libraryName)
    missing = [lcsc for lcsc in in_library if lcsc not in available]
    if len(in_library) >= 8 and len(missing) > MAX_ARCHIVE_FRACTION * len(in_library):
        raise LibraryShrinkError(
            f"{libraryName}: {len(missing)} of {len(in_library)} symbols are missing from the feed; "
            f"refusing to archive them (limit {MAX_ARCHIVE_FRACTION:.0%}, set JLC_MAX_ARCHIVE_FRACTION to override)"
        )

    no_stock = False
    lcsc = 0
    symbol_start_line = 0

    for i, line in enumerate(lines):
        lines[i] = lines[i].replace("℃", "°C")
        if line.startswith("\t(") or line.startswith(")"):
            if no_stock == True:
                create_archived_symbol_file(symbol_start_line, i, lines, lcsc)
                lines[symbol_start_line:i] = [""] * (
                    i - symbol_start_line
                )  # Remove symbol from library by replacing lines with empty strings
                no_stock = False
            symbol_start_line = i

        elif '(property "LCSC" "C' in line:
            # print(f"LCSC Found on line {i} {line}")
            numbers = [int(num) for num in re.findall("\\d+", line)]
            lcsc = numbers[0]

            if lcsc not in available:
                no_stock = True
                print(f"Error: No Stock found for https://jlcpcb.com/partdetail/C{lcsc}")

        elif '(property "Stock"' in line and no_stock == True:
            lines[i] = f'		(property "Stock" "0"\n'

    with open(filename, "w", encoding="utf-8") as file:
        file.writelines(lines)
        return
