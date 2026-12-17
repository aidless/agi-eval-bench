"""Offline contracts for multimodal evaluation samples.

This module defines resource descriptors and validation rules for image, audio,
video and document attachments. It stores references (local path, URI, or hash)
only; it does not download media, inspect pixels, or call a vision model.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

ALLOWED_MODALITIES = {"text", "image", "audio", "video", "document"}
ALLOWED_MEDIA_ROLES = {"input", "reference", "expected", "context"}


@dataclass(frozen=True)
class MediaResource:
    resource_id: str
    modality: str
    role: str
    ref: str
    mime_type: str
    metadata: dict[str, Any] = field(default_factory=dict)


def _require_str(record: dict[str, Any], key: str, index: int) -> str:
    value = record.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"media resource {index}: `{key}` must be a non-empty string")
    return value


def validate_media_resource(record: dict[str, Any], index: int) -> MediaResource:
    if not isinstance(record, dict):
        raise ValueError(f"media resource {index}: entry must be an object")
    resource_id = _require_str(record, "resource_id", index)
    modality = _require_str(record, "modality", index)
    role = _require_str(record, "role", index)
    ref = _require_str(record, "ref", index)
    mime_type = _require_str(record, "mime_type", index)
    if modality not in ALLOWED_MODALITIES:
        raise ValueError(f"media resource {index}: unsupported modality {modality!r}")
    if role not in ALLOWED_MEDIA_ROLES:
        raise ValueError(f"media resource {index}: unsupported role {role!r}")
    metadata = record.get("metadata") or {}
    if not isinstance(metadata, dict):
        raise ValueError(f"media resource {index}: `metadata` must be an object")
    return MediaResource(resource_id, modality, role, ref, mime_type, metadata)


def validate_multimodal_resources(resources: Iterable[dict[str, Any]]) -> list[MediaResource]:
    validated: list[MediaResource] = []
    seen: set[str] = set()
    for index, record in enumerate(resources):
        media = validate_media_resource(record, index)
        if media.resource_id in seen:
            raise ValueError(f"duplicate media resource id: {media.resource_id}")
        seen.add(media.resource_id)
        validated.append(media)
    return validated


def sample_modalities(resources: list[dict[str, Any]]) -> set[str]:
    return {
        record["modality"]
        for record in resources
        if isinstance(record, dict) and "modality" in record
    }
