#!/usr/bin/env python3
"""v13 documents for the Australian Journal of Mechanical Engineering (Engineers Australia / Taylor & Francis):
manuscript, supplementary material (v7.1 supplement plus the v8 sections), cover letter and PDFs. Every number is
read from the model outputs."""
import layout  # noqa: F401
import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.shared import Cm, Pt

import build_documents as BD
import agro as AG
import inputs as I
from build_documents import N, f0, f1, f2, para, head, table, style, rich, words

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
FIG = HERE / "paper_figures"
PKG = BD.PKG
L = lambda f: json.load(open(OUT / f))
C, REC, R, MC = L("central.json"), L("reconciled.json"), L("scenarios.json"), L("montecarlo.json")["summary"]
A = C["agro"]
V8 = R["v8"]
B0 = V8["central_loads_free"]["cost_bn"]   # reference for scenario differences (loads free)
VERSION = "v13"
COMMIT = None      # set to the GitHub commit hash once the flat upload is pushed

# ------------------------------------------------------------------------------------------ numbers
V = {}
fc = C["fossil_cost_bn"]
b26 = I.BRENT_2026
rc = REC["reconciled_cost_bn"]
pct = lambda a, b: 100 * (a / b - 1)
V["cost"], V["cost_a"] = f1(rc), f1(C["objective_bn"])
V["f25"], V["f26"], V["f26p"] = f1(fc["avg2025"]), f1(fc["avg2026"]), f1(fc["oct2026"])
V["b25"], V["b26"], V["b26p"] = f0(I.BRENT_USD_BBL["avg2025"]), f0(b26["avg2026"]), f0(b26["peak2026"])
V["b26_months"] = str(b26["months"])
V["steo"] = f"{b26['steo_full_year']:.2f}"
V["vs25"] = f0(pct(rc, fc["avg2025"]))
V["vs26_abs"] = f0(abs(pct(rc, fc["avg2026"])))
V["vs26_cmp"] = "above" if rc > fc["avg2026"] else "below"
V["vs26p"] = f0(-pct(rc, fc["oct2026"]))
V["be"] = f0(R["fossil_breakeven"]["reconciled_brent_usd"])
V["dem"] = N["dem"]
V["mc_med"], V["mc5"], V["mc95"] = f1(MC["reconciled_median"]), f1(MC["reconciled_p5"]), f1(MC["reconciled_p95"])
V["mc_b25"], V["mc_b26"], V["mc_b26p"] = (f"{MC['reconciled_beat_2025'] / 10:.1f}", f"{MC['reconciled_beat_avg2026'] / 10:.1f}",
                                         f"{MC['reconciled_beat_oct2026'] / 10:.1f}")
V["mc_be"], V["mc_be5"], V["mc_be95"] = (f0(MC["breakeven_reconciled_median"]), f0(MC["breakeven_reconciled_p5"]),
                                         f0(MC["breakeven_reconciled_p95"]))
V["mc_off"] = f2(MC["reconciliation_offset_bn"])
V["mc_area"], V["mc_area5"], V["mc_area95"] = f0(MC["crop_area_median_kha"]), f0(MC["crop_area_p5_kha"]), f0(MC["crop_area_p95_kha"])
V["mc_htgr"] = f"{MC['htgr_any'] / 10:.1f}"
V["mc_area_txt"] = (f"the same {V['mc_area']} kha is chosen in every Monte Carlo draw" if V["mc_area5"] == V["mc_area95"]
                    else f"the irrigated area has a Monte Carlo median of {V['mc_area']} kha ({V['mc_area5']}–{V['mc_area95']})")
none = V8["no_arid_crops"]["cost_bn"]
V["save_bn"] = f1(none - B0)
D_ = V8["with_desalination_least_cost"]
V["desal_save_extra"] = f2(B0 - D_["cost_bn"])
V["desal_area"] = f0(D_["crop_area_mha"] * 1000)
V["desal_fuel"] = f0(D_["crop_fuel_twh"])
V["save_share"] = f0(100 * (none - B0) / (none - D_["cost_bn"]))
V["area_kha"] = f0(A["total_area_mha"] * 1000)
V["harvest"] = f1(A["total_harvest_mt"])
V["fuel"] = f0(A["fuel_twh"])
V["fuel_gl"] = f1(A["fuel_twh"] / I.KWH_PER_L["diesel"])
V["water"] = f2(A["total_water_km3"])
V["water_gl"] = f0(A["total_water_km3"] * 1000)
V["pump"] = f2(A["pumping_twh"])
V["pv_pump"] = f2(A["pv_gw_pumping"])
Z = A["zones"]
chosen = [z for z in Z if Z[z]["area_mha"] > 1e-4]
V["n_chosen"] = str(len(chosen))
V["n_cand"] = str(len(Z))
V["chosen_names"] = ", ".join(Z[z]["name"] for z in chosen)
V["res_gl"] = f0(sum(Z[z]["reservoir_gl"] for z in chosen))
V["res_km2"] = f0(sum(Z[z]["reservoir_km2"] for z in chosen))
V["evap_gl"] = f0(sum(Z[z]["evaporation_gl"] for z in chosen))
V["capex"] = f1(sum(Z[z]["capex_total_bn"] for z in chosen))
V["w_lo"], V["w_hi"] = f2(min(Z[z]["water_aud_m3"] for z in chosen)), f2(max(Z[z]["water_aud_m3"] for z in chosen))
hemp = sum(v for k, v in A["area_mha"].items() if k.endswith("hemp"))
bamb = sum(v for k, v in A["area_mha"].items() if k.endswith("bamboo"))
V["hemp_kha"], V["bamb_kha"] = f0(hemp * 1000), f0(bamb * 1000)
DZ = V8["with_desalination_zones"]
dz = [z for z, d in DZ.items() if d["area_mha"] > 1e-4 and d["src"] in ("seawater", "brackish")]
V["dz_intake"] = f0(sum(DZ[z]["intake_gl"] for z in dz))
V["dz_brine"] = f0(sum(DZ[z]["brine_gl"] for z in dz))
V["dz_plants"] = f0(sum(DZ[z]["desal_plants_500k"] for z in dz))
V["dz_m3d"] = f1(sum(DZ[z]["desal_m3d"] for z in dz) / 1e6)
V["dz_pv"] = f1(sum(DZ[z]["pv_gw_desal"] for z in dz))
V["dz_bat"] = f0(sum(DZ[z]["battery_gwh_desal"] for z in dz))
V["dz_capex"] = f0(sum(DZ[z]["capex_total_bn"] for z in dz))
FL = json.load(open(OUT / "water_fleet.json"))
V["fl_lo"] = f2(min(v["cost_aud_m3"] for k, v in FL.items() if k in dz or True))
V["fl_hi"] = f2(max(v["cost_aud_m3"] for k, v in FL.items()))
V["fl_bh"] = f0(min(v["battery_h"] for v in FL.values())) + "–" + f0(max(v["battery_h"] for v in FL.values()))
sc = V8["supply_curve"]
fresh = [r for r in sc if r["src"] in ("river", "groundwater")]
des = [r for r in sc if r["src"] in ("seawater", "brackish")]
_fo = [r for r in fresh if AG.ZONES[r["zone"]].get("tier") != "excluded"]
V["sc_f_lo"], V["sc_f_hi"] = f2(min(r["aud_l"] for r in _fo)), f2(max(r["aud_l"] for r in _fo))
V["fz_l"] = f2(min(r["aud_l"] for r in fresh if r["zone"] == "fitzroy"))
_bestd = {}
for r in des:
    _bestd.setdefault(r["zone"], r)
V["sc_d_lo"], V["sc_d_hi"] = f2(min(r["aud_l"] for r in _bestd.values() if r["src"] == "seawater")), \
    f2(max(r["aud_l"] for r in _bestd.values() if r["src"] == "seawater"))
sw = V8["fuel_cost_cap_sweep"]
V["h2"] = f1(A["h2_twh"]["pyrolysis"])
V["h2_kt"] = f0(A["h2_kt"]["pyrolysis"])
V["gas_pj"] = f0(A["gas_pj"])
ph = A["pyro_heat_twh"]
V["ph_csp"], V["ph_htgr"], V["ph_el"] = f2(abs(ph["csp"])), f2(abs(ph["htgr"])), f2(abs(ph["electric"]))
cm = A["carbon_mt"]
V["cb_kt"] = f0(cm["pyrolysis_c"] * 1000)
V["cb_tha"] = f2(A["carbon_soil_t_ha"])
V["char_kt"] = f0(cm["hydrochar_c"] * 1000)
V["fossil_ret"] = f2(A["fossil_carbon_retained_mt_co2"])
V["nopyro"] = f2(V8["no_pyrolysis"]["cost_bn"] - B0)
V["gas16_elec"] = f1(V8["gas_16"]["elec_h2_twh"])
V["leak3"] = f2(V8["gas_leak_3pct"]["residual_mt"] - V8["central_loads_free"]["residual_mt"])
V["csp_heat"] = f1(V8["central"]["csp_heat_twh"])
V["htgr_heat"] = f2(V8["central"]["htgr_heat_twh"])
V["htgr_mod"] = str(sum(A["htgr_modules"].values()))
ncsp = V8["no_csp"]
V["nocsp_mod"] = str(sum((ncsp["htgr_modules"] or {}).values()))
V["nocsp_gap"] = f2(ncsp["cost_bn"] - B0)
V["noboth_gap"] = f2(V8["no_csp_no_htgr"]["cost_bn"] - B0)
cs = V8["csp_capex_sweep"]
ent = [float(k) for k, v in cs.items() if sum((v["htgr_modules"] or {}).values()) > 0]
V["csp_entry"] = (f"{min(ent):g}" if ent else f">{max(float(k) for k in cs):g}")
V["csp_el"] = f1(C["generation_twh"].get("csp", 0.0))
cc = A["costs_aud_mwh"]
cspv = [v for k, v in cc["csp_heat"].items() if v and k != "HUB"]
V["csp_lo"], V["csp_hi"] = f0(min(cspv)), f0(max(cspv))
V["htgr_c"], V["smr_c"], V["csp_el_c"] = f0(cc["htgr_heat"]), f0(AG.smr_heat_aud_mwh()), f0(cc["csp_el"])
CK = json.load(open(OUT / "csp_check.json"))
V["ck_lo"] = f0(100 * min(v["0.7"]["curtailed"] for v in CK.values()))
V["ck_hi"] = f0(100 * max(v["0.7"]["curtailed"] for v in CK.values()))
V["ck8_hi"] = f0(100 * max(v["0.8"]["curtailed"] for v in CK.values()))
sh = C["shadow_aud_mwh"]
V["el_dir"] = f0(sh["el_direct"])
V["sh_jet"], V["sh_jet_l"] = f0(sh["jet"]), f2(sh["jet"] * I.KWH_PER_L["jet"] / 1000)
V["smr_gw"] = f2(C["smr_gw_total"])
V8 = json.load(open(OUT / "scenarios.json"))["v8"]
B0_ = V8["central_loads_free"]["cost_bn"]
_hm = sum(A["htgr_modules"].values())
if C["smr_gw_total"] < 0.01 and _hm == 0:
    V["reactor_txt"] = ("No reactor is built: nuclear power is prohibited in Australia, so the central case allows "
                        "none; permitting reactors would change the cost by less than 0.1%")
elif C["smr_gw_total"] < 0.3 and _hm == 0:
    V["reactor_txt"] = (f"No whole reactor module is built (the continuous SMR solution is {V['smr_gw']} GW, "
                        f"{C['smr_gw_total'] / 0.3:.0%} of one 300-MW module, and no HTGR module)")
else:
    V["reactor_txt"] = f"Reactors play a minor role (SMRs {V['smr_gw']} GW, HTGR modules {_hm})"
npk = A["npk"]
for n in "NPK":
    d = npk[n]
    V[f"{n}_rem"], V[f"{n}_loss"], V[f"{n}_rec"], V[f"{n}_mk"] = (f1(d["removal_kt"]), f1(d["losses_kt"]),
                                                                  f1(d["recycled_kt"]), f1(d["makeup_kt"]))
    V[f"{n}_recpct"] = f0(100 * d["recycled_kt"] / (d["recycled_kt"] + d["makeup_kt"]))
