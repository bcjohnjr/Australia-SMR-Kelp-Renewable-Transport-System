"""v12 map figures in the shared cartographic style (mapstyle.py): Figure 2, the modelled 2050 system, and Figure 3,
the irrigated fuel crops, water and processing hubs. All quantities come from the model outputs."""
import layout  # noqa: F401
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, FancyArrowPatch, Ellipse, Rectangle
from matplotlib.lines import Line2D

import agro as AG
import geo
import inputs as I
import mapstyle as M
from figures import save, L, OUT

BLUE_ERS = "#1f6fd1"
ROAD = "#55534d"
HEMP_FC, HEMP_EC = "#bfe39a", "#3f8f2f"
BELT_FC, BELT_EC = "#f4d27a", "#c99a1d"
KELP_FC, KELP_EC = "#8fd6cc", "#1d7f77"
HUB_RED = "#d63a36"
FLOW = "#8a5a1c"
SEAFOOD = "#6a4fd1"
SMR_COL = "#e8742c"
ZONE_ORDER = ["ord", "gilbert", "lagrange", "fitzroy", "darwin", "mitchell", "pilbara", "carnarvon", "spencer", "ceduna",
              "alice", "woomera", "murchison"]
ARID_NUM = {"ord": (126.0, -11.2), "darwin": (131.6, -9.6), "mitchell": (137.6, -12.3), "gilbert": (139.6, -15.9),
            "lagrange": (119.3, -16.4), "fitzroy": (122.6, -14.6), "pilbara": (114.4, -18.8), "carnarvon": (110.9, -24.4),
            "murchison": (110.9, -28.8), "alice": (130.4, -23.4), "ceduna": (131.4, -35.4), "spencer": (136.2, -36.7),
            "woomera": (140.6, -38.6)}
GEN_XY = {"QLD": (146.6, -21.9), "NSW_VIC": (147.6, -32.4), "SA_TAS": (139.6, -30.9), "WA": (116.9, -29.2),
          "NT": (131.6, -16.9)}


def _legend_rows(ax, y, rows, dy=0.052, size=5.5):
    for kind, sty, text in rows:
        x0, x1, xm = 0.05, 0.15, 0.10
        y0_ = y
        y = y0_ - dy * text.count("\n") / 2
        tr = ax.transAxes
        if kind == "line":
            if sty.get("casing"):
                ax.plot([x0, x1], [y, y], color="white", lw=sty["lw"] + 1.4, transform=tr, solid_capstyle="round")
            ax.plot([x0, x1], [y, y], color=sty["c"], lw=sty["lw"], ls=sty.get("ls", "-"), transform=tr,
                    solid_capstyle="round")
        elif kind == "arrow":
            ax.annotate("", (x1, y), (x0, y), xycoords=tr, arrowprops=dict(arrowstyle="-|>", color=sty["c"], lw=0.9,
                                                                          ls=sty.get("ls", "-"), mutation_scale=7))
        elif kind == "patch":
            ax.add_patch(Rectangle((x0 + 0.005, y - 0.017), x1 - x0 - 0.01, 0.034, transform=tr, fc=sty["fc"],
                                   ec=sty["ec"], lw=0.7, hatch=sty.get("hatch"), ls=sty.get("ls", "-")))
        elif kind == "ellipse":
            ax.add_patch(Ellipse((xm, y), 0.10, 0.035, transform=tr, fc=sty["fc"], ec=sty["ec"], lw=0.8,
                                 ls=(0, (2, 1.5))))
        elif kind == "marker":
            ax.scatter([xm], [y], marker=sty["m"], s=sty.get("s", 28), c=[sty["c"]], edgecolors=sty.get("ec", "none"),
                       linewidths=sty.get("lw", 0.6), transform=tr, zorder=5)
        elif kind == "sun":
            ax.scatter([xm], [y], marker=(12, 1, 0), s=60, c=["#f2a900"], edgecolors="#b77800", linewidths=0.4,
                       transform=tr)
            ax.scatter([xm], [y], marker="o", s=18, c=["#f7c531"], edgecolors="#b77800", linewidths=0.4,
                       transform=tr)
        elif kind == "turbine":
            ax.scatter([xm], [y], marker=M.TURBINE, s=70, facecolors="none", edgecolors=M.NAVY, linewidths=1.2,
                       transform=tr)
        elif kind == "dash":
            ax.plot([x0, x1], [y, y], color=sty["c"], lw=sty["lw"], ls=sty["ls"], transform=tr)
        ax.text(0.19, y, text, fontsize=size, va="center", transform=tr, color="#1c1c1a", linespacing=1.05)
        y = y0_ - dy * (text.count("\n") + 1)
    return y


