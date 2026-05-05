from __future__ import annotations

import asyncio
import base64
import os
from pathlib import Path
from typing import Any, Dict, Literal, Optional, Tuple

import httpx
from dotenv import load_dotenv

# Ensure we always load the correct .env regardless of CWD.
_REPO_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(dotenv_path=_REPO_ROOT / ".env", override=True)


DID_API_URL = "https://api.d-id.com/talks"

LanguageCode = Literal["fr", "en", "ar"]


class AvatarError(RuntimeError):
	def __init__(self, message: str, *, status_code: Optional[int] = None, payload: Optional[Dict[str, Any]] = None):
		super().__init__(message)
		self.status_code = status_code
		self.payload = payload


def _basic_auth_header_from_did_key(did_api_key: str) -> str:
	token = base64.b64encode(did_api_key.encode("utf-8")).decode("ascii")
	return f"Basic {token}"


def _get_did_api_key() -> str:
	load_dotenv(dotenv_path=_REPO_ROOT / ".env", override=True)
	key = (os.getenv("DID_API_KEY") or "").strip()
	if not key:
		raise AvatarError("Missing DID_API_KEY in backend .env")
	return key


def _get_did_source_url() -> str:
	load_dotenv(dotenv_path=_REPO_ROOT / ".env", override=True)
	url = (os.getenv("DID_SOURCE_URL") or "").strip()
	if not url:
		raise AvatarError("Missing DID_SOURCE_URL in backend .env")
	return url


def _voice_for_language(language: LanguageCode) -> Tuple[str, str]:
	# (voice_id, locale)
	if language == "fr":
		return ("fr-FR-DeniseNeural", "fr-FR")
	if language == "ar":
		return ("ar-SA-ZariyahNeural", "ar-SA")
	return ("en-US-JennyNeural", "en-US")


def _extract_result_url(payload: Dict[str, Any]) -> Optional[str]:
	return payload.get("result_url") or payload.get("video_url") or payload.get("url")


async def create_avatar_talk(text: str, language: LanguageCode = "fr") -> Dict[str, Any]:
	"""Create a D-ID talk and return immediately.

	The frontend polls the talk status separately until the video URL is ready.
	Returns a dict: {talk_id, status, video_url}.
	Raises AvatarError on failures.
	"""

	cleaned = (text or "").strip()
	if not cleaned:
		raise AvatarError("Missing avatar text")

	did_api_key = _get_did_api_key()
	did_source_url = _get_did_source_url()
	voice_id, locale = _voice_for_language(language)

	headers = {
		"Authorization": _basic_auth_header_from_did_key(did_api_key),
		"Content-Type": "application/json",
		"Accept": "application/json",
	}

	payload = {
		"source_url": did_source_url,
		"script": {
			"type": "text",
			"input": cleaned[:800],
			"provider": {
				"type": "microsoft",
				"voice_id": voice_id,
				"language": locale,
			},
		},
	}

	async with httpx.AsyncClient(timeout=httpx.Timeout(30.0)) as client:
		try:
			res = await client.post(DID_API_URL, headers=headers, json=payload)
		except Exception as e:
			raise AvatarError("Network error contacting D-ID") from e

		res_payload: Dict[str, Any] = {}
		try:
			res_payload = res.json()
		except Exception:
			res_payload = {}

		if res.status_code >= 400:
			msg = res_payload.get("message") or res_payload.get("error") or res_payload.get("detail") or f"D-ID error ({res.status_code})"
			raise AvatarError(msg, status_code=res.status_code, payload=res_payload)

		talk_id = res_payload.get("id") or res_payload.get("talk_id")
		if not talk_id:
			# Rare case: D-ID may return a direct URL.
			video_url = _extract_result_url(res_payload)
			if video_url:
				return {"talk_id": None, "status": str(res_payload.get("status") or "done"), "video_url": video_url}
			raise AvatarError("D-ID did not return a talk id")

		return {
			"talk_id": str(talk_id),
			"status": str(res_payload.get("status") or res_payload.get("state") or "created"),
			"video_url": str(_extract_result_url(res_payload) or ""),
		}


async def get_avatar_talk_status(talk_id: str) -> Dict[str, Any]:
	"""Fetch the current D-ID talk status once."""

	cleaned = (talk_id or "").strip()
	if not cleaned:
		raise AvatarError("Missing talk id")

	did_api_key = _get_did_api_key()
	headers = {
		"Authorization": _basic_auth_header_from_did_key(did_api_key),
		"Content-Type": "application/json",
		"Accept": "application/json",
	}

	async with httpx.AsyncClient(timeout=httpx.Timeout(30.0)) as client:
		try:
			res = await client.get(f"{DID_API_URL}/{cleaned}", headers=headers)
		except Exception as e:
			raise AvatarError("Network error contacting D-ID") from e

		try:
			payload: Dict[str, Any] = res.json()
		except Exception:
			payload = {}

		if res.status_code >= 400:
			msg = payload.get("message") or payload.get("error") or f"D-ID poll failed ({res.status_code})"
			raise AvatarError(msg, status_code=res.status_code, payload=payload)

		status = str(payload.get("status") or payload.get("state") or "").lower()
		video_url = _extract_result_url(payload)
		if status in {"failed", "error", "canceled", "cancelled"}:
			raise AvatarError(
				payload.get("error")
				or payload.get("message")
				or f"D-ID talk failed with status {payload.get('status')}"
			)

		return {
			"talk_id": cleaned,
			"status": status or "processing",
			"video_url": str(video_url or ""),
		}

