"""
Paddy Farming Assistant - End-to-End Real Browser CDP Verification Suite
GPS-Based Farmer-Specific Crop Health Summary on Main Home Dashboard
"""

import asyncio
import base64
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import websockets

BACKEND_URL = "http://127.0.0.1:8000"
FRONTEND_URL = "http://127.0.0.1:5173"
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PROFILE_DIR = r"C:\paddy project\.chrome-profile-gps-home-sync"
ARTIFACT_DIR = r"C:\Users\jayav\.gemini\antigravity\brain\f67108fb-fc1f-4d60-88c4-2a97c40a90a3"

GPS_IMAGES_DIR = os.path.abspath(r"test_gps_images")

TEST_IMAGES = [
    {
        "filename": "field_image_01_healthy_field03.jpg",
        "field_id": "FIELD_03",
        "expected_ndvi": 0.7532,
        "category": "Healthy",
    },
    {
        "filename": "field_image_02_healthy_field04.jpg",
        "field_id": "FIELD_04",
        "expected_ndvi": 0.6154,
        "category": "Healthy",
    },
    {
        "filename": "field_image_03_attention_field02.jpg",
        "field_id": "FIELD_02",
        "expected_ndvi": 0.4439,
        "category": "Needs Attention",
    },
    {
        "filename": "field_image_04_attention_field05.jpg",
        "field_id": "FIELD_05",
        "expected_ndvi": 0.4355,
        "category": "Needs Attention",
    },
    {
        "filename": "field_image_05_highrisk_field01.jpg",
        "field_id": "FIELD_01",
        "expected_ndvi": 0.2304,
        "category": "High Risk",
    },
]


class CDPClient:
    def __init__(self, port=9222):
        self.port = port
        self.proc = None
        self.ws = None
        self.msg_id = 0

    async def start(self):
        try:
            subprocess.run(["taskkill", "/F", "/IM", "chrome.exe"], capture_output=True)
            time.sleep(1)
        except Exception:
            pass

        cmd = [
            CHROME_PATH,
            f"--remote-debugging-port={self.port}",
            "--headless=new",
            f"--user-data-dir={PROFILE_DIR}",
            "--no-sandbox",
            "--disable-gpu",
            "--window-size=1440,1050",
            "about:blank",
        ]
        self.proc = subprocess.Popen(cmd)
        time.sleep(2)

        for _ in range(25):
            try:
                req = urllib.request.Request(f"http://127.0.0.1:{self.port}/json/list")
                with urllib.request.urlopen(req) as resp:
                    targets = json.loads(resp.read().decode())
                    page_target = next((t for t in targets if t.get("type") == "page"), None)
                    if page_target:
                        ws_url = page_target["webSocketDebuggerUrl"]
                        break
            except Exception:
                time.sleep(0.5)
        else:
            raise RuntimeError("Failed to connect to Chrome DevTools port")

        self.ws = await websockets.connect(ws_url, max_size=100 * 1024 * 1024)
        await self.send("Page.enable")
        await self.send("Runtime.enable")
        await self.send("DOM.enable")
        await self.send("Network.enable")

    async def send(self, method, params=None):
        self.msg_id += 1
        mid = self.msg_id
        await self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            raw = await self.ws.recv()
            data = json.loads(raw)
            if data.get("id") == mid:
                if "error" in data:
                    raise RuntimeError(f"CDP error in {method}: {data['error']}")
                return data.get("result", {})

    async def eval(self, expr):
        res = await self.send(
            "Runtime.evaluate",
            {"expression": expr, "awaitPromise": True, "returnByValue": True},
        )
        if "exceptionDetails" in res:
            print(f"[EVAL EXCEPTION]: {res['exceptionDetails']}", flush=True)
        val = res.get("result", {})
        return val.get("value")

    async def navigate(self, url, wait_sec=2.0):
        await self.send("Page.navigate", {"url": url})
        await asyncio.sleep(wait_sec)

    async def reload(self, wait_sec=2.0):
        await self.send("Page.reload", {"ignoreCache": True})
        await asyncio.sleep(wait_sec)

    async def set_file_input(self, selector, file_path):
        doc = await self.send("DOM.getDocument")
        root_node_id = doc["root"]["nodeId"]
        elem = await self.send("DOM.querySelector", {"nodeId": root_node_id, "selector": selector})
        node_id = elem["nodeId"]
        await self.send("DOM.setFileInputFiles", {"files": [file_path], "nodeId": node_id})
        # Trigger change event in DOM
        await self.eval(f"""
        (function() {{
            const el = document.querySelector('{selector}');
            if (el) {{
                el.dispatchEvent(new Event('change', {{ bubbles: true }}));
            }}
        }})()
        """)

    async def capture_screenshot(self, output_path):
        res = await self.send("Page.captureScreenshot", {"format": "png", "quality": 100})
        img_data = base64.b64decode(res["data"])
        with open(output_path, "wb") as f:
            f.write(img_data)
        print(f"[Screenshot Captured] -> {output_path}")

    async def stop(self):
        if self.ws:
            try:
                await self.ws.close()
            except Exception:
                pass
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except Exception:
                self.proc.kill()


