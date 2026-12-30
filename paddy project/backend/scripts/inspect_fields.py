import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services.field_health import FieldHealthService

def main():
    service = FieldHealthService()
    print("Master Fields & Sentinel-2 Indices:")
    for fid in sorted(service.field_mapping._master_fields.keys()):
        m = service.field_mapping._master_fields[fid]
        try:
            h = service.get_field_health(fid)
            latest = h.get("latest_indices", {})
            ndvi = latest.get("ndvi")
            ndre = latest.get("ndre")
            gndvi = latest.get("gndvi")
            cond = h.get("overall_health", {}).get("condition", "Unknown")
            print(f"{fid:10s} | lat: {m['latitude']:10.6f} | lon: {m['longitude']:10.6f} | NDVI: {ndvi:.4f} | NDRE: {ndre:.4f} | GNDVI: {gndvi:.4f} | {cond}")
        except Exception as e:
            print(f"{fid:10s} | Error: {e}")

if __name__ == "__main__":
    main()
