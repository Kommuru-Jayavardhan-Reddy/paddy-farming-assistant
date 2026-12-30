import os
import sys
from fractions import Fraction
from PIL import Image
from PIL.ExifTags import IFD

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services.ocr_gps_service import OcrGpsService

FIELDS_CONFIG = [
    {
        "filename": "field_image_01_healthy_field03.jpg",
        "source_img": r"AI_model\Dataset_Split\test\bacterial_leaf_blight\100162.jpg",
        "field_id": "FIELD_03",
        "field_name": "Paddy Field 03 (North Sector)",
        "latitude": 13.434257,
        "longitude": 79.578605,
        "expected_ndvi": 0.7532,
        "expected_category": "Healthy",
    },
    {
        "filename": "field_image_02_healthy_field04.jpg",
        "source_img": r"AI_model\Dataset_Split\test\bacterial_leaf_blight\100234.jpg",
        "field_id": "FIELD_04",
        "field_name": "Paddy Field 04 (East Canopy)",
        "latitude": 13.433872,
        "longitude": 79.581135,
        "expected_ndvi": 0.6154,
        "expected_category": "Healthy",
    },
    {
        "filename": "field_image_03_attention_field02.jpg",
        "source_img": r"AI_model\Dataset_Split\test\bacterial_leaf_blight\100542.jpg",
        "field_id": "FIELD_02",
        "field_name": "Paddy Field 02",
        "latitude": 13.429626,
        "longitude": 79.581415,
        "expected_ndvi": 0.4439,
        "expected_category": "Needs Attention",
    },
    {
        "filename": "field_image_04_attention_field05.jpg",
        "source_img": r"AI_model\Dataset_Split\test\bacterial_leaf_blight\100709.jpg",
        "field_id": "FIELD_05",
        "field_name": "Paddy Field 05 (South Basin)",
        "latitude": 13.429553,
        "longitude": 79.579276,
        "expected_ndvi": 0.4355,
        "expected_category": "Needs Attention",
    },
    {
        "filename": "field_image_05_highrisk_field01.jpg",
        "source_img": r"AI_model\Dataset_Split\test\bacterial_leaf_blight\100760.jpg",
        "field_id": "FIELD_01",
        "field_name": "Paddy Field 01 (Bhimavaram West)",
        "latitude": 13.285588,
        "longitude": 79.296860,
        "expected_ndvi": 0.2304,
        "expected_category": "High Risk",
    },
]

def deg_to_dms(deg):
    d = int(deg)
    rem = (deg - d) * 60
    m = int(rem)
    s = round((rem - m) * 60, 4)
    return (Fraction(d, 1), Fraction(m, 1), Fraction(int(s * 10000), 10000))

def main():
    output_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "test_gps_images"))
    os.makedirs(output_dir, exist_ok=True)
    svc = OcrGpsService.get_instance()

    print("=" * 80)
    print("PREPARING 5 GPS-TAGGED AGRICULTURAL FIELD IMAGES")
    print("=" * 80)

    for i, cfg in enumerate(FIELDS_CONFIG, 1):
        src_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", cfg["source_img"]))
        dst_path = os.path.join(output_dir, cfg["filename"])

        img = Image.open(src_path).convert("RGB")
        exif = img.getexif()
        gps_ifd = exif.get_ifd(IFD.GPSInfo)

        lat = cfg["latitude"]
        lon = cfg["longitude"]

        gps_ifd[1] = "N" if lat >= 0 else "S"
        gps_ifd[2] = deg_to_dms(abs(lat))
        gps_ifd[3] = "E" if lon >= 0 else "W"
        gps_ifd[4] = deg_to_dms(abs(lon))

        img.save(dst_path, format="JPEG", exif=exif, quality=95)

        # Validate extraction
        with open(dst_path, "rb") as f:
            bytes_data = f.read()
        res = svc.extract_gps(bytes_data)

        assert res.get("found") is True, f"Failed GPS extraction for {cfg['filename']}"
        assert abs(res["latitude"] - lat) < 0.0001, f"Latitude mismatch in {cfg['filename']}"
        assert abs(res["longitude"] - lon) < 0.0001, f"Longitude mismatch in {cfg['filename']}"

        print(f"[{i}/5] Created {cfg['filename']}")
        print(f"      Field: {cfg['field_id']} ({cfg['field_name']})")
        print(f"      GPS: ({res['latitude']:.6f}, {res['longitude']:.6f}) via {res['source']}")
        print(f"      Expected NDVI: {cfg['expected_ndvi']} -> [{cfg['expected_category']}]")

    print("\nAll 5 GPS-tagged images created and verified successfully in:")
    print(f"-> {output_dir}")

if __name__ == "__main__":
    main()
