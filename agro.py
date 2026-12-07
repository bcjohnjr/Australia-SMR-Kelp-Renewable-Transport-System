"""Irrigated arid-land hemp and bamboo, hydrothermal liquefaction (HTL), methane pyrolysis, HTGR and concentrated
solar thermal (CSP) heat, and the nutrient and carbon balances that tie them together (added in v8).

Chain modelled (all annual, 2050, AUD 2025):

  desalinated seawater, brackish groundwater or river water
      -> solar-powered pumping (dedicated PV, no battery) along a pipeline with a reservoir that buffers
         night-time and seasonal demand -> drip-irrigated hemp or bamboo on candidate arid zones
      -> HTL at the farm zone (heat from CSP, HTGR, SMR steam, heat pumps or electric boilers in the zone's pool)
      -> biocrude hydrotreated to diesel and jet with hydrogen from methane pyrolysis of natural gas
         (process heat from CSP below 565 C, HTGR below 750 C, electric heating above) or from electrolysis
      -> pyrolysis carbon (carbon black) and HTL hydrochar spread on the irrigated fields; HTL aqueous phase and
         hydrotreater ammonia returned as fertigation; make-up nitrogen as green ammonia, make-up P and K bought.

Every zone's water cost is head x distance: desalination (if any) + pumping energy for static head and pipe
friction + pipeline and pump capital + reservoir + brine disposal. The optimiser chooses zones and crops by cost
against every other fuel pathway in optimise.py ("let cost decide"). All parameters are screening values with the
sources listed in PARAM_SOURCES (Supplementary Table S14).
"""
import layout  # noqa: F401
import json
import math
from pathlib import Path

import inputs as I


def CRF(r, n):
    return r / (1 - (1 + r) ** -n)


R = 0.04

# --------------------------------------------------------------------------------------------- candidate zones
# lon, lat, heat pool, water source, pipeline km, static head m, effective rain m/yr, area cap Mha, climate, water charge
# AUD/m3 and, where a statutory plan limits it, the water available (GL/yr). Caps: Ord expansion of about 15,400 ha in the
# short term with more possible (WA Government; 905 GL/yr allocation limit across the Ord plan), 30 kha used; Gilbert
# large instream dams could support 20,000-30,000 ha in 85% of years (CSIRO FGARA), 25 kha used; La Grange allocation
# limit 50 GL/yr with about 6.7 GL in use, 43 GL used; Ti Tree southern aquifer sustainable yield about 7.3 GL/yr, 5 GL
# used. Seawater zones are capped by suitable land only (screening).
ZONES = {
    "ord":       dict(name="Ord River Stage 3 (Kununurra)", lon=128.75, lat=-15.55, pool="WA", src="river",
                      km=40, head=25, rain=0.35, cap=0.03, tropical=True, charge=0.03, water_cap_gl=None, fresh=dict(supply="dam", reliability=1.0, conveyance=0.10, pan_mm=2800), tier="current", status="Existing scheme (Lake Argyle); the 905 GL/yr Ord allocation limit covers the whole scheme; Stage 3 (Keep River plains) under a full federal EIS"),
    "gilbert":   dict(name="Gilbert-Flinders (new dams)", lon=142.6, lat=-18.6, pool="INLAND", src="river",
                      km=30, head=30, rain=0.35, cap=0.025, tropical=True, charge=0.30, water_cap_gl=None, fresh=dict(supply="dam", reliability=0.925, conveyance=0.10, pan_mm=2600), tier="current", status="Gulf water plan general reserve; further releases only after the plan review and regional assessment (new plan due 2027-28)"),
    "lagrange":  dict(name="La Grange aquifer (Broome)", lon=121.9, lat=-18.75, pool="WA", src="groundwater",
                      km=10, head=50, rain=0.20, cap=0.02, tropical=True, charge=0.05, water_cap_gl=43.0, fresh=dict(supply="groundwater", reliability=1.0, conveyance=0.02, pan_mm=2900), tier="current", status="La Grange groundwater allocation limit 50 GL/yr, about 6.7 GL in use"),
    "pilbara":   dict(name="Pilbara coast (Karratha)", lon=117.2, lat=-21.0, pool="WA", src="seawater",
                      km=25, head=30, rain=0.10, cap=0.30, tropical=True, charge=0.0),
    "carnarvon": dict(name="Gascoyne (Carnarvon)", lon=114.0, lat=-24.6, pool="WA", src="seawater",
                      km=15, head=15, rain=0.05, cap=0.10, tropical=True, charge=0.0),
    "spencer":   dict(name="Upper Spencer Gulf (Port Augusta)", lon=137.5, lat=-32.3, pool="SA", src="seawater",
                      km=20, head=50, rain=0.10, cap=0.30, tropical=False, charge=0.0),
    "ceduna":    dict(name="Far West Coast SA (Ceduna)", lon=133.9, lat=-31.8, pool="SA", src="seawater",
                      km=40, head=60, rain=0.12, cap=0.40, tropical=False, charge=0.0),
    "alice":     dict(name="Ti Tree basin (Alice Springs)", lon=133.4, lat=-22.2, pool="INLAND", src="brackish",
                      km=20, head=90, rain=0.12, cap=0.05, tropical=False, charge=0.0, water_cap_gl=5.0),
    "woomera":   dict(name="Arcoona plateau (Woomera)", lon=136.6, lat=-31.1, pool="SA", src="seawater",
                      km=180, head=160, rain=0.08, cap=1.0, tropical=False, charge=0.0),
    # v9: northern catchments assessed by CSIRO NAWRA (2018): Fitzroy WA water harvesting into ringtanks (160,000 ha of
    # one dry-season crop, up to 1700 GL), Darwin catchments (90,000 ha, two dams releasing 436 GL), Mitchell (four dams,
    # 2800 GL, 140,000 ha year-round). Dry-season zones grow hemp only and get no help from rain.
    "fitzroy":   dict(name="Fitzroy WA (water harvesting)", lon=124.6, lat=-17.9, pool="WA", src="river",
                      km=20, head=20, rain=0.0, cap=0.16, tropical=True, charge=0.25, water_cap_gl=1700.0, dry_season=True, fresh=dict(supply="harvest", reliability=0.925, conveyance=0.02, pan_mm=3000), tier="excluded", status="WA policy (Oct 2023) and draft Fitzroy-Derby plan (Apr 2026): no new surface-water licences"),
    "darwin":    dict(name="Darwin catchments (dams)", lon=131.3, lat=-13.0, pool="INLAND", src="river",
                      km=25, head=25, rain=0.0, cap=0.09, tropical=True, charge=0.35, water_cap_gl=436.0, dry_season=True, fresh=dict(supply="dam", reliability=0.925, conveyance=0.10, pan_mm=2500), tier="prospective", status="Two new instream dams identified by NAWRA; would need new NT water allocation planning"),
    "mitchell":  dict(name="Mitchell QLD (dams)", lon=142.6, lat=-16.0, pool="INLAND", src="river",
                      km=25, head=30, rain=0.99, cap=0.14, tropical=True, charge=0.30, water_cap_gl=2800.0, fresh=dict(supply="dam", reliability=0.925, conveyance=0.10, pan_mm=2500), tier="prospective", status="Mitchell water plan: 70 GL of unallocated reserves; release of the 55 GL general reserve initiated (not a licence); NAWRA dams need a new plan"),
    "murchison": dict(name="Murchison (Meekatharra)", lon=118.5, lat=-26.6, pool="WA", src="seawater",
                      km=480, head=520, rain=0.10, cap=1.0, tropical=False, charge=0.0),
}

