"""Writes the schematic of the TX915 front end from design.py: the project symbol library tx915.kicad_sym, the one-sheet
schematic tx915_frontend.kicad_sch (every pin on a wire stub with a global label, so the nets are the labels), the library tables
and the project file with the net classes and design rules. Run with the system python3 (no extra modules)."""
import json
import os
import uuid

import design

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = "tx915_frontend"
NS = uuid.UUID("5d1f3c2e-8a7b-4c1d-9e2f-0a1b2c3d4e5f")


def uid(*key):
    return str(uuid.uuid5(NS, "/".join(str(k) for k in key)))


def f(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


FONT = "(effects (font (size 1.27 1.27)))"
FONT_H = "(effects (font (size 1.27 1.27)) (hide yes))"


def geometry(key):
    """Box size and pin points (lib coordinates, y up) of a symbol."""
    s = design.SYMS[key]
    pins = s["pins"]
    left = [p for p in pins if p[0] in s["left"]]
    right = [p for p in pins if p[0] not in s["left"]]
    two = len(pins) == 2 and key in ("R", "C", "L", "D", "TANK")
    if key == "PWR_FLAG":
        return dict(w=2.54, h=2.54, pins={"1": (0, 0, 90)}, left=left, right=right, small=True)
    if two:
        return dict(w=5.08, h=2.54, pins={pins[0][0]: (-5.08, 0, 0), pins[1][0]: (5.08, 0, 180)}, left=left, right=right, small=True)
    n = max(len(left), len(right))
    longest = max(len(p[1]) for p in pins)
    w = 2 * 1.27 * max(3, int((longest * 1.27 * 2 + 3) / 1.27 / 2 + 1))
    h = 2.54 * (n + 1)
    top = h / 2 - 2.54
    top = round(top / 2.54) * 2.54
    pts = {}
    for i, p in enumerate(left):
        pts[p[0]] = (-w / 2 - 2.54, top - 2.54 * i, 0)
    for i, p in enumerate(right):
        pts[p[0]] = (w / 2 + 2.54, top - 2.54 * i, 180)
    return dict(w=w, h=h, top=top, pins=pts, left=left, right=right, small=False)


def lib_symbol(key, name):
    s = design.SYMS[key]
    g = geometry(key)
    out = [f'(symbol "{name}"']
    if g["small"]:
        out.append("(pin_numbers (hide yes)) (pin_names (offset 0) (hide yes))")
    else:
        out.append("(pin_names (offset 1.016))")
    power = key == "PWR_FLAG"
    if power:
        out[-1] = "(power) (pin_numbers (hide yes)) (pin_names (offset 0) (hide yes))"
    out.append(f'(exclude_from_sim no) (in_bom {"no" if power else "yes"}) (on_board {"no" if power else "yes"})')
    out.append(f'(property "Reference" "{s["prefix"]}" (at 0 {f(g["h"] / 2 + 1.27)} 0) {FONT})')
    out.append(f'(property "Value" "{key}" (at 0 {f(-g["h"] / 2 - 1.27)} 0) {FONT})')
    out.append(f'(property "Footprint" "" (at 0 0 0) {FONT_H})')
    out.append(f'(property "Datasheet" "" (at 0 0 0) {FONT_H})')
    out.append(f'(property "Description" "" (at 0 0 0) {FONT_H})')
    base = name.split(":")[-1]
    if power:
        out.append(f'(symbol "{base}_0_1" (polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 1.905) (xy 0 2.54) '
                   f'(xy 1.016 1.905) (xy 0 1.27)) (stroke (width 0) (type default)) (fill (type none))))')
    else:
        hw, hh = g["w"] / 2, g["h"] / 2 if not g["small"] else 1.016
        out.append(f'(symbol "{base}_0_1" (rectangle (start {f(-hw)} {f(hh)}) (end {f(hw)} {f(-hh)}) '
                   f'(stroke (width 0.254) (type default)) (fill (type background))))')
    out.append(f'(symbol "{base}_1_1"')
    for num, pname, ptype in s["pins"]:
        x, y, a = g["pins"][num]
        hide = " hide" if (ptype == "no_connect" and False) else ""
        length = 2.54
        if power:
            x, y, a, length = 0, 0, 90, 0
        style = "line"
        out.append(f'(pin {ptype} {style} (at {f(x)} {f(y)} {a}) (length {length}){hide} '
                   f'(name "{pname}" {FONT}) (number "{num}" {FONT}))')
    out.append("))")
    return " ".join(out)


def write_library():
    syms = [lib_symbol(k, k) for k in design.SYMS]
    with open(os.path.join(HERE, "tx915.kicad_sym"), "w") as fh:
        fh.write('(kicad_symbol_lib (version 20241209) (generator "tx915_gen_schematic") (generator_version "10.0")\n')
        for s in syms:
            fh.write("  " + s + "\n")
        fh.write(")\n")


def schematic():
    root = uid("root")
    items = []
    used = sorted({p["sym"] for p in design.PARTS} | {"PWR_FLAG"})
    lib = [lib_symbol(k, "tx915:" + k) for k in used]
    # placement on an A0 sheet: stages in columns, parts top to bottom
    stages = []
    for p in design.PARTS:
        if p["stage"] not in stages:
            stages.append(p["stage"])
    X0, Y0, YMAX = 25.4, 30.48, 800.0
    x, y, colw = X0, Y0, 0.0

    def place(sym, ref, value, props, at, nets, dnp=False, in_bom=True, on_board=True):
        g = geometry(sym)
        X, Y = at
        u = uid("sym", ref)
        pr = [f'(property "Reference" "{ref}" (at {f(X)} {f(Y - g["h"] / 2 - 1.27)} 0) {FONT})',
              f'(property "Value" "{value}" (at {f(X)} {f(Y + g["h"] / 2 + 1.27)} 0) {FONT})']
        for k, v in props.items():
            pr.append(f'(property "{k}" "{v}" (at {f(X)} {f(Y)} 0) {FONT_H})')
        pins = " ".join(f'(pin "{n}" (uuid "{uid("pin", ref, n)}"))' for n, _, _ in design.SYMS[sym]["pins"])
        items.append(f'(symbol (lib_id "tx915:{sym}") (at {f(X)} {f(Y)} 0) (unit 1) (exclude_from_sim no) '
                     f'(in_bom {"yes" if in_bom else "no"}) (on_board {"yes" if on_board else "no"}) '
                     f'(dnp {"yes" if dnp else "no"}) (uuid "{u}") {" ".join(pr)} {pins} '
                     f'(instances (project "{PROJ}" (path "/{root}" (reference "{ref}") (unit 1)))))')
        for num, pname, ptype in design.SYMS[sym]["pins"]:
            px, py, a = g["pins"][num]
            sx, sy = X + px, Y - py
            net = nets.get(num)
            if net is None:
                items.append(f'(no_connect (at {f(sx)} {f(sy)}) (uuid "{uid("nc", ref, num)}"))')
                continue
            if a == 0:
                ex, ey, la, just = sx - 2.54, sy, 180, "right"
            elif a == 180:
                ex, ey, la, just = sx + 2.54, sy, 0, "left"
            else:   # power flag: pin points down
                ex, ey, la, just = sx, sy + 2.54, 270, "right"
            items.append(f'(wire (pts (xy {f(sx)} {f(sy)}) (xy {f(ex)} {f(ey)})) (stroke (width 0) (type default)) '
                         f'(uuid "{uid("w", ref, num)}"))')
            items.append(f'(global_label "{net}" (shape passive) (at {f(ex)} {f(ey)} {la}) (fields_autoplaced yes) '
                         f'(effects (font (size 1.27 1.27)) (justify {just})) (uuid "{uid("l", ref, num)}"))')
        return g

    for st in stages:
        items.append(f'(text "Stage {st}" (exclude_from_sim no) (at {f(x)} {f(y - 7.62)} 0) '
                     f'(effects (font (size 3 3) (thickness 0.6) bold) (justify left bottom)) (uuid "{uid("t", st)}"))')
        for p in [p for p in design.PARTS if p["stage"] == st]:
            g = geometry(p["sym"])
            need = g["h"] + 10.16
            if y + need > YMAX:
                x, y = x + colw + 12.7, Y0
                colw = 0.0
            w = g["w"] + 2 * 2.54 + 2 * 22.86
            X = x + w / 2
            X = round(X / 2.54) * 2.54
            Y = round((y + g["h"] / 2 + 2.54) / 2.54) * 2.54
            props = {"Footprint": p["fp"], "Datasheet": "", "Description": p["note"], "MPN": p["mpn"],
                     "PRD_ref": p["prd"], "Stage": p["stage"]}
            place(p["sym"], p["ref"], p["value"], props, (X, Y), p["nets"], dnp=p["dnp"],
                  in_bom=p["ref"] != "PA1")
            y = Y + g["h"] / 2 + 7.62
            colw = max(colw, w)
        x, y, colw = x + colw + 25.4, Y0, 0.0
    # power flags
    items.append(f'(text "Power flags" (exclude_from_sim no) (at {f(x)} {f(Y0 - 7.62)} 0) '
                 f'(effects (font (size 3 3) (thickness 0.6) bold) (justify left bottom)) (uuid "{uid("t", "flags")}"))')
    for k, net in enumerate(design.POWER_FLAGS):
        place("PWR_FLAG", f"#FLG{k + 1:02d}", "PWR_FLAG", {"Footprint": "", "Datasheet": ""},
              (round((x + 10) / 2.54) * 2.54, Y0 + 12.7 * k), {"1": net}, in_bom=False, on_board=False)
    head = (f'(kicad_sch (version 20250114) (generator "eeschema") (generator_version "10.0") (uuid "{root}") (paper "A0")\n'
            f'(title_block (title "TX915 front end (all stages except the PA)") (date "2026-12-19") (rev "initial layout") '
            f'(comment 1 "Generated by src/pcb/gen_schematic.py from src/pcb/design.py"))\n')
    body = head + "(lib_symbols\n" + "\n".join(lib) + "\n)\n" + "\n".join(items) + \
        '\n(sheet_instances (path "/" (page "1")))\n(embedded_fonts no)\n)\n'
    with open(os.path.join(HERE, PROJ + ".kicad_sch"), "w") as fh:
        fh.write(body)


RF_NETS = ["LO_M", "LO_OUT", "LO_MX", "RF_MIX", "SAW_MID", "SAW_OUT", "ANT", "RF_FB"]
PWR_NETS = ["V_CELL", "V_PA_RAW", "V_PA_F", "V_PA", "VRM_L1", "VRM_L2", "BUCK_L1", "BUCK_L2", "+3V3_BUCK", "+3V3_RF", "+3V3_CSA", "SMPS_LX",
            "VDD11", "+2V8_VCO", "+2V8_SYN", "+2V8_DIG", "+5V0_VP", "+5V0_VPB", "VP_PLL"]


def netclass(name, width, clearance=0.1524, prio=0):
    return {"name": name, "clearance": clearance, "track_width": width, "via_diameter": 0.6, "via_drill": 0.3,
            "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_width": 0.2, "diff_pair_gap": 0.25,
            "diff_pair_via_gap": 0.25, "wire_width": 6, "bus_width": 12, "line_style": 0,
            "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)", "priority": prio}


def project():
    pro = {
        "board": {"design_settings": {
            "defaults": {"board_outline_line_width": 0.1, "copper_line_width": 0.2, "copper_text_size_h": 1.0,
                         "copper_text_size_v": 1.0, "copper_text_thickness": 0.15, "silk_line_width": 0.12,
                         "silk_text_size_h": 0.8, "silk_text_size_v": 0.8, "silk_text_thickness": 0.12},
            "rules": {"min_clearance": 0.1524, "min_track_width": 0.1524, "min_connection": 0.1524,
                      "min_via_diameter": 0.6, "min_via_annular_width": 0.15, "min_through_hole_diameter": 0.3,
                      "min_hole_to_hole": 0.25, "min_hole_clearance": 0.25, "min_copper_edge_clearance": 0.3,
                      "min_silk_clearance": 0.0, "min_text_height": 0.6, "min_text_thickness": 0.08,
                      "min_microvia_diameter": 0.2, "min_microvia_drill": 0.1, "use_height_for_length_calcs": True,
                      "solder_mask_to_copper_clearance": 0.0, "max_error": 0.005},
            "track_widths": [0.0, 0.2, 0.3, 0.4, 0.6, 0.8, 1.0, 2.08],
            "via_dimensions": [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}],
            "rule_severities": {"silk_overlap": "ignore", "silk_over_copper": "warning", "silk_edge_clearance": "ignore",
                                "lib_footprint_issues": "ignore", "lib_footprint_mismatch": "ignore",
                                "footprint_symbol_mismatch": "error", "text_height": "warning",
                                "text_thickness": "warning", "track_dangling": "error", "via_dangling": "error",
                                "isolated_copper": "error"}}},
        "meta": {"filename": PROJ + ".kicad_pro", "version": 3},
        "net_settings": {"classes": [netclass("Default", 0.2, prio=2147483647), netclass("RF", 2.08, prio=0),
                                     netclass("PWR", 0.4, prio=1)],
                         "meta": {"version": 4},
                         "netclass_patterns": [{"netclass": "RF", "pattern": n} for n in RF_NETS] +
                                              [{"netclass": "PWR", "pattern": n} for n in PWR_NETS]},
        "schematic": {"meta": {"version": 1}},
        "sheets": [[uid("root"), "Root"]],
        "boards": [], "text_variables": {},
    }
    with open(os.path.join(HERE, PROJ + ".kicad_pro"), "w") as fh:
        json.dump(pro, fh, indent=2)
    with open(os.path.join(HERE, PROJ + ".kicad_dru"), "w") as fh:
        # J1 is part of the PA block (owner, 19 December 2026): its courtyard lies inside the block's
        fh.write('(version 1)\n(rule "J1 inside the PA block"\n  (condition "A.Reference == \'J1\' && B.Reference == \'PA1\'")\n'
                 '  (constraint courtyard_clearance)\n  (severity ignore))\n')
    with open(os.path.join(HERE, "sym-lib-table"), "w") as fh:
        fh.write('(sym_lib_table\n  (version 7)\n  (lib (name "tx915")(type "KiCad")(uri "${KIPRJMOD}/tx915.kicad_sym")'
                 '(options "")(descr "TX915 project symbols"))\n)\n')
    libs = sorted({p["fp"].split(":")[0] for p in design.PARTS} - {"tx915"})
    with open(os.path.join(HERE, "fp-lib-table"), "w") as fh:
        fh.write('(fp_lib_table\n  (version 7)\n  (lib (name "tx915")(type "KiCad")(uri "${KIPRJMOD}/tx915.pretty")'
                 '(options "")(descr "TX915 project footprints"))\n')
        for lb in libs:   # KiCad's standard libraries used here (no global library table on the design machine)
            fh.write(f'  (lib (name "{lb}")(type "KiCad")(uri "${{KICAD10_FOOTPRINT_DIR}}/{lb}.pretty")(options "")(descr ""))\n')
        fh.write(')\n')


if __name__ == "__main__":
    write_library()
    schematic()
    project()
    print("schematic, library and project written:", len(design.PARTS), "parts,", len(design.nets()), "nets")
