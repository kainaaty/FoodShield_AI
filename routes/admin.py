"""Admin analytics (Pandas) routes for scanned products."""

import pandas as pd
from flask import Blueprint, jsonify

from database.db import list_comparisons, list_scans
from routes.auth import admin_required

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.route("/analytics", methods=["GET"])
@admin_required
def admin_analytics():
    scans = list_scans(limit=1000)
    comparisons = list_comparisons(limit=1000)

    if scans:
        scan_cats = [
            (s.get("analysis") or {}).get("product_category") or "Unclassified"
            for s in scans
        ]
        df_scan = pd.DataFrame({"product_category": scan_cats})
        product_category_trends = df_scan["product_category"].value_counts().to_dict()
        star_vals = [
            float((s.get("rating") or {}).get("stars"))
            for s in scans
            if (s.get("rating") or {}).get("stars") is not None
        ]
        avg_rating = round(sum(star_vals) / len(star_vals), 2) if star_vals else None
        top_products = (
            pd.Series([s.get("product_name") or "Unidentified" for s in scans])
            .value_counts()
            .head(8)
            .to_dict()
        )
    else:
        product_category_trends = {}
        avg_rating = None
        top_products = {}

    return jsonify(
        {
            "totals": {
                "total_scans": len(scans),
                "total_comparisons": len(comparisons),
                "avg_star_rating": avg_rating,
            },
            "frequently_scanned_products": top_products,
            "product_category_trends": product_category_trends,
        }
    )
