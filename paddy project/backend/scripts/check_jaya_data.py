import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.db.session import AsyncSessionLocal
from app.db.models.farmer import Farmer
from app.core.security import verify_password, hash_password
from sqlalchemy import select

async def main():
    async with AsyncSessionLocal() as db:
        res = await db.execute(select(Farmer).where(Farmer.username == "jaya"))
        jaya = res.scalar_one_or_none()
        if jaya:
            print(f"Jaya: id={jaya.id}, username={jaya.username}, mobile={jaya.mobile_number}")
            for p in ["password123", "FarmerPass@123", "password", "jaya123", "admin123", "Paddy@123", "password@123", "Jaya@123"]:
                try:
                    ok = verify_password(p, jaya.password_hash)
                    if ok:
                        print(f"MATCH FOUND! Password is: '{p}'")
                        return
                except Exception as e:
                    pass
            print(f"Hash starts with: {jaya.password_hash[:30]}")
            # If no match, update jaya's password to 'FarmerPass@123'
            print("Updating jaya's password to 'FarmerPass@123'...")
            jaya.password_hash = hash_password("FarmerPass@123")
            await db.commit()
            print("Password updated successfully.")

if __name__ == "__main__":
    asyncio.run(main())
