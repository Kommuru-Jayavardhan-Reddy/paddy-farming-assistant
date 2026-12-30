import asyncio
import json
import subprocess
import time
import urllib.request
import websockets

async def test_chrome():
    print("Launching Chrome...")
    cmd = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        "--remote-debugging-port=9222",
        "--headless=new",
        r"--user-data-dir=C:\paddy project\.chrome-profile",
        "--no-sandbox",
        "--disable-gpu",
        "--window-size=1280,900",
        "about:blank"
    ]
    proc = subprocess.Popen(cmd)
    time.sleep(2)
    try:
        # Get list of targets
        req = urllib.request.Request("http://127.0.0.1:9222/json/list")
        with urllib.request.urlopen(req) as resp:
            targets = json.loads(resp.read().decode())
            print(f"Found {len(targets)} targets: {targets}")
            # Find page target
            page_target = next((t for t in targets if t.get("type") == "page"), None)
            if not page_target:
                # PUT to /json/new
                put_req = urllib.request.Request("http://127.0.0.1:9222/json/new", method="PUT")
                with urllib.request.urlopen(put_req) as p_resp:
                    page_target = json.loads(p_resp.read().decode())
            ws_url = page_target["webSocketDebuggerUrl"]
            print(f"Connecting to ws_url: {ws_url}")
        
        async with websockets.connect(ws_url, max_size=50*1024*1024) as ws:
            msg_id = 1
            async def send(method, params=None):
                nonlocal msg_id
                mid = msg_id
                msg_id += 1
                await ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
                while True:
                    raw = await ws.recv()
                    data = json.loads(raw)
                    if data.get("id") == mid:
                        if "error" in data:
                            raise RuntimeError(f"Error {method}: {data['error']}")
                        return data.get("result", {})

            await send("Page.enable")
            await send("Runtime.enable")
            await send("DOM.enable")
            
            # Navigate to frontend
            print("Navigating to http://127.0.0.1:5173/...")
            await send("Page.navigate", {"url": "http://127.0.0.1:5173/"})
            await asyncio.sleep(2)
            
            res = await send("Runtime.evaluate", {
                "expression": "document.title",
                "returnByValue": True
            })
            print("Document title:", res.get("result", {}).get("value"))
            
            page_info = await send("Runtime.evaluate", {
                "expression": "JSON.stringify({ location: window.location.href, bodyLength: document.body.innerHTML.length, readyState: document.readyState })",
                "returnByValue": True
            })
            print("Page info:", page_info.get("result", {}).get("value"))
            
    finally:
        proc.terminate()
        proc.wait()
        print("Chrome closed.")

if __name__ == "__main__":
    asyncio.run(test_chrome())
