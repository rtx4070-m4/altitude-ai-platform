"""Auth dependencies stub."""
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer

security = HTTPBearer(auto_error=False)

async def get_current_user(token=Depends(security)):
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return {"id": "demo", "email": "demo@apex-health.ai", "role": "researcher"}

def require_role(*roles):
    async def _dep(user=Depends(get_current_user)):
        if user["role"] not in roles and "admin" not in roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user
    return _dep
