"""Seasonal freshwater supply for the northern irrigation zones (v10), sized and verified hour by hour.

v9 sized freshwater pumping with a fixed 30% PV capacity factor and a 60-day reservoir. Northern Australia has a
monsoonal climate: rivers flow in the wet season and crops are irrigated in the dry season. Here, for every freshwater
zone, the supply chain is simulated over every hour of 2015-2024 at the nearest ERA5 site:

  * irrigation demand follows a crop schedule: dry-season zones irrigate May-September, the others April-November
    (December-March is the wet season and crops are rain-fed), weighted within the season by solar radiation (the
    ERA5 PV capacity factor as an evapotranspiration proxy);
  * supply type, after CSIRO NAWRA/FGARA:
      dam          water released from an existing or new instream dam (the dam's seasonal storage and evaporation are
                   inside the NAWRA/FGARA yield and the water charge), lost in river and channel conveyance, then lifted
                   by PV pumps (batteries optional) into a farm buffer dam that bridges nights and cloudy spells;
      harvest      water harvesting: PV pumps lift river flow into ringtanks only in January-March, and the ringtanks
                   must carry the whole dry season, losing open-water evaporation all the while; fields are fed by
                   gravity from the ringtanks;
      groundwater  bores pumped by PV into a farm buffer dam;
  * open-water evaporation = pan evaporation x 0.8 (lake coefficient), spread over the year by solar radiation;
  * pipelines are sized for the peak pumped flow (v9 sized them for the mean flow);
  * the least-cost combination of pump size, PV size, battery, buffer or ringtank volume is kept whose storage
    never runs dry and ends the ten years holding at least what it started with (v11 terminal condition; batteries
    start empty)
    whose storage never runs dry in any hour of the ten years.

Hydrological reliability (NAWRA/FGARA dams and water harvesting supply the full volume in 85% of years) is not a PV
question; it is applied in agro.py as an expected-yield factor. Output: outputs/fresh_fleet.json, read by agro.py.
"""
import layout  # noqa: F401
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

import inputs as I

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
R = 0.04


def crf(r, n):
    return r / (1 - (1 + r) ** -n)


P = dict(pv_capex_kw=I.GENCOST_CAPEX["solar"][2050], pv_fom=14.0, pv_life=30, pump_capex_kw=1200.0, pump_life=20,
         pump_fom=0.02, storage_aud_m3=2.5, storage_life=50, storage_fom=0.005, buffer_depth_m=4.0,
         ringtank_depth_m=6.0, lake_coef=0.8,
         # pipeline: 4.0 M AUD/km carries 95 Mm3/yr at constant flow (10,845 m3/h); capital scales with peak flow
         pipe_aud_km_per_m3h=4.0e6 / (95e6 / 8766.0), pipe_life=50, pipe_om=0.01)
BUF_DAYS = np.array([0.5, 1.0, 2.0, 3.0, 5.0, 7.0, 10.0, 14.0, 21.0, 30.0, 45.0, 60.0])
PUMP_MULT = np.array([0.6, 0.7, 0.8, 0.85, 0.9, 1.0, 1.1, 1.25, 1.5, 2.0, 3.0])      # pump flow / peak-month mean flow
PV_MULT = np.array([0.7, 0.8, 0.9, 1.0, 1.25, 1.5, 2.0, 2.5])                               # PV kW / (pump-energy at CF of season)
BAT_H = np.array([0.0, 4.0, 8.0, 12.0, 16.0, 20.0, 24.0])                                     # battery, hours of pump power
RING_MULT = np.array([1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.8, 2.0])
BAT = dict(kwh=250.0, kw=300.0, life=15, eff=0.92)


def _haversine(a, b):
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def _load():
    d = np.load(HERE / "observed_data" / "cf_hourly.npz", allow_pickle=True)
    sites = json.load(open(HERE / "observed_data" / "sites.json"))["sites"]
    t0 = pd.Timestamp(str(d["t0"])) if "t0" in d.files else pd.Timestamp("2015-01-01")
    return d["pv"], list(d["sites"]), sites, t0


def _profiles(pv, t0, season):
    """Hourly demand (m3/h per 1 m3/yr net, each year summing to 1) and hourly open-water evaporation weights."""
    H = len(pv)
    idx = pd.date_range(t0.tz_localize(None) if t0.tzinfo else t0, periods=H, freq="h")
    month = idx.month.values - 1
    year = idx.year.values
    mcf = np.array([pv[month == m].mean() for m in range(12)])
    months = list(range(4, 9)) if season == "dry" else list(range(3, 11))       # May-Sep or Apr-Nov (0-based)
    w = np.zeros(12)
    w[months] = mcf[months]
    dem = np.zeros(H)
    for y in np.unique(year):
        sel = year == y
        hw = w[month[sel]]
        dem[sel] = hw / hw.sum()
    ev = mcf[month]
    ev = ev / ev.sum() * (H / 8766.0)               # sums to 1 per year on average
    return dem, ev, month, year