V["nrec_low"] = f2(V8["nutrient_recovery_x0.5"]["cost_bn"] - B0)
V["aq60"] = f2(V8["aqueous_treatment_60"]["cost_bn"] - B0)
em, cdr = A["emissions_mt"], A["cdr_mt"]
V["em_tot"] = f2(A["emissions_total_mt"])
V["cdr"] = f2(A["cdr_total_mt"])
f0w = C["fossil_wtw_mt"]
res = REC["residual_wtw_mt"]
V["wtw0"], V["wtw1"] = f0(f0w), f1(res)
V["wtwp"] = f1(100 * (1 - res / f0w))
V["wtwp_net"] = f1(100 * (1 - (res - A["cdr_total_mt"]) / f0w))
V["wtw_lo"] = f0(100 * (1 - REC["residual_range_mt"]["hi"] / f0w))
V["wtw_hi"] = f0(100 * (1 - REC["residual_range_mt"]["lo"] / f0w))
sd6 = json.load(open(OUT / "source_data" / "Fig7.json"))
cf = sd6["crop_fuel_aud_mwh"]
lpk = I.KWH_PER_L["diesel"] / 1000
V["crop_l"], V["crop_l_lo"], V["crop_l_hi"] = f2(cf["mean"] * lpk), f2(cf["lo"] * lpk), f2(cf["hi"] * lpk)
fl = sd6["fossil_aud_l"]
V["d25"], V["d26"], V["d26p"] = f2(fl["diesel_2025"]), f2(fl["diesel_2026"]), f2(fl["diesel_oct2026"])
V["j25"], V["j26"], V["j26p"] = f2(fl["jet_2025"]), f2(fl["jet_2026"]), f2(fl["jet_oct2026"])
V["pyro_c"], V["pyro_kg"] = f0(sd6["pyro_h2_aud_mwh"]), f2(sd6["pyro_h2_aud_mwh"] * 33.3 / 1000)
BF = L("biofuel_costs.json")
V["eft_l"] = f2(BF["pathways"]["Fischer-Tropsch electrofuel (air-captured CO2)"]["aud_l_diesel_eq"]["2050"])
F = C["fuels_twh"]
V["eft"] = f0(F["efuel_ft_wind"] + F["efuel_ft_solar"])
V["kelp"] = f0(C["kelp_total_km2"])
V["elz"] = f0(C["electrolyser_gw"])
for k in ("water_x0.7", "water_x1.5", "yields_x0.7", "yields_x1.15", "zone_caps_x0.5", "zone_caps_x2",
          "correlated_energy_stress"):
    V[f"s_{k}_area"] = f0(V8[k]["crop_area_mha"] * 1000)
    V[f"s_{k}_cost"] = f2(V8[k]["cost_bn"] - B0)
FF = json.load(open(OUT / "fresh_fleet.json"))
fz = [z for z in chosen if z in FF]
V["ff_buf_lo"], V["ff_buf_hi"] = f0(min(FF[z]["buffer_days"] for z in fz)), f0(max(FF[z]["buffer_days"] for z in fz))
V["ff_bat_lo"], V["ff_bat_hi"] = f0(min(FF[z]["battery_h"] for z in fz)), f0(max(FF[z]["battery_h"] for z in fz))
V["ff_loss_lo"] = f0(100 * min(1 - 1 / FF[z]["gross_per_net"] for z in fz))
V["ff_loss_hi"] = f0(100 * max(1 - 1 / FF[z]["gross_per_net"] for z in fz))
V["fz_ring"] = f1(FF["fitzroy"]["ringtank_mult"])
V["fz_evap"] = f0(100 * FF["fitzroy"]["storage_evap_per_net"] / FF["fitzroy"]["gross_per_net"])
V["conv_gl"] = f0(sum(Z[z]["conveyance_loss_gl"] for z in chosen))
V["bat_pump"] = f1(sum(Z[z]["battery_gwh_pumping"] for z in chosen))
FR, CP = V8["full_freshwater_resource"], V8["current_plans_only"]
V["fr_area"], V["fr_fuel"], V["fr_d"] = f0(FR["crop_area_mha"] * 1000), f0(FR["crop_fuel_twh"]), f2(B0 - FR["cost_bn"])
V["fr_rc"] = f1(FR["cost_bn"] + MC["reconciliation_offset_bn"])
V["cp_area"], V["cp_fuel"], V["cp_d"] = f0(CP["crop_area_mha"] * 1000), f0(CP["crop_fuel_twh"]), f2(CP["cost_bn"] - B0)
V["cp_rc"] = f1(CP["cost_bn"] + MC["reconciliation_offset_bn"])
V["cp_vs26"] = "below" if CP["cost_bn"] + MC["reconciliation_offset_bn"] < fc["avg2026"] else "above"
V["none_rc"] = f1(none + MC["reconciliation_offset_bn"])
pros = [z for z in chosen if Z[z].get("tier") == "prospective"]
V["pros_names"] = " and ".join({"darwin": "Darwin", "mitchell": "Mitchell"}.get(z, z) for z in pros)
V["pros_kha"] = f0(sum(Z[z]["area_mha"] for z in pros) * 1000)
V["pros_gl"] = f0(sum(Z[z]["water_km3"] for z in pros) * 1000)
_sea = [r for r in _bestd.values() if r["src"] == "seawater"]
V["sc_sw_lo"], V["sc_sw_hi"] = f2(min(r["aud_l"] for r in _sea)), f2(max(r["aud_l"] for r in _sea))
_bw = [r for r in sc if r["src"] == "brackish"]
V["sc_bw"] = f2(min(r["aud_l"] for r in _bw)) if _bw else "n/a"
V["ch4_p"] = f0(json.load(open(OUT / "dispatch.json"))["params"]["methane_aud_mwh"])
CG, CGO = V8["current_plans_no_gilbert"], V8["current_plans_no_gilbert_no_ord"]
V["cg_area"], V["cg_gl"], V["cg_fuel"] = f0(CG["crop_area_mha"] * 1000), f0(sum(CG["zones_gl"].values())), f1(CG["crop_fuel_twh"])
V["cgo_area"], V["cgo_gl"], V["cgo_fuel"] = f0(CGO["crop_area_mha"] * 1000), f0(sum(CGO["zones_gl"].values())), f1(CGO["crop_fuel_twh"])
V["cg_d"], V["cgo_d"] = f2(CG["cost_bn"] - B0), f2(CGO["cost_bn"] - B0)
V["cgo_rc"] = f1(CGO["cost_bn"] + MC["reconciliation_offset_bn"])
V["cgo_vs26"] = "below" if CGO["cost_bn"] + MC["reconciliation_offset_bn"] < fc["avg2026"] else "above"
V["dc2_d"], V["dc3_d"] = f2(V8["dam_charge_x2"]["cost_bn"] - B0), f2(V8["dam_charge_x3"]["cost_bn"] - B0)
V["dc2_area"], V["dc3_area"] = f0(V8["dam_charge_x2"]["crop_area_mha"] * 1000), f0(V8["dam_charge_x3"]["crop_area_mha"] * 1000)
V["pros_pct"] = f0(100 * sum(Z[z]["water_km3"] for z in pros) / A["total_water_km3"])
V["site_km_lo"] = f0(min(FF[z]["site_km"] for z in fz))
V["site_km_hi"] = f0(max(FF[z]["site_km"] for z in fz))
NPF = V8["nuclear_permitted_fixed_loads"]
V["np_d"] = f2(C["objective_bn"] - NPF["cost_bn"])
V["np_rc"] = f1(1000 * (C["objective_bn"] - NPF["cost_bn"]))
V["np_smr"] = f0(1000 * NPF.get("smr_gw", 0.0))
V["np_frac"] = f0(100 * NPF.get("smr_gw", 0.0) / 0.3)
_np_none = NPF.get("smr_gw", 0.0) < 1e-3 and not sum((NPF.get("htgr_modules") or {}).values())
V["np_txt"] = ("permitting SMRs and HTGRs on the same electricity loads builds none and leaves the cost unchanged"
               if _np_none else
               f"permitting SMRs and HTGRs on the same electricity loads would add only {V['np_smr']} MW of SMR "
               f"({V['np_frac']}% of one 300-MW module, which could not be built) and save A${V['np_rc']} million a year")
_m = REC["methane"]
V["ch4_store"], V["ch4_store_pj"] = f1(_m["store_twh"]), f0(_m["store_twh"] * 3.6)
V["ch4_open"] = f1(_m["opening_twh"])
V["ch4_need"] = f1(_m["turbine_need_twh"])
V["ch4_store_bn"] = f2(_m["cost_bn"]["store"])
V["ch4_store_x5"] = f2(4 * _m["cost_bn"]["store"])
V["robust_txt"] = (f"stays at {V['s_water_x1.5_area']} kha" if V["s_water_x1.5_area"] == V["s_yields_x0.7_area"] == V["area_kha"]
                   else f"is {V['s_water_x1.5_area']} and {V['s_yields_x0.7_area']} kha")
V["stress_rc"] = f1(V8["correlated_energy_stress"]["cost_bn"] + MC["reconciliation_offset_bn"])
V["n_tests"] = N["n_tests"]
V["ers_km"], V["n_corr"], V["corr_names"] = N["ers_km"], N["n_corr"], N["corr_names"]

TITLE = ("Integrated engineering optimisation of Australia's transport decarbonisation: irrigated biomass, "
         "hydrothermal liquefaction, methane pyrolysis and solar process heat")
AUTHORS = BD.AUTHORS
AFFIL = BD.AFFIL
KEYWORDS = ("transport decarbonisation; hydrothermal liquefaction; methane pyrolysis; concentrated solar thermal; "
            "high-temperature gas reactor; irrigation; supply curve; nutrient recycling")

ABSTRACT = (
    f"An integrated engineering model evaluates replacing the {V['dem']} TWh of transport fuel Australia used in 2025 "
    f"with electricity, renewable fuels and irrigated biomass. A national mixed-integer optimisation is coupled to an "
    f"hourly electricity model run over 2015–2024 weather. The biomass subsystem combines seasonal water "
    f"storage and solar-powered pumping sized hour by hour, off-grid desalination, hemp and bamboo, hydrothermal "
    f"liquefaction, pyrolysis hydrogen and nutrient recovery. {V['n_cand']} irrigation options show a cost sweet "
    f"spot in prospective freshwater development, with the Fitzroy excluded under current Western Australian "
    f"policy: northern dam and aquifer water irrigates {V['area_kha']} kha and supplies {V['fuel']} "
    f"TWh of diesel and jet at a screening cost of A${V['crop_l_lo']}–{V['crop_l_hi']} per litre, though "
    f"{V['pros_pct']}% of that water needs unapproved dams and water plans. Desalinated seawater fuel "
    f"(A${V['sc_d_lo']}–{V['sc_d_hi']}) is left out. Solar heat serves the process plants; no reactor is built. The central system costs A${V['cost']} "
    f"billion a year, {V['vs25']}% above pre-tax petroleum at 2025 prices and {V['vs26_abs']}% {V['vs26_cmp']} a "
    f"Brent-indexed January–October 2026 estimate. Across 1,000 uncertainty draws the median is A${V['mc_med']} billion "
    f"(5th–95th percentile {V['mc5']}–{V['mc95']}); the system is cheaper than that 2026 estimate in {V['mc_b26']}% of "
    f"draws. Life-cycle emissions fall by {V['wtwp']}%. The results are conditional engineering pathways, not "
    f"demonstrated commercial feasibility.")

