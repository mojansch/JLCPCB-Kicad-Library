import os
import re
import shutil
import sys
import tempfile
from datetime import datetime
from datetime import timezone

import pandas as pd
import requests

from autoLibrarySymbols import *  # librarySymbols.py
from handmadeLibrarySymbols import *  # handmadeLibrarySymbols.py
from packageTools import *  # packageTools.py
from feed import (
    FEED_BASE_URL,
    FEED_FILENAME,
    parse_base_price,
    row_attributes,
    row_description,
    text,
    to_int,
    validate_feed,
)

# Libraries that are regenerated from scratch from the feed on every run.
AUTO_LIBRARIES = ["Resistors", "Capacitors", "Diodes", "Transistors", "Inductors", "Variable-Resistors"]
# Hand-drawn libraries: only the properties (stock, price, ...) of existing symbols are updated.
HANDMADE_LIBRARIES = [
    "Analog",
    "Connectors_Buttons",
    "Crystals",
    "Diode-Packages",
    "ICs",
    "Interface",
    "Memory",
    "MCUs",
    "Optocouplers",
    "Power",
    "Transformers",
    "Transistor-Packages",
]
# Refuse to write an auto library that lost more than this share of its symbols.
MAX_SHRINK_FRACTION = float(os.environ.get("JLC_MAX_SHRINK_FRACTION", "0.25"))

warnings = []


def warn(message):
    print(f"Warning: {message}")
    warnings.append(message)


def atomic_write_text(path, content):
    directory = os.path.dirname(path) or "."
    handle, temporary = tempfile.mkstemp(prefix=".tmp-", dir=directory)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="") as f:
            f.write(content)
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise


def download_file(url, filename):
    """
    Download ``url/filename`` to ``filename``. The file is only replaced once the
    download completed; any failure aborts the run.
    """
    full_url = f"{url}/{filename}"
    response = requests.get(full_url, stream=True, timeout=120)
    response.raise_for_status()
    temporary = f"{filename}.part"
    with open(temporary, "wb") as f:
        for chunk in response.iter_content(chunk_size=None):
            f.write(chunk)
    os.replace(temporary, filename)
    print(f"Downloaded {full_url} to {filename}")


def extract_capacitor_value(description, lcsc_id):
    """
    Extracts the capacitor value from the given description based on the LCSC ID.
    If the LCSC ID matches a known value, it returns the corresponding capacitance.
    Otherwise, it uses a regex pattern to extract the capacitance from the description.

    :param description: The description of the capacitor.
    :param lcsc_id: The LCSC ID of the capacitor.
    :return: The extracted capacitance value as a string, or None if no value is found.
    """
    # Define known LCSC IDs and their corresponding capacitance values
    known_values = {30274: "6pF", 3013473: "100nF", 3008298: "4.7nF"}

    # Check if the LCSC ID matches a known value
    if lcsc_id in known_values:
        return known_values[lcsc_id]

    # Define a regex pattern to match capacitance values
    pattern = r"(\d+(?:\.\d+)?(?:[pnu]?)(?:f|farad))"  # matches numbers followed by F, f, Farad, farad, pF, pf, nF, nf, uF, uf

    # Search for the pattern in the description
    match = re.search(pattern, description, re.IGNORECASE)
    if match:
        return match.group(0)
    else:
        print(f"Error: No value found for https://jlcpcb.com/partdetail/C{lcsc_id}  ({description})")
        return None


def extract_resistance_value(description, lcsc_id):
    """
    Extracts the resistance value from the given description based on the LCSC ID.
    If the LCSC ID matches a known value, it returns the corresponding resistance.
    Otherwise, it uses a regex pattern to extract the resistance from the description.

    :param description: The description of the resistor.
    :param lcsc_id: The LCSC ID of the resistor.
    :return: The extracted resistance value as a string, or None if no value is found.
    """
    # Define known LCSC IDs and their corresponding resistance values
    known_values = {22818: "16kΩ"}

    # Check if the LCSC ID matches a known value
    if lcsc_id in known_values:
        return known_values[lcsc_id]

    # Define a regex pattern to match resistance values
    pattern = r"(\d+(?:\.\d+)?(?:[kMGT]?)(?:Ω|ohm))"  # matches numbers followed by Ω, ohm, Ohm, or OHM

    # Search for the pattern in the description
    match = re.search(pattern, description, re.IGNORECASE)
    if match:
        return match.group(0)
    else:
        print(f"Error: No value found for https://jlcpcb.com/partdetail/C{lcsc_id}  ({description})")
        return None


