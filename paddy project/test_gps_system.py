"""
Verification script for Two-Stage GPS Extraction System
Tests:
1. GPS Map Camera image with printed text overlay (OCR Fallback)
2. Image with embedded EXIF GPS tags (Primary Stage)
3. Image with neither EXIF nor visible GPS text (Graceful Fallback)
"""

import sys
import os
import io

sys.path.insert(0, os.path.abspath("backend"))

from PIL import Image, ExifTags
from app.services.ocr_gps_service import ocr_gps_service

def run_tests():
    print("====================================================================")
    print(" GPS EXTRACTION ENGINE VERIFICATION SUITE")
    print("====================================================================\n")

    # -----------------------------------------------------------------
    # TEST 1: GPS Map Camera Image (Visual Text Overlay Fallback)
    # -----------------------------------------------------------------
    print("--- TEST 1: GPS Map Camera Image (Visual Text Overlay Fallback) ---")
    img1_path = r"C:\Users\jayav\.gemini\antigravity\brain\575a7d90-b11e-420c-a6fb-78102f3bd5ac\.user_uploaded\media_1793860083484_5fafd153.jpg"
    with open(img1_path, "rb") as f:
        b1 = f.read()

    res1 = ocr_gps_service.extract_gps(b1)
    print("Result 1:", res1)
    assert res1["found"] is True, "Expected found=True"
    assert res1["latitude"] == 13.433905, f"Expected 13.433905, got {res1['latitude']}"
    assert res1["longitude"] == 79.578698, f"Expected 79.578698, got {res1['longitude']}"
    assert res1["source"] == "Image Text (OCR)", f"Expected Image Text (OCR), got {res1['source']}"
    assert res1["status"] == "Successful", f"Expected Successful, got {res1['status']}"
    assert "Samudayam" in (res1.get("location_name") or ""), "Expected Samudayam in location_name"
    assert "Jangalapalli Village" in (res1.get("village") or ""), "Expected Jangalapalli Village in village"
    print("  [PASS] Test 1: Successfully extracted Lat: 13.433905, Lon: 79.578698, Location: Samudayam via OCR!\n")

    # -----------------------------------------------------------------
    # TEST 2: Image with EXIF GPS Metadata (Primary Stage)
    # -----------------------------------------------------------------
    print("--- TEST 2: Image with EXIF GPS Metadata (Primary Stage) ---")
    img2 = Image.new("RGB", (100, 100), color="green")
    exif2 = img2.getexif()
    gps_ifd = exif2.get_ifd(ExifTags.IFD.GPSInfo)
    # 13° 26' 2.058'' N = 13.433905
    gps_ifd[1] = "N"
    gps_ifd[2] = (13.0, 26.0, 2.058)
    # 79° 34' 43.3128'' E = 79.578698
    gps_ifd[3] = "E"
    gps_ifd[4] = (79.0, 34.0, 43.3128)

    bio2 = io.BytesIO()
    img2.save(bio2, format="JPEG", exif=exif2)
    b2 = bio2.getvalue()

    res2 = ocr_gps_service.extract_gps(b2)
    print("Result 2:", res2)
    assert res2["found"] is True, "Expected found=True"
    assert res2["source"] == "EXIF Metadata", f"Expected EXIF Metadata, got {res2['source']}"
    assert res2["status"] == "Successful", f"Expected Successful, got {res2['status']}"
    assert round(res2["latitude"], 4) == 13.4339
    assert round(res2["longitude"], 4) == 79.5787
    print("  [PASS] Test 2: Successfully extracted coordinates via EXIF Metadata!\n")

    # -----------------------------------------------------------------
    # TEST 3: Image with Neither EXIF nor Text Overlay
    # -----------------------------------------------------------------
    print("--- TEST 3: Image with Neither EXIF nor Text Overlay ---")
    img3_path = r"AI_model\Dataset_Split\test\bacterial_leaf_blight\100162.jpg"
    with open(img3_path, "rb") as f:
        b3 = f.read()

    res3 = ocr_gps_service.extract_gps(b3)
    print("Result 3:", res3)
    assert res3["found"] is False, "Expected found=False"
    assert res3["latitude"] is None
    assert res3["longitude"] is None
    assert res3["source"] == "None"
    assert res3["status"] == "Not Found"
    print("  [PASS] Test 3: Gracefully handled image without GPS (Manual Entry available)!\n")

    print("====================================================================")
    print(" ALL 3 SCENARIOS VERIFIED SUCCESSFULLY (3/3 PASSED)")
    print("====================================================================")

if __name__ == "__main__":
    run_tests()

