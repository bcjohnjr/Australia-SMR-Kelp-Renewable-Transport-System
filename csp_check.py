"""Chronological check of CSP heat with 14 h of storage serving a flat process-heat load (v9).

The solar field's hourly output follows single-axis PV capacity factors at a representative site of each heat pool
(ERA5 2015-2024, a proxy for direct-normal irradiance); storage holds 14 hours of the load. For a target share of a flat
load served by CSP, the field is enlarged until the share is met in every hour-weighted sense over ten years, and the
share of field output that cannot be stored or used (curtailment) is recorded. agro.py raises the cost of CSP heat by
1 / (1 - curtailment) at the share cap. Output: outputs/csp_check.json."""
import layout  # noqa: F401
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SITES = {"SA": "SA_Northern_Port_Augusta", "WA": "WA_Pilbara", "INLAND": "NT_Alice_Springs",
         "VIC": "VIC_Murray_River", "SE": "NSW_Central_West_Orana", "HUB": "WA_Pilbara"}
SHARES = (0.6, 0.7, 0.8)
STORE_H = 14.0


def serve(cf, E, S=STORE_H):
    f = cf / cf.mean() * E
    soc = served = spill = 0.0
    for x in f:
        avail = x + soc
        out = min(1.0, avail)
        left = avail - out
        soc = min(S, left)
        spill += max(0.0, left - S)
        served += out
    return served / len(f), spill / len(f) / E


def run():
    d = np.load(HERE / "observed_data" / "cf_hourly.npz", allow_pickle=True)
    names = list(d["sites"])
    out = {}
    for pool, site in SITES.items():
        cf = d["pv"][names.index(site)].astype(float)
        out[pool] = {"site": site}
        for sh in SHARES:
            lo, hi = sh, 3 * sh
            for _ in range(22):
                m = (lo + hi) / 2
                if serve(cf, m)[0] < sh:
                    lo = m
                else:
                    hi = m
            s, c = serve(cf, hi)
            out[pool][f"{sh:g}"] = dict(field_to_load=hi, served=s, curtailed=c)
    (HERE / "outputs" / "csp_check.json").write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    for k, v in run().items():
        print(k, v)