# coast intake / water source point for each zone (pipeline start) and the hydrotreating hub its biocrude goes to
SOURCE_PT = {"fitzroy": (124.9, -18.15), "darwin": (131.1, -12.7), "mitchell": (143.0, -16.3), "ord": (128.70, -16.15), "gilbert": (143.0, -18.9), "lagrange": (121.8, -18.55), "pilbara": (116.85, -20.68),
             "carnarvon": (113.65, -24.88), "spencer": (137.77, -32.50), "ceduna": (133.67, -32.12),
             "alice": (133.3, -22.05), "woomera": (137.77, -32.50), "murchison": (114.60, -28.77)}
HUBS = {"Karratha": dict(lon=116.85, lat=-20.74, gas="North West Shelf"),
        "Port Bonython": dict(lon=137.98, lat=-33.02, gas="Moomba pipeline"),
        "Gladstone": dict(lon=151.25, lat=-23.85, gas="Surat-Bowen basins"),
        "Darwin": dict(lon=130.84, lat=-12.46, gas="Ichthys and Bayu-Undan")}
ZONE_HUB = {"fitzroy": "Karratha", "darwin": "Darwin", "mitchell": "Gladstone", "ord": "Darwin", "lagrange": "Karratha", "pilbara": "Karratha", "carnarvon": "Karratha",
            "murchison": "Karratha", "spencer": "Port Bonython", "ceduna": "Port Bonython", "woomera": "Port Bonython",
            "alice": "Port Bonython", "gilbert": "Gladstone"}

# --------------------------------------------------------------------------------------------- crops
# yield odt/ha/yr; gross irrigation m3/ha/yr with zero rain (drip, 90% efficient); share of effective rain used;
# growing cost AUD/ha/yr (establishment amortised, drip system, seed or rhizomes, harvest, baling, haul to HTL,
# pastoral-lease rent); nutrient removal kg/odt (N, P, K)
CROPS = {
    "hemp":   dict(yield_trop=14.0, yield_temp=12.0, water=7500.0, rain_use=0.5, cost=1700.0, npk=(10.0, 1.8, 14.0)),
    "bamboo": dict(yield_trop=25.0, yield_temp=12.0, water=17000.0, rain_use=0.8, cost=1900.0, npk=(5.5, 0.9, 9.0)),
}

# --------------------------------------------------------------------------------------------- water supply
WATER = dict(
    swro_capex_m3d=3000.0, swro_life=25, swro_om_m3=0.20, swro_kwh=3.5, swro_recovery=0.45,
    bwro_capex_m3d=1200.0, bwro_om_m3=0.10, bwro_kwh=1.5, bwro_recovery=0.75, brine_pond_m3=0.25,
    outfall_m3=0.05, desal_cf=0.92, desal_el_aud_mwh=90.0,          # 24 h operation on PV + battery or grid
    pv_aud_mwh=None,                                                # computed from GenCost PV, CF below
    pv_cf=0.30, pump_capex_kw=1200.0, pump_life=20, pump_eff=0.78,
    friction_m_km=1.0, pipe_capex_m_km=4.0e6, pipe_flow_m3_yr=95e6, pipe_life=50, pipe_om=0.01,
    distribution_km=25.0, reservoir_days=60.0, reservoir_capex_m3=2.5, reservoir_life=50,
    evaporation_loss=0.06)

# --------------------------------------------------------------------------------------------- conversion
HTL_CROP = dict(lhv_mwh=4.86, biocrude_mwh=3.40, h2_mwh=0.55, fuel_mwh=3.55, jet_max=0.5, ch4_mwh=0.10,
                heat_mwh=0.55, el_mwh=0.20, conv_aud_odt=150.0, char_t=0.12, char_c=0.55, char_stable=0.5,
                # fraction of feed nutrient (N, P, K) recovered to the field via the aqueous phase, hydrotreater
                # ammonia and spread hydrochar, after handling losses
                recover=(0.70, 0.75, 0.85))
FIELD_EFF = (0.65, 0.85, 0.85)          # share of applied N, P, K taken up; the rest is lost (N2O, leaching, fixation)

PYRO = dict(h2_per_ch4=0.603, heat_mwh=0.30, heat_split=(0.35, 0.25, 0.40), el_aux=0.03, nonenergy_aud=22.0,
            c_mt_per_twh=0.0895, soil_aud_t=25.0, store_aud_t=120.0, soil_max_t_ha=5.0, el_heat_eff=0.98)
GAS = dict(aud_gj=12.0, upstream_kg_gj=5.0, leak=0.01, gwp_fossil=29.8)
H2E = dict(el_per_h2=1.45, storage_aud=10.0)
FERT = dict(n_twh_per_kt=0.00628, n_handling_aud_m_kt=0.3, p_aud_m_kt=4.0, k_aud_m_kt=1.0,
            n2o_t_per_t_n=5.0, p_t_per_t=2.0, k_t_per_t=0.5)

