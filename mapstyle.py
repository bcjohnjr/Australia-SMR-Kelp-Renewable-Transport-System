"""Shared cartographic style for the map figures (v12): shaded terrain land, graded ocean, spaced serif sea names,
dashed state borders, a navy title banner, numbered callouts, legend panels with navy headers, a north arrow and a
true-length scale bar. Text is placed in open water, open land or panels, never on lines, bars or markers."""
import math

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch, FancyBboxPatch, Circle, Polygon
from matplotlib.path import Path
import matplotlib.patheffects as pe
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter
from matplotlib.colors import LinearSegmentedColormap

import geo

NAVY = "#14365d"
NAVY2 = "#1f4f82"
SEA_TXT = "#2b5f8e"
COAST = "#5b6650"
LAT0 = -28.0
ASPECT = 1 / math.cos(math.radians(LAT0))
HALO_W = [pe.withStroke(linewidth=2.2, foreground="white")]

LAND_CMAP = LinearSegmentedColormap.from_list(
    "aus_terrain", ["#c4874a", "#d6a463", "#e4c486", "#e9d79c", "#cbd98f", "#9ec870", "#6eac55", "#4f9445"])
SEA_CMAP = LinearSegmentedColormap.from_list("aus_sea", ["#d3ecf8", "#b5dcf2", "#93c7e8", "#7ab7df"])

CITIES = {   # name: (lon, lat, label dx, dy in degrees, ha)
    "Perth": (115.86, -31.95, -0.6, 0.0, "right"), "Darwin": (130.84, -12.46, -0.5, 0.55, "right"),
    "Adelaide": (138.60, -34.93, 0.0, -1.1, "center"), "Melbourne": (144.96, -37.81, 0.0, -1.15, "center"),
    "Sydney": (151.21, -33.87, 0.6, -0.1, "left"), "Brisbane": (153.03, -27.47, 0.6, 0.0, "left"),
    "Hobart": (147.33, -42.88, 0.0, 0.75, "center"), "Canberra": (149.13, -35.28, 0.55, -0.45, "left"),
    "Port Hedland": (118.60, -20.31, 0.6, -0.6, "left"), "Townsville": (146.82, -19.26, 0.6, -0.5, "left"),
    "Cairns": (145.77, -16.92, 0.6, 0.1, "left"), "Alice Springs": (133.88, -23.70, 0.6, -0.55, "left"),
    "Port Augusta": (137.77, -32.49, -0.6, 0.0, "right"), "Gladstone": (151.25, -23.85, 0.6, 0.1, "left"),
    "Broome": (122.24, -17.96, 0.5, -0.45, "left"), "Kununurra": (128.74, -15.77, 0.5, 0.35, "left"),
}


def _shapes():
    return [geo.MAINLAND] + list(geo.ISLANDS.values())


def _densify(pts, step=0.1):
    out = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
        for k in range(n):
            out.append((x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n))
    return out


def _land_path():
    verts, codes = [], []
    for pts in _shapes():
        verts += list(pts) + [pts[0]]
        codes += [Path.MOVETO] + [Path.LINETO] * (len(pts) - 1) + [Path.CLOSEPOLY]
    return Path(verts, codes)


def _sig(x):
    return 1 / (1 + np.exp(-x))