def extract_diode_type(description, pins, lcsc_id):
    if lcsc_id == 2990493:
        return "TVS-Bi"
    if lcsc_id == 2990473:
        return "TVS-Bi"
    if lcsc_id == 2990416:
        return "TVS-Bi"
    if lcsc_id == 2990414:
        return "TVS-Bi"
    if lcsc_id == 2990261:
        return "TVS-Bi"
    if lcsc_id == 2990124:
        return "TVS-Bi"
    if lcsc_id == 3019524:
        return "TVS-Bi"
    if lcsc_id == 1323289:
        return "TVS-Bi"
    if lcsc_id == 3001945:
        return "TVS-Uni"
    if lcsc_id == 2833277:
        return "TVS-Bi"
    if lcsc_id == 2975471:
        return "TVS-Uni"
    if lcsc_id == 78395:
        return "TVS-Bi"
    if lcsc_id == 2925443:
        return "TVS-Uni"
    if lcsc_id == 2936988:
        return "TVS-Bi"
    if lcsc_id == 2925441:
        return "TVS-Bi"
    if lcsc_id == 2925451:
        return "TVS-Bi"
    if lcsc_id == 20617908:
        return "TVS-Bi"
    if lcsc_id == 20617910:
        return "TVS-Bi"
    if lcsc_id == 22466368:
        return "Schottky13"
    if lcsc_id == 22466371:
        return "Schottky13"
    if lcsc_id == 28646292:
        return "Schottky"
    if lcsc_id == 28646296:
        return "Schottky"
    if lcsc_id == 28646302:
        return "Schottky"
    if lcsc_id == 28646299:
        return "Schottky"
    if lcsc_id == 28646283:
        return "Schottky"
    if lcsc_id == 41411783:
        return "TVS-Uni"
    if lcsc_id == 41376087:
        return "TVS-Uni"

    diode_types = {
        "Schottky": {"pins": 2, "type": "Schottky"},
        "Recovery": {"pins": 2, "type": "Recovery"},
        "General": {"pins": 2, "type": "General"},
        "Switching": {"pins": 2, "type": "Switching"},
        "Zener": {"pins": 2, "type": "Zener"},
        "Bidirectional": {"pins": 2, "type": "TVS-Bi"},
        "Unidirectional": {"pins": 2, "type": "TVS-Uni"},
        "TVS": {"pins": 2, "type": "TVS-Uni"},
    }
    for keyword, diode_info in diode_types.items():
        if keyword.casefold() in description.casefold():
            if diode_info["pins"] == pins:
                return diode_info["type"]
            elif keyword == "Zener" and pins == 3:
                return "Zener13"
            else:
                return None
    return None


def extract_transistor_type(description, pins, footprint, lcsc_id):
    if lcsc_id == 484513:
        return "NMOS"
    if lcsc_id == 396043:
        return "NMOS"
    if lcsc_id == 916398:
        return "NMOS"
    if lcsc_id == 296127:
        return None
    if lcsc_id == 41375139:
        return "PNPC2"
    if lcsc_id == 28646267:
        return "NPNC2"
    if lcsc_id == 41375135:
        pins = 3
    if lcsc_id == 41375119:
        pins = 3

    transistor_types = {
        "PNP": {"pins": 3, "type": "PNP"},
        "NPN": {"pins": 3, "type": "NPN"},
        "NChannel": {"pins": 3, "type": "NMOS"},
        "PChannel": {"pins": 3, "type": "PMOS"},
        "N-Channel": {"pins": 3, "type": "NMOS"},
        "P-Channel": {"pins": 3, "type": "PMOS"},
    }
    for keyword, transistor_info in transistor_types.items():
        if keyword.casefold() in description.casefold():
            if transistor_info["pins"] == pins:
                if footprint == "SOT-89":
                    return f"{transistor_info["type"]}C2"  # Collector/ and Emitter pin number is flipped
                else:
                    return transistor_info["type"]
            else:
                # print(f"Error: Number of pins ({pins}) does not match expected ({transistor_info['pins']}) for https://jlcpcb.com/partdetail/C{lcsc_id}  ({description})")
                return None
    # print(f"Error: No transistor type found for https://jlcpcb.com/partdetail/C{lcsc_id}  ({description})")
    return None


