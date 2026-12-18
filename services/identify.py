"""
identify.py - recognise a plant from a photo using the Pl@ntNet API.

Pl@ntNet is a free botanical image-recognition service
(register at https://my.plantnet.org to get a free API key, put it in .env
as PLANTNET_API_KEY).
"""
import requests

URL = "https://my-api.plantnet.org/v2/identify/all"


class NotConfigured(Exception):
    """No API key set."""


class IdentifyError(Exception):
    """The service could not identify the picture."""


def identify(image_bytes: bytes, filename: str, content_type: str, api_key: str, limit: int = 3) -> list:
    """Return [{scientific_name, common_name, score}] best first (score 0-100)."""
    if not api_key:
        raise NotConfigured("PLANTNET_API_KEY is not set")
    try:
        r = requests.post(
            URL,
            params={"api-key": api_key, "lang": "en", "nb-results": limit},
            files={"images": (filename, image_bytes, content_type)},
            data={"organs": "auto"},
            timeout=25,
        )
    except requests.RequestException as e:
        raise IdentifyError("Could not reach the plant recognition service: " + str(e))

    if r.status_code == 404:          # Pl@ntNet says "Species not found"
        return []
    if r.status_code in (401, 403):
        raise IdentifyError("The Pl@ntNet API key was rejected.")
    if r.status_code != 200:
        raise IdentifyError(f"Plant recognition failed (HTTP {r.status_code}).")

    out = []
    for item in r.json().get("results", [])[:limit]:
        species = item.get("species", {})
        commons = species.get("commonNames") or []
        out.append({
            "scientific_name": species.get("scientificNameWithoutAuthor") or species.get("scientificName", ""),
            "common_name": commons[0] if commons else "",
            "score": round(100 * float(item.get("score", 0))),
        })
    return out
