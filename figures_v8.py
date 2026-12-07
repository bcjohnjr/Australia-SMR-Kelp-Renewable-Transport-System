"""v8 figures: arid-land fuel, water and nutrient map; process flow with nutrient and carbon balances; cost against
2025 and 2026 petroleum, emissions and heat technologies (CSP against reactors). No text is drawn on bars, lines or
markers: values sit beside bar ends and labels sit in open water or margins with leader lines."""
import layout  # noqa: F401
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, FancyArrowPatch, FancyBboxPatch
from matplotlib.lines import Line2D
import numpy as np

import agro as AG
import geo
import inputs as I
from figures import L, save, panel, SERIES, INK, INK2, MUTED, GRID, HALO, OUT

SRC_MARK = {"seawater": ("h", "#2a78d6", "Seawater reverse osmosis at the coast"),
            "brackish": ("p", "#6250d6", "Brackish-groundwater reverse osmosis"),
            "river": ("v", "#008300", "River or dam storage"),
            "groundwater": ("^", "#1baf7a", "Fresh aquifer bores")}
GAS_SRC = {"Darwin": [(128.6, -11.0), (130.84, -12.46)], "Karratha": [(115.4, -19.4), (116.85, -20.74)], "Port Bonython": [(140.2, -28.1), (139.0, -30.6), (137.98, -33.02)],
           "Gladstone": [(149.3, -26.6), (150.6, -25.0), (151.25, -23.85)]}
NUM_XY = {"fitzroy": (119.6, -14.4), "darwin": (128.6, -9.6), "mitchell": (139.2, -12.2), "ord": (126.6, -11.6), "lagrange": (118.6, -16.3), "pilbara": (113.0, -18.6), "carnarvon": (110.4, -24.0),
          "murchison": (110.4, -28.8), "ceduna": (131.0, -35.2), "spencer": (134.4, -37.6), "woomera": (140.6, -40.0),
          "alice": (135.6, -9.9), "gilbert": (139.6, -14.2)}
HUB_XY = {"Karratha": (114.2, -15.4), "Port Bonython": (139.4, -43.0), "Gladstone": (155.6, -21.8),
          "Darwin": (133.6, -9.4)}
ZONE_ORDER = ["ord", "gilbert", "lagrange", "fitzroy", "darwin", "mitchell", "pilbara", "carnarvon", "spencer", "ceduna",
              "alice", "woomera", "murchison"]


def _base(ax):
    ax.set_facecolor("#e6eef4")
    ax.add_patch(Polygon(geo.MAINLAND, closed=True, fc="#f7f6f2", ec="#7d7c77", lw=0.6, zorder=0.5))
    for pts in geo.ISLANDS.values():
        ax.add_patch(Polygon(pts, closed=True, fc="#f7f6f2", ec="#7d7c77", lw=0.6, zorder=0.5))
    for b in geo.STATE_BORDERS:
        x, y = zip(*b)
        ax.plot(x, y, color="#bdbcb6", lw=0.5, zorder=1.3)
    ax.set_xlim(107.5, 160.5)
    ax.set_ylim(-48.5, -8.5)
    ax.set_aspect(1 / math.cos(math.radians(28)))
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(True)
        sp.set_color(MUTED)