def extract_LED_value(description, lcsc):
    if lcsc == 2985996:
        return "Red", "LED"
    elif lcsc == 34499:
        return "White", "LED"
    elif lcsc == 2986058:
        return "Blue", "LED"
    elif lcsc == 2986059:
        return "Green", "LED"

    color_pattern = r"(Red|Green|Blue|Yellow|White|Emerald)"

    color_match = re.search(color_pattern, description, re.IGNORECASE)

    if color_match:
        color = color_match.group(0).replace("Emerald", "Green")
        return color, "LED"
    else:
        print(f"Error: No LED value extracted for https://jlcpcb.com/partdetail/C{lcsc}  ({description})")
        return None, None


def extract_inductor_type_value(description, joints, lcsc):
    current = None
    if lcsc == 2827387:
        current = "300mA"
    if lcsc == 2827415:
        current = "900mA"
    if lcsc == 3007708:
        current = "410mA"
    if lcsc == 2844914:
        current = "305mA"
    if lcsc == 2827354:
        current = "5.5A"
    if lcsc == 2827458:
        current = "400mA"
    if lcsc == 2835403:
        return "120nH,80mA", "Inductor"
    if lcsc == 27143:
        return "15nH,300mA", "Inductor"

    # Define patterns to match inductance values
    inductance_patterns = [
        r"\b(\d+\.\d+[u|m|n]H)\b",  # e.g. 10.5uH, 10.5mH, 10.5nH
        r"\b(\d+[u|m|n]H)\b",  # e.g. 10uH, 10mH, 10nH
    ]

    # Define patterns to match current values
    current_patterns = [
        r"(\d+(\.\d+)?)A",  # e.g. 1A, 2A, 4.95A
        r"(\d+)mA",  # e.g. 100mA, 2000mA
    ]

    # Iterate over patterns and search for matches
    for pattern in inductance_patterns:
        inductance_match = re.search(pattern, description, re.IGNORECASE)
        if inductance_match:
            # Extract inductance value
            inductance = inductance_match.group(1)

            # Extract current value
            if current == None:
                for current_pattern in current_patterns:
                    current_match = re.search(current_pattern, description, re.IGNORECASE)
                    if current_match:
                        current = current_match.group(1)
                        if "mA" in current_pattern:
                            current += "mA"
                        else:
                            current += "A"
                        break
                else:
                    current = ""
                    print(
                        f"Error: No current value extracted for https://jlcpcb.com/partdetail/C{lcsc}  ({description})"
                    )

            # Return inductance and current values
            return f"{inductance},{current}", "Inductor"

    if "Ferrite" in description:
        return "", "Ferrite"

    # If no match is found, print an error message and return None
    print(f"Error: No inductance value extracted for https://jlcpcb.com/partdetail/C{lcsc}  ({description})")
    return None, None


def extract_variable_resistor_type_value(description, lcsc):
    # NTC Thermistors
    if lcsc == 2991699:
        return "NTC", "47kΩ,4050"
    if "NTC" in description:
        pattern = r"(\d+(?:\.\d+)?Ω)"  # matches numbers followed by Ω
        match = re.search(pattern, description)
        if match:
            return "NTC", match.group(0)
        else:
            print(f"Error: Unknown resistance for https://jlcpcb.com/partdetail/C{lcsc}  ({description})")
            return None, None

    # Varistors (MOV)
    elif "Varistors" in description:
        return "MOV", ""

    # Fuses
    elif "Fuse" or "fuse" in description:
        if lcsc == 2924957:
            value = "1.5A"
        elif lcsc == 2838983:
            value = "1.5A"
        else:
            value = ""
        if "Resettable" in description:
            return "Fuse,Resettable", value
        else:
            return "Fuse", value

    # Unknown
    else:
        print(f"Error: Unknown type for https://jlcpcb.com/partdetail/C{lcsc}  ({description})")
        return None, None


