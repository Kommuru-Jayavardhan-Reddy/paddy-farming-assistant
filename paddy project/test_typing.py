import asyncio
import json
import subprocess
import time
import urllib.request
import websockets

async def test_typing():
    cmd = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        "--remote-debugging-port=9222",
        "--headless=new",
        r"--user-data-dir=C:\paddy project\.chrome-profile-fresh",
        "--no-sandbox",
        "--disable-gpu",
        "about:blank"
    ]
    proc = subprocess.Popen(cmd)
    time.sleep(2)
    try:
        req = urllib.request.Request("http://127.0.0.1:9222/json/list")
        with urllib.request.urlopen(req) as resp:
            targets = json.loads(resp.read().decode())
            ws_url = next(t["webSocketDebuggerUrl"] for t in targets if t.get("type") == "page")
        async with websockets.connect(ws_url) as ws:
            mid = 1
            async def send(method, params=None):
                nonlocal mid
                mid += 1
                await ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
                while True:
                    data = json.loads(await ws.recv())
                    if data.get("id") == mid:
                        return data.get("result", {})
            await send("Page.enable")
            await send("Runtime.enable")
            await send("DOM.enable")
            await send("Page.navigate", {"url": "http://127.0.0.1:5173/register"})
            await asyncio.sleep(2.5)

            doc = await send("DOM.getDocument")
            root_id = doc["root"]["nodeId"]

            async def type_into(selector, text):
                elem = await send("DOM.querySelector", {"nodeId": root_id, "selector": selector})
                nid = elem["nodeId"]
                await send("DOM.focus", {"nodeId": nid})
                await send("Input.insertText", {"text": text})
                await asyncio.sleep(0.1)

            ts = int(time.time())
            username = f"farmer_{ts}"
            mobile = f"9810{ts % 1000000:06d}"
            password = "FarmerPass@123"
            fullname = "Real Farmer Alpha"

            print(f"Typing into #reg-username: {username}")
            await type_into("#reg-username", username)
            print("Typing into #reg-password")
            await type_into("#reg-password", password)
            print("Typing into #reg-confirm-password")
            await type_into("#reg-confirm-password", password)
            print(f"Typing into #reg-mobile: {mobile}")
            await type_into("#reg-mobile", mobile)
            print(f"Typing into #reg-fullname: {fullname}")
            await type_into("#reg-fullname", fullname)

            # Check values in DOM
            check = await send("Runtime.evaluate", {
                "expression": """
                ({
                    u: document.querySelector('#reg-username').value,
                    p: document.querySelector('#reg-password').value,
                    m: document.querySelector('#reg-mobile').value,
                    n: document.querySelector('#reg-fullname').value
                })
                """,
                "returnByValue": True
            })
            print("Values after keyboard typing:", check.get("result", {}).get("value"))

            # Click submit button
            submit_btn = await send("DOM.querySelector", {"nodeId": root_id, "selector": "form button[type='submit']"})
            s_nid = submit_btn["nodeId"]
            print(f"Clicking submit button (nodeId={s_nid})...")
            await send("Runtime.evaluate", {
                "expression": "document.querySelector('form button[type=\"submit\"]').click()"
            })

            # Check network/DOM response
            for i in range(10):
                await asyncio.sleep(1.0)
                text_res = await send("Runtime.evaluate", {
                    "expression": "document.body.innerText",
                    "returnByValue": True
                })
                t = text_res.get("result", {}).get("value", "")
                if "registered successfully" in t or "already exists" in t:
                    print(f"Found feedback at {i}s: {t[t.find('registered successfully')-20:t.find('registered successfully')+60] if 'registered successfully' in t else t[:100]}")
                    break
    finally:
        proc.terminate()
        proc.wait()

if __name__ == "__main__":
    asyncio.run(test_typing())