def _pipe_ann(m3h_peak, km):
    return P["pipe_aud_km_per_m3h"] * m3h_peak * km * (crf(R, P["pipe_life"]) + P["pipe_om"])


def _simulate(pv, dem, ev, e, pan_m, S_list, depth, flow_ref, cf_ref, allow=None, start_full=True):
    """Grid over storage S (m3 per m3/yr net), pump flow, PV size and battery. Each hour PV (and battery) drives the
    pumps, which fill the storage up to its volume; storage feeds demand and loses open-water evaporation."""
    H = len(pv)
    Sg, Pg, Vg, Bg = np.meshgrid(np.asarray(S_list, float), PUMP_MULT, PV_MULT, BAT_H, indexing="ij")
    Sg, Pg, Vg, Bg = Sg.ravel(), Pg.ravel(), Vg.ravel(), Bg.ravel()
    q_pump = Pg * flow_ref                           # m3/h
    kw_pump = q_pump * e
    kw_pv = Vg * flow_ref * e / cf_ref
    bcap = Bg * kw_pump
    eta = math.sqrt(BAT["eff"])
    area = Sg / depth
    evh = pan_m * P["lake_coef"] * ev
    lev = Sg.copy() if start_full else np.zeros_like(Sg)
    soc = np.zeros_like(Sg)
    lmin = np.full_like(Sg, np.inf)
    pumped = np.zeros_like(Sg)
    evap = np.zeros_like(Sg)
    started = start_full
    for t in range(H):
        ee = np.minimum(area * evh[t], np.maximum(lev, 0.0))
        g = kw_pv * pv[t]
        if allow is None or allow[t]:
            want = np.minimum(kw_pump, np.maximum(Sg - lev + dem[t] + ee, 0.0) * e)
        else:
            want = 0.0
        direct = np.minimum(g, want)
        dis = np.minimum(want - direct, soc * eta)
        soc = np.minimum(bcap, soc - dis / eta + (g - direct) * eta)
        q = (direct + dis) / e
        lev = lev + q - dem[t] - ee
        pumped += q
        evap += ee
        if not started and dem[t] > 0:
            started = True
        if started:
            np.minimum(lmin, lev, out=lmin)
    lev0 = Sg if start_full else np.zeros_like(Sg)
    ok = (lmin >= -1e-9) & (lev >= lev0 - 1e-9)        # v11: never dry, and ends with at least its initial store
    return dict(S=Sg, P=Pg, V=Vg, B=Bg, q_pump=q_pump, kw_pump=kw_pump, kw_pv=kw_pv, bcap=bcap, ok=ok,
                pumped=pumped, evap=evap, lmin=lmin)


def _pick(r, km_pump, extra_pipe, yrs, conv, e, pv, charge):
    ann = (r["kw_pv"] * (P["pv_capex_kw"] * crf(R, P["pv_life"]) + P["pv_fom"])
           + r["kw_pump"] * P["pump_capex_kw"] * (crf(R, P["pump_life"]) + P["pump_fom"])
           + (r["bcap"] * BAT["kwh"] + (r["B"] > 0) * r["kw_pump"] * BAT["kw"]) * crf(R, BAT["life"])
           + r["S"] * P["storage_aud_m3"] * (crf(R, P["storage_life"]) + P["storage_fom"])
           + _pipe_ann(r["q_pump"], km_pump) + extra_pipe)
    ann_all = ann + charge * r["pumped"] / yrs / (1 - conv)          # water lost to evaporation is bought too
    ann_all = np.where(r["ok"], ann_all, np.inf)
    ann = np.where(r["ok"], ann, np.inf)
    i = int(np.argmin(ann_all))
    pump_per_net = r["pumped"][i] / yrs
    gross = pump_per_net / (1 - conv)
    comp = dict(pv=r["kw_pv"][i] * (P["pv_capex_kw"] * crf(R, P["pv_life"]) + P["pv_fom"]),
                pumps=r["kw_pump"][i] * P["pump_capex_kw"] * (crf(R, P["pump_life"]) + P["pump_fom"]),
                battery=(r["bcap"][i] * BAT["kwh"] + (r["B"][i] > 0) * r["kw_pump"][i] * BAT["kw"]) * crf(R, BAT["life"]),
                storage=r["S"][i] * P["storage_aud_m3"] * (crf(R, P["storage_life"]) + P["storage_fom"]),
                pipe=_pipe_ann(r["q_pump"][i], km_pump) + extra_pipe)
    return i, dict(ann_aud_per_m3net={k: float(v) for k, v in comp.items()},infra_aud_per_m3net=float(ann[i]), gross_per_net=float(gross), pumped_per_net=float(pump_per_net),
                   storage_evap_per_net=float(r["evap"][i] / yrs), conveyance_per_net=float(gross - pump_per_net),
                   storage_m3_per_m3net=float(r["S"][i]), pump_mult=float(r["P"][i]), pv_mult=float(r["V"][i]),
                   battery_h=float(r["B"][i]), pump_kw_per_m3net=float(r["kw_pump"][i]), pv_kw_per_m3net=float(r["kw_pv"][i]),
                   battery_kwh_per_m3net=float(r["bcap"][i]), peak_m3h_per_m3net=float(r["q_pump"][i]),
                   pv_kwh_per_m3net=float(r["kw_pv"][i] * pv.mean() * 8766), pumped_kwh_per_m3net=float(pump_per_net * e),
                   feasible_configs=int(r["ok"].sum()), configs=int(len(r["ok"])))


