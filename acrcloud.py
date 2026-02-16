import base64
import hashlib
import hmac
import os
import time
from typing import Dict, Any, Optional, BinaryIO

import requests


def _make_signature(access_secret: str, string_to_sign: str) -> str:
    """
    ACRCloud uchun HMAC-SHA1 imzo yaratish
    """
    return base64.b64encode(
        hmac.new(
            access_secret.encode("utf-8"),
            string_to_sign.encode("utf-8"),
            digestmod=hashlib.sha1,
        ).digest()
    ).decode("utf-8")


def identify_file(
        file_path: str,
        host: str,
        access_key: str,
        access_secret: str,
        data_type: str = "audio",
        timeout: int = 45,
) -> Dict[str, Any]:
    """
    Audio faylni ACRCloud API orqali tahlil qilish
    """
    http_method = "POST"
    http_uri = "/v1/identify"
    signature_version = "1"
    timestamp = int(time.time())

    string_to_sign = "\n".join(
        [http_method, http_uri, access_key, data_type, signature_version, str(timestamp)]
    )
    signature = _make_signature(access_secret, string_to_sign)

    requrl = f"https://{host}{http_uri}"
    sample_bytes = os.path.getsize(file_path)

    with open(file_path, "rb") as f:
        files = {"sample": ("sample", f, "application/octet-stream")}
        data = {
            "access_key": access_key,
            "sample_bytes": str(sample_bytes),
            "timestamp": str(timestamp),
            "signature": signature,
            "data_type": data_type,
            "signature_version": signature_version,
        }
        r = requests.post(requrl, files=files, data=data, timeout=timeout)
        r.raise_for_status()
        return r.json()


def identify_bytes(
        audio_bytes: bytes,
        host: str,
        access_key: str,
        access_secret: str,
        data_type: str = "audio",
        timeout: int = 45,
) -> Dict[str, Any]:
    """
    Audio bytestreamni ACRCloud API orqali tahlil qilish
    (fayl saqlamasdan to'g'ridan-to'g'ri yuborish uchun)
    """
    http_method = "POST"
    http_uri = "/v1/identify"
    signature_version = "1"
    timestamp = int(time.time())

    string_to_sign = "\n".join(
        [http_method, http_uri, access_key, data_type, signature_version, str(timestamp)]
    )
    signature = _make_signature(access_secret, string_to_sign)

    requrl = f"https://{host}{http_uri}"
    sample_bytes = len(audio_bytes)

    files = {"sample": ("sample", audio_bytes, "application/octet-stream")}
    data = {
        "access_key": access_key,
        "sample_bytes": str(sample_bytes),
        "timestamp": str(timestamp),
        "signature": signature,
        "data_type": data_type,
        "signature_version": signature_version,
    }
    r = requests.post(requrl, files=files, data=data, timeout=timeout)
    r.raise_for_status()
    return r.json()


def parse_best_match(acr_json: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    ACRCloud javobidan eng yaxshi natijani ajratib olish
    """
    status = acr_json.get("status", {})
    if status.get("code") != 0:
        return None

    meta = acr_json.get("metadata", {})
    music_list = meta.get("music") or []
    if not music_list:
        return None

    m = music_list[0]
    title = m.get("title")
    album = (m.get("album") or {}).get("name")

    artists = m.get("artists") or []
    artist = artists[0].get("name") if artists else None

    # Qo'shimcha ma'lumotlar
    release_date = m.get("release_date")
    label = m.get("label")
    score = m.get("score")

    # Tashqi platformalardagi ID'lar
    external_ids = m.get("external_metadata", {})

    spotify_id = None
    youtube_id = None
    deezer_id = None

    if external_ids:
        if 'spotify' in external_ids:
            spotify_id = external_ids['spotify'].get('track', {}).get('id')
        if 'youtube' in external_ids:
            youtube_id = external_ids['youtube'].get('vid')
        if 'deezer' in external_ids:
            deezer_id = external_ids['deezer'].get('track', {}).get('id')

    return {
        "title": title,
        "artist": artist,
        "album": album,
        "release_date": release_date,
        "label": label,
        "score": score,
        "spotify_id": spotify_id,
        "youtube_id": youtube_id,
        "deezer_id": deezer_id,
        "raw_data": m  # to'liq ma'lumot kerak bo'lsa
    }


def format_music_info(best: Dict[str, Any]) -> str:
    """
    Musiqa ma'lumotlarini chiroyli qilib formatlash
    """
    artist = best.get("artist") or "Noma'lum"
    title = best.get("title") or "Noma'lum"
    album = best.get("album")
    release_date = best.get("release_date")
    label = best.get("label")
    score = best.get("score")

    lines = [
        "✅ **Musiqa topildi!**",
        f"🎵 <b>{artist}</b> — <b>{title}</b>",
    ]

    if album:
        lines.append(f"💿 <b>Albom:</b> {album}")
    if release_date:
        lines.append(f"📅 <b>Chiqarilgan:</b> {release_date}")
    if label:
        lines.append(f"🏷 <b>Leybl:</b> {label}")
    if score is not None:
        lines.append(f"📊 <b>Ishonchlilik:</b> {score}%")

    return "\n".join(lines)