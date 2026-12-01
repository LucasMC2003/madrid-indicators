#!/usr/bin/env python3
"""
Visualización de centroides municipales - Comunidad de Madrid

Genera un mapa con los centroides geométricos de todos los municipios de la CM.
Los 9 municipios ausentes del CSV se completan calculando su centroide desde
el polígono del shapefile.
Exporta también un CSV con municipality_id, municipality_name, centroid_x, centroid_y.
"""

import sys
from pathlib import Path
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.lines import Line2D

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))
from shared.config.paths import RESULTS_ROOT, ensure_dir

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE       = Path(__file__).parent
GEOM_CSV   = BASE / "src/data_processing/models/geometric_centroid/results/madrid_geometric_centroids.csv"
MUNI_SHP   = BASE / "Raw-data/muni2024/muni2024.shp"
OUTPUT_DIR = ensure_dir(RESULTS_ROOT / "centroid_maps")


# ── Load & build complete centroid dataset ─────────────────────────────────────
def build_complete_centroids():
    """
    Returns (centroids GeoDataFrame, boundaries GeoDataFrame) with one centroid
    per municipality for all 179 municipalities in the shapefile.

    Strategy:
      - Use pre-computed geometric centroid from CSV when available (170 munis).
      - For the 9 missing ones, compute the polygon centroid on-the-fly from
        the shapefile.
    """
    boundaries = gpd.read_file(MUNI_SHP)
    boundaries["municipality_id"] = boundaries["CMUN"].astype(str).str.zfill(3)
    boundaries = boundaries.rename(columns={"DESCR": "municipality_name"})

    geom_df = pd.read_csv(GEOM_CSV)
    geom_df["municipality_id"] = geom_df["municipality_id"].astype(str).str.zfill(3)

    csv_ids     = set(geom_df["municipality_id"])
    missing_ids = set(boundaries["municipality_id"]) - csv_ids

    missing_rows = []
    for _, row in boundaries[boundaries["municipality_id"].isin(missing_ids)].iterrows():
        c = row.geometry.centroid
        missing_rows.append({
            "municipality_id":   row["municipality_id"],
            "municipality_name": row["municipality_name"],
            "centroid_x":        c.x,
            "centroid_y":        c.y,
            "source":            "shapefile_polygon_centroid",
        })

    geom_df["source"] = "precomputed_csv"

    combined = pd.concat([
        geom_df[["municipality_id", "municipality_name", "centroid_x", "centroid_y", "source"]],
        pd.DataFrame(missing_rows),
    ], ignore_index=True)

    gdf = gpd.GeoDataFrame(
        combined,
        geometry=gpd.points_from_xy(combined["centroid_x"], combined["centroid_y"]),
        crs="EPSG:25830",
    )
    return gdf, boundaries


# ── Export CSV ─────────────────────────────────────────────────────────────────
def export_csv(centroids: gpd.GeoDataFrame) -> Path:
    out = OUTPUT_DIR / "municipality_centroids.csv"
    centroids[["municipality_id", "municipality_name", "centroid_x", "centroid_y"]] \
        .sort_values("municipality_id") \
        .to_csv(out, index=False)
    print(f"✓ CSV saved: {out}  ({len(centroids)} rows)")
    return out


# ── Map ────────────────────────────────────────────────────────────────────────
def plot_centroids(centroids: gpd.GeoDataFrame, boundaries: gpd.GeoDataFrame) -> Path:
    """All municipality boundaries + geometric centroids, uniform style."""
    fig, ax = plt.subplots(figsize=(14, 12))
    ax.set_facecolor("#e8eef4")
    fig.patch.set_facecolor("#ffffff")

    boundaries.plot(ax=ax, color="#dce8f5", edgecolor="#9ab4cc", linewidth=0.5, alpha=0.9, zorder=1)

    centroids.plot(ax=ax, color="#1a6faf", markersize=22, alpha=0.85, zorder=3,
                   edgecolors="white", linewidths=0.5)

    legend_elements = [
        mpatches.Patch(facecolor="#dce8f5", edgecolor="#9ab4cc", linewidth=0.8,
                       label="Límite municipal"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#1a6faf",
               markeredgecolor="white", markeredgewidth=0.5, markersize=10,
               label="Centroide"),
    ]
    ax.legend(handles=legend_elements, loc="upper left", fontsize=9, framealpha=0.92)

    ax.set_title(
        f"Centroides geométricos municipales — Comunidad de Madrid\n"
        f"({len(centroids)} municipios)",
        fontsize=14, fontweight="bold", pad=14,
    )
    ax.set_xlabel("X (EPSG:25830, m)", fontsize=9)
    ax.set_ylabel("Y (EPSG:25830, m)", fontsize=9)
    ax.tick_params(labelsize=8)
    ax.grid(True, linestyle=":", alpha=0.35, color="#888888")

    out = OUTPUT_DIR / "all_municipalities_centroids.png"
    fig.savefig(out, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"✓ Map saved: {out}")
    return out


# ── Main ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("Building complete centroid dataset...")
    centroids, boundaries = build_complete_centroids()
    print(f"  Total municipalities : {len(centroids)}")
    print(f"    from CSV           : {(centroids['source']=='precomputed_csv').sum()}")
    print(f"    from polygon       : {(centroids['source']=='shapefile_polygon_centroid').sum()}")

    if (centroids["source"] == "shapefile_polygon_centroid").any():
        missing = centroids[centroids["source"] == "shapefile_polygon_centroid"]
        print("  Municipalities computed from polygon (were missing from CSV):")
        for _, r in missing.iterrows():
            print(f"    {r['municipality_id']} - {r['municipality_name']}")

    export_csv(centroids)
    plot_centroids(centroids, boundaries)

    print(f"\nAll outputs saved to: {OUTPUT_DIR.resolve()}")
