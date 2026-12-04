"""執行設定：全部從環境變數讀取，金鑰不寫進程式。"""

import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseModel):
    # demo: rules write the diagnosis; live: an LLM agent does.
    mode: Literal["demo", "live"] = "demo"
    checkpoint: Literal["memory", "postgres"] = "memory"
    data_dir: str = ".oncall-data"
    database_url: str = ""
    recursion_limit: int = Field(default=40, ge=10, le=100)

    @classmethod
    def from_env(cls):
        from dotenv import load_dotenv

        load_dotenv()
        # `or`: an empty value in .env counts as unset.
        return cls(
            mode=os.getenv("ONCALL_MODE") or "demo",
            checkpoint=os.getenv("ONCALL_CHECKPOINT") or "memory",
            data_dir=os.getenv("ONCALL_DATA_DIR") or ".oncall-data",
            database_url=os.getenv("ONCALL_DATABASE_URL") or "",
            recursion_limit=int(os.getenv("ONCALL_RECURSION_LIMIT") or "40"),
        )
