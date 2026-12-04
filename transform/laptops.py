"""Laptop titles -> brand, model, storage, condition (the same Silver columns phones use).

Laptop titles name the same machine in many ways ("Lenovo IdeaPad Slim 3 15IRH8 (Upgraded Version) ...",
"HP Victus 15 fa2392TX Gaming Laptop Intel Core i7 13620H RTX 4050 ..."), and the series name is the part the
two stores write most differently. So the MODEL is built from the specs that decide the price and that both
stores always write: the processor, a dedicated graphics card, and the memory, e.g.

    "IdeaPad Core i5-13420H 8GB RAM"    "Victus Ryzen 7 7445HS RTX 4050 16GB RAM"
    "MacBook Air 13 M4 16GB RAM"        (the series family too: the same specs come in very different
                                         machines; Apple: the line and the screen size)

with the brand in its own column and the storage as storage / storage_gb, exactly like phones. Two listings with
the same brand + model + storage + condition are the same laptop for the comparison. The series ("IdeaPad Slim 3")
goes in the version column, for display.
"""
import re

BRANDS = [  # (pattern, brand); the first one named in the title wins
    (r"\bmacbook\b|\bapple\b", "Apple"),
    # titles that name only the series ("TUF F16 ...", "Victus 15-fa1033ne ...", "Hb EliteBook ...")
    (r"\bhb\b|\bvictus\b|\bomen\b|\bpavilion\b|\belitebook\b|\bprobook\b|\bomnibook\b|\bzbook\b|\benvy\b|\bspectre\b",
     "HP"),
    (r"\blatitude\b|\binspiron\b|\bvostro\b|\bxps\b|\bprecision\b", "Dell"),
    (r"\blegion\d*\b|\bloq\b|\bthinkbook\b|\byoga\b", "Lenovo"),
    (r"\btuf\b|\bexpertbook\b", "ASUS"),
    (r"\bnitro\b|\baspire\b|\bswift\b|\btravelmate\b|\bextensa\b", "Acer"),
    (r"\bcyborg\b|\bkatana\b|\bthin gf\b", "MSI"),
    (r"\bfujitsu\b|\blifebook\b", "Fujitsu"),
    (r"\bchuwi\b", "Chuwi"),
    (r"\balienware\b", "Dell"),
    (r"\bdell\b", "Dell"),
    (r"\bhp\b|\bhewlett", "HP"),
    (r"\blenovo\b|\bthinkpad\b|\bideapad\b", "Lenovo"),
    (r"\basus\b|\bvivobook\b|\bzenbook\b|\brog\b", "ASUS"),
    (r"\bacer\b|\bpredator\b", "Acer"),
    (r"\bmsi\b", "MSI"),
    (r"\bhuawei\b|\bmatebook\b", "Huawei"),
    (r"\bhonor\b|\bmagicbook\b", "Honor"),
    (r"\bmicrosoft\b|\bsurface\b", "Microsoft"),
    (r"\bsamsung\b|\bgalaxy book\b", "Samsung"),
    (r"\btoshiba\b|\bdynabook\b", "Dynabook"),
    (r"\bgigabyte\b|\baorus\b", "Gigabyte"),
    (r"\binfinix\b|\binbook\b", "Infinix"),
    (r"\bxiaomi\b|\bredmibook\b", "Xiaomi"),
    (r"\brazer\b", "Razer"),
    (r"\blg gram\b|\blg\b", "LG"),
]

SERIES = ["ideapad slim", "ideapad flex", "ideapad gaming", "ideapad", "thinkpad", "thinkbook", "yoga", "legion",
          "loq", "vivobook pro", "vivobook s", "vivobook go", "vivobook", "zenbook", "rog strix", "rog zephyrus",
          "rog flow", "tuf gaming", "tuf", "expertbook", "victus", "omen", "pavilion", "envy", "elitebook",
          "probook", "omnibook", "spectre", "zbook", "inspiron", "latitude", "vostro", "xps", "alienware",
          "pro 14", "pro 15", "aspire", "nitro", "predator helios", "predator", "swift", "travelmate", "extensa",
          "matebook", "magicbook", "galaxy book", "inbook", "surface laptop", "cyborg", "katana", "thin",
          "modern", "prestige", "stealth", "raider", "bravo", "creator"]