# --------------------------------------------------------------------------------------------- heat technologies
CSP_CF = {"SA": 0.55, "WA": 0.58, "INLAND": 0.62, "VIC": 0.45, "SE": 0.52, "TAS": 0.0, "HUB": 0.55}
CSP = dict(capex_kwe={2025: 6493.0, 2050: 5376.0}, thermal_share=0.70, pb_eff=0.42, fom_frac=0.025, life=30,
           heat_share_max=0.70, el_cf=0.58, el_fom_frac=0.02, el_transmission=20.0, el_share_max=0.30,
           tmax_c=565)
HTGR = dict(premium=1.15, eff=0.40, avail=0.90, life=40, fuel_mult=1.5, module_mwth=200.0, tmax_c=750)


def pv_aud_mwh(year=2050):
    return I.lcoe(I.GENCOST_CAPEX["solar"][year], 14.0, WATER["pv_cf"], R, 30)


_CSPCHK = {}


def csp_curtailment(pool):
    """Share of solar-field output lost when CSP with 14 h storage serves the capped share of a flat load
    (csp_check.py, hourly over 2015-2024)."""
    if not _CSPCHK:
        f = Path(__file__).resolve().parent / "outputs" / "csp_check.json"
        if f.exists():
            _CSPCHK.update(json.loads(f.read_text()))
    r = _CSPCHK.get(pool, {}).get(f"{CSP['heat_share_max']:g}")
    return float(r["curtailed"]) if r else 0.0


def csp_heat_aud_mwh(cf, year=2050, pool=None):
    if cf <= 0:
        return None
    kwth = CSP["capex_kwe"][year] * CSP["thermal_share"] * CSP["pb_eff"] * MULT["csp"]
    return kwth * (CRF(R, CSP["life"]) + CSP["fom_frac"]) / (cf * 8.76) / (1 - (csp_curtailment(pool) if pool else 0.0))


def csp_el_aud_mwh(year=2050):
    k = CSP["capex_kwe"][year] * MULT["csp"]
    return k * (CRF(R, CSP["life"]) + CSP["el_fom_frac"]) / (CSP["el_cf"] * 8.76) + CSP["el_transmission"]


def htgr_heat_aud_mwh(year=2050):
    sm = I.SMR
    kwe = sm["capex_kw_2050"] if year == 2050 else sm["capex_kw_today"]
    kwth = kwe * HTGR["eff"] * HTGR["premium"] * MULT["htgr"]
    fom = sm["fom"] * HTGR["eff"]
    var = (sm["vom"] + sm["fuel"] * HTGR["fuel_mult"] + sm["waste"]) * HTGR["eff"]
    return (kwth * CRF(R, HTGR["life"]) + fom) / (HTGR["avail"] * 8.76) + var


def htgr_module_costs(year=2050):
    """(fixed AUD M per module-year, variable AUD/MWh_th, TWh_th per module-year)."""
    sm = I.SMR
    kwe = sm["capex_kw_2050"] if year == 2050 else sm["capex_kw_today"]
    kwth = kwe * HTGR["eff"] * HTGR["premium"] * MULT["htgr"]
    fixed = (kwth * CRF(R, HTGR["life"]) + sm["fom"] * HTGR["eff"]) * HTGR["module_mwth"] / 1000   # AUD M
    var = (sm["vom"] + sm["fuel"] * HTGR["fuel_mult"] + sm["waste"]) * HTGR["eff"]
    return fixed, var, HTGR["module_mwth"] * HTGR["avail"] * 8.76 / 1000


def htgr_modules(lp, name, heat_var, nmax):
    """Whole 200-MWth modules: heat_var <= modules x annual output; capital paid per module built."""
    fixed, _, twh = htgr_module_costs(_YEAR[0])
    terms = {heat_var: 1.0}
    mods = []
    for k in range(nmax):
        m = lp.var(f"htgr_module|{name}|{k}", cost=fixed, binary=True)
        terms[m] = -twh
        mods.append(m)
    lp.le(terms, 0.0)
    return mods


_YEAR = [2050]


_FLEET = {}


def fleet():
    """Off-grid desalination fleets sized hour by hour (water_fleet.py); empty if not yet computed."""
    if not _FLEET:
        f = Path(__file__).resolve().parent / "outputs" / "water_fleet.json"
        if f.exists():
            _FLEET.update(json.loads(f.read_text()))
    return _FLEET


_FRESH = {}


def fresh_fleet():
    """Seasonal freshwater supply sized hour by hour (fresh_fleet.py); empty if not yet computed."""
    if not _FRESH:
        f = Path(__file__).resolve().parent / "outputs" / "fresh_fleet.json"
        if f.exists():
            _FRESH.update(json.loads(f.read_text()))
    return _FRESH


def gross_per_net(z):
    """Water taken at the source per m3 delivered to the drip system (storage evaporation and conveyance losses)."""
    ff = fresh_fleet().get(z)
    if ff:
        return ff["gross_per_net"]
    return 1 / (1 - WATER["evaporation_loss"])


def reliability(z):
    f = ZONES[z].get("fresh")
    return f["reliability"] if f else 1.0