async def wait_for_http(url, timeout_sec=25):
    start = time.time()
    while time.time() - start < timeout_sec:
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=2) as resp:
                if resp.status in (200, 304):
                    return True
        except Exception:
            await asyncio.sleep(0.5)
    return False


async def run_e2e_verification():
    print("=" * 80)
    print("STARTING REAL BROWSER E2E TEST: GPS CROP HEALTH SUMMARY ON HOME DASHBOARD")
    print("=" * 80)

    # 1. Start Backend & Frontend Subprocesses
    backend_proc = None
    frontend_proc = None
    client = None

    try:
        # Check if backend already running
        backend_ready = await wait_for_http(f"{BACKEND_URL}/docs", timeout_sec=2)
        if not backend_ready:
            print("[SERVER] Starting FastAPI Backend on port 8000...", flush=True)
            backend_cmd = [
                os.path.abspath(r"venv\Scripts\uvicorn.exe"),
                "app.main:app",
                "--host", "127.0.0.1",
                "--port", "8000",
            ]
            backend_log = open(os.path.abspath("backend_server.log"), "w", encoding="utf-8")
            backend_proc = subprocess.Popen(
                backend_cmd,
                cwd=os.path.abspath("backend"),
                env={**os.environ, "PYTHONPATH": os.path.abspath("backend")},
                stdout=backend_log,
                stderr=backend_log,
            )
            assert await wait_for_http(f"{BACKEND_URL}/docs", timeout_sec=60), "Backend failed to start!"
            print("[SERVER] FastAPI Backend is ONLINE.", flush=True)
        else:
            print("[SERVER] FastAPI Backend is already running on port 8000.", flush=True)

        # Check if frontend already running
        frontend_ready = await wait_for_http(FRONTEND_URL, timeout_sec=2)
        if not frontend_ready:
            print("[SERVER] Starting Vite Frontend on port 5173...", flush=True)
            frontend_log = open(os.path.abspath("frontend_server.log"), "w", encoding="utf-8")
            frontend_proc = subprocess.Popen(
                ["npm.cmd", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"],
                cwd=os.path.abspath("frotend"),
                stdout=frontend_log,
                stderr=frontend_log,
            )
            assert await wait_for_http(FRONTEND_URL, timeout_sec=40), "Frontend failed to start!"
            print("[SERVER] Vite Frontend is ONLINE.", flush=True)
        else:
            print("[SERVER] Vite Frontend is already running on port 5173.", flush=True)

        # 2. Reset database state for jaya and farmer_b
        sys.path.insert(0, os.path.abspath("backend"))
        from app.db.session import AsyncSessionLocal
        from app.db.models.farmer import Farmer
        from app.db.repositories.field_health_repository import FieldHealthRepository
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            res_a = await db.execute(select(Farmer).where(Farmer.username == "jaya"))
            farmer_a = res_a.scalar_one_or_none()
            assert farmer_a is not None, "Farmer jaya must exist!"

            res_b = await db.execute(select(Farmer).where(Farmer.username == "farmer_b_sync_test"))
            farmer_b = res_b.scalar_one_or_none()

            repo = FieldHealthRepository(db)
            await repo.clear_farmer_analyses(farmer_a.id)
            if farmer_b:
                await repo.clear_farmer_analyses(farmer_b.id)
            await db.commit()
            print("[DB] Cleared previous analysis history for clean test execution.")

        # 3. Start Headless Chrome via CDP
        client = CDPClient()
        await client.start()
        print("[BROWSER] Chrome Headless DevTools session initialized.")

        # Navigate to application
        await client.navigate(FRONTEND_URL, wait_sec=2.5)

        # Clear session storage
        await client.eval("sessionStorage.clear(); localStorage.clear();")
        await client.reload(wait_sec=2.0)

        # Log in as jaya
        print("\n--- STEP 1: Logging in as Farmer jaya ---")
        login_res = await client.eval(f"""
        (async function() {{
            const res = await fetch('{BACKEND_URL}/api/v1/auth/login', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ username: 'jaya', password: 'FarmerPass@123' }})
            }});
            const data = await res.json();
            if (res.ok) {{
                sessionStorage.setItem('isLoggedIn', 'true');
                sessionStorage.setItem('authToken', data.access_token);
                sessionStorage.setItem('userRole', data.role);
                sessionStorage.setItem('username', data.username);
                sessionStorage.setItem('farmerId', data.farmer_id || '');
                sessionStorage.setItem('schemaName', data.schema_name || '');
                sessionStorage.setItem('welcomeCelebrationShown', 'true');
                return {{ success: true, token: data.access_token }};
            }}
            return {{ success: false, data }};
        }})()
        """)
        assert login_res["success"] is True, f"Login failed: {login_res}"
        print("[AUTH] Successfully authenticated as jaya.")

        # Navigate to Home page and verify initial zero state
        await client.eval("window.goToPage('page-home');")
        await asyncio.sleep(2.0)

        initial_summary = await client.eval("""
        (function() {
            return {
                healthy: document.getElementById('home-health-healthy-count')?.textContent.trim(),
                attention: document.getElementById('home-health-attention-count')?.textContent.trim(),
                highRisk: document.getElementById('home-health-highrisk-count')?.textContent.trim(),
            };
        })()
        """)
        print("[HOME DASHBOARD] Initial state:", initial_summary)
        assert initial_summary["healthy"] == "0 Fields"
        assert initial_summary["attention"] == "0 Fields"
        assert initial_summary["highRisk"] == "0 Fields"

        # ----------------------------------------------------------------------
        # STEP 2: Upload Exactly 5 GPS-Tagged Agricultural Field Images
        # ----------------------------------------------------------------------
        print("\n--- STEP 2: Uploading 5 GPS-Tagged Images via Field Health Workflow ---")

        for idx, item in enumerate(TEST_IMAGES, 1):
            img_path = os.path.join(GPS_IMAGES_DIR, item["filename"])
            assert os.path.exists(img_path), f"Test image missing: {img_path}"

            print(f"\n[{idx}/5] Processing Image: {item['filename']} -> Target Field: {item['field_id']} ({item['category']})")

            # Navigate to Field Health page
            await client.eval("window.goToPage('page-field-health');")
            await asyncio.sleep(1.0)

            # Upload the GPS image file into the dropzone file input
            await client.set_file_input("#field-image-input", img_path)
            await asyncio.sleep(1.5)

            # Check that GPS extraction succeeded in the UI
            gps_status = await client.eval("""
            (function() {
                const successBox = document.getElementById('gps-box-success');
                const latInput = document.getElementById('input-latitude');
                const lonInput = document.getElementById('input-longitude');
                const fieldInput = document.getElementById('input-field-id');
                return {
                    successVisible: successBox ? !successBox.classList.contains('hidden') : false,
                    latitude: latInput ? latInput.value : null,
                    longitude: lonInput ? lonInput.value : null,
                    fieldId: fieldInput ? (fieldInput.dataset.selectedId || fieldInput.value) : null,
                };
            })()
            """)
            print(f"      GPS Extraction UI Result: lat={gps_status['latitude']}, lon={gps_status['longitude']}, field={gps_status['fieldId']}")
            assert float(gps_status["latitude"]) > 0, "Latitude extraction failed"
            assert float(gps_status["longitude"]) > 0, "Longitude extraction failed"

            # Execute Field Analysis
            print("      Triggering 'Analyze Field'...", flush=True)
            await client.eval("""
            (async function() {
                const btn = document.getElementById('btn-analyze-field');
                if (btn) btn.click();
            })()
            """)
            await asyncio.sleep(4.0)

            # Check analysis results and history card in Field Health UI
            analysis_view = await client.eval("""
            (function() {
                const historyCount = document.getElementById('history-count-badge')?.textContent.trim();
                const latestHistoryCard = document.querySelector('#history-list-wrapper > div:first-child');
                const ndviVal = latestHistoryCard ? latestHistoryCard.querySelector('.text-xs.font-mono.font-extrabold')?.textContent.trim() : null;
                const statusBadge = latestHistoryCard ? latestHistoryCard.querySelector('span.rounded-full')?.textContent.trim() : null;
                return { historyCount: historyCount || '0', ndviVal: ndviVal || '--', statusBadge: statusBadge || '--' };
            })()
            """)
            if not isinstance(analysis_view, dict):
                analysis_view = {"historyCount": "0", "ndviVal": "--", "statusBadge": "--"}
            print(f"      Field Health Result: count={analysis_view.get('historyCount')}, card NDVI={analysis_view.get('ndviVal')}, status={analysis_view.get('statusBadge')}", flush=True)

            # Navigate to Home Page directly and inspect the 3 Crop Health Summary cards
            await client.eval("window.goToPage('page-home');")
            await asyncio.sleep(2.0)

            curr_summary = await client.eval("""
            (function() {
                return {
                    healthy: document.getElementById('home-health-healthy-count')?.textContent.trim(),
                    attention: document.getElementById('home-health-attention-count')?.textContent.trim(),
                    highRisk: document.getElementById('home-health-highrisk-count')?.textContent.trim(),
                    fieldId: document.getElementById('home-health-field-id')?.textContent.trim(),
                    latestNdvi: document.getElementById('home-ndvi-val')?.textContent.trim(),
                };
            })()
            """)
            print(f"      [HOME DASHBOARD AFTER IMAGE {idx}]")
            print(f"      -> HEALTHY:         {curr_summary['healthy']}")
            print(f"      -> NEEDS ATTENTION: {curr_summary['attention']}")
            print(f"      -> HIGH RISK:       {curr_summary['highRisk']}")
            print(f"      -> Active Field:    {curr_summary['fieldId']} (NDVI: {curr_summary['latestNdvi']})")

        # ----------------------------------------------------------------------
        # STEP 3: Final Verification of Home Dashboard 5-Field Summary
        # ----------------------------------------------------------------------
        print("\n" + "=" * 80)
        print("STEP 3: FINAL HOME DASHBOARD VERIFICATION & SCREENSHOT")
        print("=" * 80)

        final_summary = await client.eval("""
        (function() {
            return {
                healthyCount: document.getElementById('home-health-healthy-count')?.textContent.trim(),
                healthySub: document.getElementById('home-health-healthy-sub')?.textContent.trim(),
                attentionCount: document.getElementById('home-health-attention-count')?.textContent.trim(),
                attentionSub: document.getElementById('home-health-attention-sub')?.textContent.trim(),
                highRiskCount: document.getElementById('home-health-highrisk-count')?.textContent.trim(),
                highRiskSub: document.getElementById('home-health-highrisk-sub')?.textContent.trim(),
                activeField: document.getElementById('home-health-field-id')?.textContent.trim(),
                activeNdvi: document.getElementById('home-ndvi-val')?.textContent.trim(),
                activeNdre: document.getElementById('home-ndre-val')?.textContent.trim(),
                activeGndvi: document.getElementById('home-gndvi-val')?.textContent.trim(),
            };
        })()
        """)

        print(f"Final Crop Health Summary directly on HOME PAGE:")
        print(f"  HEALTHY:         {final_summary['healthyCount']} | {final_summary['healthySub']}")
        print(f"  NEEDS ATTENTION: {final_summary['attentionCount']} | {final_summary['attentionSub']}")
        print(f"  HIGH RISK:       {final_summary['highRiskCount']} | {final_summary['highRiskSub']}")
        print(f"  Active Field:    {final_summary['activeField']} | NDVI: {final_summary['activeNdvi']} | NDRE: {final_summary['activeNdre']} | GNDVI: {final_summary['activeGndvi']}")

        assert final_summary["healthyCount"] == "2 Fields", f"Expected 2 Healthy, got {final_summary['healthyCount']}"
        assert final_summary["attentionCount"] == "2 Fields", f"Expected 2 Needs Attention, got {final_summary['attentionCount']}"
        assert final_summary["highRiskCount"] == "1 Fields", f"Expected 1 High Risk, got {final_summary['highRiskCount']}"
        print(">>> 5-FIELD CROP HEALTH SUMMARY ON HOME DASHBOARD: VERIFIED (2 Healthy, 2 Attention, 1 Risk)")

        # Capture browser screenshot for submission evidence
        screenshot_path = os.path.join(ARTIFACT_DIR, "home_dashboard_crop_health_summary.png")
        await client.capture_screenshot(screenshot_path)

        # ----------------------------------------------------------------------
        # STEP 4: Test Page Refresh Persistence
        # ----------------------------------------------------------------------
        print("\n--- STEP 4: Test Page Refresh Persistence ---")
        await client.reload(wait_sec=3.0)
        refresh_summary = await client.eval("""
        (function() {
            return {
                healthy: document.getElementById('home-health-healthy-count')?.textContent.trim(),
                attention: document.getElementById('home-health-attention-count')?.textContent.trim(),
                highRisk: document.getElementById('home-health-highrisk-count')?.textContent.trim(),
            };
        })()
        """)
        print("[HOME DASHBOARD AFTER REFRESH]:", refresh_summary)
        assert refresh_summary["healthy"] == "2 Fields"
        assert refresh_summary["attention"] == "2 Fields"
        assert refresh_summary["highRisk"] == "1 Fields"
        print(">>> REFRESH PERSISTENCE: PASS")

        # ----------------------------------------------------------------------
        # STEP 5: Test Logout & Re-login
        # ----------------------------------------------------------------------
        print("\n--- STEP 5: Test Logout and Re-login ---")
        await client.eval("""
        (function() {
            sessionStorage.clear();
            localStorage.clear();
            window.dispatchEvent(new CustomEvent('auth:logout'));
        })()
        """)
        await client.reload(wait_sec=2.0)

        # Re-login as jaya
        relogin_res = await client.eval(f"""
        (async function() {{
            const res = await fetch('{BACKEND_URL}/api/v1/auth/login', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ username: 'jaya', password: 'FarmerPass@123' }})
            }});
            const data = await res.json();
            if (res.ok) {{
                sessionStorage.setItem('isLoggedIn', 'true');
                sessionStorage.setItem('authToken', data.access_token);
                sessionStorage.setItem('userRole', data.role);
                sessionStorage.setItem('username', data.username);
                sessionStorage.setItem('farmerId', data.farmer_id || '');
                sessionStorage.setItem('schemaName', data.schema_name || '');
                sessionStorage.setItem('welcomeCelebrationShown', 'true');
                return {{ success: true }};
            }}
            return {{ success: false }};
        }})()
        """)
        assert relogin_res["success"] is True

        await client.eval("window.goToPage('page-home');")
        await asyncio.sleep(2.0)

        relogin_summary = await client.eval("""
        (function() {
            return {
                healthy: document.getElementById('home-health-healthy-count')?.textContent.trim(),
                attention: document.getElementById('home-health-attention-count')?.textContent.trim(),
                highRisk: document.getElementById('home-health-highrisk-count')?.textContent.trim(),
            };
        })()
        """)
        print("[HOME DASHBOARD AFTER RE-LOGIN]:", relogin_summary)
        assert relogin_summary["healthy"] == "2 Fields"
        assert relogin_summary["attention"] == "2 Fields"
        assert relogin_summary["highRisk"] == "1 Fields"
        print(">>> LOGOUT & RE-LOGIN PERSISTENCE: PASS")

        # ----------------------------------------------------------------------
        # STEP 6: Test Farmer Isolation (Farmer B)
        # ----------------------------------------------------------------------
        print("\n--- STEP 6: Test Farmer Isolation (Farmer B) ---")
        await client.eval("sessionStorage.clear(); localStorage.clear();")
        await client.reload(wait_sec=2.0)

        # Log in as Farmer B
        login_b_res = await client.eval(f"""
        (async function() {{
            const res = await fetch('{BACKEND_URL}/api/v1/auth/login', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ username: 'farmer_b_sync_test', password: 'FarmerBPass@123' }})
            }});
            let data = {{}};
            if (!res.ok) {{
                // Register if not existing
                const regRes = await fetch('{BACKEND_URL}/api/v1/auth/register', {{
                    method: 'POST',
                    headers: {{ 'Content-Type': 'application/json' }},
                    body: JSON.stringify({{
                        username: 'farmer_b_sync_test',
                        password: 'FarmerBPass@123',
                        mobile_number: '9876543999',
                        full_name: 'Farmer B Sync Test'
                    }})
                }});
                const l2 = await fetch('{BACKEND_URL}/api/v1/auth/login', {{
                    method: 'POST',
                    headers: {{ 'Content-Type': 'application/json' }},
                    body: JSON.stringify({{ username: 'farmer_b_sync_test', password: 'FarmerBPass@123' }})
                }});
                data = await l2.json();
            }} else {{
                data = await res.json();
            }}
            sessionStorage.setItem('isLoggedIn', 'true');
            sessionStorage.setItem('authToken', data.access_token);
            sessionStorage.setItem('userRole', data.role);
            sessionStorage.setItem('username', data.username);
            sessionStorage.setItem('farmerId', data.farmer_id || '');
            sessionStorage.setItem('schemaName', data.schema_name || '');
            sessionStorage.setItem('welcomeCelebrationShown', 'true');
            return {{ success: true }};
        }})()
        """)
        assert login_b_res["success"] is True

        await client.eval("window.goToPage('page-home');")
        await asyncio.sleep(2.0)

        b_summary = await client.eval("""
        (function() {
            return {
                healthy: document.getElementById('home-health-healthy-count')?.textContent.trim(),
                attention: document.getElementById('home-health-attention-count')?.textContent.trim(),
                highRisk: document.getElementById('home-health-highrisk-count')?.textContent.trim(),
            };
        })()
        """)
        print("[FARMER B HOME DASHBOARD]:", b_summary)
        assert b_summary["healthy"] == "0 Fields"
        assert b_summary["attention"] == "0 Fields"
        assert b_summary["highRisk"] == "0 Fields"
        print(">>> FARMER ISOLATION: PASS (Zero leakage of Farmer jaya's data to Farmer B)")

        # ----------------------------------------------------------------------
        # STEP 7: Re-check Farmer A Deduplication
        # ----------------------------------------------------------------------
        print("\n--- STEP 7: Re-check Farmer A Deduplication ---")
        await client.eval("sessionStorage.clear(); localStorage.clear();")
        await client.reload(wait_sec=2.0)

        # Log back in as jaya
        await client.eval(f"""
        (async function() {{
            const res = await fetch('{BACKEND_URL}/api/v1/auth/login', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ username: 'jaya', password: 'FarmerPass@123' }})
            }});
            const data = await res.json();
            sessionStorage.setItem('isLoggedIn', 'true');
            sessionStorage.setItem('authToken', data.access_token);
            sessionStorage.setItem('userRole', data.role);
            sessionStorage.setItem('username', data.username);
            sessionStorage.setItem('farmerId', data.farmer_id || '');
            sessionStorage.setItem('schemaName', data.schema_name || '');
            sessionStorage.setItem('welcomeCelebrationShown', 'true');
        }})()
        """)

        # Re-upload field 3 (duplicate analysis for FIELD_02)
        await client.eval("window.goToPage('page-field-health');")
        await asyncio.sleep(1.0)
        dup_img = os.path.join(GPS_IMAGES_DIR, "field_image_03_attention_field02.jpg")
        await client.set_file_input("#field-image-input", dup_img)
        await asyncio.sleep(1.5)
        await client.eval("document.getElementById('btn-analyze-field').click();")
        await asyncio.sleep(3.0)

        # Check Home Dashboard: unique field count must remain 5!
        await client.eval("window.goToPage('page-home');")
        await asyncio.sleep(2.0)

        dedup_summary = await client.eval("""
        (function() {
            return {
                healthy: document.getElementById('home-health-healthy-count')?.textContent.trim(),
                attention: document.getElementById('home-health-attention-count')?.textContent.trim(),
                highRisk: document.getElementById('home-health-highrisk-count')?.textContent.trim(),
            };
        })()
        """)
        print("[HOME DASHBOARD AFTER DUPLICATE ANALYSIS]:", dedup_summary)
        assert dedup_summary["healthy"] == "2 Fields"
        assert dedup_summary["attention"] == "2 Fields"
        assert dedup_summary["highRisk"] == "1 Fields"
        print(">>> DUPLICATE DEDUPLICATION: PASS (Count remained exactly 5 unique fields)")

        print("\n" + "=" * 80)
        print("ALL 7 MANDATORY E2E BROWSER ACCEPTANCE TESTS PASSED WITH 100% SUCCESS!")
        print("=" * 80)
        return True

    finally:
        if client:
            await client.stop()
        if frontend_proc:
            frontend_proc.terminate()
        if backend_proc:
            backend_proc.terminate()


if __name__ == "__main__":
    success = asyncio.run(run_e2e_verification())
    sys.exit(0 if success else 1)
