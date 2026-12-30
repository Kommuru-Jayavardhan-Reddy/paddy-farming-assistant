import asyncio
import json
import subprocess
import time
import urllib.request
import websockets

async def test_form():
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
            await send("Page.navigate", {"url": "http://127.0.0.1:5173/register"})
            await asyncio.sleep(2.5)

            # Fill form and submit via form.requestSubmit()
            res = await send("Runtime.evaluate", {
                "expression": """
                (async function() {
                    function setVal(id, val) {
                        const input = document.getElementById(id);
                        if (!input) return false;
                        const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
                        setter.call(input, val);
                        input.dispatchEvent(new Event('input', { bubbles: true }));
                        input.dispatchEvent(new Event('change', { bubbles: true }));
                        return true;
                    }
                    const ts = Date.now();
                    const u = 'farmer_' + ts;
                    setVal('reg-username', u);
                    setVal('reg-password', 'Pass123456');
                    setVal('reg-confirm-password', 'Pass123456');
                    setVal('reg-mobile', '9810' + Math.floor(100000 + Math.random() * 900000));
                    setVal('reg-fullname', 'Demo Farmer');
                    
                    const form = document.querySelector('form');
                    if (form) {
                        form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
                        return { dispatched: true, user: u };
                    }
                    return { dispatched: false };
                })()
                """,
                "returnByValue": True
            })
            print("Submit Form:", res.get("result", {}).get("value"))

            for i in range(10):
                await asyncio.sleep(1.0)
                status = await send("Runtime.evaluate", {
                    "expression": """
                    (function() {
                        const text = document.body.innerText;
                        return {
                            url: window.location.href,
                            hasSuccess: text.includes('registered successfully'),
                            hasError: text.includes('must be') || text.includes('failed') || text.includes('Please enter'),
                            snippet: text.slice(0, 300)
                        };
                    })()
                    """,
                    "returnByValue": True
                })
                val = status.get("result", {}).get("value")
                print(f"Step {i}: hasSuccess={val.get('hasSuccess')}, hasError={val.get('hasError')}, snippet={val.get('snippet')[:120]}")
                if val.get("hasSuccess") or val.get("hasError"):
                    break
    finally:
        proc.terminate()
        proc.wait()

if __name__ == "__main__":
    asyncio.run(test_form())