def water_cost(z, year=2050):
    """AUD per m3 of gross supply (before reservoir evaporation) and the energy and capacity behind it, zone z.
    Desalination runs on its own PV and batteries, sized and verified hourly over 2015-2024 (water_fleet.py)."""
    w, d = WATER, ZONES[z]
    pv = pv_aud_mwh(year)
    pump_cap = w["pump_capex_kw"] * (CRF(R, w["pump_life"]) + 0.02) / (w["pv_cf"] * 8760)   # AUD per kWh pumped
    head = d["head"] + w["friction_m_km"] * (d["km"] + w["distribution_km"])
    kwh_pump = 9.81 * head / 3600 / w["pump_eff"]
    pump = kwh_pump * (pv / 1000 + pump_cap)
    km = d["km"] + w["distribution_km"]
    pipe = w["pipe_capex_m_km"] * (CRF(R, w["pipe_life"]) + w["pipe_om"]) / w["pipe_flow_m3_yr"] * km
    res = w["reservoir_days"] / 365 * w["reservoir_capex_m3"] * (CRF(R, w["reservoir_life"]) + 0.005)
    ff = fresh_fleet().get(z)
    if ff:      # v10: seasonal freshwater supply sized hour by hour; costs per m3 taken at the source
        gpn = ff["gross_per_net"]
        a = ff["ann_aud_per_m3net"]
        cx = ff["capex_aud_per_m3net"]
        pump = (a["pv"] + a["pumps"] + a["battery"]) / gpn
        pipe = a["pipe"] / gpn
        res = a["storage"] / gpn
        kwh_pump = ff["pumped_kwh_per_m3net"] / gpn
        capex = dict(desal=0.0, desal_pv=0.0, battery=cx["battery"] / gpn, pump_pv=(cx["pv"] + cx["pumps"]) / gpn,
                     pipe=cx["pipe"] / gpn, reservoir=cx["storage"] / gpn)
        return dict(total=d["charge"] + pump + pipe + res, desal=0.0, charge=d["charge"], pump=pump, pipe=pipe,
                    reservoir=res, head_m=ff["head_m"], kwh_pump=kwh_pump, kwh_desal=0.0, pv_kwh_desal=0.0,
                    desal_m3d=0.0, desal_pv_kw=0.0, bat_kwh=0.0, capex=capex, fresh=True,
                    pv_kw_pump=ff["pv_kw_per_m3net"] / gpn, pump_kw=ff["pump_kw_per_m3net"] / gpn,
                    bat_kwh_pump=ff["battery_kwh_per_m3net"] / gpn, pv_kwh_pump=ff["pv_kwh_per_m3net"] / gpn,
                    peak_m3h=ff["peak_m3h_per_m3net"] / gpn, storage_m3=ff["storage_m3_per_m3net"] / gpn,
                    evap_share=ff["storage_evap_per_net"] / gpn, conveyance_share=ff["conveyance_per_net"] / gpn)
    fl = fleet().get(z)
    extra = dict(desal_m3d=0.0, pv_kw=0.0, bat_kwh=0.0, pv_kwh=0.0)
    if d["src"] in ("seawater", "brackish"):
        sea = d["src"] == "seawater"
        brine = w["outfall_m3"] if sea else w["brine_pond_m3"]
        if fl:
            desal = fl["cost_aud_m3"] + brine
            extra = dict(desal_m3d=fl["desal_m3d_per_m3yr"], pv_kw=fl["pv_kw_per_m3yr"], bat_kwh=fl["battery_kwh_per_m3yr"],
                         pv_kwh=fl["pv_kwh_per_m3"])
        else:   # fallback before water_fleet.py has run: 24 h plant on bought power
            cap, om, kwh = ((w["swro_capex_m3d"], w["swro_om_m3"], w["swro_kwh"]) if sea else
                            (w["bwro_capex_m3d"], w["bwro_om_m3"], w["bwro_kwh"]))
            desal = cap / (365 * w["desal_cf"]) * (CRF(R, w["swro_life"]) + 0.03) + om + kwh * w["desal_el_aud_mwh"] / 1000 + brine
            extra = dict(desal_m3d=1 / (365 * w["desal_cf"]), pv_kw=0.0, bat_kwh=0.0, pv_kwh=0.0)
        kwh_desal = w["swro_kwh"] if sea else w["bwro_kwh"]
    else:
        desal, kwh_desal = 0.0, 0.0
    total = desal + d["charge"] + pump + pipe + res
    # capital per m3/yr of gross supply (for the infrastructure table)
    capex = dict(desal=extra["desal_m3d"] * (w["swro_capex_m3d"] if d["src"] == "seawater" else w["bwro_capex_m3d"]),
                 desal_pv=extra["pv_kw"] * I.GENCOST_CAPEX["solar"][2050],
                 battery=extra["bat_kwh"] * 250.0 + (extra["bat_kwh"] > 0) * extra["desal_m3d"] / 24 * kwh_desal * 300.0,
                 pump_pv=kwh_pump / (w["pv_cf"] * 8760) * (I.GENCOST_CAPEX["solar"][2050] + w["pump_capex_kw"]),
                 pipe=w["pipe_capex_m_km"] / w["pipe_flow_m3_yr"] * km,
                 reservoir=w["reservoir_days"] / 365 * w["reservoir_capex_m3"])
    return dict(total=total, desal=desal, charge=d["charge"], pump=pump, pipe=pipe, reservoir=res, head_m=head,
                kwh_pump=kwh_pump, kwh_desal=kwh_desal, pv_kwh_desal=extra["pv_kwh"], desal_m3d=extra["desal_m3d"],
                desal_pv_kw=extra["pv_kw"], bat_kwh=extra["bat_kwh"], capex=capex, fresh=False,
                pv_kw_pump=kwh_pump / (w["pv_cf"] * 8760), pump_kw=kwh_pump / (w["pv_cf"] * 8760), bat_kwh_pump=0.0,
                pv_kwh_pump=kwh_pump, peak_m3h=1 / (w["pv_cf"] * 8760),
                storage_m3=w["reservoir_days"] / 365, evap_share=w["evaporation_loss"], conveyance_share=0.0)


MULT = dict(yield_=1.0, recover=1.0, csp=1.0, htgr=1.0)     # set from p["agro"] by build()


def crop_table(year=2050):
    rows = {}
    for z, d in ZONES.items():
        wc = water_cost(z, year)
        for c, cr in CROPS.items():
            if d.get("dry_season") and c == "bamboo":     # a perennial needs year-round water
                continue
            y = (cr["yield_trop"] if d["tropical"] else cr["yield_temp"]) * MULT["yield_"] * reliability(z)
            net = max(cr["water"] - cr["rain_use"] * d["rain"] * 10000, 0.0)
            m3 = net * gross_per_net(z)       # taken at the source: storage evaporation and conveyance losses (v10)
            cost_ha = cr["cost"] + m3 * wc["total"]
            rows[(z, c)] = dict(yield_odt_ha=y, m3_ha=m3, m3_net_ha=net, water_aud_m3=wc["total"], cost_aud_ha=cost_ha,
                                aud_odt=cost_ha / y, water_aud_odt=m3 * wc["total"] / y,
                                fuel_feed_aud_mwh=cost_ha / y / HTL_CROP["fuel_mwh"])
    return rows