INTRO = [
    "Transport emitted 100.9 Mt CO₂e in Australia in 2025, second only to electricity [[nggi]], and almost all of its "
    "fuel is imported: Australia sold 33.5 billion litres of diesel in 2025, a quarter of it to mines "
    "[[aps,ai_diesel]], and domestic refineries supply about a fifth of national fuel [[fuelplan]]. The conflict that began "
    f"in February 2026 lifted Brent crude to a monthly average of US${V['b26p']} per barrel in October and to an average of "
    f"US${V['b26']} over the first {V['b26_months']} months of 2026 [[eia,steo]], and left 28 to 41 days of jet, diesel and "
    "petrol in stock [[fuelplan,accc]]. Net-zero studies pair electrification with low-carbon fuels and firm low-carbon "
    "power [[davis,sepulveda,ipcc]], but few national studies replace every transport fuel, including mining, "
    "international flights and ships, in one optimisation, test the electricity such a system needs against observed "
    "weather, and ask what Australia's sunshine and underused land can add.",
    "This article extends an earlier national model of Australian transport fuel with a chain of process units: "
    "seasonal water storage and solar-powered pumping along mains with a static head and friction loss; off-grid "
    "reverse osmosis; "
    "drip-irrigated hemp and bamboo; hydrothermal liquefaction (HTL) of the harvest [[elliott,gollakota]]; hydrotreating "
    "of the biocrude to diesel and jet; and methane pyrolysis, CH₄ → C + 2H₂, which makes hydrogen from natural gas and "
    "keeps its carbon solid [[sanchez]]. Process heat can come from concentrated solar thermal (CSP) with molten-salt "
    "storage [[irena,gencost]], from high-temperature gas-cooled reactors (HTGRs) [[iaea_smr]], from light-water small "
    "modular reactors (SMRs), from heat pumps or from electric heating, and the model chooses by cost. The carbon black, "
    "the hydrochar and the nutrient-rich aqueous phase of liquefaction go back to the fields, so the nitrogen, "
    "phosphorus and potassium balances can be closed [[lehmann,leow]]. Figure 1 gives a conceptual overview of the "
    "system; Figures 2 and 3 map the modelled solution.",
    "Irrigating deserts is an old engineering temptation. Here a supply curve of every irrigation option, from fresh "
    "water in the tropical north to desalinated seawater pumped inland, is placed against the fuels it would displace, "
    "to find the cost sweet spot for liquid fuels, and each fresh-water source is placed in its legal setting: "
    "existing allocations, unallocated water in current plans, prospective developments that need new dams and plans, "
    "and water closed by state policy. We ask which options are worth the water, whether solar or nuclear "
    "heat drives the process plants, whether the nutrients balance, and what the system costs and emits against "
    "petroleum at 2025 and 2026 prices.",
]

METHODS = [
    ("2.1 Scope, demand and prices", [
        f"Demand is calendar-2025 sales of every transport fuel, {V['dem']} TWh in nine segments from cars to "
        "international ships [[aps]] (Supplementary Material, section S1). Costs are 2026 Australian dollars before GST "
        "and excise on both sides of every comparison. Fossil benchmarks are pre-tax supply prices: retail less GST and "
        "excise for road fuels, less 8 c/L off-road; IATA jet prices; and 0.9 × Brent for fuel oil [[accc,aip_tgp,eia,rba]]. "
        f"The 2025 benchmark uses 2025-average prices (Brent US${V['b25']} per barrel). The 2026 high-price case uses "
        f"October 2026, the highest monthly Brent average in the observed series (US${V['b26p']}); individual products "
        f"may have peaked in other months. The 2026 comparator is an estimate, not an observed fuel bill: the fuel bill is "
        f"interpolated linearly in Brent between the two priced benchmarks at the January–October 2026 mean of EIA monthly "
        f"Brent, US${V['b26']} (EIA's November outlook puts the full year at US${V['steo']}) [[eia,steo]]. Refining "
        "margins, exchange rates and jet premiums need not follow crude proportionally, so a correlated stress case "
        "raises gas, renewable and electrolyser costs together (section 3.6). Capital is annualised at 4% real.",
    ]),
    ("2.2 National least-cost model", [
        "A mixed-integer programme solved with HiGHS [[highs,scipy]] meets demand at least annualised cost in a 2050 "
        "technology-learning case. It chooses battery, catenary or fuel vehicles by segment; eight highway catenary "
        "corridors as yes-or-no investments; wind and solar in resource tiers with firming and network adders; "
        "electrofuels with electrolysers and air capture; crop, cane and forest residues; tallow, used cooking oil and "
        "canola; ethanol; waste biomethane; native kelp in nine ocean-bounded zones; SMR fleets; and the irrigated "
        "biomass chain below. Process heat is met in six regional pools by heat pumps (up to 60% of each pool), electric "
        "boilers, thermal storage charged from solar, SMR steam, CSP and HTGR heat. Each source can turn only part of "
        "its output into jet fuel, so jet carries its own balance. Parameters, sources and tested ranges are in the "
        "Supplementary Material (tables S2 and S25–S31) and the machine-readable provenance file.",
    ]),
    ("2.3 Water, irrigation and crops", [
        f"{V['n_cand']} candidate zones span the arid, semi-arid and seasonally dry margins (table S25): river and dam "
        "water in the Ord, Gilbert–Flinders, Darwin and Mitchell catchments and water harvested from the Fitzroy (WA) "
        "[[ord,fgara,nawra]]; the La Grange aquifer near Broome [[lagrange]]; brackish groundwater in the Ti Tree basin "
        "[[titree]]; and seawater from the Pilbara, Gascoyne, Spencer Gulf and Far West Coast of South Australia, piped "
        "15–480 km inland to the Woomera plateau and the Murchison. Fresh-water zones are capped by statutory or assessed "
        "limits: 30 kha in the Ord, 25 kha in the Gilbert, 43 GL a year from La Grange, 5 GL a year from Ti Tree, and the "
        "NAWRA estimates for the Fitzroy (160,000 ha of one dry-season crop, up to 1,700 GL), the Darwin catchments "
        "(436 GL from two dams) and the Mitchell (140,000 ha year-round, 2,800 GL). Dry-season zones grow hemp only. "
        "Table 3 sets out the legal standing of each fresh source. The central case is prospective freshwater "
        "development with the Fitzroy excluded under current Western Australian policy: it excludes "
        "the Fitzroy, where Western Australia decided in October 2023 that no new surface water will be licensed and the "
        "April 2026 draft Fitzroy–Derby plan keeps allocation limits at current licences [[wa_fitzroy,wa_fitzroy_plan]]. "
        "It includes the Darwin and Mitchell dams, which NAWRA identified but which would need new dams and new water "
        "plans: the current Mitchell plan holds only 70 GL of unallocated reserves [[qld_mitchell]]. Two alternatives "
        "bracket it: the full NAWRA resource including the Fitzroy, and a current-plan resource envelope (Ord, Gilbert, "
        "La Grange and the 55 GL Mitchell general reserve). The envelope is not water already licensed to this use: "
        "Queensland will release further Gulf water only after its plan review [[qld_gulf]], the 55 GL Mitchell "
        "release is not a licence awarded to the project, and Ord Stage 3 on the Keep River plains is under a full "
        "federal environmental impact assessment [[ord3_eis]]; two tighter cases therefore drop the Gilbert, and the "
        "Gilbert and the Ord. For zone z the cost per m³ "
        "taken at the source is",
        "EQ c_{w,z} = c_{desal,z} + c_{charge,z} + (K_{PV,z} + K_{pump,z} + K_{bat,z} + K_{store,z} + K_{pipe,z}) / V_{z}\t(1)",
        "EQ e_{p,z} = ρg[H_{z} + f(L_{z} + L_{d})] / (3.6 × 10^{6} η_{p})\t(2)",
        "where c_{desal,z} is the desalination cost, c_{charge,z} the water charge (NAWRA and FGARA dam water, A$0.25–0.35 "
        "per m³), K the annualised capital and fixed costs of the zone's PV, pumps, batteries, storage and mains, V_{z} "
        "the water taken a year, e_{p,z} the pumping energy (kWh m⁻³), H_{z} the static head, L_{z} the main length, "
        "L_{d} = 25 km of distribution, f = 1 m km⁻¹ the design friction gradient and η_{p} = 0.78 the wire-to-water "
        "efficiency. Northern rivers flow in the wet season while the crops are irrigated in the dry season, so each "
        "fresh-water zone is sized chronologically (fresh_fleet.py): over every hour of 2015–2024 at the nearest ERA5 site, "
        "irrigation demand follows the crop season (May–September for dry-season hemp, April–November otherwise, weighted "
        "by solar radiation); dam water is released from the NAWRA or FGARA dams, whose seasonal storage and evaporation "
        "are inside their published yields, loses 10% in river and channel conveyance, and is lifted by PV pumps with "
        "optional batteries into a farm buffer dam; groundwater is pumped the same way; and Fitzroy water harvesting "
        "pumps river flow into ringtanks in January–March only, which then carry the whole dry season. Open-water "
        "evaporation is pan evaporation (2.5–3.0 m a year) × 0.8. The cheapest combination of pump, PV, battery and "
        "storage size whose storage never runs dry in any hour of the ten years is kept, and mains are sized for the peak "
        f"pumped flow. The chosen zones keep {V['ff_buf_lo']}–{V['ff_buf_hi']} days of peak demand in buffer dams and "
        f"{V['ff_bat_lo']}–{V['ff_bat_hi']} hours of battery, and lose {V['ff_loss_lo']}–{V['ff_loss_hi']}% of the water "
        f"taken to evaporation and conveyance; Fitzroy ringtanks would need {V['fz_ring']} times the season's net demand "
        f"and lose {V['fz_evap']}% of the water taken to evaporation (table S33). NAWRA and FGARA dams and water harvesting "
        "supply their full volume in 85% of years [[nawra,fgara]]; assuming half supply in the other years, a screening "
        "assumption that the NAWRA reliability figure does not itself establish, expected yields there are multiplied "
        "by 0.925. This hydrological reliability is separate from electricity-system reliability, which the hourly "
        "model verifies (section 2.6). The dam water charge stands in for the capital of the new dams; it is doubled "
        "and tripled in sensitivity cases. Fresh-water reservoirs must end the ten years holding at least their "
        "initial inventory, while desalination reservoirs may end within one day of mean demand of theirs; batteries "
        "start empty, so no initial inventory is counted as free. Desalination runs on its own PV and batteries, off the grid: for each "
        "desalination zone the plant, PV and battery were sized together in the same way, with a 60-day reservoir, "
        f"keeping the cheapest configuration whose reservoir never runs dry (A${V['fl_lo']}–{V['fl_hi']} per m³ including "
        f"energy; {V['fl_bh']} hours of battery; table S30). Seawater "
        "reverse osmosis costs A$3,000 per m³ d⁻¹, uses 3.5 kWh m⁻³ and recovers 45% of the intake [[voutchkov]]. "
        "Hemp is assumed to yield 12–14 and bamboo 12–25 t dry ha⁻¹ yr⁻¹ under drip irrigation, needing 7,500 and "
        "17,000 m³ ha⁻¹ yr⁻¹ in a rainless year [[amaducci,yuen]]. Australian trials have tested hemp varieties for "
        "grain and dual purpose, including in the Ord dry season [[agrifutures_hemp]], but not biomass yields at this "
        "scale, so yields are a Monte Carlo input (0.7–1.1 times).",
        "The supply curve ranks each zone's cheapest crop by levelised cost of diesel and jet (A$ per litre), using the "
        "calibrated electricity price and pyrolysis hydrogen, against the zone's maximum output. These are screening-level "
        "production costs at the hydrotreater: they include cultivation, delivered water, liquefaction, aqueous-phase "
        "treatment, hydrogen, CSP heat and electricity, but not nutrient make-up, the full backup-heat mix or fuel "
        "distribution, which the national model counts elsewhere, so they are not delivered fuel prices. A sweep then caps the "
        "levelised cost allowed and re-solves the national model, to show how system cost and irrigated area respond. "
        "The central case is the sweet spot of that sweep: prospective fresh-water zones other than the Fitzroy, no "
        "desalination (section 3.2).",
    ]),
    ("2.4 Liquefaction, hydrogen and heat", [
        "HTL converts each dry tonne (4.86 MWh) to 3.40 MWh of biocrude with 0.55 MWh of heat below 400 °C and 0.20 "
        "MWh of electricity [[elliott,gollakota]]; hydrotreating with 0.55 MWh (16.5 kg) of hydrogen yields 3.55 MWh of "
        "diesel and jet, up to half as jet. Conversion costs A$150 per dry tonne plus A$15 for aqueous-phase treatment "
        "(A$10–60 tested). Pyrolysis yields hydrogen holding 60.3% of the methane's lower heating value and 3.0 t of "
        "solid carbon per tonne of hydrogen, and needs 0.30 MWh of heat per MWh of hydrogen [[sanchez]]: 35% below "
        "565 °C (CSP, HTGR or electric), 25% between 565 and 750 °C (HTGR or electric) and 40% above 750 °C (electric). "
        "Gas costs A$12 per GJ (8–16 tested) with 5 kg CO₂e GJ⁻¹ of upstream emissions and 1% leakage at the "
        "fossil-methane GWP100 of 29.8 [[ar6]]. Electrolytic hydrogen is the alternative.",
        "CSP heat is priced from GenCost's solar-thermal plant with 14 hours of storage (A$5,376 per kW in 2050) "
        "[[gencost]], taking 70% of its capital as the solar field, receiver and salt store and converting at the power "
        "block's 42% efficiency, with capacity factors of 0.45–0.62 by region. This is a derived cost, not a quoted cost "
        "of an industrial heat plant, so its capital is a sensitivity (0.8–3 times). A chronological check over 2015–2024 "
        "(csp_check.py) found that 14 hours of storage serve 70% of a flat process-heat load while curtailing "
        f"{V['ck_lo']}–{V['ck_hi']}% of the solar field's output, against up to {V['ck8_hi']}% at 80%; CSP is therefore "
        "capped at 70% of each heat pool, and of the pyrolysis heat below 565 °C, and its cost raised by the curtailment. "
        "The check uses single-axis PV output as a proxy for direct normal irradiance and omits receiver efficiency, "
        "thermal and heat-exchanger losses and storage charge and discharge limits, so it screens CSP heat rather than "
        "designing an industrial thermal system. HTGRs are whole 200-MWth modules "
        "(Xe-100 class [[iaea_smr]]) at GenCost's 2050 SMR capital per kW of electricity times 0.40 kWe/kWth and a 15% "
        "premium, 90% available. Australian law prohibits licensing and approving nuclear power plants "
        "[[epbc_act,arpans]], so every reactor option here, including dedicated heat reactors whose legal classification "
        "would need clarifying, is a regulatory counterfactual.",
    ]),
    ("2.5 Nutrient and carbon balances", [
        "For each nutrient n (N, P, K) the programme imposes",
        "EQ Σ_{z,c} A_{z,c} Y_{z,c} r_{n,c} / ε_{n} = Σ_{z,c} A_{z,c} Y_{z,c} r_{n,c} ρ_{n} + M_{n}\t(3)",
        "where A_{z,c} is the area of crop c in zone z, Y_{z,c} its yield, r_{n,c} the nutrient removed per dry tonne "
        "(hemp 10, 1.8 and 14 kg; bamboo 5.5, 0.9 and 9 kg), ε_{n} the share of applied nutrient taken up (N 0.65, P "
        "and K 0.85), ρ_{n} the share of the harvest's nutrient returned to the field in the HTL aqueous phase, "
        "hydrotreater ammonia and spread hydrochar (N 0.70, P 0.75, K 0.85) [[leow]] and M_{n} the make-up: nitrogen as "
        "the model's own green ammonia, phosphorus and potassium bought. Recovery is a Monte Carlo input (0.5–1.0 "
        "times), because numerical closure does not show that recovered nutrients are bioavailable or that repeated "
        "application is benign; aqueous-phase toxicity, salinity and leaching need field trials. Three carbon quantities "
        "are kept apart: life-cycle emissions of the energy supply; fossil carbon retained as carbon black, which is "
        "carbon that is never oxidised, not a removal of atmospheric CO₂; and potential durable biogenic removal, half "
        "the hydrochar carbon [[lehmann]], reported beside the life-cycle total and never inside it.",
    ]),
    ("2.6 Hourly electricity model, uncertainty and reported cost", [
        "A chronological model plans wind, solar, batteries, turbines on stored renewable methane, electrolysers, "
        "hydrogen storage and inter-regional links for the loads the annual model sets, over 2015–2024 weather "
        "[[era5,aemo_isp]], and the two models are iterated until prices and loads agree. HTL, pyrolysis auxiliaries and "
        "electric process heat are grid loads in that model. The irrigation pumps and any desalination plants are "
        "off the grid on their own PV and batteries; both were sized by the chronological simulations of section 2.3 "
        "(fresh_fleet.py and water_fleet.py), which use the same ERA5 years but are separate from the national hourly "
        "model, and their PV and battery life-cycle emissions are counted. The reported system cost replaces the annual model's stylised electricity "
        "supply by the cost of the hourly model's final fleet, verified in every hour of every weather year. A Monte Carlo "
        "analysis draws 1,000 sets of finance, technology, kelp, residue, catenary, firming, water, gas, crop-yield, "
        "nutrient-recovery, aqueous-treatment and CSP inputs and re-solves the annual model; the hourly "
        f"reconciliation adjustment (A${V['mc_off']} billion) is held fixed rather than re-optimised for each draw. "
        "The draws keep the central case's water-development envelope and its nuclear prohibition, so they measure "
        "cost robustness given that envelope, not the chance that the water will be approved; the HTGR capital draw "
        "is inactive because reactors are not permitted in them. "
        "Life-cycle emissions use ICAO CORSIA default values for biofuels [[icao_corsia]] and harmonised values for power "
        f"[[nrel_lca]]. The code regenerates every number, figure and document and runs {V['n_tests']} tests.",
    ]),
]

