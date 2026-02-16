from typing import Optional, Dict, Any
import requests
import urllib.parse


def itunes_preview(artist: str, title: str, timeout: int = 20) -> Optional[Dict[str, Any]]:
    """
    iTunes Search API orqali 30s preview topib beradi (ko'p qo'shiqlarda bor).
    Qaytaradi: {preview_url, track_view_url, artwork_url, track_name, artist_name}
    """
    if not artist or not title:
        return None

    query = f"{artist} {title}".strip()
    params = {
        "term": query,
        "entity": "song",
        "limit": 5,
    }

    try:
        r = requests.get("https://itunes.apple.com/search", params=params, timeout=timeout)
        r.raise_for_status()
        data = r.json()
        results = data.get("results", []) or []
        if not results:
            return None

        # eng mosini 1-chi deb olamiz
        best = results[0]
        preview_url = best.get("previewUrl")
        if not preview_url:
            return None

        return {
            "preview_url": preview_url,
            "track_view_url": best.get("trackViewUrl"),
            "artwork_url": best.get("artworkUrl100"),
            "track_name": best.get("trackName"),
            "artist_name": best.get("artistName"),
            "collection_name": best.get("collectionName"),
        }
    except Exception as e:
        print(f"iTunes API xatosi: {e}")
        return None


def youtube_search_url(artist: str, title: str) -> str:
    """YouTube qidiruv URL yaratish"""
    if not artist or not title:
        return "https://www.youtube.com"
    q = f"{artist} {title}".strip().replace(" ", "+")
    return f"https://www.youtube.com/results?search_query={q}"


def spotify_search_url(artist: str, title: str) -> str:
    """Spotify qidiruv URL yaratish"""
    if not artist or not title:
        return "https://open.spotify.com"
    q = urllib.parse.quote(f"{artist} {title}")
    return f"https://open.spotify.com/search/{q}"


def deezer_search_url(artist: str, title: str) -> str:
    """Deezer qidiruv URL yaratish"""
    if not artist or not title:
        return "https://www.deezer.com"
    q = urllib.parse.quote(f"{artist} {title}")
    return f"https://www.deezer.com/search/{q}"