def default_params(year=2050):
    return dict(enabled=True, year=year, gas_aud_gj=GAS["aud_gj"], gas_leak=GAS["leak"], area_mult=1.0,
                force_htgr_share=None, csp_enabled=True, htgr_enabled=True, pyro_enabled=True,
                carbon_black_sale_mt=0.0, carbon_black_price=1000.0, water_cost_mult=1.0, yield_mult=1.0,
                recover_mult=1.0, aq_treat_aud_odt=15.0, csp_capex_mult=1.0, htgr_capex_mult=1.0,
                max_fuel_aud_l=None, exclude_zones=(), desal_allowed=False, water_policy="policy", dam_charge_mult=1.0)


# v10 water-allocation tiers. "policy" (central): every freshwater zone except those closed by state policy (the
# Fitzroy: WA, Oct 2023, no new surface-water licences). "full_resource": also the Fitzroy (the NAWRA physical potential,
# a long-term counterfactual). "current_plans": only water a current statutory plan already holds as unallocated or
# released reserve (Ord, Gilbert, La Grange, Mitchell general reserve of 55 GL); the new NAWRA dams are left out.
CURRENT_PLAN_CAP_GL = {"mitchell": 55.0}


def zone_open(z, g):
    d = ZONES[z]
    if z in g["exclude_zones"]:
        return False
    if d["src"] in ("seawater", "brackish"):
        return bool(g["desal_allowed"])
    tier = d.get("tier", "current")
    pol = g.get("water_policy", "policy")
    if pol == "full_resource":
        return True
    if pol == "current_plans":
        return tier == "current" or z in CURRENT_PLAN_CAP_GL
    return tier != "excluded"


def water_cap(z, g):
    if g.get("water_policy") == "current_plans" and z in CURRENT_PLAN_CAP_GL:
        return CURRENT_PLAN_CAP_GL[z]
    return ZONES[z].get("water_cap_gl")


def build(lp, p, add, heat_dem, ec_w):
    """Add the v8 chain to the LP. Returns handles and the terms to splice into the national balances."""
    g = p["agro"]
    yr = g["year"]
    set_mult(g)
    ct = crop_table(yr)
    H = dict(area={}, hc={}, ch4={}, el_dir={}, el_wind={}, ammonia={}, ct=ct)
    if not g["enabled"]:
        return H
    # crops and HTL
    hv = lp.var("crop_htl", cost=HTL_CROP["conv_aud_odt"] + g["aq_treat_aud_odt"])   # Mt odt processed
    harvest = {hv: -1.0}
    nut = [{}, {}, {}]
    zone_area = {}
    for (z, c), row in ct.items():
        cost = CROPS[c]["cost"] + row["m3_ha"] * row["water_aud_m3"] * g["water_cost_mult"]
        if (ZONES[z].get("fresh") or {}).get("supply") == "dam":     # v11: dam water charge sensitivity
            cost += row["m3_ha"] * ZONES[z]["charge"] * (g.get("dam_charge_mult", 1.0) - 1.0) * g["water_cost_mult"]
        allowed = zone_open(z, g)
        if allowed and g["max_fuel_aud_l"] is not None:
            allowed = crop_fuel_cost(z, c, REF_EL, pyro_h2_cost(g["gas_aud_gj"], REF_EL, yr), yr) * L_DIESEL <= g["max_fuel_aud_l"]
        j = lp.var(f"crop|{z}|{c}", cost=cost, ub=None if allowed else 0.0)   # Mha; AUD/ha x Mha = AUD M
        H["area"][(z, c)] = j
        zone_area.setdefault(z, {})[j] = 1.0
        y = row["yield_odt_ha"]
        harvest[j] = y
        add(heat_dem, ZONES[z]["pool"], j, y * HTL_CROP["heat_mwh"])   # TWh_th per Mha
        for i in range(3):
            rem = CROPS[c]["npk"][i]
            nut[i][j] = y * rem * (1 / FIELD_EFF[i] - recover(i))   # kt per Mha net make-up
    for z, terms in zone_area.items():
        lp.le(terms, ZONES[z]["cap"] * g["area_mult"], f"zone|{z}")
        wcap = water_cap(z, g)
        if wcap is not None:
            lp.le({j: ct[(z, c)]["m3_ha"] / 1000 for (zz, c), j in H["area"].items() if zz == z}, wcap / 1000 * g["area_mult"],
                  f"water|{z}")
    lp.eq(harvest, 0.0, "crop_harvest")
    H["hv"] = hv
    H["hc"][hv] = HTL_CROP["fuel_mwh"]
    H["ch4"][hv] = HTL_CROP["ch4_mwh"]
    H["el_dir"][hv] = HTL_CROP["el_mwh"]
    # nutrient make-up (kt): N as green ammonia, P and K purchased
    mk = [lp.var("makeup|N", FERT["n_handling_aud_m_kt"]), lp.var("makeup|P", FERT["p_aud_m_kt"]),
          lp.var("makeup|K", FERT["k_aud_m_kt"])]
    for i in range(3):
        lp.le({**nut[i], mk[i]: -1.0}, 0.0, f"nutrient|{'NPK'[i]}")
    H["makeup"] = mk
    H["ammonia"][mk[0]] = FERT["n_twh_per_kt"]
    # hydrogen for hydrotreating
    gas_mwh = 3.6 * g["gas_aud_gj"]
    pyro = lp.var("pyro_h2", cost=gas_mwh / PYRO["h2_per_ch4"] + PYRO["nonenergy_aud"],
                  ub=None if g["pyro_enabled"] else 0.0)
    h2e = lp.var("elec_h2", cost=H2E["el_per_h2"] * ec_w + H2E["storage_aud"])
    lp.le({hv: HTL_CROP["h2_mwh"], pyro: -1.0, h2e: -1.0}, 0.0, "h2_upgrading")
    H["pyro"], H["h2e"] = pyro, h2e
    H["el_wind"][h2e] = H2E["el_per_h2"]
    H["el_dir"][pyro] = PYRO["el_aux"]
    # pyrolysis heat by temperature band: <=565 C (CSP, HTGR, electric), 565-750 C (HTGR, electric), >750 C electric
    f1, f2, f3 = (PYRO["heat_mwh"] * s for s in PYRO["heat_split"])
    cspc = csp_heat_aud_mwh(CSP_CF["HUB"], yr, "HUB")
    htc = htgr_heat_aud_mwh(yr)
    py_csp = lp.var("pyro_heat|csp", cspc, None if g["csp_enabled"] else 0.0)
    _YEAR[0] = yr
    py_htgr = lp.var("pyro_heat|htgr", htgr_module_costs(yr)[1], None if g["htgr_enabled"] else 0.0)
    H["htgr_mods"] = {"HUB": htgr_modules(lp, "HUB", py_htgr, 6)} if g["htgr_enabled"] else {}
    py_el = lp.var("pyro_heat|electric", p["heat"]["eb_cost"])
    lp.le({py_csp: 1.0, pyro: -f1 * CSP["heat_share_max"]}, 0.0, "pyro_csp_share")   # v10: same 70% cap as the pools
    lp.le({py_csp: 1.0, py_htgr: 1.0, pyro: -(f1 + f2)}, 0.0)
    lp.eq({py_csp: 1.0, py_htgr: 1.0, py_el: 1.0, pyro: -(f1 + f2 + f3)}, 0.0, "pyro_heat")
    H["el_dir"][py_el] = 1.0 / PYRO["el_heat_eff"]
    H["pyro_heat"] = dict(csp=py_csp, htgr=py_htgr, electric=py_el)
    # carbon: soil application up to a rate cap, the rest stored; optional sale
    cb_soil = lp.var("carbon|soil", PYRO["soil_aud_t"])               # Mt C; AUD/t x Mt = AUD M
    cb_store = lp.var("carbon|store", PYRO["store_aud_t"])
    cb_sale = lp.var("carbon|sale", -g["carbon_black_price"], ub=g["carbon_black_sale_mt"])
    lp.eq({cb_soil: 1.0, cb_store: 1.0, cb_sale: 1.0, pyro: -PYRO["c_mt_per_twh"]}, 0.0, "carbon")
    soil_terms = {cb_soil: 1.0}
    for (z, c), j in H["area"].items():
        soil_terms[j] = -PYRO["soil_max_t_ha"]
    lp.le(soil_terms, 0.0)
    H["carbon"] = dict(soil=cb_soil, store=cb_store, sale=cb_sale)
    return H


