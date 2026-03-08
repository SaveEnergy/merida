from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _int_env(name: str, default: int) -> int:
    value = os.getenv(name)
    return int(value) if value else default


def _float_env(name: str, default: float) -> float:
    value = os.getenv(name)
    return float(value) if value else default


@dataclass(frozen=True)
class Settings:
    repo_root: Path
    data_dir: Path
    render_dir: Path
    run_dir: Path
    bfl_api_key: str | None
    renderer_mode: str
    bfl_base_url: str
    bfl_model: str
    image_width: int
    image_height: int
    poll_timeout_sec: float
    poll_interval_sec: float

    @classmethod
    def from_env(cls, repo_root: Path | None = None) -> "Settings":
        root = repo_root or Path(__file__).resolve().parent.parent
        data_dir = Path(os.getenv("MERIDA_DATA_DIR", root / ".merida"))
        return cls(
            repo_root=root,
            data_dir=data_dir,
            render_dir=data_dir / "renders",
            run_dir=data_dir / "runs",
            bfl_api_key=os.getenv("BFL_API_KEY"),
            renderer_mode=os.getenv("MERIDA_RENDERER", "auto").strip().lower(),
            bfl_base_url=os.getenv("MERIDA_BFL_BASE_URL", "https://api.bfl.ai"),
            bfl_model=os.getenv("MERIDA_BFL_MODEL", "flux-2-klein-4b"),
            image_width=_int_env("MERIDA_IMAGE_WIDTH", 768),
            image_height=_int_env("MERIDA_IMAGE_HEIGHT", 768),
            poll_timeout_sec=_float_env("MERIDA_BFL_POLL_TIMEOUT_SEC", 120.0),
            poll_interval_sec=_float_env("MERIDA_BFL_POLL_INTERVAL_SEC", 0.5),
        )

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.render_dir.mkdir(parents=True, exist_ok=True)
        self.run_dir.mkdir(parents=True, exist_ok=True)
