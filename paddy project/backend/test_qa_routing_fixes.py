"""
Targeted regression test script to verify routing fixes for:
- Sheath Blight (Q7, Q8)
- Leaf Streak (Q11, Q12)
- BLB regression
- Standalone blight
- Generic fertilizer schedule
"""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_fixes():
    print("==================================================================")
    print("RUNNING TARGETED QA ROUTING REGRESSION TESTS")
    print("==================================================================")
    all_passed = True

    # 1. Q7: Sheath Blight Fertilizer
    print("\n--- Testing Q7: Sheath Blight Fertilizer ---")
    q7 = "How should fertilizer management be carried out for paddy affected by Sheath Blight? What is the recommended quantity per acre?"
    r7 = client.post("/qa", json={"question": q7})
    d7 = r7.json()
    print(f"Status: {r7.status_code}, Category: {d7.get('category')}")
    print(f"Sources: {d7.get('retrieved_sources')}")
    ans7 = d7.get("answer", "")
    ok7 = (
        r7.status_code == 200
        and d7.get("category") == "disease_fertilizer_management"
        and "Sheath Blight" in ans7
        and "Bacterial Leaf Blight" not in ans7
        and "48 kg N" in ans7
        and "MOP" in ans7
    )
    if ok7:
        print("✓ Q7 PASS: Correctly routed to Sheath Blight fertilizer management.")
    else:
        print("✗ Q7 FAIL!")
        print(f"Answer snippet: {ans7[:200]}")
        all_passed = False

    # 2. Q8: Sheath Blight Fungicide
    print("\n--- Testing Q8: Sheath Blight Fungicide ---")
    q8 = "Which fungicide should be used to control Sheath Blight? What is the recommended dosage per acre?"
    r8 = client.post("/qa", json={"question": q8})
    d8 = r8.json()
    print(f"Status: {r8.status_code}, Category: {d8.get('category')}")
    print(f"Sources: {d8.get('retrieved_sources')}")
    ans8 = d8.get("answer", "")
    ok8 = (
        r8.status_code == 200
        and d8.get("category") == "disease_chemical_management"
        and "Sheath Blight" in ans8
        and "Bacterial Leaf Blight" not in ans8
        and ("Hexaconazole" in ans8 or "Validamycin" in ans8 or "Thifluzamide" in ans8)
    )
    if ok8:
        print("✓ Q8 PASS: Correctly routed to Sheath Blight chemical management.")
    else:
        print("✗ Q8 FAIL!")
        print(f"Answer snippet: {ans8[:200]}")
        all_passed = False

    # 3. Q11: Leaf Streak Fertilizer
    print("\n--- Testing Q11: Leaf Streak Fertilizer ---")
    q11 = "How much fertilizer should be applied per acre to paddy affected by Leaf Streak?"
    r11 = client.post("/qa", json={"question": q11})
    d11 = r11.json()
    print(f"Status: {r11.status_code}, Category: {d11.get('category')}")
    print(f"Sources: {d11.get('retrieved_sources')}")
    ans11 = d11.get("answer", "")
    ok11 = (
        r11.status_code == 200
        and d11.get("category") == "disease_fertilizer_management"
        and "Bacterial Leaf Streak" in ans11
        and "40–48 kg N" in ans11
        and "3 equal splits" in ans11
    )
    if ok11:
        print("✓ Q11 PASS: Correctly routed to Leaf Streak fertilizer management.")
    else:
        print("✗ Q11 FAIL!")
        print(f"Answer snippet: {ans11[:200]}")
        all_passed = False

    # 4. Q12: Leaf Streak Chemical Treatment
    print("\n--- Testing Q12: Leaf Streak Chemical Treatment ---")
    q12 = "What chemical treatment is recommended for Leaf Streak? What is the recommended dosage per acre?"
    r12 = client.post("/qa", json={"question": q12})
    d12 = r12.json()
    print(f"Status: {r12.status_code}, Category: {d12.get('category')}")
    print(f"Sources: {d12.get('retrieved_sources')}")
    ans12 = d12.get("answer", "")
    ok12 = (
        r12.status_code == 200
        and d12.get("category") == "disease_chemical_management"
        and "Bacterial Leaf Streak" in ans12
        and "Copper Oxychloride 50% WP" in ans12
        and "500 g per acre" in ans12
        and "Brown Spot" not in ans12
    )
    if ok12:
        print("✓ Q12 PASS: Correctly routed to Leaf Streak chemical management.")
    else:
        print("✗ Q12 FAIL!")
        print(f"Answer snippet: {ans12[:200]}")
        all_passed = False

    # 5. BLB Regression Checks
    print("\n--- Testing Regression: BLB Fertilizer & Pesticide ---")
    r_blb_f = client.post("/qa", json={"question": "How much fertilizer should be applied per acre to paddy affected by Bacterial Leaf Blight?"})
    d_blb_f = r_blb_f.json()
    ans_blb_f = d_blb_f.get("answer", "")
    ok_blb_f = (
        r_blb_f.status_code == 200
        and d_blb_f.get("category") == "disease_fertilizer_management"
        and "Bacterial Leaf Blight" in ans_blb_f
        and "suspend nitrogen" in ans_blb_f.lower()
    )
    r_blb_c = client.post("/qa", json={"question": "Is any pesticide recommended for Bacterial Leaf Blight? If so, what is the recommended quantity per acre?"})
    d_blb_c = r_blb_c.json()
    ans_blb_c = d_blb_c.get("answer", "")
    ok_blb_c = (
        r_blb_c.status_code == 200
        and d_blb_c.get("category") == "disease_chemical_management"
        and "Bacterial Leaf Blight" in ans_blb_c
        and ("Copper Hydroxide" in ans_blb_c or "Streptocycline" in ans_blb_c)
    )
    if ok_blb_f and ok_blb_c:
        print("✓ BLB Regression PASS: Both BLB questions routed correctly.")
    else:
        print("✗ BLB Regression FAIL!")
        all_passed = False

    # 6. Standalone "blight" query
    print("\n--- Testing Standalone Blight Query ---")
    r_blight = client.post("/qa", json={"question": "What fertilizer is recommended for blight in paddy?"})
    d_blight = r_blight.json()
    ans_blight = d_blight.get("answer", "")
    ok_blight = (
        r_blight.status_code == 200
        and "Bacterial Leaf Blight" in ans_blight
    )
    if ok_blight:
        print("✓ Standalone Blight PASS: Maps to Bacterial Leaf Blight when sheath/panicle absent.")
    else:
        print("✗ Standalone Blight FAIL!")
        all_passed = False

    # 7. General Fertilizer Schedule Regression
    print("\n--- Testing General Fertilizer Schedule ---")
    r_gen = client.post("/qa", json={"question": "What is the general fertilizer schedule for paddy per hectare?"})
    d_gen = r_gen.json()
    ok_gen = (
        r_gen.status_code == 200
        and d_gen.get("category") == "general_fertilizer_schedule"
    )
    if ok_gen:
        print("✓ General Schedule PASS: Generic query not hijacked by disease routing.")
    else:
        print("✗ General Schedule FAIL!")
        all_passed = False

    print("\n==================================================================")
    if all_passed:
        print("✓ ALL REGRESSION TESTS PASSED SUCCESSFULLY!")
    else:
        print("✗ SOME REGRESSION TESTS FAILED!")
    print("==================================================================")
    return all_passed

if __name__ == "__main__":
    success = test_fixes()
    sys.exit(0 if success else 1)