# The series family both stores write the same way. Part of the model, because the same processor, memory and
# storage come in very different machines: an HP ProBook 4 and an HP OmniBook 5 Flip with a Core 7 150U, 16GB RAM
# and 512GB were matched as one laptop before (1 Dec), and the "saving" was really the price of a different laptop.
FAMILIES = [("ideapad", "IdeaPad"), ("thinkpad", "ThinkPad"), ("thinkbook", "ThinkBook"), ("yoga", "Yoga"),
            (r"legion\d*", "Legion"), ("loq", "LOQ"), ("vivobook", "Vivobook"), ("zenbook", "Zenbook"), ("rog", "ROG"),
            ("tuf", "TUF"), ("expertbook", "ExpertBook"), ("victus", "Victus"), ("omen", "Omen"),
            ("pavilion", "Pavilion"), ("envy", "Envy"), ("elitebook", "EliteBook"), ("probook", "ProBook"),
            ("omnibook", "OmniBook"), ("spectre", "Spectre"), ("zbook", "ZBook"), ("inspiron", "Inspiron"),
            ("latitude", "Latitude"), ("vostro", "Vostro"), ("xps", "XPS"), ("precision", "Precision"),
            ("alienware", "Alienware"), ("aspire", "Aspire"), ("nitro", "Nitro"), ("predator", "Predator"),
            ("swift", "Swift"), ("travelmate", "TravelMate"), ("extensa", "Extensa"), ("matebook", "MateBook"),
            ("magicbook", "MagicBook"), ("galaxy book", "Galaxy Book"), ("inbook", "InBook"), ("surface", "Surface"),
            ("cyborg", "Cyborg"), ("katana", "Katana"), ("modern", "Modern"), ("prestige", "Prestige"),
            ("stealth", "Stealth"), ("raider", "Raider"), ("lifebook", "LifeBook"), ("freebook", "FreeBook")]


def family(title: str, brand):
    """'IdeaPad', 'Victus', 'ProBook' ... (Apple: 'MacBook Air 13'); None when the title names no series."""
    if brand == "Apple":
        return apple_line(title)
    low = title.lower()
    found = [(m.start(), name) for pat, name in FAMILIES for m in [re.search(r"\b" + pat + r"\b", low)] if m]
    return min(found)[1] if found else None


_GB_SIZES = (4, 6, 8, 12, 16, 18, 20, 24, 32, 36, 40, 48, 64, 96, 128)


def _norm(title: str) -> str:
    t = re.sub("[\u2010-\u2015\u2212]", "-", title)                  # unicode dashes
    t = re.sub("[\u2122\u00ae\u00a9]", " ", t)                       # "Core\u2122 Ultra", "Ryzen\u2122 7", "Snapdragon\u00ae"
    t = re.sub(r"(?i)(\d)\s*giga(?:\s*bytes?)?\b", r"\1 GB", t)     # "48 Gigabyte" (not the brand GIGABYTE)
    t = re.sub(r"(?i)(\d)\s*tera(?:\s*bytes?)?\b", r"\1 TB", t)     # "1 Terabyte", "1 Tera SSD"
    return re.sub(r"\s+", " ", t)


def laptop_brand(title: str):
    low = title.lower()
    found = [(m.start(), name) for pattern, name in BRANDS for m in [re.search(pattern, low)] if m]
    return min(found)[1] if found else None


