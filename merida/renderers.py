from __future__ import annotations

import time
from pathlib import Path

import requests

from merida.cache import load_metadata, media_path, metadata_path, stable_cache_key, write_metadata
from merida.config import Settings
from merida.models import RenderedScene, RendererStats, SpatialScene


class RendererError(RuntimeError):
    """Raised when a renderer cannot fulfill a request."""


class BaseRenderer:
    kind = "base"

    def __init__(self, settings: Settings):
        self.settings = settings
        self.stats = RendererStats()
        self.settings.ensure_directories()

    def render(self, scene: SpatialScene) -> RenderedScene:
        cache_payload = self._cache_payload(scene)
        cache_key = stable_cache_key(cache_payload)
        meta_path = metadata_path(self.settings.render_dir, cache_key)
        cached = load_metadata(meta_path)
        if cached:
            cached_media_path = Path(cached["media_path"])
            if cached_media_path.exists():
                self.stats.cache_hits += 1
                return RenderedScene(
                    fact_id=scene.fact_id,
                    cache_key=cache_key,
                    prompt=scene.prompt,
                    seed=scene.seed,
                    media_path=cached_media_path,
                    metadata_path=meta_path,
                    source="cache",
                )

        self.stats.cache_misses += 1
        return self._render_uncached(scene, cache_key)

    def _cache_payload(self, scene: SpatialScene) -> dict[str, object]:
        return {
            "renderer": self.kind,
            "model": getattr(self.settings, "bfl_model", None),
            "width": self.settings.image_width,
            "height": self.settings.image_height,
            "fact_id": scene.fact_id,
            "prompt": scene.prompt,
            "seed": scene.seed,
        }

    def _render_uncached(self, scene: SpatialScene, cache_key: str) -> RenderedScene:
        raise NotImplementedError


class MockRenderer(BaseRenderer):
    kind = "mock"

    def _render_uncached(self, scene: SpatialScene, cache_key: str) -> RenderedScene:
        body = "\n".join(
            [
                f"room: {scene.room}",
                f"locus: {scene.locus}",
                f"anchor: {scene.anchor}",
                f"seed: {scene.seed}",
                "",
                scene.canonical_text,
                "",
                scene.prompt,
            ]
        )
        asset_path = media_path(self.settings.render_dir, cache_key, ".txt")
        asset_path.write_text(body)
        meta_path = metadata_path(self.settings.render_dir, cache_key)
        write_metadata(
            meta_path,
            {
                "fact_id": scene.fact_id,
                "renderer": self.kind,
                "prompt": scene.prompt,
                "seed": scene.seed,
                "media_path": str(asset_path),
            },
        )
        return RenderedScene(
            fact_id=scene.fact_id,
            cache_key=cache_key,
            prompt=scene.prompt,
            seed=scene.seed,
            media_path=asset_path,
            metadata_path=meta_path,
            source="mock",
        )


class BFLRenderer(BaseRenderer):
    kind = "bfl"

    def __init__(self, settings: Settings):
        if not settings.bfl_api_key:
            raise RendererError("BFL renderer requested but BFL_API_KEY is not set.")
        super().__init__(settings)

    def _headers(self) -> dict[str, str]:
        return {
            "accept": "application/json",
            "x-key": self.settings.bfl_api_key or "",
            "Content-Type": "application/json",
        }

    def _render_uncached(self, scene: SpatialScene, cache_key: str) -> RenderedScene:
        submit_url = f"{self.settings.bfl_base_url.rstrip('/')}/v1/{self.settings.bfl_model}"
        payload = {
            "prompt": scene.prompt,
            "seed": scene.seed,
            "width": self.settings.image_width,
            "height": self.settings.image_height,
            "output_format": "jpeg",
        }
        try:
            response = requests.post(submit_url, headers=self._headers(), json=payload, timeout=30)
            response.raise_for_status()
        except requests.RequestException as exc:
            raise RendererError(f"BFL submit failed for {scene.fact_id}: {exc}") from exc

        self.stats.remote_requests += 1
        submitted = response.json()
        polling_url = submitted.get("polling_url")
        request_id = submitted.get("id")
        if not polling_url or not request_id:
            raise RendererError(f"BFL submit response missing polling details: {submitted}")

        deadline = time.time() + self.settings.poll_timeout_sec
        result_payload: dict[str, object] | None = None

        while time.time() < deadline:
            time.sleep(self.settings.poll_interval_sec)
            try:
                poll_response = requests.get(
                    polling_url,
                    headers={"accept": "application/json", "x-key": self.settings.bfl_api_key or ""},
                    params={"id": request_id},
                    timeout=30,
                )
                poll_response.raise_for_status()
            except requests.RequestException as exc:
                raise RendererError(f"BFL polling failed for {scene.fact_id}: {exc}") from exc

            result_payload = poll_response.json()
            status = result_payload.get("status")
            if status == "Ready":
                break
            if status in {"Error", "Task not found", "Request Moderated", "Content Moderated"}:
                raise RendererError(f"BFL generation did not complete for {scene.fact_id}: {result_payload}")
        else:
            raise RendererError(f"BFL polling timed out for {scene.fact_id} after {self.settings.poll_timeout_sec}s.")

        result = result_payload.get("result") if result_payload else None
        sample_url = result.get("sample") if isinstance(result, dict) else None
        if not sample_url:
            raise RendererError(f"BFL result missing sample URL for {scene.fact_id}: {result_payload}")

        asset_path = media_path(self.settings.render_dir, cache_key, ".jpg")
        try:
            delivery_response = requests.get(sample_url, timeout=60)
            delivery_response.raise_for_status()
        except requests.RequestException as exc:
            raise RendererError(f"BFL download failed for {scene.fact_id}: {exc}") from exc

        asset_path.write_bytes(delivery_response.content)
        meta_path = metadata_path(self.settings.render_dir, cache_key)
        write_metadata(
            meta_path,
            {
                "fact_id": scene.fact_id,
                "renderer": self.kind,
                "model": self.settings.bfl_model,
                "prompt": scene.prompt,
                "seed": scene.seed,
                "request_id": request_id,
                "polling_url": polling_url,
                "media_path": str(asset_path),
            },
        )
        return RenderedScene(
            fact_id=scene.fact_id,
            cache_key=cache_key,
            prompt=scene.prompt,
            seed=scene.seed,
            media_path=asset_path,
            metadata_path=meta_path,
            source="bfl",
        )


def build_renderer(settings: Settings, requested_mode: str | None = None) -> BaseRenderer:
    mode = (requested_mode or settings.renderer_mode).lower()
    if mode == "auto":
        return BFLRenderer(settings) if settings.bfl_api_key else MockRenderer(settings)
    if mode == "bfl":
        return BFLRenderer(settings)
    if mode == "mock":
        return MockRenderer(settings)
    raise RendererError(f"Unknown renderer mode: {mode}")