def fig_arid_map():
    C = L("central.json")
    A = C["agro"]
    fig = plt.figure(figsize=(7.4, 6.4))
    ax = fig.add_axes([0.0, 0.11, 0.62, 0.84])
    tx = fig.add_axes([0.63, 0.13, 0.37, 0.80])
    tx.axis("off")
    _base(ax)
    cmap = plt.get_cmap("YlOrBr")
    wc = {z: d["water_aud_m3"] for z, d in A["zones"].items()}
    vmax = max(wc.values())
    for h, pts in GAS_SRC.items():
        if A["hubs"][h]["biocrude_twh"] > 1e-6:
            x, y = zip(*pts)
            ax.plot(x, y, color="#7d7c77", lw=1.4, ls=(0, (4, 1.5)), zorder=2)
    lines = []
    for i, z in enumerate(ZONE_ORDER, 1):
        d = A["zones"][z]
        chosen = d["area_mha"] > 1e-4
        s_ = AG.SOURCE_PT[z]
        col = cmap(0.35 + 0.65 * wc[z] / vmax)
        ax.plot([s_[0], d["lon"]], [s_[1], d["lat"]], color=col if chosen else "#a9a8a3", lw=2.0 if chosen else 1.0,
                ls="-" if chosen else (0, (1.2, 1.6)), zorder=3, solid_capstyle="round")
        mk, mc, _ = SRC_MARK[d["src"]]
        ax.scatter(*s_, marker=mk, s=40, color=mc if chosen else "white", edgecolor=mc, lw=0.9, zorder=5)
        if chosen:
            ax.scatter(d["lon"], d["lat"], marker="s", s=30 + 260 * d["area_mha"], color="#8c6d1f", alpha=0.9,
                       edgecolor="white", lw=0.9, zorder=6)
            ax.scatter(d["lon"] + 1.0, d["lat"] + 1.0, marker="*", s=40, color=SERIES[3], edgecolor=INK, lw=0.4, zorder=6.5)
            hb = A["hubs"][AG.ZONE_HUB[z]]
            if (abs(hb["lon"] - d["lon"]) + abs(hb["lat"] - d["lat"])) > 0.5:
                ax.add_patch(FancyArrowPatch((d["lon"], d["lat"]), (hb["lon"], hb["lat"]), arrowstyle="-|>",
                                             mutation_scale=7, color="#8c6d1f", lw=0.9, ls=(0, (3, 2)),
                                             connectionstyle="arc3,rad=0.18", zorder=4))
        else:
            ax.scatter(d["lon"], d["lat"], marker="s", s=40, facecolor="white", edgecolor="#8c6d1f", lw=0.9, zorder=6)
        ax.annotate(str(i), (d["lon"], d["lat"]), NUM_XY[z], fontsize=6.6, fontweight="bold",
                    color=INK if chosen else MUTED, ha="center", va="center", zorder=8,
                    arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.45, shrinkA=3, shrinkB=3))
        if chosen:
            crops = ", ".join(c for c, a in d["crops"].items() if a > 1e-4)
            lines.append((f"{i}  {d['name']}", INK, True))
            lines.append((f"    {d['area_mha'] * 1000:,.1f} kha {crops}; {d['water_km3'] * 1000:,.0f} GL yr⁻¹ at A${d['water_aud_m3']:.2f} m⁻³;"
                          f"\n    {d.get('supply', d['src'])}, head {d['head_m']:.0f} m over {d['km']:.0f} km"
                          + (f"; limit {d['water_cap_gl']:.0f} GL" if d.get("water_cap_gl") else ""), INK2, False))
        else:
            why = (" (desalinated: excluded)" if d["src"] in ("seawater", "brackish") else
                   " (no new surface-water licences)" if AG.ZONES[z].get("tier") == "excluded" else "")
            lines.append((f"{i}  {d['name']}: not chosen{why}", MUTED, True))
            lines.append((f"    A${d['water_aud_m3']:.2f} m⁻³, head {d['head_m']:.0f} m over {d['km']:.0f} km", MUTED, False))
    used = [(h, d) for h, d in A["hubs"].items() if d["biocrude_twh"] > 1e-6]
    for k, (h, d) in enumerate(used):
        lab = "ABCD"[k]
        ax.scatter(d["lon"], d["lat"], marker="D", s=46, color=SERIES[7], edgecolor=INK, lw=0.7, zorder=7.5)
        ax.scatter(d["lon"] - 1.0, d["lat"] - 1.0, marker="*", s=40, color=SERIES[3], edgecolor=INK, lw=0.4, zorder=7.6)
        ax.annotate(lab, (d["lon"], d["lat"]), HUB_XY[h], fontsize=6.6, fontweight="bold", color=SERIES[7], ha="center",
                    va="center", zorder=8, arrowprops=dict(arrowstyle="-", color=SERIES[7], lw=0.45, shrinkA=3, shrinkB=3))
        lines.append((f"{lab}  {h} hub ({d['gas']} gas)", SERIES[7], True))
        lines.append((f"    H₂ {d['h2_twh']:.2f} TWh yr⁻¹; carbon black {d['carbon_mt'] * 1000:,.0f} kt C yr⁻¹ to fields", INK2, False))
    yy = 1.0
    for t, c, b in lines:
        tx.text(0.0, yy, t, fontsize=5.2, color=c, fontweight="bold" if b else "normal", va="top", transform=tx.transAxes,
                linespacing=1.1)
        yy -= 0.0235 * (t.count("\n") + 1) + (0.0 if b else 0.006)
    nm = sum(v for v in A["htgr_modules"].values())
    h = [Line2D([], [], marker="s", ls="", color="#8c6d1f", ms=7, label="Irrigated hemp and bamboo (area to scale)"),
         Line2D([], [], marker="s", ls="", mfc="white", mec="#8c6d1f", ms=6, label="Candidate zone not chosen"),
         Line2D([], [], color=cmap(0.8), lw=2.0, label="Solar-pumped main with seasonal or buffer storage"),
         Line2D([], [], color="#8c6d1f", lw=0.9, ls=(0, (3, 2)), label="Biocrude to hub; carbon black returned"),
         Line2D([], [], marker="*", ls="", color=SERIES[3], mec=INK, ms=8, label="CSP heat: HTL (zone), pyrolysis (hub)"),
         Line2D([], [], marker="D", ls="", color=SERIES[7], mec=INK, ms=6, label="Methane pyrolysis and hydrotreating"),
         Line2D([], [], color="#7d7c77", lw=1.4, ls=(0, (4, 1.5)), label="Natural-gas feed to pyrolysis")]
    for k, (mk, mc, lab) in SRC_MARK.items():
        h.append(Line2D([], [], marker=mk, ls="", color=mc, ms=6, label=lab))
    fig.legend(handles=h, loc="lower left", bbox_to_anchor=(0.0, 0.0), fontsize=5.8, ncol=3, frameon=True,
               framealpha=1.0, facecolor="white", edgecolor=GRID, borderpad=0.6, columnspacing=1.0)
    fig.suptitle(f"Irrigated fuel crops, water and nutrients in 2050: {A['total_area_mha'] * 1000:,.0f} kha, "
                 f"{A['fuel_twh']:.0f} TWh yr⁻¹ of diesel and jet; HTGR modules: {nm}", x=0.0, ha="left",
                 y=0.985, fontsize=7.8, fontweight="bold")
    save(fig, "Fig3_arid_land_system_map")
    return dict(zones=A["zones"], hubs=A["hubs"])