def cpu(title: str):
    """'Core i5-13420H', 'Core Ultra 5 226V', 'Core 5 120U', 'Ryzen 7 7445HS', 'M4 Pro', 'Snapdragon X Elite' ..."""
    t = title
    # Intel Core Ultra 5 226V / Core Ultra X9 378H / "Ultra 9 275HX" (without "Core", only with a number)
    m = re.search(r"(?i)\b(?:core\s*)?ultra\s*(x?[3579])\b(?:\s*(?:processor\s*)?[- ]?\s*(\d{3}[a-z]{0,2})\b)?", t)
    if m and (re.search(r"(?i)\bcore\s*ultra\b", t) or m.group(2)):
        return f"Core Ultra {m.group(1).upper()}" + (f" {m.group(2).upper()}" if m.group(2) else "")
    # Intel Core i5-13420H, i7 13620H, Ci5-1135G7, Core i7-1185G7
    m = re.search(r"(?i)\b(?:core\s*|c)?i\s*([3579])\s*[- ]?\s*(\d{4,5}(?:[a-z]\d|[a-z]{0,2}))\b", t)
    if m and _real_intel_number(m.group(2), t):
        return f"Core i{m.group(1)}-{m.group(2).upper()}"
    if m:                                       # "Core i7 3050" (the RTX 3050), "i7-85120D": keep only "Core i7"
        return f"Core i{m.group(1)}"
    # Intel Core 5 120U, Core 7 350, Core 9-270H, "Core 5 Processor 210H" (2024+ names)
    m = re.search(r"(?i)\bcore\s*([3579])\s*(?:processor\s*)?[- ]?\s*(\d{3}[a-z]{0,2})\b", t)
    if m:
        return f"Core {m.group(1)} {m.group(2).upper()}"
    # "Core i5", "Core-i7", "Core Processor i7", "i5 Processor" (no model number)
    m = re.search(r"(?i)\b(?:core[\s-]*(?:processor\s*)?|c)?i([3579])\b", t)
    if m:
        return f"Core i{m.group(1)}"
    m = re.search(r"(?i)\bxeon\s*((?:e|w)\s*-?\s*\d{4,5}[a-z]{0,2})\b", t)
    if m:
        return "Xeon " + re.sub(r"\s+", "", m.group(1)).upper()
    # AMD
    m = re.search(r"(?i)\bryzen\s*ai\s*r?([3579]|max\+?)\s*(?:pro\s*)?(hx\s*)?(\d{3})?", t)
    if m:
        return ("Ryzen AI " + m.group(1).upper() + (" HX" if m.group(2) else "")
                + (f" {m.group(3)}" if m.group(3) else "")).strip()
    m = re.search(r"(?i)\bryzen\s*r?([3579])\s*(?:pro\s*)?[- ]?\s*(\d{3,4}[a-z]{0,3})?\b", t)
    if m:
        return f"Ryzen {m.group(1)}" + (f" {m.group(2).upper()}" if m.group(2) and len(m.group(2)) >= 3 else "")
    m = re.search(r"(?i)\bryzen\s*(z\d(?:\s*extreme|\s*a)?)\b", t)
    if m:
        return "Ryzen " + m.group(1).title()
    m = re.search(r"(?i)\b(?:amd\s*|cpu\s*)r([3579])\s*[- ]?\s*(\d{4}[a-z]{0,3})\b|\br([3579])-(\d{4}[a-z]{0,3})\b", t)
    if m:                                       # "AMD R5 7235HS", "CPU R9-8940HX"
        return f"Ryzen {m.group(1) or m.group(3)} {(m.group(2) or m.group(4)).upper()}"
    m = re.search(r"(?i)\bamd\s*(a\d{1,2})\s*-\s*(\d{4}[a-z]?)\b", t)
    if m:
        return f"AMD {m.group(1).upper()}-{m.group(2).upper()}"
    # Apple
    m = re.search(r"(?i)\bapple\s*(m[1-6])(\s*(?:pro|max))?\b|\b(m[1-6])(\s*(?:pro|max))?\s*(?:air\s*)?chip\b", t)
    if m:
        chip = (m.group(1) or m.group(3)).upper()
        extra = (m.group(2) or m.group(4) or "").strip().title()
        return f"{chip} {extra}".strip()
    if re.search(r"(?i)macbook", t):
        m = re.search(r"(?i)\b(m[1-6])\s*(pro|max)?\b(?=[^|]{0,40}\b(?:cpu|gpu|core)\b)", t)   # "with M4 Pro, 12-core CPU"
        if m:
            return f"{m.group(1).upper()} {(m.group(2) or '').title()}".strip()
        m = re.search(r"(?i)\b(a1[5-9])\s*(pro)?\b", t)
        if m:
            return f"{m.group(1).upper()}" + (" Pro" if m.group(2) else "")
    # Qualcomm, low-end Intel
    m = re.search(r"(?i)\bsnapdragon\s*(x2?)\s*(elite|plus)?", t)
    if m:
        return f"Snapdragon {m.group(1).upper()}" + (f" {m.group(2).title()}" if m.group(2) else "")
    m = re.search(r"(?i)\b(celeron|pentium(?:\s*silver|\s*gold)?|athlon(?:\s*silver|\s*gold)?)\s*([a-z]?\d{4}[a-z]?)?", t)
    if m:
        return m.group(1).title() + (f" {m.group(2).upper()}" if m.group(2) else "")
    m = re.search(r"(?i)\bintel\s*(n\d{3,4})\b", t)
    if m:
        return f"Intel {m.group(1).upper()}"
    return None