def extract_capacitor_voltage(description, lcsc):
    voltage_pattern = r"\b(\d+(?:\.\d+)?)(V|kV)\b"
    voltage_match = re.search(voltage_pattern, description, re.IGNORECASE)

    if voltage_match:
        return voltage_match.group(0)
    else:
        return None


def get_basic_or_prefered_type(row):
    if to_int(row.get("basic")) > 0:
        return "Basic Component"
    elif to_int(row.get("preferred")) > 0:
        return "Preferred Component"
    else:
        print("extended component found")
        return "Extended Component"


def count_symbols(lib_name):
    filename = os.path.join("symbols", f"JLCPCB-{lib_name}.kicad_sym")
    if not os.path.exists(filename):
        return 0
    with open(filename, "r", encoding="utf-8") as f:
        return sum(1 for line in f if line.startswith('\t(symbol "'))


def generate_kicad_symbol_libs(symbols):
    for lib_name, symbol_list in symbols.items():
        lib_content = "(kicad_symbol_lib\n"
        lib_content += "\t(version 20231120)\n"
        lib_content += '\t(generator "CDFER")\n'
        lib_content += '\t(generator_version "8.0")\n'
        for symbol in symbol_list:
            lib_content += symbol + "\n"
        lib_content += ")\n"

        lib_content = lib_content.replace("℃", "°C")

        atomic_write_text(os.path.join("symbols", f"JLCPCB-{lib_name}.kicad_sym"), lib_content)


def check_models():
    exempt_footprints = [
        "Hole, 3mm",
        "Hole_Tooling_JLCPCB",
        "MouseBites, Cosmetic, JLCPCB, 1.6mm",
        "MouseBites, Mechanical, JLCPCB, 1.6mm",
        "Part_Num_JLCPCB",
    ]

    footprints_folder_path = os.path.join("footprints", "JLCPCB.pretty")
    models_folder_path = os.path.join("3dmodels", "JLCPCB.3dshapes")
    archived_models_folder_path = os.path.join("Archived-Symbols-Footprints", "JLCPCB-Kicad-Footprints", "3dModels")

    footprint_names = [
        os.path.splitext(filename)[0]
        for filename in os.listdir(footprints_folder_path)
        if filename.endswith(".kicad_mod")
    ]
    archived_model_names = [
        os.path.splitext(filename)[0]
        for filename in os.listdir(archived_models_folder_path)
        if filename.endswith(".step")
    ]
    model_names = [
        os.path.splitext(filename)[0] for filename in os.listdir(models_folder_path) if filename.endswith(".step")
    ]

    model_names_used = []

    for footprint_name in footprint_names:
        footprint_file_path = os.path.join(footprints_folder_path, f"{footprint_name}.kicad_mod")

        with open(footprint_file_path, "r", encoding="utf-8") as file:
            content = file.read()
            match = re.search(r'\(model "([^"]+)"', content)

            if match:
                model_path = match.group(1)
                model = re.search(
                    r'/3dmodels/com_github_CDFER_JLCPCB-Kicad-Library/JLCPCB.3dshapes/([^"]+).step', model_path
                )
                if model:
                    model = model.group(1)
                    if model not in model_names:
                        if model in archived_model_names:
                            post_move_file_path = os.path.join(models_folder_path, f"{model}.step")
                            pre_move_file_path = os.path.join(archived_models_folder_path, f"{model}.step")
                            shutil.move(pre_move_file_path, post_move_file_path)
                            archived_model_names.remove(model)
                            model_names.append(model)
                            model_names_used.append(model)
                            print(f"Un-archived needed model: {model}")
                        else:
                            warn(f"Missing 3D model for footprint {footprint_name} ({model_path})")
                    else:
                        model_names_used.append(model)
                else:
                    warn(f"Incorrect model path for footprint {footprint_name} ({model_path})")
            elif footprint_name not in exempt_footprints:
                print(f"Empty Model Field for Footprint: {footprint_name}")

    for model in model_names:
        if model not in model_names_used:
            pre_move_file_path = os.path.join(models_folder_path, f"{model}.step")
            post_move_file_path = os.path.join(archived_models_folder_path, f"{model}.step")
            shutil.move(pre_move_file_path, post_move_file_path)
            print(f"Archived unused model: {model}")