def _box(ax, xy, w, h, text, fc):
    ax.add_patch(FancyBboxPatch((xy[0], xy[1]), w, h, boxstyle="round,pad=0.02,rounding_size=0.03", fc=fc, ec=MUTED,
                                lw=0.6, zorder=2))
    ax.text(xy[0] + w / 2, xy[1] + h / 2, text, ha="center", va="center", fontsize=5.7, color=INK, zorder=3,
            linespacing=1.1)


def _arrow(ax, a, b, col=INK2, ls="-", rad=0.0):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=8, color=col, lw=0.9, ls=ls,
                                 connectionstyle=f"arc3,rad={rad}", zorder=1.5))


def fig_flow_nutrients():
    C = L("central.json")
    A = C["agro"]
    fig = plt.figure(figsize=(7.4, 7.2))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 1], hspace=0.3, wspace=0.62)
    ax = fig.add_subplot(gs[0, :])
    ax.axis("off")
    W = A["total_water_km3"]
    pump, desal = A["pumping_twh"], A["desal_twh"]
    hv = A["total_harvest_mt"]
    npk = A["npk"]
    car = A["carbon_mt"]
    ph = A["pyro_heat_twh"]
    blue, sand, green, red, grey = "#dceaf7", "#f6ecd2", "#dff2e7", "#f9e0d9", "#efeeea"
    G2 = "#1baf7a"
    _box(ax, (0.0, 3.9), 1.7, 1.0, f"River, dam and\naquifer water\n{W:.2f} km³ yr⁻¹" if desal <= 1e-3 else
         f"Sea, brackish,\nriver or aquifer\nwater {W:.2f} km³ yr⁻¹", blue)
    _box(ax, (2.0, 3.9), 1.8, 1.0, (f"Off-grid reverse osmosis\n{desal:.1f} TWh yr⁻¹;\n" if desal > 1e-3 else "No desalination\n(sweet spot);\n")
         + f"solar pumps\n{pump:.2f} TWh, {A['pv_gw_pumping']:.2f} GW PV", blue)
    _box(ax, (4.1, 3.9), 1.6, 1.0, f"Dams and buffer\nstorage {sum(z['reservoir_gl'] for z in A['zones'].values()):,.0f} GL;\ndrip lines", blue)
    _box(ax, (6.0, 3.9), 1.9, 1.0, f"Hemp and bamboo\n{A['total_area_mha'] * 1000:,.0f} kha,\n{hv:.2f} Mt dry yr⁻¹", green)
    _box(ax, (8.2, 3.9), 1.8, 1.0, f"HTL at the farm\nCSP heat ≤400 °C\nbiocrude {A['biocrude_twh']:.1f} TWh", sand)
    _box(ax, (0.0, 2.1), 1.9, 1.1, f"Make-up nutrients\nN {npk['N']['makeup_kt']:.0f} kt as green NH₃;\n"
                                    f"P {npk['P']['makeup_kt']:.1f}, K {npk['K']['makeup_kt']:.0f} kt bought", green)
    _box(ax, (2.2, 2.1), 2.3, 1.1, f"Fertigation: HTL aqueous\nphase, NH₃ and hydrochar\nN {npk['N']['recycled_kt']:.0f}, "
                                    f"P {npk['P']['recycled_kt']:.1f}, K {npk['K']['recycled_kt']:.0f} kt yr⁻¹", green)
    _box(ax, (4.9, 2.1), 2.4, 1.1, f"Carbon black to fields\n{car['pyrolysis_c'] * 1000:,.0f} kt C yr⁻¹\n"
                                    f"({A['carbon_soil_t_ha']:.2f} t ha⁻¹ yr⁻¹)", grey)
    _box(ax, (8.2, 2.1), 1.8, 1.1, f"Hydrotreating\n→ diesel and jet\n{A['fuel_twh']:.1f} TWh yr⁻¹", sand)
    _box(ax, (2.2, 0.2), 2.3, 1.1, f"Natural gas\n{A['gas_pj']:.0f} PJ yr⁻¹ (upstream\nand 1% leakage counted)", grey)
    _box(ax, (4.9, 0.2), 2.9, 1.1, f"Methane pyrolysis CH₄ → C + 2H₂\nH₂ {A['h2_twh']['pyrolysis']:.1f} TWh yr⁻¹; heat: CSP "
                                   f"{abs(ph['csp']):.2f},\nHTGR {abs(ph['htgr']):.2f}, electric {abs(ph['electric']):.2f} TWh", red)
    for a_, b_ in (((1.7, 4.4), (2.0, 4.4)), ((3.8, 4.4), (4.1, 4.4)), ((5.7, 4.4), (6.0, 4.4)), ((7.9, 4.4), (8.2, 4.4)),
                   ((9.1, 3.9), (9.1, 3.2)), ((4.5, 0.75), (4.9, 0.75)), ((7.8, 0.75), (8.9, 2.1))):
        _arrow(ax, a_, b_)
    _arrow(ax, (6.1, 1.3), (6.1, 2.1), col="#8c6d1f")
    _arrow(ax, (6.6, 3.2), (6.6, 3.9), col="#8c6d1f", ls=(0, (3, 2)))
    _arrow(ax, (8.3, 3.9), (4.4, 3.2), col=G2, ls=(0, (3, 2)))
    _arrow(ax, (1.9, 2.65), (2.2, 2.65), col=G2, ls=(0, (3, 2)))
    _arrow(ax, (3.0, 3.2), (6.05, 3.9), col=G2, ls=(0, (3, 2)))
    ax.set_xlim(-0.05, 10.1)
    ax.set_ylim(0.1, 5.0)
    panel(ax, "a", "Water to fields to fuel; nutrients and carbon back to the fields")
    # b nutrient balance
    ax = fig.add_subplot(gs[1, 0])
    xs = np.arange(3)
    w = 0.34
    for i, n in enumerate("NPK"):
        d = npk[n]
        ax.bar(i - w / 2 - 0.02, d["removal_kt"], w, color=SERIES[2], edgecolor="white", lw=0.8)
        ax.bar(i - w / 2 - 0.02, d["losses_kt"], w, bottom=d["removal_kt"], color=SERIES[3], edgecolor="white", lw=0.8)
        ax.bar(i + w / 2 + 0.02, d["recycled_kt"], w, color=SERIES[0], edgecolor="white", lw=0.8)
        ax.bar(i + w / 2 + 0.02, d["makeup_kt"], w, bottom=d["recycled_kt"], color=SERIES[6], edgecolor="white", lw=0.8)
        top = d["removal_kt"] + d["losses_kt"]
        ax.text(i, top * 1.04 + 0.3, f"{top:.1f} = {d['recycled_kt'] + d['makeup_kt']:.1f}", ha="center",
                fontsize=6.0, color=INK2)
    ax.set_xticks(xs, ["Nitrogen", "Phosphorus", "Potassium"])
    ax.set_ylabel("kt yr⁻¹ (left bar: need; right bar: supply)")
    ax.set_ylim(0, max(npk[n]["removal_kt"] + npk[n]["losses_kt"] for n in "NPK") * 1.22)
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    hh = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (SERIES[2], SERIES[3], SERIES[0], SERIES[6])]
    ax.legend(hh, ["Taken up by crops", "Field losses", "Recycled from HTL", "Make-up"], fontsize=5.8,
              loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2)
    panel(ax, "b", "Nutrients balance: need = supply")
    # c carbon
    ax = fig.add_subplot(gs[1, 1])
    cdr = A["cdr_mt"]
    em = A["emissions_mt"]
    items = [("Fossil carbon kept solid\n(carbon black; not a removal)", -A["fossil_carbon_retained_mt_co2"], "#b9b8b2"),
             ("Potential durable removal\n(stable hydrochar)", -cdr["hydrochar"], SERIES[5]),
             ("Gas upstream", em["gas_upstream"], SERIES[1]), ("Gas leakage (1%)", em["gas_leakage"], SERIES[7]),
             ("Fertiliser N₂O", em["n2o"], SERIES[3]), ("P and K mining", em["pk_mining"], SERIES[4])]
    if em.get("offgrid_pv", 0) + em.get("offgrid_battery", 0) > 1e-3:
        items.append(("Off-grid PV and batteries", em["offgrid_pv"] + em["offgrid_battery"], SERIES[0]))
    y = np.arange(len(items))
    ax.barh(y, [v for _, v, _ in items], color=[c for _, _, c in items], height=0.6)
    for yi, (_, v, _) in zip(y, items):
        ax.text(v + (0.06 if v >= 0 else -0.06), yi, f"{v:+.2f}", va="center", ha="left" if v >= 0 else "right",
                fontsize=6.0, color=INK2)
    ax.set_yticks(y, [n for n, _, _ in items], fontsize=6.0)
    ax.axvline(0, color=MUTED, lw=0.6)
    lo = min(v for _, v, _ in items)
    ax.set_xlim(lo * 1.45, max(0.6, max(v for _, v, _ in items) * 2.2))
    ax.set_xlabel("Mt CO₂e yr⁻¹ (negative: kept solid)")
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    panel(ax, "c", "Chain emissions and carbon kept solid")
    save(fig, "Fig5_flow_nutrients_carbon")
    return dict(npk=npk, carbon=car, cdr=cdr, emissions=em)