RESULTS = [
    ("3.1 The least-cost system", [
        f"The system replaces all {V['dem']} TWh (Figs. 2 and 6). Cars, utes and vans become battery-electric; trucks use "
        f"batteries and {V['n_corr']} catenary corridors ({V['corr_names']}, {V['ers_km']} km); mines electrify most of "
        f"their load; ships use methanol, ammonia and methane; aviation uses renewable jet. Irrigated hemp and bamboo "
        f"supply {V['fuel']} TWh ({V['fuel_gl']} GL diesel-equivalent) of diesel and jet from {V['harvest']} Mt of dry "
        f"biomass; electrofuels supply {V['eft']} TWh and kelp grows on {V['kelp']} km². Without the irrigated chain the "
        f"annual model costs A${V['save_bn']} billion a year more. {V['reactor_txt']}.",
    ]),
    ("3.2 The liquid-fuel sweet spot", [
        f"The supply curve (Fig. 4A and B) has two tiers. River, dam and aquifer water in the north delivers diesel and jet at "
        f"A${V['sc_f_lo']}–{V['sc_f_hi']} per litre before tax (screening production cost), close to fossil diesel "
        f"at A${V['d26']} on the 2026 average and below A${V['d26p']} in October 2026. Desalinated seawater raises the "
        f"least-cost option of each seawater zone to A${V['sc_d_lo']}–{V['sc_d_hi']} per litre; brackish Ti Tree water, "
        f"limited to 5 GL a year, gives A${V['sc_bw']}. Fitzroy water harvesting, once ringtanks have to carry the "
        f"whole dry season and lose {V['fz_evap']}% of the water taken to evaporation, gives A${V['fz_l']}, "
        + ("dearer than brackish water" if float(V['fz_l']) > float(V['sc_bw']) else "as dear as brackish water")
        + ", so it falls outside the sweet spot on cost as well as on policy. These are still below Fischer–Tropsch electrofuel at A${V['eft_l']}, which is why an "
        f"unconstrained optimum takes it, but far above any petroleum price. Capping the allowed cost (Fig. 4C) shows "
        f"the sweet spot. Fresh water alone captures {V['save_share']}% of the saving available from irrigation; allowing "
        f"desalination saves a further A${V['desal_save_extra']} billion a year but needs {V['desal_area']} kha, "
        f"{V['dz_m3d']} million m³ per day of reverse osmosis (about {V['dz_plants']} plants of 500,000 m³ d⁻¹), "
        f"{V['dz_pv']} GW of PV and {V['dz_bat']} GWh of batteries off the grid, A${V['dz_capex']} billion of water "
        f"capital, {V['dz_intake']} GL a year of seawater intake and {V['dz_brine']} GL of brine (table S30). We adopt the "
        f"fresh-water tier as the central case: the extra saving of desalination is small against its scale and "
        f"environmental risk.",
        f"In the central case, prospective freshwater development without the Fitzroy, {V['n_chosen']} zones are irrigated: {V['chosen_names']}. They grow {V['hemp_kha']} kha of "
        f"hemp and {V['bamb_kha']} kha of bamboo on {V['water']} km³ ({V['water_gl']} GL) of water a year at "
        f"A${V['w_lo']}–{V['w_hi']} per m³ (Fig. 3, Table 2). The fuel costs A${V['crop_l_lo']}–{V['crop_l_hi']} per litre "
        f"(A${V['crop_l']} on average). The sweet spot is robust: {V['mc_area_txt']}, and with water 50% dearer or "
        f"yields 30% lower the area {V['robust_txt']}, because the fresh tier stays cheaper than electrofuels even then. "
        f"Lower yields cost A${V['s_yields_x0.7_cost']} billion a year; halving every zone limit leaves "
        f"{V['s_zone_caps_x0.5_area']} kha (A${V['s_zone_caps_x0.5_cost']} billion).",
        f"Water policy matters more than water cost (Table 3). Adding the Fitzroy, the full physical resource NAWRA "
        f"identified, irrigates {V['fr_area']} kha, supplies {V['fr_fuel']} TWh and saves A${V['fr_d']} billion a year "
        f"in the annual model (about A${V['fr_rc']} billion a year with the hourly adjustment held fixed, an indicative "
        f"figure that was not re-verified hour by hour). The central case already depends on {V['pros_kha']} kha "
        f"({V['pros_gl']} GL a year) in the {V['pros_names']} catchments, which need new dams and new water plans. With "
        f"the current-plan resource envelope (Ord, Gilbert, La Grange and the 55 GL Mitchell general reserve) "
        f"{V['cp_area']} kha supply {V['cp_fuel']} TWh and the system costs A${V['cp_d']} billion a year more, about "
        f"A${V['cp_rc']} billion with the fixed hourly adjustment, {V['cp_vs26']} the 2026 petroleum estimate. Dropping "
        f"the Gilbert leaves {V['cg_area']} kha ({V['cg_gl']} GL, {V['cg_fuel']} TWh; A${V['cg_d']} billion more than "
        f"central), and dropping the Gilbert and the Ord leaves {V['cgo_area']} kha ({V['cgo_gl']} GL, {V['cgo_fuel']} "
        f"TWh; A${V['cgo_d']} billion more, about A${V['cgo_rc']} billion with the fixed adjustment, {V['cgo_vs26']} the "
        f"2026 estimate); with no irrigated chain at all it would be about A${V['none_rc']} billion. Every case meets "
        f"all transport demand: irrigation is an economic opportunity, not a condition of the transition. Doubling or "
        f"tripling the dam water charge, as a proxy for full dam capital, costs A${V['dc2_d']} or A${V['dc3_d']} "
        f"billion a year and " + (f"leaves the irrigated area at {V['dc2_area']} kha." if V['dc2_area'] == V['dc3_area'] == V['area_kha']
        else f"leaves {V['dc2_area']} or {V['dc3_area']} kha irrigated."),
    ]),
    ("3.3 Infrastructure", [
        f"Table 2 sizes the central irrigation system. The zones need {V['pump']} TWh a year of solar pumping from "
        f"{V['pv_pump']} GW of dedicated PV and {V['bat_pump']} GWh of batteries, {V['res_gl']} GL of farm buffer "
        f"storage (about {V['res_km2']} km² of water surface at 4 m depth, losing {V['evap_gl']} GL a year to "
        f"evaporation), {V['conv_gl']} GL a year of river and channel conveyance losses and A${V['capex']} billion of "
        f"water capital, besides the NAWRA and FGARA dams paid for through the water charge. No seawater is taken in and no brine discharged. Table S30 gives the same quantities for every "
        f"desalination zone of the least-cost alternative.",
    ]),
    ("3.4 Hydrogen and heat: solar thermal against reactors", [
        f"Hydrotreating needs {V['h2']} TWh of hydrogen ({V['h2_kt']} kt) a year, all from methane pyrolysis of "
        f"{V['gas_pj']} PJ of natural gas at about A${V['pyro_c']} per MWh (A${V['pyro_kg']} per kg). Electrolytic "
        f"hydrogen would add A${V['nopyro']} billion a year; at A$16 per GJ for gas the model switches to electrolysis. "
        f"Pyrolysis heat comes {V['ph_csp']} TWh from CSP below 565 °C, {V['ph_htgr']} TWh from HTGRs and {V['ph_el']} "
        f"TWh from electric heating. Across all process heat CSP supplies {V['csp_heat']} TWh a year and reactors "
        f"{V['htgr_heat']} TWh. CSP heat costs A${V['csp_lo']}–{V['csp_hi']} per MWh by region after storage curtailment, "
        f"against A${V['htgr_c']} for an HTGR, A${V['smr_c']} for heat-only light-water SMR steam, A$46 for heat pumps "
        f"below 150 °C and about A$99 for electric heating (Fig. 7D). The central case builds no reactor because "
        f"Australian law prohibits nuclear power [[epbc_act,arpans]]; as a counterfactual, {V['np_txt']}. Without CSP and "
        f"with reactors permitted, {V['nocsp_mod']} HTGR "
        f"module{'s are' if V['nocsp_mod'] != '1' else ' is'} "
        f"built{'' if False else ''} and the system costs A${V['nocsp_gap']} billion a year more; without CSP or HTGRs, A${V['noboth_gap']} "
        f"billion more. With reactors permitted, HTGRs enter only when CSP capital is {V['csp_entry']} times the "
        f"derived value. CSP electricity at A${V['csp_el_c']} per MWh supplies {V['csp_el']} TWh, "
        f"because firmed wind and solar deliver direct loads at A${V['el_dir']}.",
    ]),
    ("3.5 Nutrients, carbon and emissions", [
        f"The nutrient balance closes exactly (Fig. 5B). The crops remove {V['N_rem']} kt of nitrogen, {V['P_rem']} kt "
        f"of phosphorus and {V['K_rem']} kt of potassium a year; recycling supplies {V['N_recpct']}%, {V['P_recpct']}% and "
        f"{V['K_recpct']}% of what is applied. Halving recovery costs A${V['nrec_low']} billion a year and aqueous-phase "
        f"treatment at A$60 per tonne A${V['aq60']} billion. Life-cycle emissions of the energy supply fall from "
        f"{V['wtw0']} to {V['wtw1']} Mt CO₂e a year, by {V['wtwp']}% ({V['wtw_lo']}–{V['wtw_hi']}% across factor ranges; "
        f"Fig. 7C), including {V['em_tot']} Mt from the irrigated chain's gas supply, fertiliser N₂O, mining and off-grid "
        f"PV. Separately, pyrolysis keeps {V['fossil_ret']} Mt CO₂e of fossil carbon solid as carbon black ({V['cb_kt']} "
        f"kt C, {V['cb_tha']} t ha⁻¹ on the fields), which is not a removal, and the hydrochar offers up to {V['cdr']} Mt "
        f"of potential durable biogenic removal; counting that potential the cut would be {V['wtwp_net']}%.",
    ]),
    ("3.6 Cost against 2025 and 2026 petroleum", [
        f"With the hourly-verified electricity fleet the system costs A${V['cost']} billion a year (annual model "
        f"A${V['cost_a']} billion). Pre-tax petroleum cost A${V['f25']} billion at 2025 prices; the Brent-indexed "
        f"January–October 2026 estimate is A${V['f26']} billion and the October 2026 high-price case A${V['f26p']} billion "
        f"(Fig. 7A). The system is {V['vs25']}% dearer than 2025 petroleum, {V['vs26_abs']}% {V['vs26_cmp']} the 2026 "
        f"estimate and {V['vs26p']}% cheaper than October 2026, and breaks even at Brent US${V['be']}. Across 1,000 Monte "
        f"Carlo draws the cost has a median of A${V['mc_med']} billion (5th–95th percentile {V['mc5']}–{V['mc95']}); it is "
        f"cheaper than 2025 petroleum in {V['mc_b25']}% of draws, than the 2026 estimate in {V['mc_b26']}% and than "
        f"October 2026 in {V['mc_b26p']}%, and breaks even at a median Brent of US${V['mc_be']} ({V['mc_be5']}–"
        f"{V['mc_be95']}). The median lies above the central case because most input ranges reach further above "
        f"the central learning values than below them (finance 3–7% around 4%, electrolyser capital 0.7–1.6 times, "
        f"PV capital 0.8–1.4 times, crop yields 0.7–1.1 times), and the hourly adjustment is held fixed. These shares "
        f"describe the spread of our assumptions, not a probability of future competitiveness. Raising gas to A$18 per GJ and renewable, electrolyser, CSP and water costs by 20% together "
        f"adds A${V['s_correlated_energy_stress_cost']} billion (about A${V['stress_rc']} billion with the hourly "
        f"adjustment), still below the October 2026 bill.",
        f"Firming relies on stored methane. Turbines burn on average {V['ch4_need']} TWh of methane a year, but in "
        f"the worst weather years far more, so the ten-year inventory needs a store of {V['ch4_store']} TWh "
        f"({V['ch4_store_pj']} PJ) holding {V['ch4_open']} TWh at the start, costed at A${V['ch4_store_bn']} billion a "
        f"year. That is about the combined capacity of Australia's existing underground gas stores (Iona about 26 PJ, "
        f"Silver Springs 35 PJ, Roma more than 50 PJ, with small LNG and Newcastle stores) [[gas_storage]], which "
        f"serve today's gas market and sit in the east. Using them, or building depleted-field or salt-cavern storage "
        f"near the turbines, is assumed rather than designed; a storage cost five times higher would add "
        f"A${V['ch4_store_x5']} billion a year.",
    ]),
]