def sim_pumped(pv, dem, ev, e, pan_m, km, conv, charge):
    """Dam release or groundwater: PV pumps (with optional battery) into a farm buffer dam. Per 1 m3/yr net demand."""
    H = len(pv)
    yrs = H / 8766.0
    month_peak = max(dem[i:i + 730].sum() / 730 for i in range(0, H - 730, 730))     # peak mean flow, m3/h
    cf_ref = pv[dem > 0].mean()
    S_list = BUF_DAYS * 24 * month_peak
    r = _simulate(pv, dem, ev, e, pan_m, S_list, P["buffer_depth_m"], month_peak, cf_ref)
    i, out = _pick(r, km, 0.0, yrs, conv, e, pv, charge)
    out.update(buffer_days=float(r["S"][i] / (24 * month_peak)),
               capex_aud_per_m3net=dict(pv=float(r["kw_pv"][i] * P["pv_capex_kw"]),
                                        pumps=float(r["kw_pump"][i] * P["pump_capex_kw"]),
                                        battery=float(r["bcap"][i] * BAT["kwh"] + (r["B"][i] > 0) * r["kw_pump"][i] * BAT["kw"]),
                                        storage=float(r["S"][i] * P["storage_aud_m3"]),
                                        pipe=float(P["pipe_aud_km_per_m3h"] * r["q_pump"][i] * km)))
    return out


def sim_harvest(pv, dem, ev, month, e, pan_m, km, km_dist, conv, charge, window=(0, 1, 2)):
    """Water harvesting: pumps fill ringtanks in January-March only; ringtanks carry the dry season by gravity."""
    H = len(pv)
    yrs = H / 8766.0
    allow = np.isin(month, window)
    flow_ref = 1.0 / (allow.sum() / yrs)                # mean window flow for 1 m3/yr
    cf_ref = pv[allow].mean()
    peak_dem = float(dem.max())
    r = _simulate(pv, dem, ev, e, pan_m, RING_MULT, P["ringtank_depth_m"], flow_ref, cf_ref, allow=allow,
                  start_full=False)
    i, out = _pick(r, km, _pipe_ann(peak_dem, km_dist), yrs, conv, e, pv, charge)
    out.update(ringtank_mult=float(r["S"][i]), harvest_window="Jan-Mar",
               capex_aud_per_m3net=dict(pv=float(r["kw_pv"][i] * P["pv_capex_kw"]),
                                        pumps=float(r["kw_pump"][i] * P["pump_capex_kw"]),
                                        battery=float(r["bcap"][i] * BAT["kwh"] + (r["B"][i] > 0) * r["kw_pump"][i] * BAT["kw"]),
                                        storage=float(r["S"][i] * P["storage_aud_m3"]),
                                        pipe=float(P["pipe_aud_km_per_m3h"] * (r["q_pump"][i] * km + peak_dem * km_dist))))
    return out


def run():
    import agro as AG
    pv, names, sites, t0 = _load()
    out = {}
    W = AG.WATER
    for z, d in AG.ZONES.items():
        f = d.get("fresh")
        if not f:
            continue
        near = min(names, key=lambda n: _haversine((d["lon"], d["lat"]), (sites[n]["lon"], sites[n]["lat"])))
        k = names.index(near)
        s = pv[k].astype(float)
        dem, ev, month, year = _profiles(s, t0, "dry" if d.get("dry_season") else "long")
        if f["supply"] == "harvest":
            head = d["head"] + W["friction_m_km"] * d["km"]          # lift into the ringtanks; fields fed by gravity
            e = 9.81 * head / 3600 / W["pump_eff"]
            r = sim_harvest(s, dem, ev, month, e, f["pan_mm"] / 1000, d["km"], W["distribution_km"], f["conveyance"], d["charge"])
        else:
            head = d["head"] + W["friction_m_km"] * (d["km"] + W["distribution_km"])
            e = 9.81 * head / 3600 / W["pump_eff"]
            r = sim_pumped(s, dem, ev, e, f["pan_mm"] / 1000, d["km"] + W["distribution_km"], f["conveyance"], d["charge"])
        r.update(site=str(near), site_km=_haversine((d["lon"], d["lat"]), (sites[near]["lon"], sites[near]["lat"])),
                 site_pv_cf=float(s.mean()), supply=f["supply"], season="May-Sep" if d.get("dry_season") else "Apr-Nov",
                 head_m=head, kwh_per_m3=e, hours=int(len(s)))
        out[z] = r
        print(z, near, {k_: (round(v, 4) if isinstance(v, float) else v) for k_, v in r.items() if k_ != "capex_aud_per_m3net"},
              flush=True)
    (OUT / "fresh_fleet.json").write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    run()