def check_footprints():
    symbols_folder_path = "symbols"
    footprints_folder_path = os.path.join("footprints", "JLCPCB.pretty")
    archived_footprints_folder_path = os.path.join("Archived-Symbols-Footprints", "JLCPCB-Kicad-Footprints")
    # Footprints from KiCad's own libraries, which every installation has.
    stock_libraries = {"Diode_THT"}

    archived_footprint_names = [
        os.path.splitext(filename)[0]
        for filename in os.listdir(archived_footprints_folder_path)
        if filename.endswith(".kicad_mod")
    ]
    footprint_names = [
        os.path.splitext(filename)[0]
        for filename in os.listdir(footprints_folder_path)
        if filename.endswith(".kicad_mod")
    ]
    footprint_names_used = []

    for symbol_lib_filename in sorted(os.listdir(symbols_folder_path)):
        symbol_lib_path = os.path.join(symbols_folder_path, symbol_lib_filename)

        if not (os.path.isfile(symbol_lib_path) and symbol_lib_filename.endswith(".kicad_sym")):
            continue
        with open(symbol_lib_path, "r", encoding="utf-8") as file:
            symbol_name = None

            for line in file:
                match = re.search(r'\(symbol "([^"]+)"', line)
                if match:
                    symbol_name = match.group(1)

                match = re.search(r'\(property "Footprint" "([^"]+)"', line)
                if not match:
                    continue
                footprint_name = match.group(1)
                library, _, name = footprint_name.partition(":")
                if library in stock_libraries:
                    continue
                if library != "PCM_JLCPCB":
                    warn(f"Symbol {symbol_name} uses footprint {footprint_name} from another library ({symbol_lib_path})")
                    continue
                if name in footprint_names:
                    footprint_names_used.append(name)
                elif name in archived_footprint_names:
                    shutil.move(
                        os.path.join(archived_footprints_folder_path, f"{name}.kicad_mod"),
                        os.path.join(footprints_folder_path, f"{name}.kicad_mod"),
                    )
                    archived_footprint_names.remove(name)
                    footprint_names.append(name)
                    footprint_names_used.append(name)
                    print(f"Un-archived needed footprint: {name}")
                else:
                    warn(f"Missing footprint for symbol {symbol_name} -> {name} ({symbol_lib_path})")

    for footprint in footprint_names:
        if footprint not in footprint_names_used:
            pre_move_file_path = os.path.join(footprints_folder_path, f"{footprint}.kicad_mod")
            post_move_file_path = os.path.join(archived_footprints_folder_path, f"{footprint}.kicad_mod")
            shutil.move(pre_move_file_path, post_move_file_path)
            print(f"Archived unused footprint: {footprint}")


def load_feed():
    """Download (or read ``JLC_FEED_FILE``) and sanity check the parts feed."""
    local_feed = os.environ.get("JLC_FEED_FILE")
    if local_feed:
        print(f"Using local feed {local_feed}")
        df = pd.read_csv(local_feed)
    else:
        download_file(FEED_BASE_URL, FEED_FILENAME)
        df = pd.read_csv(FEED_FILENAME)

    problems = validate_feed(df)
    if problems:
        for problem in problems:
            print(f"Error: {problem}")
        sys.exit("The parts feed looks broken, refusing to rebuild the libraries from it.")
    return df