def terrain(ax, xlim, ylim, res=0.07, borders=True):
    """Ocean graded by distance from shore; land shaded by a rainfall-like wetness field (wet tropical north, east
    coast, south-west and south-east; dry interior and Nullarbor) with a faint relief texture."""
    xs = np.arange(xlim[0], xlim[1] + res, res)
    ys = np.arange(ylim[0], ylim[1] + res, res)
    X, Y = np.meshgrid(xs, ys)
    pts = np.column_stack([X.ravel(), Y.ravel()])
    coast = np.array(sum((_densify(list(s)) for s in _shapes()), []))
    km = np.column_stack([(coast[:, 0]) * 111.0 * math.cos(math.radians(LAT0)), coast[:, 1] * 111.0])
    tree = cKDTree(km)
    d, _ = tree.query(np.column_stack([pts[:, 0] * 111.0 * math.cos(math.radians(LAT0)), pts[:, 1] * 111.0]))
    D = d.reshape(X.shape)
    lp = _land_path()
    inside = lp.contains_points(pts).reshape(X.shape)
    rng = np.random.default_rng(7)
    noise = gaussian_filter(rng.standard_normal(X.shape), 3.0)
    noise = noise / (np.abs(noise).max() + 1e-9)
    fine = gaussian_filter(rng.standard_normal(X.shape), 1.0)
    fine = fine / (np.abs(fine).max() + 1e-9)
    # ocean
    sea = np.clip(D / 650.0, 0, 1) ** 0.7 + 0.04 * noise
    ax.imshow(SEA_CMAP(np.clip(sea, 0, 1)), extent=(xs[0] - res / 2, xs[-1] + res / 2, ys[0] - res / 2, ys[-1] + res / 2),
              origin="lower", interpolation="bilinear", zorder=0, aspect="auto")
    # land wetness
    north = _sig((Y + 18.5) / 2.2)
    east = _sig((X - 145.5) / 1.6) * _sig((Y + 39.5) / 1.0)
    sw = _sig((-Y - 31.0) / 1.2) * _sig((118.8 - X) / 1.2)
    se = _sig((-Y - 35.5) / 1.0) * _sig((X - 139.5) / 1.5)
    tas = _sig((-Y - 40.0) / 0.5)
    rain = np.maximum.reduce([north, east, sw, se, tas])
    wet = rain * (0.42 + 0.58 * np.exp(-D / 320.0)) + 0.05 * np.exp(-D / 60.0)
    ridge = np.exp(-((X - (150.6 + 0.16 * (Y + 30))) / 1.4) ** 2) * _sig((Y + 39) / 1.0) * _sig((-Y - 15) / 1.0)
    wet = np.clip(wet + 0.18 * ridge + 0.07 * noise, 0, 1)
    img = LAND_CMAP(wet)
    shade = 1.0 + 0.06 * fine - 0.08 * ridge * (fine > 0)
    img[..., :3] = np.clip(img[..., :3] * shade[..., None], 0, 1)
    img[..., 3] = 1.0
    im = ax.imshow(img, extent=(xs[0] - res / 2, xs[-1] + res / 2, ys[0] - res / 2, ys[-1] + res / 2), origin="lower",
                   interpolation="bilinear", zorder=0.5, aspect="auto")
    clip = PathPatch(lp, transform=ax.transData, fc="none", ec="none")
    ax.add_patch(clip)
    im.set_clip_path(clip)
    for s in _shapes():
        ax.add_patch(Polygon(s, closed=True, fc="none", ec=COAST, lw=0.7, zorder=1.0))
    if borders:
        for b in geo.STATE_BORDERS:
            x, y = zip(*b)
            ax.plot(x, y, color="#4a4a46", lw=0.6, ls=(0, (3.5, 2.5)), zorder=1.1)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect(ASPECT)
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(True)
        sp.set_color(NAVY)
        sp.set_linewidth(0.8)


def spaced(t):
    return "   ".join(" ".join(w) for w in t.split())


def sea_labels(ax, items, size=7.0):
    for t, (x, y), kw in items:
        txt = "\n".join(spaced(r) for r in t.split("\n")) if t.isupper() else t
        ax.text(x, y, txt, color=SEA_TXT, fontsize=kw.get("size", size if t.isupper() else size - 0.8),
                family="DejaVu Serif", style="italic", ha="center", va="center", linespacing=1.25,
                rotation=kw.get("rot", 0), zorder=2.5)


def state_labels(ax, items, size=6.6):
    for t, (x, y) in items:
        ax.text(x, y, "\n".join(spaced(r) for r in t.split("\n")), color="#2d2c29", fontsize=size, fontweight="bold",
                ha="center", va="center", linespacing=1.3, zorder=2.4, alpha=0.9)


def cities(ax, names, size=5.9):
    for n in names:
        x, y, dx, dy, ha = CITIES[n]
        ax.scatter(x, y, s=16, facecolor="white", edgecolor="#111111", lw=0.9, zorder=9)
        ax.text(x + dx, y + dy, n, fontsize=size, fontweight="bold", color="#111111", ha=ha, va="center", zorder=9.5,
                path_effects=HALO_W)


def banner(fig, text, rect=(0.005, 0.935, 0.83, 0.058), size=11.5):
    ax = fig.add_axes(rect)
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0,rounding_size=0.18", transform=ax.transAxes,
                                fc=NAVY, ec="none", mutation_aspect=1 / 12))
    ax.text(0.02, 0.5, text, color="white", fontsize=size, fontweight="bold", va="center", ha="left",
            transform=ax.transAxes)
    return ax