def fig_cost_co2():
    C = L("central.json")
    REC = L("reconciled.json")
    R = L("scenarios.json")
    A = C["agro"]
    V = R.get("v8", {})
    fig = plt.figure(figsize=(7.4, 6.6))
    gs = fig.add_gridspec(2, 2, hspace=0.6, wspace=0.55)
    # a annual cost vs petroleum
    ax = fig.add_subplot(gs[0, 0])
    fc = C["fossil_cost_bn"]
    b26 = I.BRENT_2026
    bars = [("This system\n(hourly-verified)", REC["reconciled_cost_bn"], SERIES[2]),
            ("This system\n(annual model)", C["objective_bn"], "#8fd6b8"),
            (f"Petroleum 2025\n(Brent US${I.BRENT_USD_BBL['avg2025']:.0f})", fc["avg2025"], MUTED),
            (f"Petroleum 2026 avg\n(US${b26['avg2026']:.0f})", fc["avg2026"], SERIES[1]),
            (f"Petroleum Oct 2026\npeak (US${b26['peak2026']:.0f})", fc["oct2026"], SERIES[7])]
    y = np.arange(len(bars))[::-1]
    ax.barh(y, [v for _, v, _ in bars], color=[c for _, _, c in bars], height=0.6)
    MCs = L("montecarlo.json")["summary"]
    lo_, hi_ = MCs.get("reconciled_p5"), MCs.get("reconciled_p95")
    for yi, (n_, v, _) in zip(y, bars):
        if n_.startswith("This system\n(hourly") and lo_:
            ax.plot([lo_, hi_], [yi + 0.42, yi + 0.42], color=INK2, lw=0.9)
            for xx in (lo_, hi_):
                ax.plot([xx, xx], [yi + 0.34, yi + 0.5], color=INK2, lw=0.9)
            ax.text(max(v, hi_) + 1.5, yi, f"{v:.1f} (5–95%: {lo_:.0f}–{hi_:.0f})", va="center", fontsize=6.0, color=INK2)
        else:
            ax.text(v + 1.5, yi, f"{v:.1f}", va="center", fontsize=6.2, color=INK2)
    ax.set_yticks(y, [n.replace("\n", " ") if n.startswith("Petroleum") else n for n, _, _ in bars], fontsize=5.8)
    ax.set_xlabel("AUD bn yr⁻¹, before GST and excise")
    ax.set_xlim(0, max(v for _, v, _ in bars) * 1.35)
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    panel(ax, "a", "Annual cost against petroleum")
    # b per litre
    ax = fig.add_subplot(gs[0, 1])
    sh = C["shadow_aud_mwh"]
    el = sh.get("el_direct", 93.0)
    h2 = AG.pyro_h2_cost(A["params"]["gas_aud_gj"], el)
    ks = [k for k, a in A["area_mha"].items() if a > 1e-4]
    costs = [AG.crop_fuel_cost(*k.split("|"), el, h2) for k in ks]
    wts = [A["harvest_mt"][k] for k in ks]
    avg = sum(c * w for c, w in zip(costs, wts)) / sum(wts)
    lpk = I.KWH_PER_L["diesel"] / 1000
    ljk = I.KWH_PER_L["jet"] / 1000
    d25, d26p = I.pretax_aud_mwh("diesel", "avg2025"), I.pretax_aud_mwh("diesel", "oct2026")
    j25, j26p = I.pretax_aud_mwh("jet", "avg2025"), I.pretax_aud_mwh("jet", "oct2026")
    t = (b26["avg2026"] - I.BRENT_USD_BBL["avg2025"]) / (I.BRENT_USD_BBL["oct2026"] - I.BRENT_USD_BBL["avg2025"])
    d26, j26 = d25 + t * (d26p - d25), j25 + t * (j26p - j25)
    rows = [("Arid-land HTL diesel/jet\n(mean; line: zone range)", avg * lpk, (min(costs) * lpk, max(costs) * lpk), SERIES[2]),
            ("Diesel 2025", d25 * lpk, None, MUTED), ("Diesel 2026 avg", d26 * lpk, None, SERIES[1]),
            ("Diesel Oct 2026", d26p * lpk, None, SERIES[7]),
            ("Jet 2025", j25 * ljk, None, MUTED), ("Jet 2026 avg", j26 * ljk, None, SERIES[1]),
            ("Jet Oct 2026", j26p * ljk, None, SERIES[7])]
    y = np.arange(len(rows))[::-1]
    for yi, (n, lo, hi, c) in zip(y, rows):
        ax.barh(yi, lo, color=c, height=0.6)
        if hi is None:
            ax.text(lo + 0.04, yi, f"{lo:.2f}", va="center", fontsize=6.0, color=INK2)
        else:
            ax.plot([hi[0], hi[1]], [yi + 0.42, yi + 0.42], color=INK2, lw=0.9)
            ax.plot([hi[0], hi[0]], [yi + 0.34, yi + 0.5], color=INK2, lw=0.9)
            ax.plot([hi[1], hi[1]], [yi + 0.34, yi + 0.5], color=INK2, lw=0.9)
            ax.text(max(lo, hi[1]) + 0.06, yi, f"{lo:.2f} ({hi[0]:.2f}–{hi[1]:.2f})", va="center", fontsize=6.0, color=INK2)
    ax.set_yticks(y, [r[0] for r in rows], fontsize=5.8)
    ax.set_xlabel("AUD per litre, before GST and excise")
    ax.set_xlim(0, max(max(r[1], (r[2] or (0, 0))[1]) for r in rows) * 1.45)
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    panel(ax, "b", "Fuel cost per litre")
    # c emissions
    ax = fig.add_subplot(gs[1, 0])
    f0 = C["fossil_wtw_mt"]
    res = REC["residual_wtw_mt"]
    net = res - A["cdr_total_mt"]
    bars = [("Petroleum\n(well to wheel)", f0, MUTED), ("This system\n(life cycle)", res, SERIES[1]),
            ("Less potential\nbiochar removal", net, SERIES[2])]
    x = np.arange(3)
    ax.bar(x, [v for _, v, _ in bars], color=[c for _, _, c in bars], width=0.6)
    for xi, (_, v, _) in zip(x, bars):
        ax.text(xi, v + 4, f"{v:.1f}", ha="center", fontsize=6.2, color=INK2)
    ax.set_xticks(x, [n for n, _, _ in bars], fontsize=6.0)
    ax.set_ylabel("Mt CO₂e yr⁻¹")
    ax.set_ylim(0, f0 * 1.15)
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    panel(ax, "c", f"Emissions fall {100 * (1 - res / f0):.1f}%")
    # d heat technologies
    ax = fig.add_subplot(gs[1, 1])
    cc = A["costs_aud_mwh"]
    csp = [v for k, v in cc["csp_heat"].items() if v and k != "HUB"]
    flex = sh.get("el_flex_solar", 60.0)
    rows = [("CSP heat, molten salt\n(≤565 °C, by region)", min(csp), max(csp), SERIES[3]),
            ("Heat pump (≤150 °C)", 12.0 + el / 2.8, None, SERIES[0]),
            ("HTGR heat (≤750 °C)", cc["htgr_heat"], None, SERIES[6]),
            ("Light-water SMR steam\n(≤290 °C)", AG.smr_heat_aud_mwh(), None, SERIES[4]),
            ("Thermal storage on PV", 18.0 + flex / 0.95, None, SERIES[5]),
            ("Electric heating (any °C)", 4.0 + el, None, SERIES[7])]
    y = np.arange(len(rows))[::-1]
    for yi, (n, lo, hi, c) in zip(y, rows):
        if hi is None:
            ax.barh(yi, lo, color=c, height=0.6)
            ax.text(lo + 2, yi, f"{lo:.0f}", va="center", fontsize=6.0, color=INK2)
        else:
            ax.barh(yi, hi - lo, left=lo, color=c, height=0.6)
            ax.text(hi + 2, yi, f"{lo:.0f}–{hi:.0f}", va="center", fontsize=6.0, color=INK2)
    ax.set_yticks(y, [r[0] for r in rows], fontsize=5.8)
    ax.set_xlabel("AUD per MWh of heat (2050)")
    ax.set_xlim(0, max(max(r[1], r[2] or 0) for r in rows) * 1.25)
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    panel(ax, "d", "Process heat: solar thermal against reactors")
    save(fig, "Fig7_cost_emissions_heat")
    return dict(annual=bars, crop_fuel_aud_mwh=dict(lo=min(costs), hi=max(costs), mean=avg), pyro_h2_aud_mwh=h2,
                fossil_aud_l=dict(diesel_2025=d25 * lpk, diesel_2026=d26 * lpk, diesel_oct2026=d26p * lpk,
                                  jet_2025=j25 * ljk, jet_2026=j26 * ljk, jet_oct2026=j26p * ljk),
                heat_aud_mwh={r[0]: (r[1], r[2]) for r in rows})


