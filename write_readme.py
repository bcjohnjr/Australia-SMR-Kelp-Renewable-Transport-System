"""Write the package README and the code README from the model outputs (run by run_all.py after the documents)."""
import layout  # noqa: F401  (rebuilds the folder layout if the files arrived flat)
import json
from pathlib import Path

import inputs as I

HERE = Path(__file__).resolve().parent
PKG = layout.PKG
L = lambda f: json.loads((HERE / "outputs" / f).read_text())


def main():
    C, R, MC = L("central.json"), L("scenarios.json"), L("montecarlo.json")["summary"]
    D, st, rt = L("dispatch.json"), L("document_stats.json"), L("runtime.json") if (HERE / "outputs" / "runtime.json").exists() else {}
    cal = json.loads((HERE / "calibration.json").read_text())
    REC, V = L("reconciled.json"), L("verify_hourly.json")
    PH = REC["portfolio_hourly"]
    T = ("Integrated engineering optimisation of Australia's transport decarbonisation: irrigated biomass, "
         "hydrothermal liquefaction, methane pyrolysis and solar process heat")
    sysd = D["design"]["systems"]
    batt_gw = sum(v["battery_gw"] for v in sysd.values())
    batt_gwh = sum(v["battery_gwh"] for v in sysd.values())
    A = C["agro"]
    fc = C["fossil_cost_bn"]
    v8 = R["v8"]
    top = f"""# {T}

Version 13 (v13). Submission package for the Australian Journal of Mechanical Engineering (Engineers Australia / Taylor & Francis), Research Article. Authors: Jonathan Karl Bily (corresponding), Christoph Pahl, Patricia Valdés Bacallao. Prepared 6 December 2026. Version 7.1 (Science) was declined; v8 added irrigated arid-land hemp and bamboo, hydrothermal liquefaction, methane pyrolysis hydrogen for hydrotreating, HTGR and concentrated solar thermal (CSP) heat and electricity, solar-pumped desalinated, brackish, river and aquifer water with reservoirs, and closed N-P-K and carbon balances. v9 answers an informal referee report and finds the liquid-fuel sweet spot: a supply curve of 13 irrigation options shows that fresh river, dam and aquifer water in the north grows diesel and jet near 2026 petroleum prices, while desalinated water costs two to four times more; the central case uses fresh water only (desalination, sized off-grid hour by hour, is a scenario). v10 answers a second informal referee report: the central case excludes the Fitzroy under current WA policy (no new surface-water licences, Oct 2023), fresh-water storage and solar pumping are sized hour by hour through the wet-dry seasons (fresh_fleet.py), the CSP 70% cap also applies to pyrolysis heat, and the full-resource and current-plans water cases bracket the result. v11 answers a third report: the central case is nuclear-free (nuclear power is prohibited in Australia; reactors remain counterfactuals), it is named prospective freshwater development, the current-plan resource envelope is bracketed by cases without the Gilbert and the Ord, dam-charge and methane-storage sensitivities are added, and water and battery storages carry a terminal inventory condition. v12 answers a fourth report with two wording clarifications (terminal storage condition; what the Monte Carlo draws hold fixed), adds the authors' conceptual overview map as Figure 1 and redraws the model maps (Figures 2 and 3) in the same style (maps_v12.py, mapstyle.py); the model and results are unchanged from v11. v13 replaces Figure 1 with the authors' corrected overview map (not to scale; local water routes; onshore wind). See Review/Changes_v12_to_v13.md and the earlier change logs.

- Submission/: manuscript (DOCX for upload, PDF reference copy with figures) and cover letter.
- Supplementary/: Supplementary Material (DOCX and PDF): Materials and Methods (with the v8 chain and the AI-use disclosure and prompts), Supplementary Text, Figs. S1 to S15, Tables S1 to S33 and the references cited only there.
- Figures/: Figures 1 to 7 and the supplementary figures as PNG (300 dpi), TIFF (600 dpi) and vector PDF.
- Data/: model outputs (JSON), Source Data (Data/source_data/), the provenance table (`input_provenance.csv`), processed observations (Data/observed/) and `runtime.json`.
- Code/model/: complete model, download scripts and README; LICENSE (MIT), CITATION.cff, .zenodo.json.
- Repository/: `flat_upload/` holds every code and data file in one folder, ready to drop into the public repository (https://github.com/bcjohnjr/Australia-SMR-Kelp-Renewable-Transport-System); the code rebuilds its sub-folders by itself.

Format: abstract {st['abstract_words']} words, main text {st['main_words']:,} words, {st['figures']} figures, 3 tables, {st['main_references']} references in the main text ({st['references']} with those cited only in the supplementary material).

Reproduce: `python Code/model/run_all.py` (any OS; `--no-pdf` without LibreOffice). Measured: {rt.get('total', 0):.0f} s using the shipped hourly calibration; `--recalibrate` re-runs the full hourly calibration over ten weather years including the mechanism tests (about 4.7 h measured for v7.1); the v11 recalibration of the iteration, final pass, direct-loads case and verification took {cal.get('runtime_s', 0) / 3600:.1f} h.

Headline results (central 2050 learning case; cost with the hourly model's final fleet): system cost AUD {REC['reconciled_cost_bn']:.2f} bn/yr (annual programme {C['objective_bn']:.2f}) against pre-tax petroleum AUD {fc['avg2025']:.1f} bn (2025 average), {fc['avg2026']:.1f} bn (2026 average, Brent US${I.BRENT_2026['avg2026']:.0f}) and {fc['oct2026']:.1f} bn (October 2026 peak); break-even Brent US${R['fossil_breakeven']['reconciled_brent_usd']:.0f}/bbl; Monte Carlo cost median AUD {MC['reconciled_median']:.1f} bn (5-95% {MC['reconciled_p5']:.1f}-{MC['reconciled_p95']:.1f}), cheaper than 2025 / 2026-estimate / Oct-2026 petroleum in {MC['reconciled_beat_2025'] / 10:.1f} / {MC['reconciled_beat_avg2026'] / 10:.1f} / {MC['reconciled_beat_oct2026'] / 10:.1f}% of draws; life-cycle emissions -{REC['wtw_reduction_pct']:.1f}% (fossil carbon kept solid as carbon black {A['fossil_carbon_retained_mt_co2']:.2f} Mt CO2e and potential biochar removal {A['cdr_total_mt']:.2f} Mt reported separately); irrigated land {A['total_area_mha'] * 1000:,.0f} kha in {sum(1 for z in A['zones'].values() if z['area_mha'] > 1e-4)} of {len(A['zones'])} candidate zones (fresh water only), {A['total_water_km3']:.2f} km³/yr of water, {A['fuel_twh']:.0f} TWh/yr of diesel and jet; pyrolysis hydrogen {A['h2_twh']['pyrolysis']:.1f} TWh/yr from {A['gas_pj']:.0f} PJ of gas; CSP heat {v8['central']['csp_heat_twh']:.1f} TWh/yr, HTGR modules built {sum(A['htgr_modules'].values())} (without CSP: {sum((v8['no_csp']['htgr_modules'] or {}).values())}); N-P-K balances close exactly; catenary {C['ers_km_electrified']:,.0f} km; kelp {C['kelp_total_km2']:,.0f} km²; electricity fleet {PH['wind_gw']:.0f} GW wind, {PH['pv_gw']:.0f} GW solar, batteries {batt_gw:.0f} GW / {batt_gwh:.0f} GWh, turbines {PH['turbine_gw']:.1f} GW, verified hour by hour in every year 2015-2024 (worst-year unserved {max(v['unserved_mwh'] for v in V['years'].values()):.0f} MWh); no SMRs in the long-run optimum.
"""
    (PKG / "README.md").write_text(top)
    code = f"""# {T}: model and data

Python model for the article by Jonathan Karl Bily, Christoph Pahl and Patricia Valdés Bacallao (version 9, for the Australian Journal of Mechanical Engineering).

## Reproduce

```bash
python -m pip install -r requirements-lock.txt
python run_all.py              # or --no-pdf without LibreOffice; --recalibrate to redo the hourly calibration
python test_model.py           # the tests alone
```

Measured: {rt.get('total', 0):.0f} s for the full build with PDFs using the shipped calibration; the v11 hourly recalibration (iteration, final pass, direct-loads case, verification) took {cal.get('runtime_s', 0) / 3600:.1f} h, and the full recalibration with mechanism tests about 4.7 h (v7.1). Step times are written to `outputs/runtime.json` on every run.

## Observed data

`observed_data/` holds the processed observations the models read (about 7 MB). They are built from the raw downloads (about 450 MB, not shipped) by `observed.py --raw <folder>`; `observed_data/raw_manifest.json` lists every raw file with size and SHA-256. The raw files come from:

- `fetch_data.py`: ERA5 hourly weather at 24 sites and waves at nine kelp zones (Open-Meteo), AEMO NEM and WEM demand, NOAA OISST sea-surface temperature, World Ocean Atlas 2023 nitrate, ETOPO bathymetry, EIA Brent, RBA exchange rates;
- `fetch_data_part2.py`: conversion of the nitrate files and AIP terminal-gate prices;
- by hand: AEMO Draft 2026 ISP Inputs and Assumptions workbook, Australian Petroleum Statistics data extract December 2025.

## Files

| File | Content |
|---|---|
| `inputs.py` | APS 2025 volumes, energy and emission factors, prices (EIA Brent, RBA, AIP check), GenCost costs, SMR, sites, water, highways; provenance |
| `observed.py` | Builds observed_data/ from the raw downloads (capacity factors calibrated to ISP REZs, demand, ocean, prices, APS, ISP extract) |
| `optimise.py` | Annual national mixed-integer programme (binary highway corridors), shadow prices, life-cycle emissions; reads calibration.json |
| `dispatch.py` | Hourly capacity expansion and dispatch over 2015-2024 weather: five grids, wind/PV groups, batteries (power and energy), turbines, electrolysers, hydrogen storage, links |
| `calibrate.py` | Iterates the annual and hourly models to one portfolio (prices, electrolyser use, wind share), runs the final hourly pass with yearly checks, the one-hour adequacy pass and verification of the fixed fleet, and the mechanism tests (daily-flexible and flat industrial demand, direct loads only) |
| `layout.py` | Imported first by every script: if the files arrived as one flat folder (GitHub web upload), rebuilds `outputs/`, `observed_data/` and `illustrations/`; documents then go to `./package/` |
| `reconcile.py` | Replaces the annual model's stylised electricity supply by the hourly final fleet: reported cost, portfolio, emissions and the ten-year turbine-methane inventory |
| `biofuel_costs.py` | Projected production cost of each fuel pathway, today to 2050 (table S24, fig. S13) |
| `agro.py` | v8: irrigated arid-land zones (solar-pumped desalinated, brackish, river or aquifer water; reservoirs), hemp and bamboo, HTL, methane pyrolysis and electrolytic hydrogen for hydrotreating, CSP and HTGR heat, N-P-K and carbon balances |
| `fresh_fleet.py` | v10: seasonal freshwater supply (dam releases, groundwater, Fitzroy water harvesting into ringtanks) with PV pumps, batteries and storage sized hour by hour over 2015-2024 |
| `water_fleet.py`, `csp_check.py` | v9: off-grid desalination fleets (RO, PV, batteries) sized hour by hour over 2015-2024; chronological check of CSP storage serving a flat heat load |
| `figures_v8.py`, `build_ajme.py` | v8 figures (arid-land map, process flow and nutrients, cost against 2025/2026 petroleum, heat technologies) and the AJME documents |
| `kelp.py` | Kelp zones with area, nitrogen, heatwave loss and exposure from ocean data; deployment cap |
| `scenarios.py`, `cascade.py`, `water.py`, `feed.py`, `coproduction.py`, `adequacy.py`, `montecarlo.py`, `transition.py`, `accounts.py` | Scenarios, SMR site screen, water, aquafeed, co-products, screening lulls, Monte Carlo, transition, accounts and reconciliations |
| `test_model.py` | Consistency, observed-data, hourly-reliability, regional-balance, verification, reconciliation, methane-balance and inventory, load-consistency, calibration and regression tests |
| `figures.py`, `source_data.py`, `provenance.py`, `build_documents.py`, `write_readme.py`, `run_all.py` | Figures, Source Data, provenance, documents, READMEs, build |

## Limits

Hourly capacity planning in three-hour steps (final fleet verified at one-hour resolution in every year); three nodes in the National Electricity Market with intra-node transmission costed per MW; no existing generation or hydro credited; hydrogen storage at lined-rock-cavern cost (tested 0.3-15 AUD/kWh); kelp zones from coarse ocean data with half the shelf set aside (marine-park polygons not used); SMR costs from GenCost and one overseas project; feed formulations and aquaculture costs are screening values.

## Licence

Code: MIT. Outputs, figures and illustrations: CC BY 4.0.
"""
    (HERE / "README.md").write_text(code)


if __name__ == "__main__":
    main()