def set_mult(g):
    MULT.update(yield_=g.get("yield_mult", 1.0), recover=g.get("recover_mult", 1.0), csp=g.get("csp_capex_mult", 1.0),
                htgr=g.get("htgr_capex_mult", 1.0))


def recover(i):
    return min(1.0, HTL_CROP["recover"][i] * MULT["recover"])


REF_EL = 95.0                   # AUD/MWh, calibrated direct-load price used for the supply curve and the cost screen
L_DIESEL = I.KWH_PER_L["diesel"] / 1000


def heat_supply_vars(lp, p, pool):
    """CSP and HTGR heat for an existing refinery heat pool (TWh_th)."""
    g = p["agro"]
    set_mult(g)
    yr = g["year"]
    out = {}
    c = csp_heat_aud_mwh(CSP_CF[pool], yr, pool)
    if g["enabled"] and g["csp_enabled"] and c is not None:
        out["csp"] = lp.var(f"csp_heat|{pool}", c)
    if g["enabled"] and g["htgr_enabled"]:
        _YEAR[0] = yr
        out["htgr"] = lp.var(f"htgr_heat|{pool}", htgr_module_costs(yr)[1])
        out["_mods"] = htgr_modules(lp, pool, out["htgr"], 3)
    return out


def results(val, H, p, heat_csp_htgr, csp_el_twh):
    g = p["agro"]
    if not g["enabled"]:
        return dict(enabled=False)
    ct = H["ct"]
    area = {f"{z}|{c}": val(j) for (z, c), j in H["area"].items()}
    harvest = {k: a * ct[tuple(k.split("|"))]["yield_odt_ha"] for k, a in area.items()}
    m3 = {k: a * ct[tuple(k.split("|"))]["m3_ha"] / 1000 for k, a in area.items()}          # km3
    hv = val(H["hv"])
    pyro, h2e = val(H["pyro"]), val(H["h2e"])
    gas_twh = pyro / PYRO["h2_per_ch4"]
    gas_pj = gas_twh * 3.6
    # nutrients (kt)
    npk = {}
    for i, n in enumerate("NPK"):
        removal = sum(harvest[k] * CROPS[k.split("|")[1]]["npk"][i] for k in harvest)
        applied_need = removal / FIELD_EFF[i]
        recycled = removal * recover(i)
        makeup = val(H["makeup"][i])
        npk[n] = dict(removal_kt=removal, losses_kt=applied_need - removal, recycled_kt=recycled, makeup_kt=makeup,
                      applied_kt=recycled + makeup, closure_kt=recycled + makeup - applied_need)
    # zone summaries
    zones = {}
    for z, d in ZONES.items():
        a = sum(v for k, v in area.items() if k.startswith(z + "|"))
        wc = water_cost(z, g["year"])
        w = sum(v for k, v in m3.items() if k.startswith(z + "|"))
        Q = w * 1e9                                      # m3/yr gross supply
        sea, brk = d["src"] == "seawater", d["src"] == "brackish"
        rec_ = WATER["swro_recovery"] if sea else (WATER["bwro_recovery"] if brk else 1.0)
        res_gl = w * 1000 * wc["storage_m3"]
        cx = {k: v * Q / 1e9 for k, v in wc["capex"].items()}          # AUD bn
        zones[z] = dict(name=d["name"], lon=d["lon"], lat=d["lat"], src=d["src"], area_mha=a, cap_mha=d["cap"],
                        water_km3=w, water_aud_m3=wc["total"], head_m=wc["head_m"], km=d["km"],
                        pump_twh=w * wc["kwh_pump"], desal_twh=w * wc["kwh_desal"],
                        pv_gw_pumping=wc["pv_kw_pump"] * Q / 1e6, battery_gwh_pumping=wc["bat_kwh_pump"] * Q / 1e6,
                        pv_twh_pumping=wc["pv_kwh_pump"] * Q / 1e9,
                        pv_gw_desal=wc["desal_pv_kw"] * Q / 1e6, battery_gwh_desal=wc["bat_kwh"] * Q / 1e6,
                        pv_twh_desal=wc["pv_kwh_desal"] * Q / 1e9,
                        desal_m3d=wc["desal_m3d"] * Q, desal_plants_500k=wc["desal_m3d"] * Q / 5e5,
                        pump_mw=wc["pump_kw"] * Q / 1e3,
                        main_m3s=wc["peak_m3h"] * Q / 3600 if Q > 0 else 0.0,
                        reservoir_gl=res_gl,
                        reservoir_km2=res_gl / {"harvest": 6.0, "dam": 4.0, "groundwater": 4.0}.get(
                            (d.get("fresh") or {}).get("supply"), 8.0), evaporation_gl=w * 1000 * wc["evap_share"],
                        conveyance_loss_gl=w * 1000 * wc["conveyance_share"],
                        supply=(d.get("fresh") or {}).get("supply", d["src"]), reliability=reliability(z),
                        tier=d.get("tier", "desalination"), status=d.get("status", ""),
                        water_cap_gl=d.get("water_cap_gl"),
                        intake_gl=w * 1000 / rec_ if (sea or brk) else 0.0,
                        intake_m3s=Q / rec_ / (8766 * 3600) if (sea or brk) else 0.0,
                        brine_gl=w * 1000 * (1 / rec_ - 1) if (sea or brk) else 0.0,
                        brine_salinity_g_l=(35.0 / (1 - rec_)) if sea else ((3.0 / (1 - rec_)) if brk else 0.0),
                        capex_bn=cx, capex_total_bn=sum(cx.values()),
                        annual_water_cost_bn=wc["total"] * Q / 1e9,
                        harvest_mt=sum(v for k, v in harvest.items() if k.startswith(z + "|")),
                        crops={c: area.get(f"{z}|{c}", 0.0) for c in CROPS})
    hcp = H["pyro_heat"]
    car = {k: val(j) for k, j in H["carbon"].items()}
    char_c = hv * HTL_CROP["char_t"] * HTL_CROP["char_c"]
    # emissions (Mt CO2-e)
    gas_up = gas_pj * 1e6 * GAS["upstream_kg_gj"] / 1e9
    gas_leak = gas_twh * (3.6e9 / 50.0 / 1e6) * g["gas_leak"] * GAS["gwp_fossil"] / 1000
    n_applied = npk["N"]["applied_kt"]
    pv_off = sum(zz["pv_twh_desal"] + zz["pv_twh_pumping"] for zz in zones.values())    # off-grid PV generation, TWh
    bat_off = sum(zz["battery_gwh_desal"] + zz["battery_gwh_pumping"] for zz in zones.values())
    em = dict(gas_upstream=gas_up, gas_leakage=gas_leak, n2o=n_applied * FERT["n2o_t_per_t_n"] / 1000,
              pk_mining=(npk["P"]["makeup_kt"] * FERT["p_t_per_t"] + npk["K"]["makeup_kt"] * FERT["k_t_per_t"]) / 1000,
              offgrid_pv=pv_off * 0.035, offgrid_battery=bat_off * 1e6 * 60.0 / 15 / 1e9)
    # carbon kept solid: fossil carbon retained (not a removal) and potential durable biogenic removal, kept apart
    cdr = dict(hydrochar=char_c * HTL_CROP["char_stable"] * 44 / 12)
    fossil_retained = (car["soil"] + car["store"]) * 44 / 12
    total_area = sum(area.values())
    hubs = {h: dict(**d, biocrude_twh=0.0, h2_twh=0.0, carbon_mt=0.0, zones=[]) for h, d in HUBS.items()}
    for z, zz in zones.items():
        if zz["harvest_mt"] > 1e-9:
            hb = hubs[ZONE_HUB[z]]
            hb["biocrude_twh"] += zz["harvest_mt"] * HTL_CROP["biocrude_mwh"]
            hb["zones"].append(z)
    tot_bc = sum(h["biocrude_twh"] for h in hubs.values()) or 1.0
    for h in hubs.values():
        h["share"] = h["biocrude_twh"] / tot_bc
        h["h2_twh"] = (pyro + h2e) * h["share"]
        h["carbon_mt"] = pyro * PYRO["c_mt_per_twh"] * h["share"]
    return dict(hubs=hubs, 
        enabled=True, area_mha=area, total_area_mha=total_area, harvest_mt=harvest, total_harvest_mt=hv,
        water_km3=m3, total_water_km3=sum(m3.values()), zones=zones, crop_table={f"{z}|{c}": r for (z, c), r in ct.items()},
        fuel_twh=hv * HTL_CROP["fuel_mwh"], biocrude_twh=hv * HTL_CROP["biocrude_mwh"],
        h2_twh=dict(pyrolysis=pyro, electrolysis=h2e), h2_kt=dict(pyrolysis=pyro / 33.3e-3, electrolysis=h2e / 33.3e-3),
        gas_twh=gas_twh, gas_pj=gas_pj, pyro_heat_twh={k: val(j) for k, j in hcp.items()},
        carbon_mt=dict(pyrolysis_c=pyro * PYRO["c_mt_per_twh"], hydrochar_c=char_c, **car),
        carbon_soil_t_ha=(car["soil"] / total_area) if total_area > 0 else 0.0,
        npk=npk, emissions_mt=em, emissions_total_mt=sum(em.values()), cdr_mt=cdr, cdr_total_mt=sum(cdr.values()),
        fossil_carbon_retained_mt_co2=fossil_retained, offgrid_pv_twh=pv_off, offgrid_battery_gwh=bat_off,
        offgrid_pv_gw=sum(zz["pv_gw_desal"] + zz["pv_gw_pumping"] for zz in zones.values()),
        heat_csp_htgr_twh=heat_csp_htgr, csp_el_twh=csp_el_twh,
        pumping_twh=sum(zz["pump_twh"] for zz in zones.values()), desal_twh=sum(zz["desal_twh"] for zz in zones.values()),
        pv_gw_pumping=sum(zz["pv_gw_pumping"] for zz in zones.values()),
        costs_aud_mwh=dict(csp_heat={k: csp_heat_aud_mwh(v, g["year"], k) for k, v in CSP_CF.items()},
                           csp_el=csp_el_aud_mwh(g["year"]), htgr_heat=htgr_heat_aud_mwh(g["year"]),
                           pv_pumping=pv_aud_mwh(g["year"])),
        params=dict(gas_aud_gj=g["gas_aud_gj"], gas_leak=g["gas_leak"], year=g["year"], yield_mult=MULT["yield_"],
                    recover_mult=MULT["recover"], csp_capex_mult=MULT["csp"], htgr_capex_mult=MULT["htgr"],
                    max_fuel_aud_l=g["max_fuel_aud_l"], desal_allowed=g["desal_allowed"]))