def fig_supply_curve():
    """Liquid-fuel supply curve of the irrigation options and the system response to a cap on their cost."""
    R = L("scenarios.json")["v8"]
    C = L("central.json")
    BF = L("biofuel_costs.json")
    sc = R["supply_curve"]
    best = {}
    for r in sc:                                         # cheapest crop per zone
        if r["zone"] not in best:
            best[r["zone"]] = r
    rows = sorted(best.values(), key=lambda r: r["aud_l"])
    fig = plt.figure(figsize=(9.6, 3.7))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.25, 0.85, 1.0], wspace=0.42)
    order = {z: i for i, z in enumerate(ZONE_ORDER, 1)}
    ft = BF["pathways"]["Fischer-Tropsch electrofuel (air-captured CO2)"]["aud_l_diesel_eq"]["2050"]
    fl = L("source_data/Fig7.json")["fossil_aud_l"] if (OUT / "source_data" / "Fig7.json").exists() else {}
    refs = [("e-Fischer–Tropsch 2050", ft, SERIES[6])] + [(lab, fl[k], col) for lab, k, col in
            (("diesel Oct 2026", "diesel_oct2026", SERIES[7]), ("diesel 2026 avg", "diesel_2026", SERIES[1]),
             ("diesel 2025", "diesel_2025", MUTED)) if k in fl]

    def draw(ax, rows_, min_label_w):
        x0 = 0.0
        ticks, labs = [], []
        for r in rows_:
            w = r["twh_max"]
            col = SERIES[2] if r["src"] in ("river", "groundwater") else (SERIES[4] if r["src"] == "brackish" else SERIES[1])
            closed = AG.ZONES[r["zone"]].get("tier") == "excluded"
            ax.bar(x0, r["aud_l"], width=w, align="edge", color="white" if closed else col,
                   edgecolor=col if closed else "white", lw=0.8, hatch="////" if closed else None, zorder=3)
            if w >= min_label_w:
                ticks.append(x0 + w / 2)
                labs.append(str(order[r["zone"]]))
            x0 += w
        for lab, v, col in refs:
            ax.axhline(v, color=col, lw=0.9, ls=(0, (3, 2)), zorder=4)
        ax.set_xlim(0, x0)
        top = ax.secondary_xaxis("top")
        top.set_xticks(ticks)
        top.set_xticklabels(labs, fontsize=6.0, color=INK2)
        top.tick_params(length=2, pad=1)
        ax.grid(axis="y", color=GRID, lw=0.6, zorder=0)
        ax.set_axisbelow(True)
        return x0

    ax = fig.add_subplot(gs[0, 0])
    draw(ax, rows, 5.0)
    ax.set_ylim(0, max(r["aud_l"] for r in rows) * 1.5)
    ax.set_xlabel("Cumulative diesel and jet, TWh yr⁻¹ (zone limits)")
    ax.set_ylabel("AUD per litre before tax")
    rh = [Line2D([], [], color=col, lw=0.9, ls=(0, (3, 2)), label=f"{lab}: {v:.2f}") for lab, v, col in refs]
    hh = [plt.Rectangle((0, 0), 1, 1, color=SERIES[2], label="River, dam or aquifer water"),
          plt.Rectangle((0, 0), 1, 1, facecolor="white", edgecolor=SERIES[2], hatch="////",
                        label="Closed to new licences (Fitzroy)"),
          plt.Rectangle((0, 0), 1, 1, color=SERIES[4], label="Desalinated brackish water"),
          plt.Rectangle((0, 0), 1, 1, color=SERIES[1], label="Desalinated seawater")] + rh
    ax.legend(handles=hh, fontsize=5.4, loc="upper left", ncol=2, columnspacing=0.8, framealpha=1.0)
    panel(ax, "a", "Supply curve (top: zones in Fig. 3)")
    ax = fig.add_subplot(gs[0, 1])
    cheap = [r for r in rows if r["aud_l"] < 3.3]
    draw(ax, cheap, 0.0)
    ax.set_ylim(0, 3.6)
    ax.set_xlabel("Cumulative diesel and jet, TWh yr⁻¹")
    ax.set_ylabel("AUD per litre before tax")
    panel(ax, "b", "Fresh-water tier (zoom)")
    ax = fig.add_subplot(gs[0, 2])
    sw = R["fuel_cost_cap_sweep"]
    ks = [k for k in sw if k != "none"]
    xs = [float(k) for k in ks]
    none = R["no_arid_crops"]["cost_bn"]
    sav = [none - sw[k]["cost_bn"] for k in ks]
    ar = [sw[k]["crop_area_mha"] * 1000 for k in ks]
    ax.plot(xs, sav, color=SERIES[0], marker="o", ms=3.5, lw=1.2)
    ax.set_xlabel("Cap on crop-fuel cost, AUD per litre")
    ax.set_ylabel("System saving, AUD bn yr⁻¹", color=SERIES[0])
    ax2 = ax.twinx()
    ax2.plot(xs, ar, color=SERIES[3], marker="s", ms=3.0, lw=1.0, ls=(0, (3, 1.5)))
    ax2.set_ylabel("Irrigated area, kha", color=SERIES[3])
    ax2.spines["right"].set_visible(True)
    open_fresh = [r["aud_l"] for r in rows if r["src"] in ("river", "groundwater")
                  and AG.ZONES[r["zone"]].get("tier") != "excluded"]
    desal_min = min(r["aud_l"] for r in rows if r["src"] in ("seawater", "brackish"))
    ax.axvspan(max(open_fresh), desal_min, color=SERIES[2], alpha=0.12, lw=0)
    ax.set_ylim(0, max(sav) * 1.3)
    ax2.set_ylim(0, max(ar) * 1.3)
    ax.legend(handles=[Line2D([], [], color=SERIES[0], marker="o", ms=3.5, label="saving"),
                       Line2D([], [], color=SERIES[3], marker="s", ms=3, ls=(0, (3, 1.5)), label="area"),
                       plt.Rectangle((0, 0), 1, 1, color=SERIES[2], alpha=0.12, label="sweet spot: no desalination")],
              fontsize=5.6, loc="upper left")
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    panel(ax, "c", "Saving against the cost cap")
    save(fig, "Fig4_supply_curve_sweet_spot")
    return dict(supply_curve=rows, cap_sweep={k: dict(cap=float(k), saving_bn=none - sw[k]["cost_bn"],
                                                         area_kha=sw[k]["crop_area_mha"] * 1000) for k in ks},
                efuel_ft_aud_l=ft)


def all_v8():
    cost = fig_cost_co2()
    import json as _j
    (OUT / "source_data").mkdir(exist_ok=True)
    _j.dump(cost, open(OUT / "source_data" / "Fig7.json", "w"), default=float)
    import maps_v12
    return {"Fig3_arid": maps_v12.arid_map(), "Fig4_supply": fig_supply_curve(), "Fig5_flow": fig_flow_nutrients(),
            "Fig7_cost": cost}


if __name__ == "__main__":
    all_v8()