def _hub_diamond(ax, x, y, lab, s=150, z=8):
    ax.scatter(x, y, marker="D", s=s, color=HUB_RED, edgecolor="white", lw=1.0, zorder=z)
    ax.text(x, y, lab, color="white", fontsize=5.8, fontweight="bold", ha="center", va="center", zorder=z + 0.1)


def _zone_patch(ax, x, y, area_mha, z=6):
    side = 0.75 + 4.2 * math.sqrt(area_mha)
    ax.add_patch(Rectangle((x - side / 2, y - side / 2 / M.ASPECT), side, side / M.ASPECT, fc=HEMP_FC, ec=HEMP_EC,
                           lw=0.9, hatch="////", zorder=z))


def system_map():
    C, R, CA = L("central.json"), L("scenarios.json"), L("cascade.json")
    D = L("dispatch.json")
    A = C["agro"]
    fig = plt.figure(figsize=(7.4, 5.0))
    M.banner(fig, "Australia's transport–energy–biofuel system in 2050 (modelled central case)",
             rect=(0.005, 0.935, 0.99, 0.058), size=10.5)
    ax = fig.add_axes([0.005, 0.005, 0.70, 0.925])
    ax.set_anchor("N")
    xl, yl = (108.0, 158.5), (-46.0, -7.5)
    M.terrain(ax, xl, yl)
    # grain belts: crop residues and fish-feed crops
    for pts in geo.FEED_BELTS.values():
        ax.add_patch(Polygon(pts, closed=True, fc=BELT_FC, ec=BELT_EC, lw=0.6, alpha=0.55, hatch="////", zorder=1.2))
    # kelp
    kc = C["kelp_km2"]
    for z, (x, y) in geo.KELP_CENTROIDS.items():
        a = kc.get(z, 0.0)
        if a >= 50:
            w = 1.3 + math.sqrt(a) / 22
            ax.add_patch(Ellipse((x, y), w, w / M.ASPECT * 0.75, fc=KELP_FC, ec=KELP_EC, lw=0.9, ls=(0, (2.5, 1.5)),
                                 alpha=0.95, zorder=1.6))
        else:
            ax.add_patch(Ellipse((x, y), 1.1, 0.7, fc="none", ec=KELP_EC, lw=0.7, ls=(0, (1.5, 1.5)), zorder=1.6))
    # highways
    for c, pts in geo.HIGHWAYS.items():
        x, y = zip(*pts)
        if C["ers_built"].get(c, 0):
            ax.plot(x, y, color="white", lw=3.6, solid_capstyle="round", zorder=2.9)
            ax.plot(x, y, color=BLUE_ERS, lw=2.3, solid_capstyle="round", zorder=3)
        else:
            ax.plot(x, y, color=ROAD, lw=0.8, zorder=2.8)
    # gas feed and biocrude flows
    import figures_v8 as F8
    used = [(h, d) for h, d in A["hubs"].items() if d["biocrude_twh"] > 1e-6]
    for h, d in used:
        if h in F8.GAS_SRC:
            x, y = zip(*F8.GAS_SRC[h])
            ax.plot(x, y, color="#6b6a66", lw=1.3, ls=(0, (4, 1.6)), zorder=3.5)
    chosen = [z for z in ZONE_ORDER if A["zones"][z]["area_mha"] > 1e-4]
    for z in chosen:
        d = A["zones"][z]
        hb = A["hubs"][AG.ZONE_HUB[z]]
        if abs(hb["lon"] - d["lon"]) + abs(hb["lat"] - d["lat"]) > 0.5:
            ax.add_patch(FancyArrowPatch((d["lon"], d["lat"]), (hb["lon"], hb["lat"]), arrowstyle="-|>",
                                         mutation_scale=8, color=FLOW, lw=1.0, ls=(0, (3, 2)),
                                         connectionstyle="arc3,rad=0.15", zorder=4))
    # irrigated zones, water sources
    for z in chosen:
        d = A["zones"][z]
        s_ = AG.SOURCE_PT[z]
        _zone_patch(ax, d["lon"], d["lat"], d["area_mha"])
        mk = "^" if d.get("supply") == "groundwater" else "v"
        ax.scatter(*s_, marker=mk, s=34, color="#138a2e", edgecolor="white", lw=0.6, zorder=6.5)
    # generation by region
    cap = D["capacities"]
    for sysn, (x, y) in GEN_XY.items():
        if sysn in cap:
            M.sun_marker(ax, x - 0.75, y, s=46)
            M.turbine_marker(ax, x + 0.75, y + 0.15, s=95)
    # heat and seafood users
    for n, ((x, y), _, _) in geo.HUBS.items():
        ax.scatter(x, y, marker="^", s=30, color=SEAFOOD, edgecolor="white", lw=0.6, zorder=7)
    # counterfactual SMR sites (not built)
    for n in CA["sites"]:
        s = I.SITES[n]
        if n == "Gladstone (test)":
            continue
        ax.scatter(s["lon"], s["lat"], marker="o", s=22, facecolor="white", edgecolor=SMR_COL, lw=1.2, zorder=7.2)
    # hubs
    for k, (h, d) in enumerate(used):
        _hub_diamond(ax, d["lon"], d["lat"], "ABCD"[k])
    # cities
    M.cities(ax, ["Perth", "Adelaide", "Melbourne", "Sydney", "Brisbane", "Hobart", "Canberra", "Port Hedland",
                  "Townsville", "Cairns", "Alice Springs", "Port Augusta", "Broome"])
    for n, dx, dy, ha in (("Darwin", -1.35, 0.0, "right"), ("Gladstone", 0.9, 0.25, "left")):
        x, y = M.CITIES[n][:2]
        ax.text(x + dx, y + dy, n, fontsize=5.9, fontweight="bold", ha=ha, va="center", zorder=9.5,
                path_effects=M.HALO_W)
    # names of seas and states
    M.sea_labels(ax, [("INDIAN\nOCEAN", (111.4, -21.5), {}), ("TIMOR SEA", (122.6, -11.0), {"size": 6.2}),
                      ("ARAFURA SEA", (139.0, -8.6), {"size": 6.2}), ("CORAL\nSEA", (154.8, -14.8), {}),
                      ("TASMAN\nSEA", (155.2, -37.0), {}), ("SOUTHERN OCEAN", (127.5, -41.8), {}),
                      ("Great Australian Bight", (130.2, -34.6), {"size": 6.0}),
                      ("Gulf of\nCarpentaria", (139.0, -14.4), {"size": 5.2})])
    M.state_labels(ax, [("WESTERN\nAUSTRALIA", (122.6, -25.6)), ("SOUTH\nAUSTRALIA", (137.6, -28.6)),
                        ("QUEENSLAND", (144.6, -24.9)), ("NEW SOUTH\nWALES", (145.4, -30.3))], size=5.6)
    M.state_labels(ax, [("NORTHERN\nTERRITORY", (131.4, -21.2))], size=4.8)
    # callouts for the irrigated zones (numbers as in Figure 3)
    lab = {"ord": (119.6, -13.6), "gilbert": (151.0, -18.0), "lagrange": (110.0, -16.2), "darwin": (127.6, -9.4),
           "mitchell": (147.6, -10.4), "fitzroy": (114.5, -12.5)}
    short = {"ord": "Ord Stage 3", "gilbert": "Gilbert–Flinders", "lagrange": "La Grange", "darwin": "Darwin catchments",
             "mitchell": "Mitchell", "fitzroy": "Fitzroy"}
    for z in chosen:
        d = A["zones"][z]
        M.callout(ax, (d["lon"], d["lat"]), lab[z], str(ZONE_ORDER.index(z) + 1), short[z], size=5.5)
    kel = sum(v for v in kc.values() if v >= 50)
    ax.text(152.6, -44.6, f"Kelp farms\n{kel:,.0f} km²", fontsize=5.3, style="italic", color=KELP_EC, ha="center",
            va="center", zorder=5)
    M.north_arrow(ax, 109.6, -45.0, size=1.7)
    M.scale_bar(ax, 112.0, -44.4, km=1000, step=250)
    # ---- panels
    lg, y = M.panel_box(fig, (0.712, 0.385, 0.283, 0.545), "Legend")
    rows = [("line", dict(c=BLUE_ERS, lw=2.3, casing=True), "Highway electrified with catenary"),
            ("line", dict(c=ROAD, lw=0.8), "Other freight highway (battery trucks)"),
            ("patch", dict(fc=HEMP_FC, ec=HEMP_EC, hatch="////"), "Irrigated hemp and bamboo\n(area to scale)"),
            ("marker", dict(m="v", c="#138a2e", ec="white", s=30), "Dam or river water source"),
            ("marker", dict(m="^", c="#138a2e", ec="white", s=30), "Aquifer bores"),
            ("arrow", dict(c=FLOW, ls=(0, (3, 2))), "Biocrude to hub; carbon\nblack returned to fields"),
            ("dash", dict(c="#6b6a66", lw=1.3, ls=(0, (4, 1.6))), "Natural-gas feed to pyrolysis"),
            ("marker", dict(m="D", c=HUB_RED, ec="white", s=40), "Pyrolysis H₂ and hydrotreating hub"),
            ("patch", dict(fc=BELT_FC, ec=BELT_EC, hatch="////"), "Grain belts: crop residues and\nfish-feed crops"),
            ("ellipse", dict(fc=KELP_FC, ec=KELP_EC), "Kelp farm (outline: zone not chosen)"),
            ("sun", {}, "Solar generation region"), ("turbine", {}, "Wind generation region"),
            ("marker", dict(m="^", c=SEAFOOD, ec="white", s=30), "Heat and seafood users"),
            ("marker", dict(m="o", c="white", ec=SMR_COL, s=22, lw=1.2), "SMR site examined as a\ncounterfactual (not built)"),
            ("marker", dict(m="o", c="white", ec="#111111", s=16, lw=0.9), "City or port")]
    _legend_rows(lg, y - 0.02, rows, dy=0.0445, size=5.2)
    hp, y = M.panel_box(fig, (0.712, 0.215, 0.283, 0.16), "Processing hubs")
    hr = []
    for k, (h, d) in enumerate(used):
        hr.append((f"{'ABCD'[k]}  {h}: biocrude {d['biocrude_twh']:.1f} TWh, H₂ {d['h2_twh']:.2f} TWh", "#1c1c1a", False, 0))
    M.text_rows(hp, y - 0.03, hr, size=5.2, dy=0.2)
    zp, y = M.panel_box(fig, (0.712, 0.005, 0.283, 0.20), "Irrigated zones (Figure 3)")
    zr = []
    for z in chosen:
        d = A["zones"][z]
        crops = " and ".join(c for c, a in d["crops"].items() if a > 1e-4)
        zr.append((f"{ZONE_ORDER.index(z) + 1}  {short[z]}: {d['area_mha'] * 1000:,.0f} kha {crops}, "
                   f"{d['water_km3'] * 1000:,.0f} GL", "#1c1c1a", False, 0))
    M.text_rows(zp, y - 0.03, zr, size=5.0, dy=0.15)
    # fleet summary under the title, inside the map's top-left water? keep in caption to avoid crowding
    save(fig, "Fig2_system_map")
    return dict(kelp_km2=kc, ers_twh=C["ers_twh"], ers_built=C["ers_built"],
                sites={n: dict(npv_bn=d["npv_bn"], breakeven_bn=CA["breakeven_module_bn"][n], lon=I.SITES[n]["lon"],
                               lat=I.SITES[n]["lat"], built=False) for n, d in CA["sites"].items()},
                corridors={c: dict(km=R["ers_corridors"][c]["km"], built=C["ers_built"].get(c, 0)) for c in geo.HIGHWAYS},
                irrigated={z: dict(area_kha=A["zones"][z]["area_mha"] * 1000, water_gl=A["zones"][z]["water_km3"] * 1000)
                           for z in chosen},
                hubs={h: dict(biocrude_twh=d["biocrude_twh"], h2_twh=d["h2_twh"]) for h, d in used})


