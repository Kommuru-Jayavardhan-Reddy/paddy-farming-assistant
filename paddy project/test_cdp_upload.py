import asyncio
import json
import os
import subprocess
import time
import urllib.request
import websockets

async def test_ui_upload():
    print("Testing UI image upload & prediction in Chrome...")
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
                        if "error" in data:
                            raise RuntimeError(f"Error {method}: {data['error']}")
                        return data.get("result", {})

            await send("Page.enable")
            await send("Runtime.enable")
            await send("DOM.enable")
            
            # Navigate to frontend
            await send("Page.navigate", {"url": "http://127.0.0.1:5173/"})
            await asyncio.sleep(2)
            
            # Switch to page-detection
            res = await send("Runtime.evaluate", {
                "expression": """
                (function() {
                    if (window.goToPage) {
                        window.goToPage('page-detection');
                        return 'navigated';
                    }
                    return 'no goToPage';
                })()
                """,
                "returnByValue": True
            })
            print("Navigate to page-detection:", res.get("result", {}).get("value"))
            
            # Find leaf-photo-input
            doc = await send("DOM.getDocument")
            root_node_id = doc["root"]["nodeId"]
            
            elem = await send("DOM.querySelector", {
                "nodeId": root_node_id,
                "selector": "#leaf-photo-input"
            })
            input_node_id = elem["nodeId"]
            print(f"leaf-photo-input nodeId: {input_node_id}")
            
            img_path = os.path.abspath(r"AI_model\Dataset_Split\test\bacterial_leaf_blight\100162.jpg")
            await send("DOM.setFileInputFiles", {
                "files": [img_path],
                "nodeId": input_node_id
            })
            print(f"Set file input to {img_path}")
            
            # Dispatch change event
            disp_res = await send("Runtime.evaluate", {
                "expression": """
                (function() {
                    const input = document.getElementById('leaf-photo-input');
                    input.dispatchEvent(new Event('change', { bubbles: true }));
                    return {
                        filesCount: input.files ? input.files.length : 0,
                        fileName: input.files && input.files[0] ? input.files[0].name : null,
                        analyzeBtnDisabled: document.getElementById('btn-analyze-action').disabled
                    };
                })()
                """,
                "returnByValue": True
            })
            print("Dispatch change result:", disp_res.get("result", {}).get("value"))
            
    finally:
        proc.terminate()
        proc.wait()
        print("Chrome closed.")

if __name__ == "__main__":
    asyncio.run(test_ui_upload())