def build_symbols(df, footprints_lookup):
    smt_joint_cost = 0.0017
    hand_solder_joint_cost = 0.0173

    # Which hand-made library holds which LCSC part. Used to update those symbols in place,
    # independent of how JLCPCB names the categories this week.
    handmade_index = {}
    for lib_name in HANDMADE_LIBRARIES:
        for number in library_lcsc_numbers(lib_name):
            handmade_index.setdefault(number, lib_name)

    symbols = {lib_name: [] for lib_name in AUTO_LIBRARIES}
    names_lookup = []
    leftover = []

    for row in df.to_dict("records"):
        lcsc = to_int(row.get("lcsc"))
        category_name = text(row.get("category"))
        subcategory = text(row.get("subcategory"))
        category = f"{category_name},{subcategory}"
        manufacturer = text(row.get("manufacturer"))
        manufacturerPartID = text(row.get("mfr"))
        # Some through-hole parts use the prefix Plugin or the chinese equivalent
        footprint_name = text(row.get("package")).replace("插件", "Plugin")
        attributes = row_attributes(row)
        description = row_description(row, attributes)
        joints = to_int(row.get("joints"))
        stock = to_int(row.get("stock"))
        assembly_process = text(row.get("Assembly Process")) or text(row.get("assembly_process"), "SMT")
        min_order_qty = to_int(row.get("Min Order Qty"))
        attrition_qty = to_int(row.get("Attrition Qty"))
        datasheet = text(row.get("datasheet"))
        units = 1
        secondary_mode = ""
        keywords = ""
        value = None
        lib_name = None

        if not category_name:
            warn(f"No category for https://jlcpcb.com/partdetail/C{lcsc} ({manufacturerPartID}), skipped")
            leftover.append(row)
            continue

        if assembly_process == "THT":
            assembly_process = "Hand-Soldered"
            joint_cost = hand_solder_joint_cost
        else:
            joint_cost = smt_joint_cost

        base_price = parse_base_price(row.get("price"))
        if base_price is None:
            price = None
            price_str = ""
            print(f"Error: Price cannot be parsed https://jlcpcb.com/partdetail/C{lcsc}")
        else:
            # Calculate the total price considering joints and joint cost
            price = round(base_price + (joints * joint_cost), 3)
            price_str = f"{price:.3f}USD"

        if (price is not None and price > 3.0) or footprint_name == "0201" or lcsc == 882967 or stock < min_order_qty:
            leftover.append(row)
            continue

        component_class = get_basic_or_prefered_type(row)

        component_properties = {
            "price": price_str,
            "stock": stock,
            "datasheet": datasheet,
            "description": description,
            "process": assembly_process,
            "minimum qty": min_order_qty,
            "attrition qty": attrition_qty,
            "class": component_class,
            "category": category,
            "manufacturer": manufacturer,
            "part": manufacturerPartID,
        }
        component_properties = {**component_properties, **attributes}

        if category_name == "Resistors" and lcsc != 2909989:
            value = extract_resistance_value(description, lcsc)
            if "x4" in footprint_name:
                units = 4
            lib_name = "Resistors"

        elif category_name == "Capacitors":
            value = extract_capacitor_value(description, lcsc)
            lib_name = "Capacitors"
            if lcsc == 360353:
                footprint_name = "Plugin,P=5mm"
            if attributes == {}:
                # {'Voltage Rated': '50V', 'Tolerance': '±5%', 'Capacitance': '15pF', 'Temperature Coefficient': 'NP0'}
                capacitor_voltage = extract_capacitor_voltage(description, lcsc)
                if capacitor_voltage != None:
                    attributes = {"Voltage Rated": capacitor_voltage}

        elif category_name == "Diodes" or ("TVS" in subcategory) or ("ESD" in subcategory):
            value = extract_diode_type(description, joints, lcsc)
            secondary_mode = value
            lib_name = "Diodes"

        elif subcategory == "Light Emitting Diodes (LED)" or "LED" in description:
            if lcsc != 2895565 and lcsc != 2835341:
                value, secondary_mode = extract_LED_value(description, lcsc)
                lib_name = "Diodes"

        elif (
            subcategory == "MOSFETs"
            or (subcategory == "Bipolar Transistors - BJT")
            or (subcategory == "Bipolar (BJT)")
            or (category_name == "Triode/MOS Tube/Transistor")
            or (category_name == "Transistors")
            or (category_name == "Transistors/Thyristors")
        ):
            if footprint_name == "SOT-23-3L" or footprint_name == "SOT-23-3":
                footprint_name = "SOT-23"
            elif footprint_name == "SOT-89-3":
                footprint_name = "SOT-89"

            value = extract_transistor_type(description, joints, footprint_name, lcsc)
            secondary_mode = value
            lib_name = "Transistors"

        elif subcategory == "Inductors (SMD)" or (subcategory == "Ferrite Beads") or (subcategory == "Power Inductors"):
            value, secondary_mode = extract_inductor_type_value(description, joints, lcsc)
            lib_name = "Inductors"

        elif (
            subcategory == "NTC Thermistors"
            or (subcategory == "Varistors")
            or (subcategory == "Fuses")
            or (subcategory == "Resettable Fuses")
        ):
            secondary_mode, value = extract_variable_resistor_type_value(description, lcsc)
            lib_name = "Variable-Resistors"
            if lcsc == 210465:
                footprint_name = "Plugin,P=5mm"

        if value is not None and lib_name is not None:
            symbol = generate_kicad_symbol(
                lib_name,
                secondary_mode,
                lcsc,
                datasheet,
                description,
                footprint_name,
                value,
                keywords,
                price_str,
                assembly_process,
                min_order_qty,
                attrition_qty,
                component_class,
                stock,
                category,
                manufacturer,
                manufacturerPartID,
                attributes,
                units,
                footprints_lookup,
                names_lookup,
            )
            symbols[lib_name].append(symbol)
            continue

        handmade_lib = handmade_index.get(lcsc)
        if handmade_lib is not None:
            if handmade_lib == "MCUs":
                del component_properties["datasheet"]
                del component_properties["description"]
            if update_component_inplace(lcsc, handmade_lib, component_properties):
                continue
        leftover.append(row)

    return symbols, leftover