def arid_map():
    C = L("central.json")
    A = C["agro"]
    import figures_v8 as F8
    fig = plt.figure(figsize=(7.4, 5.3))
    nm = sum(v for v in A["htgr_modules"].values())
    M.banner(fig, f"Irrigated fuel crops, water and processing in 2050: {A['total_area_mha'] * 1000:,.0f} kha, "
                  f"{A['fuel_twh']:.0f} TWh yr⁻¹ of diesel and jet", rect=(0.005, 0.938, 0.99, 0.056), size=9.5)
    ax = fig.add_axes([0.005, 0.175, 0.60, 0.755])
    ax.set_anchor("N")
    M.terrain(ax, (108.5, 155.5), (-42.0, -8.3))
    wc = {z: d["water_aud_m3"] for z, d in A["zones"].items()}
    cmap = plt.get_cmap("YlOrBr")
    vmax = max(wc.values())
    used = [(h, d) for h, d in A["hubs"].items() if d["biocrude_twh"] > 1e-6]
    for h, d in used:
        if h in F8.GAS_SRC:
            x, y = zip(*F8.GAS_SRC[h])
            ax.plot(x, y, color="#6b6a66", lw=1.3, ls=(0, (4, 1.6)), zorder=3)
    rows = []
    for i, z in enumerate(ZONE_ORDER, 1):
        d = A["zones"][z]
        ch = d["area_mha"] > 1e-4
        s_ = AG.SOURCE_PT[z]
        col = cmap(0.35 + 0.65 * wc[z] / vmax)
        ax.plot([s_[0], d["lon"]], [s_[1], d["lat"]], color=col if ch else "#7b7a75", lw=2.2 if ch else 1.0,
                ls="-" if ch else (0, (1.2, 1.6)), zorder=3.2, solid_capstyle="round")
        mk, mc, _ = F8.SRC_MARK[d["src"]]
        ax.scatter(*s_, marker=mk, s=36, color=mc if ch else "white", edgecolor=mc, lw=0.9, zorder=5)
        if ch:
            _zone_patch(ax, d["lon"], d["lat"], d["area_mha"])
            M.sun_marker(ax, d["lon"] + 1.15, d["lat"] + 1.0, s=26)
            hb = A["hubs"][AG.ZONE_HUB[z]]
            if abs(hb["lon"] - d["lon"]) + abs(hb["lat"] - d["lat"]) > 0.5:
                ax.add_patch(FancyArrowPatch((d["lon"], d["lat"]), (hb["lon"], hb["lat"]), arrowstyle="-|>",
                                             mutation_scale=8, color=FLOW, lw=1.0, ls=(0, (3, 2)),
                                             connectionstyle="arc3,rad=0.18", zorder=4))
        else:
            ax.add_patch(Rectangle((d["lon"] - 0.45, d["lat"] - 0.45 / M.ASPECT), 0.9, 0.9 / M.ASPECT, fc="white",
                                   ec=HEMP_EC, lw=0.8, zorder=6))
        bx, by = ARID_NUM[z]
        ax.annotate("", (d["lon"], d["lat"]), (bx, by), arrowprops=dict(arrowstyle="-", color=M.NAVY if ch else "#8a8984",
                                                                       lw=0.5, shrinkA=5, shrinkB=3), zorder=9)
        M.num_badge(ax, bx, by, str(i), size=5.2, fc=M.NAVY if ch else "#9a9993", r=0.6)
        if ch:
            crops = " and ".join(c for c, a in d["crops"].items() if a > 1e-4)
            rows.append((f"{i}  {d['name']}", M.NAVY, True, 0))
            rows.append((f"{d['area_mha'] * 1000:,.1f} kha {crops}; {d['water_km3'] * 1000:,.0f} GL yr⁻¹ at "
                         f"A${d['water_aud_m3']:.2f} m⁻³;\n{d.get('supply', d['src'])}, head {d['head_m']:.0f} m over "
                         f"{d['km']:.0f} km" + (f"; limit {d['water_cap_gl']:.0f} GL" if d.get("water_cap_gl") else ""),
                         "#2b2a27", False, 0.055))
        else:
            why = ("desalination excluded" if d["src"] in ("seawater", "brackish") else
                   "closed to new licences" if AG.ZONES[z].get("tier") == "excluded" else "")
            rows.append((f"{i}  {d['name'].split(' (')[0]}: not chosen, {why}; A${d['water_aud_m3']:.2f} m⁻³",
                         "#8a8984", False, 0))
    hub_rows = []
    for k, (h, d) in enumerate(used):
        lab = "ABCD"[k]
        _hub_diamond(ax, d["lon"], d["lat"], lab, s=130)
        M.sun_marker(ax, d["lon"] - 1.15, d["lat"] - 0.95, s=26)
        hub_rows.append((f"{lab}  {h} hub ({d['gas']} gas)", "#b02a26", True, 0))
        hub_rows.append((f"H₂ {d['h2_twh']:.2f} TWh yr⁻¹; carbon black {d['carbon_mt'] * 1000:,.0f} kt C yr⁻¹ to fields",
                         "#2b2a27", False, 0.055))
    M.cities(ax, ["Perth", "Adelaide", "Alice Springs", "Port Hedland", "Cairns", "Townsville"])
    M.sea_labels(ax, [("INDIAN\nOCEAN", (111.6, -35.0), {}), ("CORAL\nSEA", (152.2, -14.2), {}),
                      ("Great Australian Bight", (126.8, -37.6), {"size": 6.0}),
                      ("TIMOR SEA", (121.3, -11.0), {"size": 6.0}), ("ARAFURA SEA", (135.8, -8.9), {"size": 6.0})])
    M.state_labels(ax, [("WESTERN\nAUSTRALIA", (123.3, -24.5)), ("NORTHERN\nTERRITORY", (131.2, -20.5)),
                        ("QUEENSLAND", (145.0, -24.9)), ("SOUTH\nAUSTRALIA", (136.6, -28.4))], size=5.4)
    M.north_arrow(ax, 109.7, -41.5, size=1.6)
    M.scale_bar(ax, 112.2, -40.8, km=750, step=250)
    # panels
    zp, y = M.panel_box(fig, (0.613, 0.175, 0.382, 0.755), "Irrigation zones and hubs")
    y = M.text_rows(zp, y - 0.015, rows, size=4.85, dy=0.0275, x=0.025)
    M.text_rows(zp, y - 0.008, hub_rows, size=4.85, dy=0.0275, x=0.025)
    lg, y = M.panel_box(fig, (0.005, 0.005, 0.99, 0.16), "Legend")
    items = [("patch", dict(fc=HEMP_FC, ec=HEMP_EC, hatch="////"), "Irrigated hemp and bamboo (area to scale)"),
             ("patch", dict(fc="white", ec=HEMP_EC), "Candidate zone not chosen"),
             ("line", dict(c=cmap(0.8), lw=2.2), "Solar-pumped main with seasonal or buffer storage"),
             ("arrow", dict(c=FLOW, ls=(0, (3, 2))), "Biocrude to hub; carbon black returned"),
             ("sun", {}, "CSP heat: HTL (zone) and pyrolysis (hub)"),
             ("marker", dict(m="D", c=HUB_RED, ec="white", s=40), "Methane pyrolysis and hydrotreating hub"),
             ("dash", dict(c="#6b6a66", lw=1.3, ls=(0, (4, 1.6))), "Natural-gas feed to pyrolysis")]
    for k_, (mk, mc, lab_) in F8.SRC_MARK.items():
        items.append(("marker", dict(m=mk, c=mc, s=30), lab_))
    cols = [items[0:4], items[4:8], items[8:]]
    import matplotlib.transforms as mtransforms
    for j, col in enumerate(cols):
        sub = fig.add_axes([0.012 + j * 0.33, 0.01, 0.32, 0.125])
        sub.axis("off")
        _legend_rows(sub, 0.88, col, dy=0.25, size=5.3)
    save(fig, "Fig3_arid_land_system_map")
    return dict(zones=A["zones"], hubs=A["hubs"], htgr_modules=nm)
