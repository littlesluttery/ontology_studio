"""启动后端：python run.py（默认 0.0.0.0:8000，内网可访问）。"""
from __future__ import annotations

import uvicorn

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=False)
