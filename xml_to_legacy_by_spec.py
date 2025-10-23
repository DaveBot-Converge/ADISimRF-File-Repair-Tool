#!/usr/bin/env python3
import sys
import xml.etree.ElementTree as ET
from typing import Optional

BOOL_TRUE = "#TRUE#"
BOOL_FALSE = "#FALSE#"

def fmt_bool(text: Optional[str]) -> str:
    if text is None:
        return BOOL_FALSE
    t = text.strip().lower()
    if t in ("true", "1", "#true#"):
        return BOOL_TRUE
    if t in ("false", "0", "#false#"):
        return BOOL_FALSE
    # tolerate numeric-ish strings
    try:
        return BOOL_TRUE if float(t) != 0.0 else BOOL_FALSE
    except Exception:
        return BOOL_TRUE if t else BOOL_FALSE

def fmt_num(text: Optional[str]) -> str:
    # legacy likes plain decimal strings
    if text is None:
        return "0"
    t = text.strip()
    return t if t else "0"

def read_root_info(root: ET.Element) -> ET.Element:
    """Prefer ./info, else ./tx/info or ./rx/info."""
    node = root.find("./info")
    if node is not None:
        return node
    for tag in ("tx", "rx"):
        alt = root.find(f"./{tag}/info")
        if alt is not None:
            return alt
    # fallback: first info that isn't under a <stage>
    for info in root.findall(".//info"):
        # stdlib ElementTree has no parent; best effort fallback
        return info
    return ET.Element("info")  # empty

def main(inp: str, outp: str) -> None:
    # Quick guard: if the file doesn't start with '<', it's not XML
    with open(inp, "rb") as f:
        head = f.read(200).lstrip()
    if not head.startswith(b"<"):
        sys.stderr.write(
            "ERROR: Input does not look like an XML .sgc (expected it to start with '<').\n"
            "Pass the *saved* XML file (the one with '-saved.sgc' in its name).\n"
        )
        sys.exit(2)

    # Parse XML
    tree = ET.parse(inp)
    root = tree.getroot()

    out_lines = []

    # 1) First line (per your spec)
    out_lines.append("Signal Chain")

    # 2) Root <info> ➜ mode, nr-stages, input-power
    root_info = read_root_info(root)
    def get_text(elem: Optional[ET.Element], tag: str) -> Optional[str]:
        if elem is None:
            return None
        node = elem.find(tag)
        return node.text if node is not None else None

    mode        = get_text(root_info, "mode")         or get_text(root, "mode") or "Tx"
    nr_stages   = get_text(root_info, "nr-stages")    or "0"
    input_power = get_text(root_info, "input-power")  or "0"

    out_lines.extend([mode, nr_stages, fmt_num(input_power)])

    # 3) Each <stage> in the order you specified
    for st in root.findall(".//stage"):
        info = st.find("info")
        ps   = st.find("part-specs")
        cf   = st.find("calc-fields")

        def gi(tag: str) -> Optional[str]:
            n = info.find(tag) if info is not None else None
            return n.text if n is not None else None

        def gp(tag: str) -> Optional[str]:
            n = ps.find(tag) if ps is not None else None
            return n.text if n is not None else None

        def gc(tag: str) -> Optional[str]:
            n = cf.find(tag) if cf is not None else None
            return n.text if n is not None else None

        # ---- info ----
        out_lines.append(gi("type") or "Device")
        out_lines.append(gi("part") or "Temp Part")
        out_lines.append(fmt_num(gi("freq")))
        out_lines.append(fmt_num(gi("gain")))
        out_lines.append(fmt_num(gi("gain")))
        out_lines.append(fmt_bool(gi("gain-valid")))
        out_lines.append(fmt_bool(gi("custom")))

        # ---- part-specs ----
        out_lines.append(fmt_bool(gp("loaded")))
        out_lines.append(fmt_num(gp("power-gain")))
        out_lines.append(fmt_num(gp("ip3")))
        out_lines.append(fmt_num(gp("p1db")))
        out_lines.append(fmt_num(gp("noise-figure")))
        out_lines.append(fmt_num(gp("input-impedance")))
        out_lines.append(fmt_num(gp("output-impedance")))
        out_lines.append(fmt_num(gp("stage-input-power")))
        out_lines.append(fmt_num(gp("chip-vcc")))
        out_lines.append(fmt_num(gp("chip-supply-current")))

        # ---- calc-fields ----  (revised order you requested)
        out_lines.append(fmt_num(gc("voltage-gain")))
        out_lines.append(fmt_num(gc("power-gain")))
        out_lines.append(fmt_num(gc("stage-output-power")))
        out_lines.append(fmt_num(gc("ip3")))
        out_lines.append(fmt_num(gc("p1db")))
        out_lines.append(fmt_num(gc("noise-figure")))
        out_lines.append(fmt_num(gc("power-consumption")))

        # ---- part-any-specs ----
        pas = st.findtext("part-any-specs")
        out_lines.append(fmt_bool(pas))

    # 4) <user-input> block
    ui = root.find(".//user-input")
    if ui is not None:
        def u(tag: str) -> Optional[str]:
            n = ui.find(tag)
            return n.text if n is not None else None
        out_lines.append(fmt_num(u("analysis-bandwidth")))
        out_lines.append(fmt_num(u("peak-to-average-ratio")))
        out_lines.append(fmt_num(u("rms-backoff-warning")))
        out_lines.append(fmt_num(u("peak-backoff-warning")))
        out_lines.append(fmt_num(u("min-sn-for-demodulation")))

    # Write legacy-style text file
    with open(outp, "w", encoding="utf-8") as f:
        f.write("\n".join(out_lines) + "\n")

if __name__ == "__main__":
    if len(sys.argv) != 2 and len(sys.argv) != 3:
        print("Usage: python xml_to_legacy_by_spec.py INPUT_XML.sgc OUTPUT_LEGACY.sgc")
        sys.exit(1)
    inp  = sys.argv[1]
    outp = sys.argv[2] if len(sys.argv) == 3 else "converted_legacy.sgc"
    main(inp, outp)