def panel_box(fig, rect, title, size=7.2):
    """A legend panel: white rounded body with a navy header bar. Returns an axes in [0, 1] units for content."""
    ax = fig.add_axes(rect)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((0.005, 0.005), 0.99, 0.99, boxstyle="round,pad=0,rounding_size=0.02",
                                fc="white", ec=NAVY, lw=1.0, transform=ax.transAxes))
    w, h = fig.get_size_inches()
    hh = min(0.16, 0.20 / (rect[3] * h))
    ax.add_patch(FancyBboxPatch((0.005, 1 - hh - 0.005), 0.99, hh, boxstyle="round,pad=0,rounding_size=0.02",
                                fc=NAVY, ec=NAVY, lw=1.0, transform=ax.transAxes))
    ax.text(0.04, 1 - hh / 2 - 0.005, title, color="white", fontsize=size, fontweight="bold", va="center",
            transform=ax.transAxes)
    return ax, 1 - hh - 0.02


def num_badge(ax, x, y, label, size=6.2, fc=NAVY, r=0.62, z=10):
    ax.add_patch(Circle((x, y), r, transform=ax.transData, fc=fc, ec="white", lw=0.8, zorder=z))
    ax.text(x, y, label, color="white", fontsize=size, fontweight="bold", ha="center", va="center", zorder=z + 0.1)


def callout(ax, pt, lab_xy, num, text, ec=NAVY, fc_num=NAVY, size=6.0, line_col=NAVY, z=10):
    """Leader line from a feature to a white label box that starts with a numbered badge."""
    ax.annotate("", pt, lab_xy, zorder=z - 0.5,
                arrowprops=dict(arrowstyle="-", color=line_col, lw=0.6, shrinkA=6, shrinkB=2))
    t = ax.text(lab_xy[0] + 0.75, lab_xy[1], text, fontsize=size, fontweight="bold", color=NAVY, ha="left",
                va="center", zorder=z, linespacing=1.05,
                bbox=dict(boxstyle="round,pad=0.25,rounding_size=0.25", fc="white", ec=ec, lw=0.8))
    num_badge(ax, lab_xy[0], lab_xy[1], num, size=size, fc=fc_num, z=z + 0.5)
    return t


def north_arrow(ax, x, y, size=1.6):
    ax.annotate("", (x, y + size), (x, y), arrowprops=dict(arrowstyle="-|>", color="#111111", lw=1.2,
                                                          mutation_scale=11), zorder=9)
    ax.text(x, y + size + 0.35, "N", fontsize=8, fontweight="bold", style="italic", ha="center", va="bottom",
            family="DejaVu Serif", zorder=9)


def scale_bar(ax, x0, y0, km=1000, step=250, lat=LAT0):
    """True-length bar at latitude `lat` (km per degree of longitude = 111.32 cos(lat))."""
    deg = km / (111.32 * math.cos(math.radians(lat)))
    n = km // step
    for k in range(n):
        ax.add_patch(plt.Rectangle((x0 + deg * k / n, y0), deg / n, 0.32, fc="#111111" if k % 2 == 0 else "white",
                                   ec="#111111", lw=0.6, zorder=9))
    for k in range(n + 1):
        if k in (0, n // 2, n) or n <= 4:
            ax.text(x0 + deg * k / n, y0 - 0.45, f"{step * k:,}", fontsize=5.4, ha="center", va="top", zorder=9)
    ax.text(x0 + deg + 1.5, y0 - 0.45, "km", fontsize=5.4, ha="left", va="top", zorder=9)
    ax.text(x0, y0 + 0.75, f"Scale true at {abs(lat):.0f}° S", fontsize=4.8, ha="left", va="bottom", color="#444444",
            zorder=9)


def sun_marker(ax, x, y, s=70, z=6):
    ax.scatter(x, y, marker=(12, 1, 0), s=s * 1.7, color="#f2a900", edgecolor="#b77800", lw=0.4, zorder=z)
    ax.scatter(x, y, marker="o", s=s * 0.55, color="#f7c531", edgecolor="#b77800", lw=0.4, zorder=z + 0.1)


TURBINE = Path([(0, -1.0), (0, 0.1), (0, 0.1), (0.06, 0.95), (0, 0.1), (0.78, -0.35), (0, 0.1), (-0.8, -0.3)],
               [Path.MOVETO, Path.LINETO, Path.MOVETO, Path.LINETO, Path.MOVETO, Path.LINETO, Path.MOVETO, Path.LINETO])


def turbine_marker(ax, x, y, s=90, z=6):
    ax.scatter(x, y, marker=TURBINE, s=s, facecolor="none", edgecolor=NAVY, lw=1.3, zorder=z)


def text_rows(ax, y0, rows, size=5.6, dy=0.055, x=0.04):
    """rows: (text, colour, bold, indent). Returns the next free y."""
    y = y0
    for t, c, b, ind in rows:
        ax.text(x + ind, y, t, fontsize=size, color=c, fontweight="bold" if b else "normal", va="top",
                transform=ax.transAxes, linespacing=1.15)
        y -= dy * (t.count("\n") + 1)
    return y
