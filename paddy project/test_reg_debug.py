import asyncio
import json
import subprocess
import time
import urllib.request
import websockets

async def test_reg():
    cmd = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        "--remote-debugging-port=9222",
        "--headless=new",
        r"--user-data-dir=C:\paddy project\.chrome-profile-test",
        "--no-sandbox",
        "--disable-gpu",
        "--window-size=1400,900",
        "about:blank"
    ]
    proc = subprocess.Popen(cmd)
    time.sleep(2)
    try:
        req = urllib.request.Request("http://127.0.0.1:9222/json/list")
        with urllib.request.urlopen(req) as resp:
            targets = json.loads(resp.read().decode())
            page_target = next((t for t in targets if t.get("type") == "page"), None)
            ws_url = page_target["webSocketDebuggerUrl"]
        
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
                        return data.get("result", {})

            await send("Page.enable")
            await send("Runtime.enable")
            await send("DOM.enable")
            await send("Network.enable")
            
            await send("Page.navigate", {"url": "http://127.0.0.1:5173/register"})
            await asyncio.sleep(2.0)
            
            # Fill inputs using tracker
            res = await send("Runtime.evaluate", {
                "expression": """
                (async function() {
                    function setReactInput(selector, val) {
                        const input = document.querySelector(selector);
                        if (!input) return false;
                        const lastValue = input.value;
                        input.value = val;
                        const tracker = input._valueTracker;
                        if (tracker) {
                            tracker.setValue(lastValue);
                        }
                        input.dispatchEvent(new Event('input', { bubbles: true }));
                        input.dispatchEvent(new Event('change', { bubbles: true }));
                        return true;
                    }
                    setReactInput('#reg-username', 'test_user_react');
                    setReactInput('#reg-password', 'Pass123456');
                    setReactInput('#reg-confirm-password', 'Pass123456');
                    setReactInput('#reg-mobile', '9876543210');
                    setReactInput('#reg-fullname', 'Test User');
                    
                    return {
                        u: document.querySelector('#reg-username').value,
                        p: document.querySelector('#reg-password').value
                    };
                })()
                """,
                "returnByValue": True
            })
            print("Set React input result:", res.get("result", {}).get("value"))
            
            # Click submit
            click_res = await send("Runtime.evaluate", {
                "expression": """
                (function() {
                    const btn = document.querySelector('form button[type="submit"]');
                    btn.click();
                    return 'clicked';
                })()
                """,
                "returnByValue": True
            })
            print("Click submit result:", click_res.get("result", {}).get("value"))
            
            # Wait and check for error/success text in the DOM
            for _ in range(10):
                await asyncio.sleep(0.5)
                dom_status = await send("Runtime.evaluate", {
                    "expression": """
                    (function() {
                        const text = document.body.innerText;
                        return {
                            hasSuccess: text.includes('registered successfully'),
                            hasError: text.includes('must be at least') || text.includes('failed') || text.includes('already exists'),
                            url: window.location.href,
                            bodyTextSnippet: text.slice(0, 300)
                        };
                    })()
                    """,
                    "returnByValue": True
                })
                val = dom_status.get("result", {}).get("value")
                if val.get("hasSuccess") or val.get("hasError"):
                    print("Registration DOM feedback:", val)
                    break
    finally:
        proc.terminate()
        proc.wait()

if __name__ == "__main__":
    asyncio.run(test_reg())