PARAM_SOURCES = [
    ("Solar thermal 14 h capital cost", "6,493 (2025), 5,376 (2050) AUD/kW", "CSIRO GenCost 2025-26 final, Apx Table B.1 (Current policies)"),
    ("CSP thermal share of capital, power-block efficiency", "0.70; 0.42", "screening split of solar field, receiver and storage vs power block"),
    ("CSP capacity factor by pool", "0.45-0.62", "screening; GenCost notes solar-thermal sites carry up to 20 AUD/MWh transmission"),
    ("HTGR capital", "SMR 15,355 AUD/kWe x 0.40 kWe/kWth x 1.15", "GenCost SMR; HTGR premium screening"),
    ("Methane pyrolysis", "60.3% H2/CH4 (LHV); 0.30 MWh_th/MWh H2; 3.0 t C/t H2", "stoichiometry CH4 -> C + 2H2 (74.8 kJ/mol) with 1.6x heat losses"),
    ("Natural gas price", "12 AUD/GJ (8-16)", "screening around AEMO ISP east-coast and WA domestic gas"),
    ("Gas upstream and leakage", "5 kg CO2-e/GJ + 1% CH4 x GWP100 29.8", "IPCC AR6 fossil methane GWP100"),
    ("HTL of lignocellulose", "70% energy to biocrude; 4 wt% H2 in hydrotreating", "NREL/PNNL HTL design reports (screening)"),
    ("Hemp, bamboo yields", "hemp 12-14, bamboo 12-25 odt/ha/yr irrigated", "screening from irrigated trials"),
    ("Seawater RO", "3,000 AUD per m3/d; 3.5 kWh/m3; 45% recovery", "Australian large SWRO plants (Perth, Sydney, Adelaide)"),
    ("Solar pumping (fresh water)", "PV at GenCost 2050 capex, pumps 1,200 AUD/kW, batteries 250 AUD/kWh + 300 AUD/kW; sized hour by hour 2015-2024 (fresh_fleet.py)", "screening; ERA5 PV at the nearest site"),
    ("Crop season and storage", "May-Sep (dry-season hemp) or Apr-Nov; farm buffer dams 4 m deep; Fitzroy ringtanks filled Jan-Mar, 6 m deep", "CSIRO NAWRA (2018); screening"),
    ("Evaporation and conveyance", "pan 2.5-3.0 m/yr x 0.8; 10% river and channel loss for dam water, 2% otherwise", "BoM climate maps; screening"),
    ("Hydrological reliability", "NAWRA/FGARA dams and water harvesting: full supply in 85% of years, half otherwise (yield x 0.925)", "CSIRO NAWRA, FGARA"),
    ("Pipelines", "4 M AUD/km for 95 GL/yr at constant flow, scaled to the peak pumped flow; 1 m/km friction", "screening for 2 m steel main"),
    ("Storage capital", "2.5 AUD/m3 (buffer dams, ringtanks); desalination zones 60-day reservoir, 6% evaporation", "turkey-nest earth dams, screening"),
]


