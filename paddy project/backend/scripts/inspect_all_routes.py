import sys
sys.path.insert(0, r"c:\paddy project\backend")
from app.api.routes import router as r1
from app.api.admin import router as r2
from app.api.auth import router as r3

for name, r in [('ROUTES', r1), ('ADMIN', r2), ('AUTH', r3)]:
    print(f"\n=== {name} ===")
    for route in r.routes:
        if hasattr(route, 'path'):
            methods = ','.join(route.methods) if hasattr(route, 'methods') else ''
            summary = getattr(route, 'summary', '') or route.name
            print(f"{methods:10} {route.path:35} {summary}")