DISCUSSION = [
    "Three engineering results stand out. First, the irrigated biomass chain has a sweet spot set by water: northern "
    "river, dam and aquifer water grows diesel and jet near the price of 2026 petroleum, while desalinated water "
    "raises the cost two- to fourfold and multiplies the infrastructure. Second, in a sunny country concentrated solar heat "
    "with salt storage is the cheapest source of process heat below 565 °C, so Australia's prohibition of nuclear "
    "power costs almost nothing here: even where reactors are permitted, nuclear heat enters only if CSP costs "
    "about three times its derived value; this differs from the companion analyses for Spain and Canada, where reactors "
    "play a larger role, which suggests the shared framework does not favour one technology regardless of geography "
    "[[spain_ssrn]]. Third, methane pyrolysis is the cheaper hydrogen for hydrotreating below about A$16 per GJ of gas, "
    "and its carbon black, with the liquefaction nutrients and hydrochar, closes the field balances.",
    "The limits are those of a screening model. Hemp and bamboo biomass yields at this scale have not been "
    "demonstrated in Australia; northern water development is contested and governed by state plans, native title and "
    "the rights and interests of Traditional Owners, who retain significant roles in water planning [[nawra]], and the "
    "central case still relies on prospective Darwin and Mitchell dams that no current plan provides for; the "
    "freshwater simulation uses monthly crop schedules and NAWRA's 85% reliability rather than modelled river flows "
    f"and drought sequences, and its solar data come from ERA5 sites {V['site_km_lo']}–{V['site_km_hi']} km from the "
    "irrigation zones; new dams enter only through the water charge; HTL "
    "aqueous-phase recovery, carbon black on these soils, salinity and leaching need field trials; CSP costs are "
    "derived from electricity plants and its storage was checked against a PV-based proxy for direct irradiance, "
    "without receiver, thermal-loss or charge-rate limits; HTGR "
    "costs rest on overseas designs and nuclear power is prohibited in Australian law; the 2026 comparator is "
    "Brent-indexed; and the Monte Carlo analysis holds the hourly reconciliation fixed. The fossil gas used for "
    "pyrolysis keeps a fossil supply chain, with its leakage, in an otherwise renewable system.",
]

CONCLUSIONS = [
    f"Australia can replace all of its transport fuel at A${V['cost']} billion a year in a central 2050 case, "
    f"{V['vs25']}% above 2025 petroleum, {V['vs26_abs']}% {V['vs26_cmp']} a Brent-indexed 2026 estimate and "
    f"{V['vs26p']}% below the October 2026 high, with a Monte Carlo median of A${V['mc_med']} billion, while cutting "
    f"life-cycle emissions by {V['wtwp']}%. The sweet spot for irrigated fuel is prospective freshwater development: "
    f"with the Fitzroy excluded under current Western Australian policy, {V['area_kha']} kha in the north yield {V['fuel']} TWh of diesel and jet at A${V['crop_l_lo']}–{V['crop_l_hi']} per litre, and desalinated "
    f"water adds little saving at a very large scale. Of that fresh water, {V['pros_pct']}% depends on Darwin and "
    f"Mitchell dams and water plans not yet approved; with only the current-plan envelope, or less, the system "
    f"still meets all transport demand at a higher cost. Which northern water is legally available matters more "
    f"than its price. With nuclear power prohibited, solar thermal heat drives the liquefaction and "
    f"pyrolysis plants, and the nutrient balances close with recycling and green ammonia.",
]

NEW_REFS = {
    "steo": "U.S. Energy Information Administration, Short-Term Energy Outlook, November 2026 (EIA, 10 November 2026).",
    "gollakota": "A. R. K. Gollakota, N. Kishore, S. Gu, A review on hydrothermal liquefaction of biomass. Renew. Sustain. Energy Rev. 81, 1378–1392 (2018).",
    "sanchez": "N. Sánchez-Bastardo, R. Schlögl, H. Ruland, Methane pyrolysis for zero-emission hydrogen production: a potential bridge technology from fossil fuels to a renewable and sustainable hydrogen economy. Ind. Eng. Chem. Res. 60, 11855–11881 (2021).",
    "irena": "International Renewable Energy Agency, Renewable Power Generation Costs in 2023 (IRENA, Abu Dhabi, 2024).",
    "iaea_smr": "International Atomic Energy Agency, Advances in Small Modular Reactor Technology Developments: A Supplement to IAEA Advanced Reactors Information System (ARIS), 2022 Edition (IAEA, Vienna, 2022).",
    "lehmann": "J. Lehmann et al., Biochar in climate change mitigation. Nat. Geosci. 14, 883–892 (2021).",
    "leow": "S. Leow et al., Prediction of microalgae hydrothermal liquefaction products from feedstock biochemical composition. Green Chem. 17, 3584–3599 (2015).",
    "ord": "Department of Water, Western Australia, Ord surface water allocation plan (Government of Western Australia, October 2013).",
    "fgara": "CSIRO, Flinders and Gilbert Agricultural Resource Assessment: a report to the Australian Government (CSIRO, 2013).",
    "nawra": "CSIRO, Northern Australia Water Resource Assessment: key findings for the Fitzroy, Darwin and Mitchell catchments (CSIRO, July 2018).",
    "lagrange": "Department of Water, Western Australia, La Grange groundwater allocation plan (Government of Western Australia, 2010).",
    "titree": "Northern Territory Government, Ti Tree Water Allocation Plan 2020–2030 (Northern Territory Government, 2020).",
    "voutchkov": "N. Voutchkov, Desalination Project Cost Estimating and Management (CRC Press, Boca Raton, 2018).",
    "amaducci": "S. Amaducci et al., Key cultivation techniques for hemp in Europe and China. Ind. Crops Prod. 68, 2–16 (2015).",
    "yuen": "J. Q. Yuen, T. Fung, A. D. Ziegler, Carbon stocks in bamboo ecosystems worldwide: estimates and uncertainties. For. Ecol. Manage. 393, 113–138 (2017).",
    "agrifutures_hemp": "AgriFutures Australia, Industrial Hemp Variety Trials: Final Report – Kununurra, Western Australia (AgriFutures Australia; trials 2022–2024; accessed December 2026).",
    "ar6": "P. Forster et al., The Earth's energy budget, climate feedbacks and climate sensitivity, in Climate Change 2021: The Physical Science Basis, chap. 7 (Cambridge Univ. Press, 2021).",
    "ipcc_n2o": "Intergovernmental Panel on Climate Change, 2019 Refinement to the 2006 IPCC Guidelines for National Greenhouse Gas Inventories, vol. 4, chap. 11 (IPCC, 2019).",
    "wa_fitzroy": "Government of Western Australia, Water allocation planning in the Fitzroy – Policy position paper (Department of Water and Environmental Regulation, Perth, October 2023).",
    "wa_fitzroy_plan": "Department of Water and Environmental Regulation, Consultation draft Fitzroy–Derby water resources management plan: policy and guidance, Water Resource Allocation and Planning Report 80 (Government of Western Australia, April 2026).",
    "qld_mitchell": "Queensland Government, Identifying unallocated water in the Mitchell water plan area; Mitchell unallocated water release (Business Queensland, accessed December 2026).",
    "qld_gulf": "Queensland Government, Unlocking water in the Gulf water plan area (Department of Local Government, Water and Volunteers, accessed December 2026).",
    "gas_storage": "Department of Industry, Science and Resources, Future Gas Strategy, chapter 5: Adapting gas and electricity markets (table of Australia's gas storage facilities, from AEMO) (Australian Government, 2024); Argus Media, Australia's Origin increases gas storage investment (12 February 2026).",
    "ord3_eis": "Environmental Justice Australia, Federal Environment Minister declares Ord 3 (Sweetwater Agricultural Development Stage 1) subject to a full environmental impact statement (press release, 29 April 2026); NT EPA, Sweetwater Agricultural Development Stage 1, draft terms of reference.",
    "north1987": "W. J. North, Biology of the Macrocystis resource in North America, in M. S. Doty, J. F. Caddy, B. Santelices (eds), Case Studies of Seven Commercial Seaweed Resources, FAO Fisheries Technical Paper 281 (FAO, Rome, 1987).",
    "epbc_act": "Environment Protection and Biodiversity Conservation Act 1999 (Cth), s 140A (nuclear installations).",
    "arpans": "Australian Radiation Protection and Nuclear Safety Act 1998 (Cth), s 10 (prohibition of certain nuclear installations).",
}
BD.REFDB.update(NEW_REFS)