def _real_intel_number(num: str, title: str) -> bool:
    """A Core iN model number: 4 digits from gen 2 to 9 (8250U) or 5 digits from gen 10 to 14 (13420H), and not the
    number of the graphics card written next to it ("Core i7 3050 RTX")."""
    digits = re.match(r"\d+", num).group(0)
    if len(digits) == 5 and not 10 <= int(digits[:2]) <= 14:
        return False
    if len(digits) == 4 and (digits[0] == "0" or (digits[0] == "1" and not 10 <= int(digits[:2]) <= 14)):
        return False                            # 1145G7, 1235U are gen 11 / 12 with 4 digits
    card = gpu(title)
    return not (card and re.sub(r"\D", "", card) == digits)


def intel_generation(chip):
    """8 for 'Core i5-8250U', 13 for 'Core i7-13650HX'; None for anything else."""
    m = re.match(r"Core i[3579]-(\d+)", chip or "")
    if not m:
        return None
    d = m.group(1)
    return int(d[:2]) if len(d) == 5 or d[0] == "1" else int(d[0])


OLD_INTEL_GENERATION = 8     # no shop sells a new laptop with an 8th-gen (2017) or older Core i: it is refurbished


def gpu(title: str):
    """A dedicated graphics card ('RTX 4050', 'RTX A1000', 'Quadro T2000', 'RX 7600S'); None = integrated."""
    m = re.search(r"(?i)\brtx\s*(a?\d{3,4})\b", title)
    if m:
        return f"RTX {m.group(1).upper()}"
    m = re.search(r"(?i)\b([2-5]0[5-9]0)\s*(?:ti\s*)?rtx\b", title)          # "3050 RTX"
    if m:
        return f"RTX {m.group(1)}"
    m = re.search(r"(?i)\bgtx\s*(\d{3,4})\b", title)
    if m:
        return f"GTX {m.group(1)}"
    m = re.search(r"(?i)\bquadro\s*([a-z]?\d{3,4})\b", title)
    if m:
        return f"Quadro {m.group(1).upper()}"
    m = re.search(r"(?i)\bradeon\s*rx\s*(\d{4}[a-z]{0,2})\b|\brx\s*(\d{4}[ms])\b", title)
    if m:
        return f"RX {(m.group(1) or m.group(2)).upper()}"
    return None


def ram_gb(title: str):
    t = title
    # a graphics card's memory is not the laptop's: "RTX 4050 6GB", "GeForce RTX 3050 4GB RAM" (sellers write that)
    t = re.sub(r"(?i)\b(?:rtx|gtx|geforce|nvidia|radeon|rx|quadro|graphics?|vga|gpu)\b[^,|/]{0,14}?\b\d{1,2}\s?gb\b(\s*(?:g?ddr\d\w*|vram|ram|memory|graphics?))?",
               " ", t)
    pats = [
        r"(?i)\b(?:ram|memory)\s*[:\-]?\s*(\d{1,3})\s?gb\b",                                 # "RAM 32 GB"
        r"(?i)\b(\d{1,3})\s?gb\b[^,|/\d]{0,12}?\b(?:ram|memory|unified)\b",                    # "16GB RAM", "16GB LPDDR5x RAM"
        r"(?i)\b(\d{1,3})\s?gb\s*(?:lp)?ddr[345]x?\b",                                         # "16GB DDR5" (DDR6/GDDR = graphics)
        r"(?i)(?<![a-z])(?:lp)?ddr[345]x?\s*[/,-]?\s*(\d{1,3})\s?gb\b",                          # "DDR5 8GB", "LPDDR5X 32GB"
    ]
    for p in pats:
        for m in re.finditer(p, t):
            v = int(m.group(1))
            if v in _GB_SIZES:
                return v
    # no label: "16GB, 256GB" (Apple) or "512GB M.2 NVMe - 16GB": a memory size that is not the storage
    # and not a graphics card's memory ("6GB NVIDIA", "8GB GDDR7")
    for m in re.finditer(r"(?i)\b(\d{1,3})\s?gb\b(?!\s*(?:g?ddr\d|gddr|nvidia|geforce|graphics|vram|rtx|ssd|hdd|emmc))", t):
        v = int(m.group(1))
        if v in _GB_SIZES and v <= 64:
            return v
    return None