def smr_heat_aud_mwh(year=2050):
    """Screening cost of steam from a light-water SMR (BWRX-300, 870 MWth) sold as heat only."""
    sm = I.SMR
    kwe = sm["capex_kw_2050"] if year == 2050 else sm["capex_kw_today"]
    kwth = kwe * sm["mwe"] / sm["mwth"]
    return ((kwth * CRF(R, sm["life"]) + sm["fom"] * sm["mwe"] / sm["mwth"]) / (sm["avail"] * 8.76)
            + (sm["vom"] + sm["fuel"] + sm["waste"]) * sm["mwe"] / sm["mwth"])


def crop_fuel_cost(z, c, el_price, h2_price, year=2050):
    """Levelised cost of hydrotreated diesel/jet from crop c in zone z, AUD per MWh of fuel (2050 inputs)."""
    row = crop_table(year)[(z, c)]
    heat = csp_heat_aud_mwh(CSP_CF[ZONES[z]["pool"]], year, ZONES[z]["pool"]) or htgr_heat_aud_mwh(year)
    per_odt = (row["aud_odt"] + HTL_CROP["conv_aud_odt"] + 15.0 + HTL_CROP["h2_mwh"] * h2_price
               + HTL_CROP["heat_mwh"] * heat + HTL_CROP["el_mwh"] * el_price)
    return per_odt / HTL_CROP["fuel_mwh"]


def pyro_h2_cost(gas_aud_gj, el_price, year=2050):
    f1, f2, f3 = (PYRO["heat_mwh"] * s for s in PYRO["heat_split"])
    heat = f1 * csp_heat_aud_mwh(CSP_CF["HUB"], year, "HUB") + (f2 + f3) * (el_price / PYRO["el_heat_eff"])
    return (3.6 * gas_aud_gj / PYRO["h2_per_ch4"] + PYRO["nonenergy_aud"] + heat + PYRO["el_aux"] * el_price
            + PYRO["c_mt_per_twh"] * PYRO["soil_aud_t"])


def supply_curve(gas_aud_gj=GAS["aud_gj"], el=REF_EL, year=2050):
    """Levelised cost (AUD per litre diesel-equivalent) and maximum output (TWh/yr) of every zone-crop option, the
    output limited by the zone's area cap and statutory water limit."""
    h2 = pyro_h2_cost(gas_aud_gj, el, year)
    rows = []
    for (z, c), r in crop_table(year).items():
        d = ZONES[z]
        area = d["cap"]
        if d.get("water_cap_gl"):
            area = min(area, d["water_cap_gl"] * 1000 / r["m3_ha"])      # GL -> Mha
        rows.append(dict(zone=z, crop=c, name=d["name"], src=d["src"], aud_l=crop_fuel_cost(z, c, el, h2, year) * L_DIESEL,
                         twh_max=area * r["yield_odt_ha"] * HTL_CROP["fuel_mwh"], area_mha_max=area,
                         water_aud_m3=r["water_aud_m3"]))
    return sorted(rows, key=lambda x: x["aud_l"])