SM_V8 = ("Irrigated biomass chain, CSP and HTGR (versions 8 to 13)", [
    "agro.py adds the irrigated biomass chain to the national programme; zones, crops, costs and sources are in tables "
    "S25, S26 and S31. Water cost follows equation (1). Version 10 sizes fresh-water supply chronologically "
    "(fresh_fleet.py, table S33): for each fresh zone a grid of pump size (0.6–3 times the peak-month mean flow), PV "
    "size, battery (0–24 h) and buffer storage (0.5–60 days of peak-month demand), or for the Fitzroy ringtank volume "
    "(1–2 times the season's net demand) with pumping in January–March only, is simulated over every hour of "
    "2015–2024, open-water evaporation and conveyance losses are tracked, mains are costed at the peak pumped flow, and "
    "the cheapest configuration that never runs dry is kept. The water taken, not the water delivered, counts against "
    "statutory caps and pays the water charge. Version 9 had used a fixed 0.30 PV capacity factor, a 60-day reservoir "
    "and mains costed at the mean flow. Desalination plants run off the grid: "
    "water_fleet.py simulates every hour of 2015–2024 at the ERA5 site nearest each desalination zone for a grid of "
    "plant oversizing (1.05–3.0 times the mean flow), battery duration (0–24 h) and PV size, with demand following the "
    "monthly solar resource and a 60-day reservoir, and keeps the cheapest configuration whose reservoir never empties "
    "(table S30). Brine goes to an ocean outfall (A$0.05 per m³) or, inland, evaporation ponds (A$0.25). Each zone's "
    "area is a decision variable for each crop, bounded by its land cap and any statutory water limit. The central case "
    "excludes desalinated water (the sweet spot of section 3.2) and the Fitzroy (state policy); the full-resource and "
    "current-plans cases change only the zones and caps open (Table 3); the least-cost alternative with desalination is a "
    "scenario. Hydrogen for hydrotreating comes from pyrolysis (allocated to the hydrotreating hubs in proportion to the "
    "biocrude they receive) or electrolysis. HTGRs are binary 200-MWth modules (up to six at the pyrolysis hubs, three "
    "per heat pool). csp_check.py simulates CSP heat with 14 h of storage against a flat load at a representative site "
    "of each heat pool, using single-axis PV capacity factors as a proxy for direct irradiance (table S32).",
    "Nutrient balances are equalities for N, P and K (equation 3); make-up N enters the national ammonia balance at "
    "6.28 MWh of ammonia per tonne of N. Pyrolysis carbon is applied to the irrigated fields up to 5 t ha⁻¹ yr⁻¹ (A$25 "
    "per t) or landfilled (A$120 per t). Emissions of the chain: gas upstream 5 kg CO₂e GJ⁻¹, leakage 1% (0.5–3%) at "
    "GWP100 29.8, N₂O 5 kg CO₂e per kg N applied (half to double), P and K mining 2 and 0.5 kg per kg, crop and "
    "conversion 12 g MJ⁻¹ (7–25), CSP heat 8 g kWh⁻¹, HTGR heat 5 g kWh⁻¹, off-grid PV 35 g kWh⁻¹ and batteries 60 kg "
    "per kWh over 15 years. Carbon black (fossil carbon retained) and half the hydrochar carbon (potential durable "
    "biogenic removal) are reported separately, outside the life-cycle total. The hourly model was re-calibrated on the "
    "version 11 loads (nuclear-free, terminal storage conditions): the annual and hourly models were iterated until prices, wind share and loads agreed, then the "
    "final hourly pass, the one-hour adequacy pass, the verification of the fixed fleet in every year 2015–2024 and the "
    "direct-loads-only case were re-run. From version 10 the hourly model prices turbine methane at the annual "
    f"model's incremental cost of one more TWh of methane (A${V['ch4_p']} per MWh) rather than at the methane dual, "
    "which is degenerate when coproduct methane or its methanol outlet sits at a bound and can then fall far below "
    "the cost of further supply. The mechanism tests (daily-flexible and flat industrial demand, hydrogen-store "
    "cost sensitivity, 7% finance) and the time-resolution and coincidence checks refer to the version 7.1 loads "
    "(tables S19–S21). The Monte Carlo analysis adds water cost (0.7–1.5 times), gas price (A$8–16 per GJ), crop yield "
    "(0.7–1.1), nutrient recovery (0.5–1.0), aqueous treatment (A$10–60 per t), CSP capital (0.8–1.5) and HTGR capital "
    "(0.6–1.4) to the draws of version 7.1, with the hourly reconciliation held fixed. Since version 11 the HTGR draw "
    "has no effect, because reactors are not permitted in the central case or its draws; the irrigated area is the "
    "same in every draw because the draws keep the central water envelope.",
])


def _zone_rows(zs, only=None):
    rows = []
    for z, d in zs.items():
        if only and not only(d):
            continue
        rows.append((d["name"], d.get("supply", d["src"]), f"{d['area_mha'] * 1000:,.1f}", f"{d['water_km3'] * 1000:,.0f}",
                     f"{d['water_aud_m3']:.2f}", f"{d['head_m']:.0f} / {d['km']:.0f}", f"{d['pump_mw']:,.0f}",
                     f"{d['main_m3s']:.1f}", f"{d['reservoir_gl']:,.0f} / {d['reservoir_km2']:,.0f}",
                     f"{d['evaporation_gl']:,.0f} / {d.get('conveyance_loss_gl', 0):,.0f}", f"{d['desal_m3d'] / 1e6:.2f}",
                     f"{d['pv_gw_desal'] + d['pv_gw_pumping']:.2f}",
                     f"{d['battery_gwh_desal'] + d.get('battery_gwh_pumping', 0):.1f}", f"{d['intake_gl']:,.0f} / {d['brine_gl']:,.0f}",
                     f"{d['brine_salinity_g_l']:.0f}", f"{d['capex_total_bn']:.2f}"))
    return rows


ZHEAD = ["Zone", "Supply", "Area kha", "Water taken GL/yr", "A$/m³", "Head m / main km", "Pumps MW", "Peak main flow m³/s",
         "Storage GL / km²", "Evap. / conveyance loss GL/yr", "RO million m³/d", "PV GW", "Battery GWh", "Intake / brine GL/yr",
         "Brine g/L", "Water capital A$ bn"]


TIER_TXT = {"current": "Current-plan envelope", "prospective": "Prospective (new dams and plan)", "excluded": "Closed by policy"}


def water_tier_table(doc, size=8.0):
    rows = []
    cases = (FR, CP, CG, CGO)
    for z in ("ord", "gilbert", "lagrange", "mitchell", "darwin", "fitzroy"):
        d = Z[z]
        rows.append((d["name"].split(" (")[0], d.get("supply", d["src"]), TIER_TXT.get(d.get("tier"), ""), d.get("status", ""),
                     f"{d['water_km3'] * 1000:,.0f}") + tuple(f"{c['zones_gl'].get(z, 0):,.0f}" for c in cases))
    rows.append(("Total", "", "", "", f"{A['total_water_km3'] * 1000:,.0f}")
                + tuple(f"{sum(c['zones_gl'].values()):,.0f}" for c in cases))
    rows.append(("Irrigated area, kha", "", "", "", V["area_kha"], V["fr_area"], V["cp_area"], V["cg_area"], V["cgo_area"]))
    rows.append(("Annual cost vs central (loads free), A$ bn", "", "", "", "0.00", f"-{V['fr_d']}", f"+{V['cp_d']}",
                 f"+{V['cg_d']}", f"+{V['cgo_d']}"))
    table(doc, ["Zone", "Supply", "Tier", "Allocation status", "Central (prospective, no Fitzroy) GL/yr",
                "Full resource GL/yr", "Current-plan envelope GL/yr", "Envelope without Gilbert GL/yr",
                "Envelope without Gilbert and Ord GL/yr"], rows, size=size)


def si_v8(doc):
    head(doc, "S-v10. Irrigated biomass chain, the liquid-fuel sweet spot, CSP against reactors, nutrients and 2026 prices")
    para(doc, "Table S25. Candidate irrigation zones, limits and the central solution.", bold=True)
    rows = [(d["name"], d["src"], f"{d['km']:.0f}", f"{d['head_m']:.0f}", f"{d['water_aud_m3']:.2f}",
             f"{d['cap_mha'] * 1000:,.0f}" + (f"; {d['water_cap_gl']:.0f} GL" if d.get("water_cap_gl") else ""),
             f"{d['area_mha'] * 1000:,.1f}", f"{d['water_km3'] * 1000:,.0f}") for z, d in Z.items()]
    table(doc, ["Zone", "Source", "Main km", "Total head m", "Water A$/m³", "Cap kha (water)", "Irrigated kha",
                "Water GL/yr"], rows, size=6.8)
    para(doc, "Table S26. Crops and conversion (screening values).", bold=True)
    rows = [(c, f"{d['yield_trop']:.0f} / {d['yield_temp']:.0f}", f"{d['water']:,.0f}", f"{d['cost']:,.0f}",
             " / ".join(f"{x:g}" for x in d["npk"])) for c, d in AG.CROPS.items()]
    table(doc, ["Crop", "Yield t/ha tropical / temperate", "Water m³/ha (no rain)", "Cost A$/ha", "N / P / K kg per t"], rows)
    para(doc, "Table S27. Supply curve: levelised cost of diesel and jet by zone and crop (A$ per litre, before tax).",
         bold=True)
    table(doc, ["Zone", "Crop", "Water source", "A$/L", "Max TWh/yr", "Max kha"],
          [(r["name"], r["crop"], r["src"], f"{r['aud_l']:.2f}", f"{r['twh_max']:.1f}", f"{r['area_mha_max'] * 1000:,.0f}")
           for r in sc], size=7)
    para(doc, "Table S28. Scenarios (annual model, A$ bn per year; Δ from the central case with loads free).", bold=True)
    rows = []
    for k, d in list(V8.items()) + [(f"csp capex x{k}", v) for k, v in V8["csp_capex_sweep"].items()] + \
            [(f"fuel cost cap {k}", v) for k, v in V8["fuel_cost_cap_sweep"].items()]:
        if not isinstance(d, dict) or "cost_bn" not in d:
            continue
        rows.append((k.replace("_", " "), f"{d['cost_bn']:.2f}", f"{d['cost_bn'] - B0:+.2f}",
                     f"{d.get('crop_area_mha', 0) * 1000:,.0f}", f"{d.get('crop_fuel_twh', 0):.1f}",
                     f"{d.get('pyro_h2_twh', 0):.1f} / {d.get('elec_h2_twh', 0):.1f}",
                     f"{d.get('csp_heat_twh', 0):.1f} / {d.get('htgr_heat_twh', 0):.1f}",
                     str(sum((d.get('htgr_modules') or {}).values())), f"{d['kelp_km2']:,.0f}",
                     f"{d['wtw_reduction_pct']:.1f}"))
    table(doc, ["Case", "Cost", "Δ", "Crop kha", "Crop fuel TWh", "H₂ pyrolysis / electrolysis TWh",
                "Heat CSP / HTGR TWh", "HTGR modules", "Kelp km²", "WTW cut %"], rows, size=6.3)
    para(doc, "Table S29. Nutrient balance of the irrigated fields (kt per year) and comparators before tax.", bold=True)
    table(doc, ["Nutrient", "Crop uptake", "Field losses", "Recycled from HTL", "Make-up", "Closure error"],
          [(n, f"{d['removal_kt']:.2f}", f"{d['losses_kt']:.2f}", f"{d['recycled_kt']:.2f}", f"{d['makeup_kt']:.2f}",
            f"{d['closure_kt']:.1e}") for n, d in npk.items()])
    table(doc, ["", "2025 average", "2026 Jan–Oct Brent-indexed estimate", "October 2026 high"],
          [("Brent, US$ per barrel", V["b25"], V["b26"], V["b26p"]),
           ("Fossil transport fuel bill, A$ bn per year", V["f25"], V["f26"], V["f26p"]),
           ("Diesel, A$ per litre", V["d25"], V["d26"], V["d26p"]), ("Jet, A$ per litre", V["j25"], V["j26"], V["j26p"])])
    para(doc, "Table S30. Infrastructure of every desalination zone in the least-cost alternative with desalination "
              "(off-grid PV and batteries sized hour by hour over 2015–2024).", bold=True)
    table(doc, ZHEAD, _zone_rows(DZ, lambda d: d["area_mha"] > 1e-4), size=5.6)
    table(doc, ["Zone", "Nearest ERA5 site", "A$/m³ (plant, PV, battery, O&M)", "Plant / mean flow", "Battery h",
                "PV kWh per m³", "Plant CF", "Curtailed", "Lowest reservoir, days"],
          [(z, v["site"], f"{v['cost_aud_m3']:.2f}", f"{v['desal_ratio']:.2f}", f"{v['battery_h']:.0f}",
            f"{v['pv_kwh_per_m3']:.2f}", f"{v['desal_cf']:.2f}", f"{v['curtailed_share']:.2f}",
            f"{v['min_reservoir_days']:.1f}") for z, v in FL.items()], size=6.5)
    para(doc, "Table S33. Seasonal freshwater supply sized hour by hour over 2015–2024 (fresh_fleet.py), per m³ a year "
              "delivered to the drip system.", bold=True)
    table(doc, ["Zone", "ERA5 site", "Supply", "Season", "Water taken per m³ delivered", "Storage evaporation",
                "Conveyance", "Storage m³ (buffer days)", "Pump / peak-month flow", "PV multiple", "Battery h",
                "Infrastructure A$/m³ delivered"],
          [(z, v["site"], v["supply"], v["season"], f"{v['gross_per_net']:.3f}", f"{v['storage_evap_per_net']:.3f}",
            f"{v['conveyance_per_net']:.3f}",
            f"{v['storage_m3_per_m3net']:.3f}" + (f" ({v['buffer_days']:.0f} d)" if "buffer_days" in v else " (ringtank)"),
            f"{v['pump_mult']:.2f}", f"{v['pv_mult']:.2f}", f"{v['battery_h']:.0f}", f"{v['infra_aud_per_m3net']:.3f}")
           for z, v in FF.items()], size=6.3)
    para(doc, "Table S31. Heat, hydrogen and water parameters (screening values) and sources.", bold=True)
    table(doc, ["Parameter", "Value", "Source"], [(k, v, s) for k, v, s in AG.PARAM_SOURCES], size=7)
    para(doc, "Table S32. Chronological check of CSP with 14 h of storage serving a flat heat load (share of field "
              "output curtailed).", bold=True)
    table(doc, ["Heat pool", "Site", "60% of load", "70% (cap used)", "80%"],
          [(k, v["site"], f"{100 * v['0.6']['curtailed']:.1f}%", f"{100 * v['0.7']['curtailed']:.1f}%",
            f"{100 * v['0.8']['curtailed']:.1f}%") for k, v in CK.items()])
    for n, cap in (("FigS14_heat_cascade", "Fig. S14. Heat cascades and distilled water at the proposed SMR sites "
                    "(transition screen of version 7.1; a regulatory counterfactual)."),
                   ("FigS15_smr_economics", "Fig. S15. SMR economics: national saving against module capital and net "
                    "present value of each transition site (version 7.1 analysis; a regulatory counterfactual).")):
        doc.add_picture(str(FIG / f"{n}.png"), width=Cm(15.5))
        para(doc, cap, bold=True, size=8.5)