def storage_gb(title: str):
    t = title
    pats = [
        r"(?i)\b(\d{3,4})\s?gb\b[^,|/]{0,20}?\b(?:ssd|sdd|hdd|nvme|emmc|storage|ufs|m\.2)\b",
        r"(?i)\b([1-8])\s?tb\b[^,|/]{0,20}?\b(?:ssd|hdd|nvme|storage|m\.2)\b",
        r"(?i)\b(?:ssd|storage|hard|hdd)\s*[:\-]?\s*(\d{3,4})\s?gb\b",
        r"(?i)\b(?:ssd|storage|hard|hdd)\s*[:\-]?\s*([1-8])\s?tb\b",
    ]
    for i, p in enumerate(pats):
        m = re.search(p, t)
        if m:
            v = int(m.group(1))
            return v * 1024 if i in (1, 3) else v
    m = re.search(r"(?i)\b([1-8])\s?tb\b", t)
    if m:
        return int(m.group(1)) * 1024
    m = re.search(r"(?i)\b(128|256|512)\s?(?:ssd|hdd)\b", t)                       # "256 SSD", "HARD 256SSD"
    if m:
        return int(m.group(1))
    sizes = [int(x) for x in re.findall(r"(?i)\b(128|240|256|320|480|500|512|1000|1024|2048)\s?gb\b", t)]
    return max(sizes) if sizes else None


def screen_inches(title: str):
    m = re.search(r"(?i)\b(1[0-8](?:\.\d)?)\s*(?:-|\s)?(?:inch(?:es)?|in\b|\"|”|''|”)", title)
    return float(m.group(1)) if m else None


def apple_line(title: str):
    m = re.search(r"(?i)\bmacbook\s*(air|pro|neo)?\b", title)
    if not m:
        return None
    line = "MacBook" + (f" {m.group(1).title()}" if m.group(1) else "")
    size = screen_inches(title)
    return f"{line} {int(round(size - 0.3))}" if size else line   # 13.6 -> 13, 15.3 -> 15, 16.2 -> 16, 14.2 -> 14


def series(title: str, brand):
    if brand == "Apple":
        return apple_line(title)
    low = title.lower()
    for s in SERIES:
        m = re.search(r"\b" + re.escape(s) + r"\b(\s+[a-z]?\d{1,2}[a-z]?\b)?", low)
        if m:
            return re.sub(r"\s+", " ", m.group(0)).title().replace("Hp", "HP").replace("Xps", "XPS").replace("Rog", "ROG") \
                .replace("Tuf", "TUF").replace("Loq", "LOQ")
    return None


# series names only one maker uses: when a title names one of these and another brand ("HP Latitude 5420"),
# the series is right and the brand is the seller's mistake
FAMILY_BRAND = {"Latitude": "Dell", "Inspiron": "Dell", "Vostro": "Dell", "XPS": "Dell", "Precision": "Dell",
                "Alienware": "Dell", "ThinkPad": "Lenovo", "ThinkBook": "Lenovo", "IdeaPad": "Lenovo", "Legion": "Lenovo",
                "LOQ": "Lenovo", "Vivobook": "ASUS", "Zenbook": "ASUS", "ROG": "ASUS", "TUF": "ASUS", "ExpertBook": "ASUS",
                "Victus": "HP", "Omen": "HP", "Pavilion": "HP", "EliteBook": "HP", "ProBook": "HP", "ZBook": "HP",
                "OmniBook": "HP", "Nitro": "Acer", "Predator": "Acer", "Aspire": "Acer", "TravelMate": "Acer",
                "Extensa": "Acer", "MateBook": "Huawei", "MagicBook": "Honor", "Katana": "MSI", "Cyborg": "MSI",
                "LifeBook": "Fujitsu"}


def parse_laptop_title(title) -> dict:
    """Same keys as cleaning.parse_title (color is filled by the caller)."""
    title = _norm(title) if isinstance(title, str) else ""
    low = title.lower()
    brand = laptop_brand(title)
    fam = family(title, brand)
    if fam in FAMILY_BRAND:
        brand = FAMILY_BRAND[fam]
    chip, card, ram = cpu(title), gpu(title), ram_gb(title)
    model = None
    if chip and ram:
        model = " ".join(x for x in (fam, chip, card, f"{ram}GB RAM") if x)
    gb = storage_gb(title)
    label = (f"{gb // 1024}TB" if gb and gb >= 1024 and gb % 1024 == 0 else f"{gb}GB") if gb else None
    if re.search(r"\b(refurbished|renewed)\b", low):
        condition = "Refurbished"
    elif re.search(r"\b(used|pre-?owned)\b", low):
        condition = "Used"
    else:
        condition = "New"
    gen = intel_generation(chip)
    if condition == "New" and gen and gen <= OLD_INTEL_GENERATION:
        condition = "Refurbished"
    return {"brand": brand, "model": model, "storage": label, "storage_gb": gb, "color": None, "sim_type": None,
            "version": series(title, brand), "condition": condition}
