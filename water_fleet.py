"""Dedicated off-grid desalination power fleets for the irrigation zones (v9), sized and verified hour by hour.

For each desalination zone the reverse-osmosis plant runs on its own single-axis PV with an optional battery, and the
60-day reservoir absorbs night-time, cloudy-spell and seasonal mismatch. For a grid of desalination oversizing
(capacity / mean flow), battery duration and PV size, the plant is simulated over every hour of 2015-2024 at the
nearest ERA5 site (scaled to AEMO's zone capacity factor), with irrigation demand following the monthly solar
resource. The least-cost configuration whose reservoir never runs dry in any hour of the ten years is kept. The
result is a delivered desalination cost per m3 (capital, O&M and energy, no grid electricity), installed capacities and
the PV output whose life-cycle emissions are charged. Output: outputs/water_fleet.json, read by agro.py.
"""
import layout  # noqa: F401
import json
import math
from pathlib import Path

import numpy as np

import inputs as I

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
R = 0.04


def crf(r, n):
    return r / (1 - (1 + r) ** -n)


P = dict(swro=dict(capex_m3d=3000.0, kwh=3.5, om_m3=0.20, fixed=0.03, life=25),
         bwro=dict(capex_m3d=1200.0, kwh=1.5, om_m3=0.10, fixed=0.03, life=25),
         pv_capex_kw=I.GENCOST_CAPEX["solar"][2050], pv_fom=14.0, pv_life=30,
         bat_kwh=250.0, bat_kw=300.0, bat_life=15, bat_eff=0.92, reservoir_days=60.0)
D_RATIO = np.array([1.05, 1.1, 1.2, 1.35, 1.5, 2.0, 2.5, 3.0])
B_HOURS = np.array([0.0, 4.0, 8.0, 12.0, 16.0, 20.0, 24.0])
P_MULT = np.linspace(1.0, 3.2, 23)


def _haversine(a, b):
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def _load():
    d = np.load(HERE / "observed_data" / "cf_hourly.npz", allow_pickle=True)
    sites = json.load(open(HERE / "observed_data" / "sites.json"))["sites"]
    names = list(d["sites"])
    return d["pv"], names, sites


def simulate(pv, kind, years=10):
    """pv: hourly capacity factor. Returns the least-cost feasible configuration per unit of annual water (1 m3/yr)."""
    p = P[kind]
    H = len(pv)
    q = 1.0 / 8766.0                                     # mean flow, m3/h per m3/yr
    # demand follows the monthly solar resource (radiation as an evapotranspiration proxy)
    month = (np.arange(H) // 730) % 12
    mprof = np.array([pv[month == m].mean() for m in range(12)])
    dem = q * (mprof / mprof.mean())[month]
    e = p["kwh"]
    mean_cf = pv.mean()
    Dg, Bg, Pg = np.meshgrid(D_RATIO, B_HOURS, P_MULT, indexing="ij")
    Dg, Bg, Pg = Dg.ravel(), Bg.ravel(), Pg.ravel()
    dcap = Dg * q                                        # m3/h
    dpow = dcap * e                                      # kW
    pvk = Pg * q * e / mean_cf                           # kW of PV
    bcap = Bg * dpow                                     # kWh
    S = p_res = P["reservoir_days"] / 365.0             # m3 of storage per m3/yr
    res = np.full(Dg.shape, S)
    soc = np.zeros_like(bcap)                            # v11: battery starts empty (no free initial charge)
    rmin = res.copy()
    prod = np.zeros(Dg.shape)
    pvgen = np.zeros(Dg.shape)
    eta = math.sqrt(P["bat_eff"])
    for t in range(H):
        g = pvk * pv[t]
        pvgen += g
        room = np.maximum(S - res, 0.0)                  # reservoir headroom (m3)
        want = np.minimum(dpow, room * e)                # kW the plant can usefully use this hour
        direct = np.minimum(g, want)
        short = want - direct
        dis = np.minimum(short, soc * eta)
        soc -= dis / eta
        surplus = g - direct
        soc = np.minimum(bcap, soc + surplus * eta)
        w = (direct + dis) / e
        prod += w
        res = res + w - dem[t]
        np.minimum(rmin, res, out=rmin)
    ok = (rmin >= -1e-12) & (res >= S - 24.0 / 8766.0)  # v11: never dry; ends within one day of mean demand of full
    yrs = H / 8766.0
    ann = lambda capex, life, fom=0.0: capex * (crf(R, life) + fom)
    cost = (ann(p["capex_m3d"] * 24 * dcap, p["life"], p["fixed"]) + ann(P["pv_capex_kw"] * pvk, P["pv_life"])
            + P["pv_fom"] * pvk + ann(P["bat_kwh"] * bcap + P["bat_kw"] * dpow * (Bg > 0), P["bat_life"])
            + p["om_m3"] * prod / yrs)                    # AUD per year per m3/yr delivered
    cost = np.where(ok, cost, np.inf)
    i = int(np.argmin(cost))
    return dict(cost_aud_m3=float(cost[i]), desal_ratio=float(Dg[i]), battery_h=float(Bg[i]), pv_mult=float(Pg[i]),
                desal_m3d_per_m3yr=float(dcap[i] * 24), pv_kw_per_m3yr=float(pvk[i]), battery_kwh_per_m3yr=float(bcap[i]),
                pv_kwh_per_m3=float(pvgen[i] / yrs), kwh_per_m3=e, desal_cf=float(prod[i] / yrs / (dcap[i] * 8766)),
                curtailed_share=float(1 - prod[i] * e / yrs / max(pvgen[i] / yrs, 1e-12)), min_reservoir_days=float(rmin[i] * 365),
                feasible_configs=int(ok.sum()), configs=int(len(ok)), hours=int(H))


def run():
    import agro as AG
    pv, names, sites = _load()
    out = {}
    for z, d in AG.ZONES.items():
        if d["src"] not in ("seawater", "brackish"):
            continue
        near = min(names, key=lambda n: _haversine((d["lon"], d["lat"]), (sites[n]["lon"], sites[n]["lat"])))
        k = names.index(near)
        r = simulate(pv[k].astype(float), "swro" if d["src"] == "seawater" else "bwro")
        r.update(site=str(near), site_km=_haversine((d["lon"], d["lat"]), (sites[near]["lon"], sites[near]["lat"])),
                 site_pv_cf=float(pv[k].mean()))
        out[z] = r
        print(z, near, {k_: round(v, 3) if isinstance(v, float) else v for k_, v in r.items()}, flush=True)
    (OUT / "water_fleet.json").write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    run()