def check_library_sizes(symbols):
    """Abort instead of overwriting a library with far fewer symbols than it has now."""
    problems = []
    for lib_name, symbol_list in symbols.items():
        before = count_symbols(lib_name)
        after = len(symbol_list)
        print(f"{lib_name}: {before} -> {after} symbols")
        if before >= 10 and after < (1 - MAX_SHRINK_FRACTION) * before:
            problems.append(f"{lib_name} would shrink from {before} to {after} symbols")
    if problems:
        for problem in problems:
            print(f"Error: {problem}")
        sys.exit(
            "Refusing to write libraries that lost more than "
            f"{MAX_SHRINK_FRACTION:.0%} of their symbols (set JLC_MAX_SHRINK_FRACTION to override)."
        )


def write_summary():
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_file:
        return
    with open(summary_file, "a", encoding="utf-8") as f:
        f.write("## Library update\n\n")
        for lib_name in AUTO_LIBRARIES + HANDMADE_LIBRARIES:
            f.write(f"- {lib_name}: {count_symbols(lib_name)} symbols\n")
        if warnings:
            f.write(f"\n### {len(warnings)} warnings\n\n")
            for message in warnings:
                f.write(f"- {message}\n")


def main():
    df = load_feed()

    footprints_dir = os.path.join("3dmodels", "JLCPCB.3dshapes")
    footprints_lookup = {os.path.splitext(file)[0] for file in os.listdir(footprints_dir)}

    symbols, leftover = build_symbols(df, footprints_lookup)
    pd.DataFrame(leftover, columns=df.columns).to_csv("leftover.csv", index=False)

    check_library_sizes(symbols)
    generate_kicad_symbol_libs(symbols)

    try:
        for lib_name in HANDMADE_LIBRARIES:
            update_library_stock_inplace(lib_name, df)
    except LibraryShrinkError as e:
        sys.exit(f"Error: {e}")

    check_footprints()
    check_models()

    files_and_dirs = ["3dmodels", "footprints", "resources", "symbols", "metadata.json"]
    current_date = os.environ.get("JLC_VERSION") or datetime.now(timezone.utc).strftime("%Y.%m.%d")

    update_version("metadata.json", current_date)
    create_zip_archive(f"JLCPCB-KiCad-Library-{current_date}.zip", files_and_dirs)

    write_summary()
    print(f"Done: version {current_date}, {len(warnings)} warnings")


if __name__ == "__main__":
    main()