def order_refs():
    BD._ORDER.clear()
    main = INTRO + [t for _, ps in METHODS for t in ps] + [t for _, ps in RESULTS for t in ps] + DISCUSSION + CONCLUSIONS
    for t in main:
        BD._scan(t)
    BD.N_MAIN_REFS = len(BD._ORDER)
    for t in [t for _, ps in BD.SM_METHODS for t in ps]:
        BD._scan(t)
    BD.REFS = [BD.REFDB[k] for k in BD._ORDER]
    return main


LEGENDS = [
    ("Figure 1. Conceptual overview of the integrated transport, energy and biofuel system.",
     " Illustration by the authors, not model output and not to scale: positions, corridors and flows are schematic, "
     "water routes are local to each development region, and wind generation is onshore. The modelled system, with "
     "its locations and quantities, is shown in Figures 2 and 3."),
    ("Figure 2. The modelled transport, energy and biofuel system in 2050 (central case).",
     " Highways built with catenary (each corridor a yes-or-no investment) and other freight highways; irrigated hemp "
     "and bamboo zones (hatched squares, area to scale; numbered as in Figure 3) with their dam, river or aquifer "
     "sources; biocrude routes and natural-gas feed to the pyrolysis and hydrotreating hubs (A–C); kelp farms (filled) "
     "and kelp zones not chosen (outline); grain belts supplying crop residues and fish-feed crops; the regions of the "
     "wind and solar fleet; heat and seafood users; and the SMR sites examined as a counterfactual, none of which is "
     "built (their transition values are in Fig. S15). Terrain shading is schematic (wetter green, drier ochre); "
     "coastline generalised; scale true at 28° S."),
    ("Figure 3. Irrigated fuel crops, water and nutrients.",
     " Candidate irrigation zones (numbered; filled squares chosen in the central case, area to scale), their water "
     "sources, solar-pumped mains with seasonal or buffer storage (colour: delivered water cost), CSP heat at the HTL plants and "
     "pyrolysis hubs (suns), biocrude routes to the methane-pyrolysis and hydrotreating hubs (dashed; carbon black "
     "returns along them) and natural-gas feed. Desalination zones, and the Fitzroy (closed to new surface-water "
     "licences), are candidates excluded from the central case."),
    ("Figure 4. The liquid-fuel sweet spot.",
     " (A) Supply curve: levelised cost of diesel and jet from each zone's cheapest crop against the zone's maximum "
     "output, with pre-tax fossil diesel in 2025, on average in 2026 and in October 2026 and the 2050 cost of "
     "Fischer–Tropsch electrofuel; zone numbers (Fig. 3) on the top axis, the hatched bar is closed to new "
     "licences. (B) The fresh-water tier enlarged. (C) System saving against having no irrigated chain, and irrigated "
     "area, when the levelised cost of irrigated fuel is capped; the shaded band is the fresh-water sweet spot."),
    ("Figure 5. Process flow, nutrient balance and carbon.",
     " (A) Annual flows from water to fields to diesel and jet, with the nutrient and carbon returns. (B) Nitrogen, "
     "phosphorus and potassium needed (uptake plus field losses, left bars) and supplied (recycled plus make-up, right "
     "bars). (C) Emissions of the chain, fossil carbon kept solid as carbon black (not a removal) and potential durable "
     "biogenic removal in hydrochar."),
    ("Figure 6. Annual replacement of Australian transport energy in the central 2050 case.",
     " (A) Fossil energy replaced in each segment, by replacing carrier. (B) Renewable liquid and gaseous fuels by "
     "source. (C) Electricity available from the hourly model's final wind and solar fleet (ten-year mean, curtailment "
     "included) and its uses."),
    ("Figure 7. Cost, emissions and process heat.",
     " (A) Annual system cost (hourly-verified, with the Monte Carlo 5th–95th percentile, and annual model) against the "
     "pre-tax petroleum bill at the 2025 average, the Brent-indexed January–October 2026 estimate and October 2026. "
     "(B) Cost per litre of irrigated diesel and jet (volume-weighted mean; line: range across chosen zones) against "
     "pre-tax fossil diesel and jet. (C) Life-cycle emissions of petroleum and of the system, and the system less "
     "potential biogenic removal. (D) Cost of process heat by technology in 2050 with its temperature limit."),
    ("Figure 8. Highways, firming and oil price.",
     " (A) Catenary cost per MWh of diesel replaced on each corridor (blue: built). (B) Hourly model, National "
     "Electricity Market: supply and demand in the 14 days with the least wind and solar of the weakest design year. "
     "(C) Cost of electricity to direct loads in the annual and hourly models and mechanism tests (values in brackets). "
     "(D) Break-even Brent price across 1,000 Monte Carlo draws against the 2025, 2026-average and October 2026 prices."),
]
FIG_NAMES = ["Fig1_overview_illustration", "Fig2_system_map", "Fig3_arid_land_system_map", "Fig4_supply_curve_sweet_spot", "Fig5_flow_nutrients_carbon",
             "Fig6_complete_replacement", "Fig7_cost_emissions_heat", "Fig8_highways_firming_oil"]

DATA_AV = ("The code (Python, MIT licence), processed observations, model inputs with a machine-readable provenance "
           "table, outputs and Source Data for every figure " + ("are openly available at " if COMMIT else
           "will be openly available, before submission, at ") +
           "https://github.com/bcjohnjr/Australia-SMR-Kelp-Renewable-Transport-System, release " + VERSION + " "
           "(commit " + (COMMIT or "[to be pinned after upload]") + "); a SHA-256 manifest of every file accompanies the release. One command "
           "reproduces every number, figure and document. Raw downloads (ERA5, OISST, World Ocean Atlas, ETOPO, AEMO, EIA, "
           "RBA, AIP and government workbooks) are not redistributed; a manifest lists each with URL, size and SHA-256 "
           "hash and the supplied scripts download them. A versioned snapshot will be archived with a DOI before "
           "publication.")

AI_STMT = ("Artificial Inventor/Synthetic Scientist V63, an AI agent system, was used for code development, numerical "
           "checks, plotting, drafting and document preparation. All charts and maps are drawn by the model code from its "
           "outputs; the Grid Harvester illustrations in the Supplementary Material are the authors' engineering "
           "drawings; no figure is an AI-generated image. The prompts are listed in the Supplementary Material. The "
           "authors verified the code, results and text and take full responsibility for them; the tool is not an author.")

_SUB = re.compile(r"([_^])\{([^}]*)\}")


def _runs(p, text, italic=False, size=None):
    pos = 0
    for m in _SUB.finditer(text):
        if m.start() > pos:
            r = p.add_run(text[pos:m.start()]); r.italic = italic
            if size: r.font.size = Pt(size)
        r = p.add_run(m.group(2)); r.italic = italic
        if size: r.font.size = Pt(size)
        if m.group(1) == "_":
            r.font.subscript = True
        else:
            r.font.superscript = True
        pos = m.end()
    if pos < len(text):
        r = p.add_run(text[pos:]); r.italic = italic
        if size: r.font.size = Pt(size)


def sub_para(doc, text):
    p = para(doc, "")
    _runs(p, text)
    return p


def eq_para(doc, text):
    from docx.enum.text import WD_TAB_ALIGNMENT
    body, num = text.split("\t")
    p = para(doc, "")
    p.paragraph_format.left_indent = Cm(0.8)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(16.0), WD_TAB_ALIGNMENT.RIGHT)
    _runs(p, body, italic=True)
    p.add_run("\t" + num)
    return p


def _finish_format(doc):
    """AJME house style used across the companion papers: 12-point body, justified paragraphs, centred title block."""
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    for i, p in enumerate(doc.paragraphs):
        if i < 6:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif len(p.text) > 120 and p.alignment is None:
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY


def manuscript():
    main = order_refs()
    doc = Document()
    style(doc, review=True)
    para(doc, "Research Article", italic=True, size=12)
    para(doc, TITLE, bold=True, size=14, space=8)
    para(doc, AUTHORS, size=12)
    para(doc, AFFIL, size=12, italic=True)
    para(doc, "Corresponding author: Jonathan Karl Bily, jonathan@cloudwashlaundry.com", size=12, space=10)
    head(doc, "Abstract", 12)
    para(doc, ABSTRACT)
    p = para(doc, "")
    p.add_run("Keywords: ").bold = True
    p.add_run(KEYWORDS)
    head(doc, "1. Introduction", 12)
    for t in INTRO:
        para(doc, BD.cite(t))
    head(doc, "2. Methods", 12)
    for h, ps in METHODS:
        head(doc, h, 12)
        for t in ps:
            if t.startswith("EQ "):
                eq_para(doc, t[3:])
            else:
                sub_para(doc, BD.cite(t))
    head(doc, "3. Results", 12)
    for h, ps in RESULTS:
        head(doc, h, 12)
        for t in ps:
            para(doc, BD.cite(t))
        if h.startswith("3.3"):
            para(doc, "Table 2. Irrigation infrastructure of the central case (annual quantities).", bold=True)
            table(doc, ZHEAD, _zone_rows(Z, lambda d: d["area_mha"] > 1e-4), size=6.0)
        if h.startswith("3.2"):
            para(doc, "Table 3. Fresh-water sources, their allocation status and the water used in five water cases "
                      "(annual model).", bold=True)
            water_tier_table(doc, size=6.5)
    para(doc, "Table 1. Headline results (central 2050 case).", bold=True)
    table(doc, ["Quantity", "Value"], [
        ("Transport energy replaced", f"{V['dem']} TWh/yr"),
        ("System cost, hourly-verified (annual model)", f"A${V['cost']} bn/yr (A${V['cost_a']} bn)"),
        ("Monte Carlo median (5th–95th percentile)", f"A${V['mc_med']} bn/yr ({V['mc5']}–{V['mc95']})"),
        ("Petroleum before tax: 2025 / 2026 Jan–Oct estimate / Oct 2026", f"A${V['f25']} / {V['f26']} / {V['f26p']} bn/yr"),
        ("Draws cheaper than 2025 / 2026 estimate / Oct 2026", f"{V['mc_b25']}% / {V['mc_b26']}% / {V['mc_b26p']}%"),
        ("Break-even Brent: central (Monte Carlo median)", f"US${V['be']} (US${V['mc_be']})/bbl"),
        ("Life-cycle emissions: petroleum / system / cut", f"{V['wtw0']} / {V['wtw1']} Mt CO₂e/yr / {V['wtwp']}%"),
        ("Fossil carbon kept solid; potential biogenic removal", f"{V['fossil_ret']}; {V['cdr']} Mt CO₂e/yr"),
        ("Irrigated hemp and bamboo; water", f"{V['area_kha']} kha; {V['water']} km³/yr, no desalination, no Fitzroy"),
        ("Irrigated diesel and jet", f"{V['fuel']} TWh/yr at A${V['crop_l']}/L (A${V['crop_l_lo']}–{V['crop_l_hi']})"),
        ("Pyrolysis hydrogen; natural gas", f"{V['h2']} TWh/yr; {V['gas_pj']} PJ/yr"),
        ("Process heat from CSP / reactors", f"{V['csp_heat']} / {V['htgr_heat']} TWh/yr"),
        ("HTGR modules / SMR capacity", f"{V['htgr_mod']} / {V['smr_gw']} GW"),
        ("N, P, K recycled share of applied", f"{V['N_recpct']}%, {V['P_recpct']}%, {V['K_recpct']}%"),
    ])
    head(doc, "4. Discussion", 12)
    for t in DISCUSSION:
        para(doc, BD.cite(t))
    head(doc, "5. Conclusions", 12)
    for t in CONCLUSIONS:
        para(doc, BD.cite(t))
    for lab, txt in (
            ("Disclosure statement", "No potential conflict of interest was reported by the authors."),
            ("Funding", "This research received no external funding."),
            ("Author contributions", "J.K.B.: conceptualisation, methodology, software, writing (original draft). C.P.: "
             "software, writing (review and editing). P.V.B.: visualisation, writing (review and editing). All authors "
             "approved the submitted version."),
            ("Related manuscripts", "Companion analyses for Spain and Canada use the same modelling framework with "
             "different resources, system boundaries and results; they are being prepared for joint submission to "
             "Renewable and Sustainable Energy Reviews, and an earlier Spanish version is available as a preprint "
             "[[spain_ssrn]]. The present article reports only the Australian system."),
            ("Data availability statement", DATA_AV),
            ("Use of generative AI", AI_STMT)):
        head(doc, lab, 12)
        para(doc, BD.cite(txt))
    head(doc, "Supplementary material", 12)
    para(doc, "Supplementary Material: Materials and Methods (with the irrigated biomass chain), Supplementary Text, Figs. "
              f"S1 to S15, Tables S1 to S33 and references {BD.N_MAIN_REFS + 1} to {len(BD.REFS)}; Data S1 (provenance, "
              "outputs, Source Data); Code S1.")
    head(doc, "References", 12)
    for i, r in enumerate(BD.REFS[:BD.N_MAIN_REFS], 1):
        para(doc, f"{i}. {r}", size=12, space=2)
    head(doc, "Figure captions", 12)
    for b, t in LEGENDS:
        p = doc.add_paragraph()
        p.add_run(b).bold = True
        p.add_run(t)
    for (b, _), n in zip(LEGENDS, FIG_NAMES):
        doc.add_page_break()
        doc.add_picture(str(FIG / f"{n}.png"), width=Cm(16.0))
        para(doc, b, bold=True, size=12)
    _finish_format(doc)
    path = PKG / "Submission" / f"Manuscript_AJME_{VERSION}.docx"
    doc.save(path)
    body = [BD._CITE.sub("", t) for t in main if not t.startswith("EQ ")]
    return path, words(body), words([ABSTRACT])


def cover(wc, wa):
    doc = Document()
    style(doc)
    doc.styles["Normal"].font.size = Pt(12)
    for x in ("6 December 2026", "The Editor-in-Chief", "Australian Journal of Mechanical Engineering",
              "Engineers Australia / Taylor & Francis", "", "Dear Professor Yousif,"):
        para(doc, x, space=2)
    for t in (
            f"We submit our Research Article “{TITLE}” for consideration in the Australian Journal of Mechanical "
            "Engineering.",
            "The article is an engineering systems assessment of how Australia could replace all of its transport fuel. "
            "It sizes and costs, in one least-cost national model checked hour by hour against ten weather years, a "
            "chain of process units: seasonal water storage and solar pumping sized hour by hour, off-grid "
            "reverse osmosis sized by hourly simulation, drip-irrigated hemp and bamboo, hydrothermal liquefaction, "
            "hydrotreating with hydrogen from methane pyrolysis, and process heat from concentrated solar thermal, "
            "heat pumps or electric heating, with high-temperature gas reactors and light-water small modular reactors "
            "as counterfactuals, since nuclear power is prohibited in Australia. A supply "
            "curve of the irrigation options locates a cost sweet spot for liquid fuels, and nutrient and carbon "
            "balances close exactly. The topic fits the journal's scope in energy and combustion, oil and gas "
            "processing, and manufacturing and industrial processes.",
            f"The main results are that prospective freshwater development in {V['n_chosen']} northern zones, with the "
            f"Fitzroy excluded under current Western Australian policy, grows {V['fuel']} TWh of diesel and jet a year "
            f"at A${V['crop_l_lo']}–{V['crop_l_hi']} per litre, though {V['pros_pct']}% of the water needs dams and "
            f"water plans not yet approved, and that the system still meets all demand at higher cost with only "
            f"current-plan water; that desalinated water costs far more for little extra saving; that concentrated "
            f"solar heat makes the central case reactor-free at no measurable cost ({V['np_txt']}); "
            f"that the system costs A${V['cost']} billion a year (Monte Carlo median A${V['mc_med']} billion) against "
            f"A${V['f25']}, {V['f26']} and {V['f26p']} billion for petroleum before tax at 2025 prices, a Brent-indexed "
            f"2026 estimate and October 2026; and that life-cycle emissions fall by {V['wtwp']}%.",
            "An earlier version of the national model without the irrigated biomass chain was submitted to Science and "
            "declined; the present manuscript is substantially extended and has not been published or submitted "
            "elsewhere. Companion analyses for Spain and Canada share the modelling framework but differ in resources, "
            "system boundaries and conclusions (in Australia solar heat displaces reactors); they are being prepared for "
            "joint submission to Renewable and Sustainable Energy Reviews, and an earlier Spanish version is a public "
            "preprint. We disclose this to avoid any concern about overlapping publication. All authors have approved "
            "this version and declare no competing interests. All code, data and documents reproduce with one command "
            "and " + ("are openly available (commit " + COMMIT + ")." if COMMIT else "will be openly available before "
            "submission (commit to be stated in the Data availability statement).") + " Generative AI was used for code and drafting as disclosed in the "
            "manuscript; the authors verified all content.",
            f"The main text has about {wc:,} words (abstract {wa} words), eight figures and three tables, with a "
            "Supplementary Material. We would be glad to suggest reviewers in energy systems modelling, hydrothermal "
            "liquefaction, desalination and solar thermal engineering.",
            "Yours sincerely,", "Jonathan Karl Bily, on behalf of the authors",
            "Independent researcher, Zaragoza, Spain; jonathan@cloudwashlaundry.com"):
        para(doc, t, size=12)
    _finish_format(doc)
    path = PKG / "Submission" / f"Cover_Letter_AJME_{VERSION}.docx"
    doc.save(path)
    return path


PROMPT_V8 = ("(v) for versions 8 to 13: “This was rejected by Science. Can we modify the manuscript to incorporate HTGR "
             "with methane pyrolisys from natural gas from the HGTRs for diesel and jet fuel upgrading, as well as hemp "
             "and bamboo crops using black carbon, biochar, and water nutrient waste from the HTL process, Also model "
             "using crop residua, nutrient balance, solar powered pumps, desalination, and reservoirs to provide low cost "
             "solar powered pumping of water to turn otherwise underutilized regions such as deserts into fertile "
             "crops..... Make sure to include all of this on the system maps, and that the nutrients balance out. State "
             "the reduction in CO2e emissions and a price comparison to petroleum fuels of 2026”; “let's target an "
             "Australian journal”; “Australia gets a lot of sun, so have we included concetrated solar for HTL heating "
             "and electricity? It should be modeled against reactors”; and “Alright, but the desert crops are too "
             "expensive. Find the cost sweet spot for liquid fuels, Here is the referee report fix what you agree with”, "
             "with an informal referee report on version 8; and for version 10 “The latest referee report. Fix what you "
             "agree with”, with an informal referee report on version 9; and for version 11 an informal referee report on version 10, sent "
             "without further text; and for version 12 “Here is the referee report. Also, your maps visually suck, so I "
             "attached a much better looking one. Try to make the other maps mimic the attached one visually, and include "
             "the comprehensive map attached as well”, with a referee report on version 11 and the authors' map; and for version 13 the authors' corrected map, "
             "checked against the model in three rounds")


def changelog():
    t = """# Changes from v12 to v13

No model change; results as in v11 and v12.

1. Figure 1 (the authors' conceptual overview map) replaced by the authors' corrected version: Ord at Kununurra,
   Karratha hub at Karratha, three hubs (Karratha, Darwin, Gladstone) doing methane pyrolysis and hydrotreating, the
   five modelled catenary corridors (5,626 km), hemp and bamboo only in the five northern freshwater zones,
   Gilbert-Flinders south of Mitchell on the Gulf side, kelp only in the two chosen Tasmanian zones, wind onshore only,
   the heat and seafood hub at the head of Spencer Gulf, and the scale bar replaced by "Schematic map - not to scale".
2. The Figure 1 caption now says the map is not to scale, that water routes are local and that wind is onshore.
"""
    (PKG / "Review").mkdir(exist_ok=True)
    p = PKG / "Review" / "Changes_v12_to_v13.md"
    p.write_text(t)
    return p


def build(pdf=True):
    h, ps = BD.SM_METHODS[-1]
    if h == "Use of artificial intelligence" and "versions 8 to 13" not in ps[0]:
        BD.SM_METHODS[-1] = (h, [ps[0].replace("downloaded files. The authors ran the downloads",
                                               "downloaded files; " + PROMPT_V8 + ". The authors ran the downloads")])
    if all(x[0] != SM_V8[0] for x in BD.SM_METHODS):
        BD.SM_METHODS.insert(len(BD.SM_METHODS) - 2, SM_V8)
    order_refs()
    BD.TITLE = TITLE
    BD.EXTRA_SI[:] = [si_v8]
    BD.SI_CONTENTS[0] = "Figs. S1 to S15; Tables S1 to S33"
    BD.SI_NAME[0] = f"Supplementary_Material_AJME_{VERSION}.docx"
    m, wc, wa = manuscript()
    s = BD.si()
    c = cover(wc, wa)
    changelog()
    print(f"words: main {wc}, abstract {wa}; references {len(BD.REFS)} (main {BD.N_MAIN_REFS})")
    if pdf:
        for pth in (m, s, c):
            BD.to_pdf(pth)
    json.dump(dict(main_words=wc, abstract_words=wa, references=len(BD.REFS), main_references=BD.N_MAIN_REFS,
                   figures=len(LEGENDS), version=VERSION), open(OUT / "document_stats.json", "w"))
    return m, s, c


if __name__ == "__main__":
    build(pdf="--no-pdf" not in sys.argv)
