import base64
import datetime
import hashlib
import html
import io
import json
import os
import re
import secrets
import string
import urllib.parse
import zipfile

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

# ==========================================
# ΑΣΦΑΛΗΣ ΕΙΣΑΓΩΓΗ ΒΙΒΛΙΟΘΗΚΩΝ GOOGLE & TRANSCRIPTS
# ==========================================
try:
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request as GoogleAuthRequest
    from google_auth_oauthlib.flow import Flow
    from googleapiclient.discovery import build
    GOOGLE_AUTH_AVAILABLE = True
except ImportError:
    GOOGLE_AUTH_AVAILABLE = False

try:
    from youtube_transcript_api import YouTubeTranscriptApi
    TRANSCRIPT_AVAILABLE = True
except ImportError:
    TRANSCRIPT_AVAILABLE = False

# ==========================================
# YOUTUBE DATA API KEY & GITHUB CONFIG
# ==========================================
ANALYTICS_SCOPES = ['https://www.googleapis.com/auth/yt-analytics.readonly']
DEFAULT_REDIRECT_URI = "https://video-creator-tube.streamlit.app/"

try:
    YOUTUBE_API_KEY = st.secrets.get("YOUTUBE_API_KEY", "") or "AIzaSyCf5YtVQBxrBAU1If2N2CJATtvOAjXk8PY"
    GITHUB_TOKEN = st.secrets.get("GITHUB_TOKEN", "")
    GITHUB_REPO = st.secrets.get("GITHUB_REPO", "")
    APP_REDIRECT_URI = st.secrets.get("APP_REDIRECT_URI", DEFAULT_REDIRECT_URI)
except Exception:
    YOUTUBE_API_KEY = "AIzaSyCf5YtVQBxrBAU1If2N2CJATtvOAjXk8PY"
    GITHUB_TOKEN = ""
    GITHUB_REPO = ""
    APP_REDIRECT_URI = DEFAULT_REDIRECT_URI

# ==========================================
# ΡΥΘΜΙΣΕΙΣ ΣΕΛΙΔΑΣ
# ==========================================
st.set_page_config(
    page_title="Video Creator Hub & Competitor Intelligence",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded",
)

DATA_FILE = "creator_hub_data.json"

TRAFFIC_SOURCE_OPTIONS = [
    "Λειτουργίες περιήγησης", "Αναζήτηση YouTube", "Προτεινόμενα βίντεο",
    "Σελίδες καναλιών", "Εξωτερικές", "Απευθείας πληκτρολόγηση ή άγνωστη πηγή",
    "Ειδοποιήσεις", "Διαφημίσεις YouTube", "Άλλες λειτουργίες του YouTube",
    "Τελικές οθόνες", "Σχετικά Short", "Ροή Shorts", "Λίστα αναπαραγωγής", "Σελίδες hashtag (#)"
]

TRAFFIC_SOURCE_MAP_GR = {
    "SUBSCRIBER": "Λειτουργίες περιήγησης",
    "BROWSE": "Λειτουργίες περιήγησης",
    "RELATED_VIDEO": "Προτεινόμενα βίντεο",
    "YT_SEARCH": "Αναζήτηση YouTube",
    "YT_CHANNEL": "Σελίδες καναλιών",
    "EXT_URL": "Εξωτερικές",
    "NO_LINK_EMBEDDED": "Εξωτερικές",
    "NO_LINK_OTHER": "Απευθείας πληκτρολόγηση ή άγνωστη πηγή",
    "NOTIFICATION": "Ειδοποιήσεις",
    "ADVERTISING": "Διαφημίσεις YouTube",
    "PROMOTED": "Διαφημίσεις YouTube",
    "YT_OTHER_PAGE": "Άλλες λειτουργίες του YouTube",
    "END_SCREEN": "Τελικές οθόνες",
    "SHORTS": "Ροή Shorts",
    "YT_PLAYLIST_PAGE": "Λίστα αναπαραγωγής",
    "PLAYLIST": "Λίστα αναπαραγωγής",
    "HASHTAGS": "Σελίδες hashtag (#)",
    "SOUND_PAGE": "Σελίδες ήχων",
    "PRODUCT_PAGE": "Σελίδες προϊόντων",
}

SEED_COMPETITORS_GR = [
    {"name": "ZAVRAS FISHING", "handle": "@ZavrasFishing"},
    {"name": "sotosvasi", "handle": "@sotosvasi"},
    {"name": "Μάρκος Βιδάλης", "handle": "@MarkosVidalis"},
    {"name": "Giannis Mastrogiannakis", "handle": "@giannismastrogiannakis"},
    {"name": "Kostas Antoniadis", "handle": "@TheKwstasantoniadis"},
    {"name": "michael trifo", "handle": "@michaeltrifo6610"},
    {"name": "Milonakis Kayak Fishing", "handle": "UCw9pG7yAviPN8RluqZJ7Uiw"},
    {"name": "Giorgos Kazoulis", "handle": "@giorgoskazoulis4928"},
    {"name": "Spinning By Tyrikos", "handle": "UC08kPE-YyUVe2gQac8nCqqw"},
    {"name": "SifisFishing", "handle": "@SifisFishing"},
    {"name": "Tsouros Marine", "handle": "UC5cxxXjrQcHnWqh_KtiCpDg"},
    {"name": "Owrka", "handle": "UCpy-2GjgEjnx97N_aan0XFQ"},
    {"name": "GB Luring", "handle": "@GBLuring"},
    {"name": "Paraktios Fishing", "handle": "@paraktiosfishing"},
    {"name": "Fishing Time GR", "handle": "@FishingTimeGR"},
    {"name": "Sea Fishing Greece", "handle": "@seafishinggreece"},
    {"name": "Captain Hook Fishing", "handle": "@captainhookfishing"},
    {"name": "Luring Mania", "handle": "@luringmania"},
    {"name": "Deep Blue Fishing", "handle": "@deepbluefishing"},
    {"name": "Aegean Anglers", "handle": "@aegeananglers"},
    {"name": "Rock Fishing Greece", "handle": "@rockfishinggreece"},
    {"name": "Shore Jigging Hellas", "handle": "@shorejigginghellas"},
    {"name": "Hellenic Fishing Hunters", "handle": "@hellenicfishinghunters"},
    {"name": "Fishing Club GR", "handle": "@fishingclubgr"}
]

SEED_COMPETITORS_INTL = [
    {"name": "Salt Strong", "country": "USA", "handle": "@SaltStrong"},
    {"name": "BlacktipH", "country": "USA", "handle": "@BlacktipH"}
]

# ==========================================
# ΒΟΗΘΗΤΙΚΕΣ ΣΥΝΑΡΤΗΣΕΙΣ & YOUTUBE API
# ==========================================
def blank_stats():
    return {
        "subs": 0,
        "totalViews": 0,
        "videos": 0,
        "avgViews": 0,
        "viewsPerSub": 0.0,
        "efficiency": 0.0,
        "growth": 0.0,
        "history": [],
        "uploadsPlaylistId": "",
        "last_seen_video_id": "",
        "last_seen_published_at": "",
        "latest_videos": []
    }

def fmt(n):
    return "—" if (n is None or n == "") else f"{n:,}".replace(",", ".")

def score_badge(score):
    if score is None or score == "" or score == 0:
        return '<span style="color:#94a3b8;">—</span>'
    try:
        val = int(score)
        color, bg = ("#10b981", "rgba(16, 185, 129, 0.2)") if val >= 65 else (("#facc15", "rgba(250, 204, 21, 0.2)") if val >= 45 else ("#ef4444", "rgba(239, 68, 68, 0.2)"))
        return f'<span style="background:{bg}; color:{color}; padding:3px 10px; border-radius:12px; font-weight:800; border:1px solid {color}50;">📊 {val}/100</span>'
    except Exception:
        return str(score)

def rank_badge(rank, is_my=True):
    if not rank or str(rank).strip() in ["", "0", "—", "-", "None"]:
        return '<span style="color:#94a3b8;">—</span>'
    r_str = str(rank).strip()
    if not r_str.startswith("#") and not r_str.startswith(">"):
        r_str = f"#{r_str}"
    bg, color = ("rgba(16, 185, 129, 0.25)", "#10b981") if is_my else ("rgba(59, 130, 246, 0.25)", "#60a5fa")
    emoji = "🟢" if is_my else "🔵"
    return f'<span style="background:{bg}; color:{color}; padding:3px 9px; border-radius:12px; font-weight:800; border:1px solid {color}50;">{emoji} {html.escape(r_str)}</span>'

def google_rank_badge(rank):
    if not rank or str(rank).strip() in ["", "0", "—", "-", "None"]:
        return '<span style="color:#94a3b8;">—</span>'
    r_str = str(rank).strip()
    if not r_str.startswith("#") and not r_str.startswith(">"):
        r_str = f"#{r_str}"
    return f'<span style="background:rgba(249, 115, 22, 0.25); color:#fb923c; padding:3px 9px; border-radius:12px; font-weight:800; border:1px solid rgba(249, 115, 22, 0.5);">🟠 {html.escape(r_str)}</span>'

def sort_channels(channels, sort_by, sort_dir):
    is_desc = "Φθίνουσα" in sort_dir
    key_map = {
        "Subscribers": lambda x: x.get("subs", 0),
        "Total Views": lambda x: x.get("totalViews", 0),
        "Videos": lambda x: x.get("videos", 0),
        "Avg Views": lambda x: x.get("avgViews", 0),
        "Views/Sub": lambda x: x.get("viewsPerSub", 0.0),
        "Efficiency": lambda x: x.get("efficiency", 0.0),
        "Growth": lambda x: x.get("growth", 0.0),
        "Όνομα (Α-Ω)": lambda x: x.get("name", "").lower()
    }
    rev = not is_desc if sort_by == "Όνομα (Α-Ω)" else is_desc
    return sorted(channels, key=key_map.get(sort_by, lambda x: 0), reverse=rev)

def parse_yt_date(iso_str):
    if not iso_str:
        return datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)
    try:
        return datetime.datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
    except Exception:
        return datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)

def parse_iso8601_duration(dur_str):
    if not dur_str:
        return "—", 0, False
    match = re.match(r'^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$', dur_str)
    if not match:
        return "Live/—", 0, False
    h = int(match.group(1) or 0)
    m = int(match.group(2) or 0)
    s = int(match.group(3) or 0)
    total_sec = h * 3600 + m * 60 + s
    formatted = f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"
    is_short = 0 < total_sec <= 60
    return formatted, total_sec, is_short

def format_seconds_avd(sec):
    try:
        sec = int(round(float(sec)))
        if sec <= 0:
            return "—"
        m, s = divmod(sec, 60)
        h, m = divmod(m, 60)
        return f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"
    except Exception:
        return "—"

def time_ago_gr(iso_str):
    if not iso_str:
        return "—"
    dt = parse_yt_date(iso_str)
    if dt.year <= 1900:
        return "—"
    now = datetime.datetime.now(datetime.timezone.utc)
    diff_sec = max(0, (now - dt).total_seconds())
    hours = diff_sec / 3600
    if hours < 1:
        return f"πριν {max(1, int(diff_sec // 60))} λεπτά"
    if hours < 24:
        return f"πριν {int(hours)} ώρες"
    days = int(hours // 24)
    if days == 1:
        return "χθες"
    if days < 30:
        return f"πριν {days} μέρες"
    return iso_str[:10]

def resolve_handle(api_key, handle):
    if not handle or not api_key:
        return None
    handle = handle.strip()
    if handle.startswith("UC"):
        return handle
    clean_handle = handle if handle.startswith("@") else f"@{handle}"
    url = f"https://www.googleapis.com/youtube/v3/channels?part=id&forHandle={urllib.parse.quote(clean_handle)}&key={api_key}"
    try:
        res = requests.get(url, timeout=10).json()
        if "items" in res and len(res["items"]) > 0:
            return res["items"][0]["id"]
    except Exception:
        pass
    return None

def fetch_channel_stats(api_key, channel_ids):
    if not api_key or not channel_ids:
        return {}
    out = {}
    unique_ids = list(dict.fromkeys([cid for cid in channel_ids if cid]))
    for i in range(0, len(unique_ids), 50):
        batch = unique_ids[i:i+50]
        url = (
            f"https://www.googleapis.com/youtube/v3/channels"
            f"?part=statistics,contentDetails&id={','.join(batch)}&key={api_key}"
        )
        try:
            res = requests.get(url, timeout=10).json()
            for item in res.get("items", []):
                stats = item.get("statistics", {})
                subs = int(stats.get("subscriberCount", 0))
                views = int(stats.get("viewCount", 0))
                videos = int(stats.get("videoCount", 0))
                avg_views = round(views / videos) if videos > 0 else 0
                views_per_sub = round(avg_views / subs, 2) if subs > 0 else 0
                efficiency = round((avg_views / subs) * 1000, 1) if subs > 0 else 0
                uploads_pl = (
                    item.get("contentDetails", {})
                        .get("relatedPlaylists", {})
                        .get("uploads", "")
                )
                if not uploads_pl and item["id"].startswith("UC"):
                    uploads_pl = "UU" + item["id"][2:]
                out[item["id"]] = {
                    "subs": subs,
                    "totalViews": views,
                    "videos": videos,
                    "avgViews": avg_views,
                    "viewsPerSub": views_per_sub,
                    "efficiency": efficiency,
                    "uploadsPlaylistId": uploads_pl
                }
        except Exception as e:
            st.error(f"Σφάλμα API: {e}")
    return out

def get_uploads_playlist_id(api_key, channel_obj):
    if channel_obj.get("uploadsPlaylistId"):
        return channel_obj["uploadsPlaylistId"]
    cid = channel_obj.get("resolvedId") or resolve_handle(api_key, channel_obj.get("handle", ""))
    if cid:
        channel_obj["resolvedId"] = cid
        stats = fetch_channel_stats(api_key, [cid])
        if cid in stats and stats[cid].get("uploadsPlaylistId"):
            channel_obj.update(stats[cid])
            return stats[cid]["uploadsPlaylistId"]
        if cid.startswith("UC"):
            pl_id = "UU" + cid[2:]
            channel_obj["uploadsPlaylistId"] = pl_id
            return pl_id
    return None

def fetch_channel_latest_videos(api_key, playlist_id, max_results=5):
    if not api_key or not playlist_id:
        return []
    url = (
        f"https://www.googleapis.com/youtube/v3/playlistItems"
        f"?part=snippet,contentDetails&playlistId={playlist_id}"
        f"&maxResults={max_results}&key={api_key}"
    )
    videos = []
    try:
        res = requests.get(url, timeout=10).json()
        for item in res.get("items", []):
            snippet = item.get("snippet", {})
            c_details = item.get("contentDetails", {})
            vid_id = c_details.get("videoId") or snippet.get("resourceId", {}).get("videoId")
            if not vid_id:
                continue
            pub_at = c_details.get("videoPublishedAt") or snippet.get("publishedAt", "")
            thumbs = snippet.get("thumbnails", {})
            thumb_url = (
                thumbs.get("medium", {}).get("url")
                or thumbs.get("high", {}).get("url")
                or thumbs.get("default", {}).get("url", "")
            )
            videos.append({
                "videoId": vid_id,
                "title": snippet.get("title", "Χωρίς Τίτλο"),
                "publishedAt": pub_at,
                "thumbnail": thumb_url,
                "views": 0,
                "likes": 0,
                "comments": 0,
                "duration": "—",
                "durationSec": 0,
                "isShort": False,
                "viewsPerHour": 0.0
            })
    except Exception:
        pass
    return videos

def enrich_videos_with_stats(api_key, video_ids):
    if not api_key or not video_ids:
        return {}
    stats_out = {}
    unique_ids = list(dict.fromkeys([vid for vid in video_ids if vid]))
    for i in range(0, len(unique_ids), 50):
        batch = unique_ids[i:i+50]
        url = (
            f"https://www.googleapis.com/youtube/v3/videos"
            f"?part=statistics,contentDetails&id={','.join(batch)}&key={api_key}"
        )
        try:
            res = requests.get(url, timeout=10).json()
            for item in res.get("items", []):
                st_data = item.get("statistics", {})
                raw_dur = item.get("contentDetails", {}).get("duration", "")
                dur_fmt, dur_sec, is_short = parse_iso8601_duration(raw_dur)
                stats_out[item["id"]] = {
                    "views": int(st_data.get("viewCount", 0)),
                    "likes": int(st_data.get("likeCount", 0)),
                    "comments": int(st_data.get("commentCount", 0)),
                    "duration": dur_fmt,
                    "durationSec": dur_sec,
                    "isShort": is_short
                }
        except Exception:
            pass
    return stats_out

def scan_competitors_uploads(api_key, channels_list, max_results=5):
    all_vid_ids = []
    temp_results = {}

    for c in channels_list:
        pl_id = get_uploads_playlist_id(api_key, c)
        if not pl_id:
            continue
        vids = fetch_channel_latest_videos(api_key, pl_id, max_results=max_results)
        if vids:
            temp_results[c["name"]] = vids
            all_vid_ids.extend([v["videoId"] for v in vids])

    stats_map = enrich_videos_with_stats(api_key, all_vid_ids)
    new_count = 0
    now_utc = datetime.datetime.now(datetime.timezone.utc)

    for c in channels_list:
        vids = temp_results.get(c["name"])
        if not vids:
            continue

        last_vid = c.get("last_seen_video_id", "")
        last_pub = c.get("last_seen_published_at", "")
        last_dt = parse_yt_date(last_pub) if last_pub else None

        enriched_vids = []
        for v in vids:
            extra = stats_map.get(v["videoId"], {})
            v.update(extra)
            v_dt = parse_yt_date(v["publishedAt"])

            hours_alive = max(1.0, (now_utc - v_dt).total_seconds() / 3600.0)
            v["viewsPerHour"] = round(v.get("views", 0) / hours_alive, 1)

            if last_dt and last_vid:
                is_new = (v_dt > last_dt) and (v["videoId"] != last_vid)
            else:
                is_new = (now_utc - v_dt).total_seconds() <= 72 * 3600

            v["is_new"] = is_new
            if is_new:
                new_count += 1
            enriched_vids.append(v)

        enriched_vids.sort(key=lambda x: parse_yt_date(x.get("publishedAt", "")), reverse=True)
        c["latest_videos"] = enriched_vids

    return new_count

def mark_all_videos_as_seen(channels_list):
    for c in channels_list:
        vids = c.get("latest_videos", [])
        if vids:
            newest = max(vids, key=lambda x: parse_yt_date(x.get("publishedAt", "")))
            c["last_seen_video_id"] = newest.get("videoId", "")
            c["last_seen_published_at"] = newest.get("publishedAt", "")
            for v in vids:
                v["is_new"] = False

# ==========================================
# ΣΥΓΧΡΟΝΙΣΜΟΣ ΒΙΝΤΕΟ ΜΟΥ (DATA API + OAUTH + ΠΗΓΕΣ + STUDIO CSV)
# ==========================================
def fetch_all_my_videos_3step(api_key, my_channel_obj):
    pl_id = get_uploads_playlist_id(api_key, my_channel_obj)
    if not pl_id:
        raise Exception("Δεν βρέθηκε το Uploads Playlist ID για το κανάλι σου.")

    video_ids = []
    next_page_token = None
    pages_called = 0
    while True:
        url = (
            f"https://www.googleapis.com/youtube/v3/playlistItems"
            f"?part=contentDetails&playlistId={pl_id}&maxResults=50&key={api_key}"
        )
        if next_page_token:
            url += f"&pageToken={urllib.parse.quote(next_page_token)}"
        res = requests.get(url, timeout=15).json()
        if "error" in res:
            raise Exception(res["error"].get("message", "Σφάλμα playlistItems.list"))
        pages_called += 1
        for item in res.get("items", []):
            vid_id = item.get("contentDetails", {}).get("videoId")
            if vid_id:
                video_ids.append(vid_id)
        next_page_token = res.get("nextPageToken")
        if not next_page_token:
            break

    unique_ids = list(dict.fromkeys(video_ids))
    if not unique_ids:
        return [], pages_called

    fetched_videos = []
    for i in range(0, len(unique_ids), 50):
        batch = unique_ids[i:i+50]
        url = (
            f"https://www.googleapis.com/youtube/v3/videos"
            f"?part=snippet,statistics,contentDetails&id={','.join(batch)}&key={api_key}"
        )
        res = requests.get(url, timeout=15).json()
        if "error" in res:
            raise Exception(res["error"].get("message", "Σφάλμα videos.list"))
        for item in res.get("items", []):
            snip = item.get("snippet", {})
            stats = item.get("statistics", {})
            cdet = item.get("contentDetails", {})

            desc = snip.get("description", "")
            desc_words = len(desc.split()) if desc else 0
            desc_links = len(re.findall(r'https?://\S+', desc)) if desc else 0

            dur_fmt, dur_sec, is_short = parse_iso8601_duration(cdet.get("duration", ""))
            typ_label = "Shorts (9:16)" if is_short else "Long-form (16:9)"

            fetched_videos.append({
                "videoId": item["id"],
                "title": snip.get("title", "—"),
                "upload_date": snip.get("publishedAt", "")[:10],
                "type": typ_label,
                "views": int(stats.get("viewCount", 0)),
                "likes": int(stats.get("likeCount", 0)),
                "comments": int(stats.get("commentCount", 0)),
                "desc_links": desc_links,
                "desc_words": desc_words,
                "duration": dur_fmt
            })

    return fetched_videos, pages_called

def get_oauth_client_config(db):
    try:
        sec_val = st.secrets.get("GOOGLE_CLIENT_SECRET", None)
        if sec_val:
            if isinstance(sec_val, str):
                return json.loads(sec_val)
            return dict(sec_val)
    except Exception:
        pass
    return db.get("client_secret_dict")

def build_oauth_credentials(client_config, refresh_token):
    if not GOOGLE_AUTH_AVAILABLE or not client_config or not refresh_token:
        return None
    block = client_config.get("web") or client_config.get("installed")
    if not block:
        return None
    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri=block.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=block["client_id"],
        client_secret=block["client_secret"],
        scopes=ANALYTICS_SCOPES,
    )
    creds.refresh(GoogleAuthRequest())
    return creds

def fetch_youtube_analytics_for_videos(creds, video_ids):
    if not creds or not video_ids:
        return {}
    yt_analytics = build("youtubeAnalytics", "v2", credentials=creds)
    today_str = datetime.date.today().isoformat()
    out = {}

    for i in range(0, len(video_ids), 100):
        batch = video_ids[i:i+100]
        resp = yt_analytics.reports().query(
            ids="channel==MINE",
            startDate="2015-01-01",
            endDate=today_str,
            dimensions="video",
            filters=f"video=={','.join(batch)}",
            metrics="views,engagedViews,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained",
            maxResults=200
        ).execute()

        headers = [h["name"] for h in resp.get("columnHeaders", [])]
        for row in resp.get("rows", []):
            row_dict = dict(zip(headers, row))
            vid = row_dict.get("video")
            if not vid:
                continue
            mins = float(row_dict.get("estimatedMinutesWatched", 0) or 0)
            avd_sec = float(row_dict.get("averageViewDuration", 0) or 0)
            ret_pct = float(row_dict.get("averageViewPercentage", 0) or 0)
            out[vid] = {
                "engaged_views": int(row_dict.get("engagedViews", 0) or 0),
                "watchTime": round(mins / 60.0, 1),
                "avd": format_seconds_avd(avd_sec),
                "retention": round(ret_pct, 1),
                "new_subs": int(row_dict.get("subscribersGained", 0) or 0),
            }
    return out

def fetch_traffic_sources_for_videos(creds, analytics_items, progress_bar=None):
    if not creds or not analytics_items:
        return 0
    yt_analytics = build("youtubeAnalytics", "v2", credentials=creds)
    today_str = datetime.date.today().isoformat()
    targets = [a for a in analytics_items if a.get("videoId")]
    total = len(targets)
    updated_count = 0

    for idx, a in enumerate(targets):
        vid = a["videoId"]
        try:
            resp = yt_analytics.reports().query(
                ids="channel==MINE",
                startDate="2015-01-01",
                endDate=today_str,
                dimensions="insightTrafficSourceType",
                filters=f"video=={vid}",
                metrics="views,estimatedMinutesWatched",
                sort="-estimatedMinutesWatched"
            ).execute()

            rows = resp.get("rows", [])
            if rows:
                agg_mins = {}
                agg_views = {}
                for r in rows:
                    src_code = str(r[0])
                    v_cnt = int(r[1] or 0)
                    m_cnt = float(r[2] or 0.0)
                    label_gr = TRAFFIC_SOURCE_MAP_GR.get(src_code, src_code)
                    agg_mins[label_gr] = agg_mins.get(label_gr, 0.0) + m_cnt
                    agg_views[label_gr] = agg_views.get(label_gr, 0) + v_cnt

                tot_mins = sum(agg_mins.values())
                tot_views = sum(agg_views.values())
                src_badges = []
                if tot_mins > 0:
                    top_srcs = sorted(agg_mins.items(), key=lambda x: x[1], reverse=True)[:3]
                    for lbl, m_val in top_srcs:
                        if m_val <= 0:
                            continue
                        hrs = round(m_val / 60.0, 1)
                        pct = round((m_val / tot_mins) * 100.0, 1)
                        src_badges.append(f"{lbl}: {hrs}h ({pct}%)")
                elif tot_views > 0:
                    top_srcs = sorted(agg_views.items(), key=lambda x: x[1], reverse=True)[:3]
                    for lbl, v_val in top_srcs:
                        if v_val <= 0:
                            continue
                        pct = round((v_val / tot_views) * 100.0, 1)
                        src_badges.append(f"{lbl}: {v_val} views ({pct}%)")

                if src_badges:
                    a["sources"] = ", ".join(src_badges)
                    updated_count += 1
        except Exception:
            pass

        if progress_bar is not None and total > 0:
            progress_bar.progress((idx + 1) / total, text=f"📡 Ανάκτηση πηγών: {idx + 1}/{total} βίντεο...")

    return updated_count

def _clean_num_str(val):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    if s in ["", "-", "—", "–", "nan", "None"]:
        return None
    return s.replace("%", "").replace("\u00a0", "").replace(" ", "")

def _parse_csv_float(val):
    s = _clean_num_str(val)
    if not s:
        return None
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    elif "," in s and "." in s:
        s = s.replace(",", "")
    try:
        return float(s)
    except Exception:
        return None

def _parse_csv_int(val):
    if isinstance(val, (int, float)) and not pd.isna(val):
        return int(round(float(val)))
    s = _clean_num_str(val)
    if not s:
        return None
    if re.match(r'^\d+\.\d{1,2}$', s):
        return int(round(float(s)))
    s = s.replace(",", "").replace(".", "")
    try:
        return int(float(s))
    except Exception:
        return None

def import_yt_studio_csv_or_zip(uploaded_file, db):
    raw_bytes = uploaded_file.read()
    csv_bytes = None

    if uploaded_file.name.lower().endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            names = zf.namelist()
            target_name = None
            for n in names:
                nl = n.lower()
                if nl.endswith(".csv") and ("table data" in nl or "δεδομένα πίνακα" in nl):
                    target_name = n
                    break
            if not target_name:
                for n in names:
                    nl = n.lower()
                    if nl.endswith(".csv") and "chart" not in nl and "totals" not in nl and "σύνολα" not in nl:
                        target_name = n
                        break
            if not target_name:
                raise Exception("Δεν βρέθηκε το αρχείο 'Table data.csv' / 'Δεδομένα πίνακα.csv' μέσα στο ZIP.")
            csv_bytes = zf.read(target_name)
    else:
        csv_bytes = raw_bytes

    df = None
    for enc in ["utf-8-sig", "utf-8", "cp1253", "latin1"]:
        try:
            df = pd.read_csv(io.BytesIO(csv_bytes), encoding=enc)
            break
        except Exception:
            continue
    if df is None or df.empty:
        raise Exception("Δεν ήταν δυνατή η ανάγνωση του CSV.")

    cols = list(df.columns)
    vid_col = next((c for c in cols if c.strip().lower() in ["content", "περιεχόμενο"]), None)
    if not vid_col:
        vid_col = next((c for c in cols if ("content" in c.lower() or "περιεχόμενο" in c.lower()) and "type" not in c.lower() and "τύπος" not in c.lower()), None)
    title_col = next((c for c in cols if "video title" in c.lower() or "τίτλος βίντεο" in c.lower()), None)
    ctr_col = next((c for c in cols if any(k in c.lower() for k in ["click-through rate", "αναλογία κλικ", "ποσοστό κλικ", "ctr"])), None)
    uniq_col = next((c for c in cols if "unique viewers" in c.lower() or "μοναδικοί θεατές" in c.lower()), None)

    if not ctr_col and not uniq_col:
        raise Exception(
            "Δεν βρέθηκαν στήλες CTR ('Αναλογία κλικ...') ή 'Μοναδικοί θεατές' στο CSV."
        )

    analytics_list = db.get("analytics", [])
    by_vid = {a.get("videoId"): a for a in analytics_list if a.get("videoId")}
    by_title = {str(a.get("title", "")).strip(): a for a in analytics_list if a.get("title")}

    matched = 0
    for _, row in df.iterrows():
        raw_vid = str(row.get(vid_col, "")).strip() if vid_col else ""
        if raw_vid.lower() in ["total", "σύνολο", "nan", ""]:
            continue
        raw_title = str(row.get(title_col, "")).strip() if title_col else ""

        target = by_vid.get(raw_vid) or (by_title.get(raw_title) if raw_title else None)
        if not target:
            continue

        changed = False
        if ctr_col:
            ctr_val = _parse_csv_float(row.get(ctr_col))
            if ctr_val is not None:
                target["ctr"] = round(ctr_val, 1)
                changed = True
        if uniq_col:
            uniq_val = _parse_csv_int(row.get(uniq_col))
            if uniq_val is not None:
                target["unique_viewers"] = uniq_val
                changed = True
        if changed:
            matched += 1

    return matched, bool(ctr_col), bool(uniq_col)

def merge_synced_videos_into_analytics(db, data_api_videos, analytics_map=None):
    existing = db.get("analytics", [])
    by_vid = {a.get("videoId"): a for a in existing if a.get("videoId")}
    by_title = {a.get("title"): a for a in existing if a.get("title")}

    added = 0
    updated = 0
    now_iso = datetime.date.today().isoformat()

    for v in data_api_videos:
        vid = v["videoId"]
        target = by_vid.get(vid) or by_title.get(v["title"])
        an_extra = (analytics_map or {}).get(vid, {})

        if target:
            target["videoId"] = vid
            target["title"] = v["title"]
            target["type"] = v["type"]
            target["upload_date"] = v["upload_date"]
            target["views"] = v["views"]
            target["likes"] = v["likes"]
            target["comments"] = v["comments"]
            target["desc_links"] = v["desc_links"]
            target["desc_words"] = v["desc_words"]
            target["duration"] = v.get("duration", "—")
            if an_extra:
                target.update(an_extra)
            updated += 1
        else:
            new_row = {
                "id": vid,
                "videoId": vid,
                "title": v["title"],
                "type": v["type"],
                "upload_date": v["upload_date"],
                "views": v["views"],
                "engaged_views": an_extra.get("engaged_views", 0),
                "unique_viewers": 0,
                "ctr": 0.0,
                "retention": an_extra.get("retention", 0.0),
                "avd": an_extra.get("avd", "—"),
                "new_subs": an_extra.get("new_subs", 0),
                "likes": v["likes"],
                "comments": v["comments"],
                "desc_links": v["desc_links"],
                "desc_words": v["desc_words"],
                "watchTime": an_extra.get("watchTime", 0.0),
                "duration": v.get("duration", "—"),
                "sources": "—",
                "date": now_iso
            }
            existing.append(new_row)
            by_vid[vid] = new_row
            added += 1

    db["analytics"] = existing
    return added, updated

# ==========================================
# KEYWORDS INTELLIGENCE HELPERS (CSV + VIDEO TAGS + AUTOCOMPLETE + RANK)
# ==========================================
def _volume_label_from_monthly(monthly_val):
    if monthly_val >= 50000:
        return "Πολύ Υψηλός"
    if monthly_val >= 10000:
        return "Υψηλός"
    if monthly_val >= 1000:
        return "Μέτριος"
    if monthly_val > 0:
        return "Χαμηλός"
    return "Μέτριος"

def _normalize_competition_gr(raw_val):
    if raw_val is None or (isinstance(raw_val, float) and pd.isna(raw_val)):
        return None
    s = str(raw_val).strip().lower()
    if s in ["", "-", "—", "nan", "none"]:
        return None
    if any(w in s for w in ["very low", "πολύ χαμηλ"]):
        return "Πολύ Χαμηλός"
    if any(w in s for w in ["very high", "πολύ υψηλ"]):
        return "Πολύ Υψηλός"
    if any(w in s for w in ["low", "χαμηλ"]):
        return "Χαμηλός"
    if any(w in s for w in ["medium", "μέτρι", "μεσαί"]):
        return "Μέτριος"
    if any(w in s for w in ["high", "υψηλ"]):
        return "Υψηλός"
    return str(raw_val).strip()

def _read_flexible_csv_bytes(raw_bytes):
    """Διαβάζει UTF-8, UTF-16 (Google Keyword Planner), CP1253, με comma, tab ή semicolon, βρίσκοντας αυτόματα τη γραμμή κεφαλίδας."""
    encodings = ["utf-8-sig", "utf-16", "utf-16-le", "utf-8", "cp1253", "latin1"]
    seps = [None, ",", "\t", ";"]
    header_hints = ["keyword", "λέξη-κλειδί", "λεξη-κλειδι", "tag", "traffic source", "πηγή επισκεψιμότητας", "search term", "όρος αναζήτησης"]

    for enc in encodings:
        try:
            text = raw_bytes.decode(enc)
        except Exception:
            continue
        lines = text.splitlines()
        if not lines:
            continue
        header_idx = 0
        for idx, ln in enumerate(lines[:15]):
            ln_low = ln.lower()
            if any(h in ln_low for h in header_hints):
                header_idx = idx
                break
        sub_text = "\n".join(lines[header_idx:])
        for sep in seps:
            try:
                kwargs = {"sep": sep, "engine": "python"} if sep is None else {"sep": sep}
                df = pd.read_csv(io.StringIO(sub_text), **kwargs)
                if df is not None and len(df.columns) >= 1 and not df.empty:
                    # Βεβαιωνόμαστε ότι αν είχε tab/semicolon δεν βγήκε 1 ενιαία στήλη με \t
                    if len(df.columns) == 1 and ("\t" in df.columns[0] or ";" in df.columns[0]):
                        continue
                    return df
            except Exception:
                continue
    raise Exception("Δεν ήταν δυνατή η ανάγνωση του CSV/TSV. Ελέγξτε τη μορφή του αρχείου.")

def import_keywords_csv_or_zip(uploaded_file, db):
    raw_bytes = uploaded_file.read()
    csv_bytes = None

    if uploaded_file.name.lower().endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            names = zf.namelist()
            target_name = None
            for n in names:
                nl = n.lower()
                if nl.endswith(".csv") and ("table data" in nl or "δεδομένα πίνακα" in nl):
                    target_name = n
                    break
            if not target_name:
                for n in names:
                    nl = n.lower()
                    if nl.endswith(".csv") and "chart" not in nl and "totals" not in nl and "σύνολα" not in nl:
                        target_name = n
                        break
            if not target_name:
                raise Exception("Δεν βρέθηκε αρχείο CSV μέσα στο ZIP.")
            csv_bytes = zf.read(target_name)
    else:
        csv_bytes = raw_bytes

    df = _read_flexible_csv_bytes(csv_bytes)
    cols = [str(c).strip() for c in df.columns]
    df.columns = cols

    def find_col(patterns):
        for pat in patterns:
            for c in cols:
                if pat in c.lower():
                    return c
        return None

    tag_col = find_col([
        "tag", "keyword", "λέξη-κλειδί", "λεξη-κλειδι",
        "search term", "όρος αναζήτησης", "traffic source", "πηγή επισκεψιμότητας"
    ])
    if not tag_col:
        tag_col = cols[0]

    monthly_col = find_col(["avg. monthly searches", "μέσες μηνιαίες αναζητήσεις", "μηνιαίες αναζητήσεις", "monthly", "search volume", "volume"])
    score_col = find_col(["overall score", "score", "σκορ"])
    my_rank_col = find_col(["youtube rank", "θέση youtube", "my_rank"])
    google_rank_col = find_col(["google rank", "θέση google", "google_rank"])
    tb_rank_col = find_col(["tubebuddy", "tb_rank"])
    comp_col = find_col(["competition", "ανταγωνισμός", "ανταγωνισμος"])
    opt_col = find_col(["optimization", "βελτιστοποίηση"])
    target_col = find_col(["target", "βίντεο"])
    prio_col = find_col(["priority", "προτεραιότητα"])
    status_col = find_col(["status", "κατάσταση"])
    views_col = find_col(["προβολές", "views"])

    existing = db.setdefault("keywords", [])
    by_tag = {str(k.get("tag", "")).strip().lower(): k for k in existing}
    added, updated = 0, 0
    now_iso = datetime.date.today().isoformat()

    for _, row in df.iterrows():
        raw_tag = row.get(tag_col)
        if raw_tag is None or (isinstance(raw_tag, float) and pd.isna(raw_tag)):
            continue
        tag_str = str(raw_tag).strip()
        if tag_str.lower() in ["", "total", "σύνολο", "nan", "none", "άλλα", "other"]:
            continue

        key = tag_str.lower()
        monthly_val = _parse_csv_int(row.get(monthly_col)) if monthly_col else None
        score_val = _parse_csv_int(row.get(score_col)) if score_col else None
        comp_val = _normalize_competition_gr(row.get(comp_col)) if comp_col else None

        def clean_str_cell(col_name):
            if not col_name:
                return None
            v = row.get(col_name)
            if v is None or (isinstance(v, float) and pd.isna(v)):
                return None
            s = str(v).strip()
            return None if s.lower() in ["", "nan", "none", "-", "—"] else s

        my_r = clean_str_cell(my_rank_col)
        g_r = clean_str_cell(google_rank_col)
        tb_r = clean_str_cell(tb_rank_col)
        opt_v = clean_str_cell(opt_col)
        tgt_v = clean_str_cell(target_col)
        prio_v = clean_str_cell(prio_col)
        stat_v = clean_str_cell(status_col)
        if not tgt_v and views_col:
            vw = _parse_csv_int(row.get(views_col))
            if vw and vw > 0:
                tgt_v = f"YouTube Search ({fmt(vw)} views)"

        if key in by_tag:
            item = by_tag[key]
            if monthly_val is not None and monthly_val > 0:
                item["monthly"] = monthly_val
                item["volume"] = _volume_label_from_monthly(monthly_val)
            if score_val is not None and 0 < score_val <= 100:
                item["score"] = score_val
            if comp_val:
                item["competition"] = comp_val
            if my_r:
                item["my_rank"] = my_r
            if g_r:
                item["google_rank"] = g_r
            if tb_r:
                item["tb_rank"] = tb_r
            if opt_v:
                item["optimization"] = opt_v
            if tgt_v and item.get("target", "—") == "—":
                item["target"] = tgt_v
            if prio_v:
                item["priority"] = prio_v
            if stat_v:
                item["status"] = stat_v
            updated += 1
        else:
            m_final = monthly_val if (monthly_val is not None and monthly_val > 0) else 0
            new_kw = {
                "id": str(datetime.datetime.now().timestamp()) + f"_{added}",
                "tag": tag_str,
                "target": tgt_v or "—",
                "my_rank": my_r or "—",
                "google_rank": g_r or "—",
                "tb_rank": tb_r or "—",
                "monthly": m_final,
                "score": score_val if (score_val is not None and 0 <= score_val <= 100) else 0,
                "volume": _volume_label_from_monthly(m_final) if m_final > 0 else "Μέτριος",
                "competition": comp_val or "Μέτριος",
                "optimization": opt_v or "Καλή (70-89%)",
                "priority": prio_v or "Μεσαία",
                "status": stat_v or "Νέα",
                "date": now_iso
            }
            existing.append(new_kw)
            by_tag[key] = new_kw
            added += 1

    return added, updated

def fetch_my_video_tags_into_keywords(api_key, db):
    """Τραβάει όλα τα tags από τα βίντεο του καναλιού σου (~3 API units) και τα περνάει στα Keywords."""
    analytics_list = db.get("analytics", [])
    vid_ids = [a.get("videoId") for a in analytics_list if a.get("videoId")]
    if not vid_ids:
        fetched_vids, _ = fetch_all_my_videos_3step(api_key, db.get("my_channel", {}))
        vid_ids = [v["videoId"] for v in fetched_vids]

    unique_ids = list(dict.fromkeys(vid_ids))
    if not unique_ids:
        return 0, 0

    tag_best_video = {}  # tag_lower -> (tag_display, best_title, best_views)
    for i in range(0, len(unique_ids), 50):
        batch = unique_ids[i:i+50]
        url = (
            f"https://www.googleapis.com/youtube/v3/videos"
            f"?part=snippet,statistics&id={','.join(batch)}&key={api_key}"
        )
        res = requests.get(url, timeout=15).json()
        for item in res.get("items", []):
            snip = item.get("snippet", {})
            v_title = snip.get("title", "—")
            v_views = int(item.get("statistics", {}).get("viewCount", 0))
            for raw_t in snip.get("tags", []) or []:
                t_clean = str(raw_t).strip()
                if not t_clean:
                    continue
                t_low = t_clean.lower()
                prev = tag_best_video.get(t_low)
                if not prev or v_views > prev[2]:
                    tag_best_video[t_low] = (t_clean, v_title, v_views)

    existing = db.setdefault("keywords", [])
    by_tag = {str(k.get("tag", "")).strip().lower(): k for k in existing}
    added, updated = 0, 0
    now_iso = datetime.date.today().isoformat()

    for t_low, (t_disp, best_title, _) in tag_best_video.items():
        if t_low in by_tag:
            if by_tag[t_low].get("target", "—") == "—":
                by_tag[t_low]["target"] = best_title
                updated += 1
        else:
            new_kw = {
                "id": str(datetime.datetime.now().timestamp()) + f"_tg_{added}",
                "tag": t_disp,
                "target": best_title,
                "my_rank": "—",
                "google_rank": "—",
                "tb_rank": "—",
                "monthly": 0,
                "score": 0,
                "volume": "Μέτριος",
                "competition": "Μέτριος",
                "optimization": "Καλή (70-89%)",
                "priority": "Μεσαία",
                "status": "Σε χρήση",
                "date": now_iso
            }
            existing.append(new_kw)
            by_tag[t_low] = new_kw
            added += 1

    return added, updated

def fetch_youtube_autocomplete(query):
    if not query or not query.strip():
        return []
    url = f"https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&hl=el&gl=GR&q={urllib.parse.quote(query.strip())}"
    try:
        res = requests.get(url, timeout=8).json()
        if isinstance(res, list) and len(res) >= 2 and isinstance(res[1], list):
            return [str(s) for s in res[1]]
    except Exception:
        pass
    return []

def check_youtube_ranks(api_key, my_channel_id, kw_items):
    """Ελέγχει τη θέση (#1-#50) του καναλιού σου στο YouTube Search (έως 15 keywords ανά κλικ)."""
    checked = 0
    for kw in kw_items[:15]:
        tag = kw.get("tag", "").strip()
        if not tag:
            continue
        url = (
            f"https://www.googleapis.com/youtube/v3/search"
            f"?part=snippet&type=video&q={urllib.parse.quote(tag)}"
            f"&maxResults=50&regionCode=GR&key={api_key}"
        )
        try:
            res = requests.get(url, timeout=12).json()
            if "error" in res:
                raise Exception(res["error"].get("message", "Search API Error"))
            found_pos = None
            for idx, item in enumerate(res.get("items", [])):
                if item.get("snippet", {}).get("channelId") == my_channel_id:
                    found_pos = idx + 1
                    break
            kw["my_rank"] = f"#{found_pos}" if found_pos else ">50"
            checked += 1
        except Exception as e:
            st.error(f"Σφάλμα ελέγχου rank για '{tag}': {e}")
            break
    return checked

def extract_video_id(url_or_id):
    if not url_or_id:
        return ""
    url_or_id = url_or_id.strip()
    if "v=" in url_or_id:
        return url_or_id.split("v=")[1].split("&")[0].split("?")[0]
    elif "youtu.be/" in url_or_id:
        return url_or_id.split("youtu.be/")[1].split("?")[0]
    elif "shorts/" in url_or_id:
        return url_or_id.split("shorts/")[1].split("?")[0]
    elif "live/" in url_or_id:
        return url_or_id.split("live/")[1].split("?")[0]
    return url_or_id

def fetch_transcript_safe(video_id):
    try:
        api = YouTubeTranscriptApi()
        if hasattr(api, 'list'):
            t_list = api.list(video_id)
            try:
                t = t_list.find_transcript(['el', 'en'])
            except Exception:
                t = next(iter(t_list))
            return t.fetch()
        elif hasattr(api, 'fetch'):
            return api.fetch(video_id)
    except Exception:
        pass

    try:
        if hasattr(YouTubeTranscriptApi, 'get_transcript'):
            try:
                return YouTubeTranscriptApi.get_transcript(video_id, languages=['el', 'en'])
            except Exception:
                return YouTubeTranscriptApi.get_transcript(video_id)
    except Exception:
        pass

    try:
        if hasattr(YouTubeTranscriptApi, 'list_transcripts'):
            t_list = YouTubeTranscriptApi.list_transcripts(video_id)
            try:
                t = t_list.find_transcript(['el', 'en'])
            except Exception:
                t = next(iter(t_list))
            return t.fetch()
    except Exception:
        pass

    raise Exception("Δεν βρέθηκαν διαθέσιμοι υπότιτλοι για αυτό το βίντεο.")

def format_transcript_text(transcript_data):
    lines = []
    for item in transcript_data:
        if isinstance(item, dict) and 'text' in item:
            lines.append(item['text'])
        elif hasattr(item, 'text'):
            lines.append(item.text)
        elif isinstance(item, str):
            lines.append(item)
    return " ".join(lines)

# ==========================================
# PERSISTENCE (LOCAL + GITHUB CLOUD SYNC)
# ==========================================
def load_from_github():
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return None
    try:
        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{DATA_FILE}"
        headers = {
            "Authorization": f"token {GITHUB_TOKEN}",
            "Accept": "application/vnd.github.v3+json"
        }
        r_get = requests.get(url, headers=headers, timeout=10)
        if r_get.status_code == 200:
            content_b64 = r_get.json().get("content", "")
            if content_b64:
                raw_json = base64.b64decode(content_b64).decode("utf-8")
                return json.loads(raw_json)
    except Exception:
        pass
    return None

def save_to_github(content_dict):
    if not GITHUB_TOKEN or not GITHUB_REPO:
        st.session_state["gh_sync_msg"] = ("warn", "Δεν έχει ρυθμιστεί GITHUB_TOKEN / GITHUB_REPO.")
        return False
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{DATA_FILE}"
    headers = {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json"
    }
    json_bytes = json.dumps(content_dict, ensure_ascii=False, indent=2).encode('utf-8')
    content_b64 = base64.b64encode(json_bytes).decode('utf-8')

    for attempt in range(2):
        try:
            sha = None
            r_get = requests.get(url, headers=headers, timeout=15)
            if r_get.status_code == 200:
                sha = r_get.json().get("sha")
            elif r_get.status_code != 404:
                st.session_state["gh_sync_msg"] = ("err", f"GET HTTP {r_get.status_code}: {r_get.text[:150]}")
                return False

            payload = {
                "message": "Auto-update Creator Hub Data [Cloud Persistence]",
                "content": content_b64
            }
            if sha:
                payload["sha"] = sha

            r_put = requests.put(url, headers=headers, json=payload, timeout=30)
            if r_put.status_code in [200, 201]:
                now_t = datetime.datetime.now().strftime("%H:%M:%S")
                st.session_state["gh_sync_msg"] = ("ok", f"Αποθηκεύτηκε στο GitHub ({now_t})")
                return True
            if r_put.status_code == 409 and attempt == 0:
                continue
            st.session_state["gh_sync_msg"] = ("err", f"HTTP {r_put.status_code}: {r_put.text[:220]}")
            return False
        except Exception as e:
            st.session_state["gh_sync_msg"] = ("err", f"Σφάλμα: {e}")
            return False
    return False

def get_default_data():
    return {
        "password_hash": hashlib.sha256("1234".encode()).hexdigest(),
        "my_channel": {"name": "Tsouros Marine", "handle": "UC5cxxXjrQcHnWqh_KtiCpDg", "resolvedId": "UC5cxxXjrQcHnWqh_KtiCpDg", **blank_stats()},
        "competitors_gr": [{**c, **blank_stats()} for c in SEED_COMPETITORS_GR],
        "competitors_intl": [{**c, **blank_stats()} for c in SEED_COMPETITORS_INTL],
        "schedule": [], "analytics": [], "keywords": [], "ideas": [], "goals": [], "prompts": [],
        "client_secret_dict": None,
        "google_refresh_token": None,
        "strategies": {
            "yt": [{"step": "1. Προ-Παραγωγή", "desc": "Έρευνα SEO, Scripting, Thumbnail Concept."}, {"step": "2. Παραγωγή", "desc": "Οριζόντια εγγραφή (16:9), Ήχος Studio, A-Roll & B-Roll."}, {"step": "3. Post-Production", "desc": "Montage, Sound Effects, Chapters, Custom Thumbnail."}],
            "shorts": [{"step": "1. Hook & Format", "desc": "Hook στα πρώτα 2'', Κάθετο (9:16), διάρκεια < 60 sec."}],
            "meta": [{"step": "1. Audio & Visuals", "desc": "Trending Sound, High Contrast Visuals, Safe Zone Text."}],
            "tiktok": [{"step": "1. Trends & Style", "desc": "Raw/Authentic aesthetic, Νέα Trends, Fast-paced storytelling."}]
        }
    }

def ensure_schema(data):
    defaults = get_default_data()
    for k, v in defaults.items():
        if k not in data:
            data[k] = v
    for group_key in ["competitors_gr", "competitors_intl"]:
        for c in data.get(group_key, []):
            for sk, sv in blank_stats().items():
                if sk not in c:
                    c[sk] = sv
    for a in data.get("analytics", []):
        if "engaged_views" not in a:
            a["engaged_views"] = 0
    return data

def load_data():
    if GITHUB_TOKEN and GITHUB_REPO:
        gh_data = load_from_github()
        if gh_data:
            gh_data = ensure_schema(gh_data)
            with open(DATA_FILE, "w", encoding="utf-8") as f:
                json.dump(gh_data, f, ensure_ascii=False, indent=2)
            return gh_data
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return ensure_schema(json.load(f))
        except Exception:
            pass
    data = get_default_data()
    save_data(data)
    return data
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return ensure_schema(data)
    except Exception:
        return get_default_data()

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    if GITHUB_TOKEN and GITHUB_REPO:
        save_to_github(data)

if "db" not in st.session_state:
    st.session_state.db = load_data()
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

# ==========================================
# ULTRA HIGH CONTRAST & BOLD CSS (16 TABS)
# ==========================================
CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap');

html, body, [class*="css"], .stApp {
    font-family: 'Plus Jakarta Sans', system-ui, -apple-system, sans-serif !important;
    background-color: #0b0f19 !important;
    background-image: 
        radial-gradient(at 0% 0%, rgba(168, 85, 247, 0.15) 0px, transparent 50%),
        radial-gradient(at 100% 100%, rgba(59, 130, 246, 0.15) 0px, transparent 50%) !important;
    background-attachment: fixed !important;
    color: #ffffff !important;
}

[data-testid="stSidebar"] {
    background-color: #111827 !important;
    border-right: 1px solid rgba(255, 255, 255, 0.12) !important;
}
[data-testid="stSidebar"] * {
    color: #ffffff !important;
    font-weight: 700 !important;
}

.stTabs, [data-testid="stTabs"] { width: 100% !important; }
.stTabs [data-baseweb="tab-list"], [data-testid="stTabs"] [data-baseweb="tab-list"], div[role="tablist"] {
    display: flex !important;
    flex-wrap: wrap !important;
    overflow: visible !important;
    overflow-x: visible !important;
    white-space: normal !important;
    justify-content: center !important;
    align-items: center !important;
    gap: 8px !important;
    background: #151c2c !important;
    padding: 14px !important;
    border-radius: 18px !important;
    border: 1px solid rgba(255, 255, 255, 0.2) !important;
    box-shadow: 0 6px 25px rgba(0, 0, 0, 0.5) !important;
    width: 100% !important;
    margin-bottom: 25px !important;
}

[data-testid="stTabs"] button[aria-label*="Scroll"], [data-baseweb="tab-highlight"], [data-baseweb="tab-border"] { display: none !important; }

.stTabs [data-baseweb="tab"], [data-testid="stTabs"] [data-baseweb="tab"], button[data-baseweb="tab"] {
    background-color: #1e293b !important;
    background: #1e293b !important;
    border: 1px solid rgba(255, 255, 255, 0.25) !important;
    padding: 10px 18px !important;
    border-radius: 12px !important;
    margin: 2px !important;
    box-shadow: 0 2px 8px rgba(0,0,0,0.35) !important;
    transition: all 0.2s ease !important;
}

.stTabs [data-baseweb="tab"] *, .stTabs [data-baseweb="tab"] p, [data-testid="stTabs"] [data-baseweb="tab"] *, [data-testid="stTabs"] [data-baseweb="tab"] p, [data-testid="stTabs"] [data-testid="stMarkdownContainer"] p, button[data-baseweb="tab"] *, button[data-baseweb="tab"] p, button[data-baseweb="tab"] span {
    color: #ffffff !important;
    font-weight: 800 !important;
    font-size: 0.95rem !important;
    opacity: 1 !important;
    visibility: visible !important;
    text-shadow: 0 1px 4px rgba(0,0,0,0.9) !important;
}

.stTabs [data-baseweb="tab"]:hover, [data-testid="stTabs"] button[data-baseweb="tab"]:hover {
    background-color: #334155 !important;
    border-color: #38bdf8 !important;
    transform: translateY(-2px) !important;
}

button[data-baseweb="tab"]:nth-of-type(1)[aria-selected="true"] { background: linear-gradient(135deg, #2e1065 0%, #a855f7 100%) !important; border: 2px solid #c084fc !important; box-shadow: 0 4px 14px rgba(168, 85, 247, 0.6) !important; }
button[data-baseweb="tab"]:nth-of-type(2)[aria-selected="true"] { background: linear-gradient(135deg, #450a0a 0%, #ef4444 100%) !important; border: 2px solid #fca5a5 !important; box-shadow: 0 4px 14px rgba(239, 68, 68, 0.6) !important; }
button[data-baseweb="tab"]:nth-of-type(3)[aria-selected="true"] { background: linear-gradient(135deg, #4c0519 0%, #f43f5e 100%) !important; border: 2px solid #fecdd3 !important; box-shadow: 0 4px 14px rgba(244, 63, 94, 0.6) !important; }
button[data-baseweb="tab"]:nth-of-type(4)[aria-selected="true"] { background: linear-gradient(135deg, #500724 0%, #ec4899 100%) !important; border: 2px solid #fbcfe8 !important; box-shadow: 0 4px 14px rgba(236, 72, 153, 0.6) !important; }
button[data-baseweb="tab"]:nth-of-type(5)[aria-selected="true"] { background: linear-gradient(135deg, #083344 0%, #06b6d4 100%) !important; border: 2px solid #a5f3fc !important; box-shadow: 0 4px 14px rgba(6, 182, 212, 0.6) !important; }
button[data-baseweb="tab"]:nth-of-type(6)[aria-selected="true"] { background: linear-gradient(135deg, #172554 0%, #3b82f6 100%) !important; border: 2px solid #bfdbfe !important; box-shadow: 0 4px 14px rgba(59, 130, 246, 0.6) !important; }
button[data-baseweb="tab"]:nth-of-type(7)[aria-selected="true"] { background: linear-gradient(135deg, #022c22 0%, #10b981 100%) !important; border: 2px solid #a7f3d0 !important; box-shadow: 0 4px 14px rgba(16, 185, 129, 0.6) !important; }
button[data-baseweb="tab"]:nth-of-type(8)[aria-selected="true"] { background: linear-gradient(135deg, #431407 0%, #f97316 100%) !important; border: 2px solid #fed7aa !important; box-shadow: 0 4px 14px rgba(249, 115, 22, 0.6) !important; }
button[data-baseweb="tab"]:nth-of-type(9)[aria-selected="true"] { background: linear-gradient(135deg, #1e1b4b 0%, #6366f1 100%) !important; border: 2px solid #c7d2fe !important; box-shadow: 0 4px 14px rgba(99, 102, 241, 0.6) !important; }
button[data-baseweb="tab"]:nth-of-type(10)[aria-selected="true"] { background: linear-gradient(135deg, #083344 0%, #22d3ee 100%) !important; border: 2px solid #a5f3fc !important; box-shadow: 0 4px 14px rgba(34, 211, 238, 0.6) !important; }
button[data-baseweb="tab"]:nth-of-type(11)[aria-selected="true"] { background: linear-gradient(135deg, #422006 0%, #ca8a04 100%) !important; border: 2px solid #fef08a !important; box-shadow: 0 4px 14px rgba(202, 138, 4, 0.6) !important; }
button[data-baseweb="tab"]:nth-of-type(12)[aria-selected="true"] { background: linear-gradient(135deg, #4c0519 0%, #e11d48 100%) !important; border: 2px solid #fecdd3 !important; box-shadow: 0 4px 14px rgba(225, 29, 72, 0.6) !important; }
button[data-baseweb="tab"]:nth-of-type(13)[aria-selected="true"] { background: linear-gradient(135deg, #312e81 0%, #4f46e5 100%) !important; border: 2px solid #818cf8 !important; box-shadow: 0 4px 14px rgba(79, 70, 229, 0.6) !important; }
button[data-baseweb="tab"]:nth-of-type(14)[aria-selected="true"] { background: linear-gradient(135deg, #831843 0%, #db2777 100%) !important; border: 2px solid #f472b6 !important; box-shadow: 0 4px 14px rgba(219, 39, 119, 0.6) !important; }
button[data-baseweb="tab"]:nth-of-type(15)[aria-selected="true"] { background: linear-gradient(135deg, #065f46 0%, #10b981 100%) !important; border: 2px solid #6ee7b7 !important; box-shadow: 0 4px 14px rgba(16, 185, 129, 0.6) !important; }
button[data-baseweb="tab"]:nth-of-type(16)[aria-selected="true"] { background: linear-gradient(135deg, #7f1d1d 0%, #dc2626 100%) !important; border: 2px solid #fca5a5 !important; box-shadow: 0 4px 14px rgba(220, 38, 38, 0.7) !important; }

button[data-baseweb="tab"][aria-selected="true"] * { color: #ffffff !important; font-weight: 800 !important; text-shadow: 0 0 10px rgba(255,255,255,0.7) !important; }

label, label p, [data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] p {
    color: #38bdf8 !important;
    font-weight: 800 !important;
    font-size: 0.96rem !important;
    opacity: 1 !important;
}

div[data-testid="stRadio"] div[role="radiogroup"] label * { color: #ffffff !important; font-weight: 700 !important; font-size: 0.92rem !important; }
input, textarea, select, [data-baseweb="select"] {
    background-color: #0d1322 !important;
    color: #ffffff !important;
    border: 1px solid rgba(56, 189, 248, 0.3) !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    font-size: 0.95rem !important;
}

[data-testid="stMetric"] {
    background: #151c2c !important;
    border: 1px solid rgba(56, 189, 248, 0.35) !important;
    border-radius: 16px !important;
    padding: 18px 22px !important;
    box-shadow: 0 6px 20px rgba(0,0,0,0.5) !important;
}
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * {
    color: #38bdf8 !important;
    font-weight: 800 !important;
    font-size: 1.05rem !important;
}
[data-testid="stMetricValue"], [data-testid="stMetricValue"] * {
    color: #ffffff !important;
    font-weight: 800 !important;
    font-size: 2.8rem !important;
    line-height: 1.1 !important;
    text-shadow: 0 2px 14px rgba(255,255,255,0.3) !important;
}

[data-testid="stExpander"], div[data-testid="stExpander"] {
    background-color: #151c2c !important;
    border: 1px solid rgba(255, 255, 255, 0.15) !important;
    border-radius: 12px !important;
    margin-bottom: 12px !important;
}
[data-testid="stExpander"] details, [data-testid="stExpander"] summary { background-color: #1e293b !important; background: #1e293b !important; border-radius: 12px !important; }
[data-testid="stExpander"] summary * { color: #38bdf8 !important; font-weight: 800 !important; font-size: 1rem !important; }
[data-testid="stExpander"] div[data-testid="stExpanderDetails"] { background-color: #151c2c !important; color: #ffffff !important; padding: 14px !important; }

div.stButton > button, button[kind="secondary"], .stButton button, [data-testid="stLinkButton"] a, [data-testid="stDownloadButton"] button {
    background-color: #1e293b !important;
    color: #ffffff !important;
    border: 1px solid rgba(255, 255, 255, 0.25) !important;
    border-radius: 10px !important;
    font-weight: 800 !important;
    transition: all 0.2s ease !important;
}
div.stButton > button:hover, [data-testid="stLinkButton"] a:hover, [data-testid="stDownloadButton"] button:hover { background-color: #334155 !important; border-color: #38bdf8 !important; color: #38bdf8 !important; }
button[kind="primary"] { background-color: #dc2626 !important; border-color: #ef4444 !important; color: #ffffff !important; font-weight: 800 !important; }
.stForm button { background-color: #16a34a !important; border: 1px solid #22c55e !important; color: #ffffff !important; font-weight: 800 !important; border-radius: 10px !important; padding: 10px 20px !important; }

.data-table-container {
    background: #151c2c;
    border-radius: 16px;
    border: 1px solid rgba(255, 255, 255, 0.12);
    margin-top: 15px;
    margin-bottom: 30px;
    box-shadow: 0 0 20px rgba(0, 0, 0, 0.4);
    overflow-x: auto;
    width: 100%;
}
.custom-table { width: 100%; border-collapse: collapse; font-size: 0.92rem; text-align: left; }
.custom-table th {
    background: rgba(13, 19, 34, 0.95);
    color: #38bdf8;
    font-weight: 800;
    font-size: 0.82rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    padding: 16px 18px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.12);
}
.custom-table td { padding: 14px 18px; border-bottom: 1px solid rgba(255, 255, 255, 0.08); color: #ffffff; font-weight: 600; }
.custom-table tr:hover { background-color: rgba(255, 255, 255, 0.05); }
.custom-table tr.my-row { background: linear-gradient(90deg, rgba(168, 85, 247, 0.22) 0%, transparent 100%) !important; border-left: 4px solid #facc15 !important; }
.badge-you { background: #facc15; color: #000; font-size: 0.72rem; padding: 2px 7px; border-radius: 4px; font-weight: 800; margin-left: 6px; }
.growth-up { color: #10b981; font-weight: 800; }
.growth-down { color: #ef4444; font-weight: 800; }
.growth-flat { color: #94a3b8; font-weight: 600; }

.source-badge {
    display: inline-block;
    background: rgba(56, 189, 248, 0.15);
    color: #38bdf8;
    border: 1px solid rgba(56, 189, 248, 0.35);
    padding: 4px 10px;
    border-radius: 8px;
    font-size: 0.82rem;
    font-weight: 700;
    margin: 2px 0;
    white-space: nowrap;
}

.goal-card-box {
    background: #151c2c;
    border: 1px solid rgba(56, 189, 248, 0.25);
    border-radius: 14px;
    padding: 18px 22px;
    margin-bottom: 16px;
    box-shadow: 0 4px 16px rgba(0,0,0,0.4);
}
.goal-bar-track {
    background: rgba(255, 255, 255, 0.1);
    height: 10px;
    border-radius: 6px;
    overflow: hidden;
    margin-top: 6px;
    margin-bottom: 10px;
}
.goal-bar-fill {
    height: 100%;
    border-radius: 6px;
    transition: width 0.3s ease;
}

.prompt-card-box {
    background: #151c2c;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 14px;
    padding: 18px;
    margin-bottom: 14px;
}

.video-feed-card {
    background: #151c2c;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 14px;
    padding: 14px 18px;
    margin-bottom: 10px;
}
.video-feed-card.is-new {
    border: 1px solid rgba(239, 68, 68, 0.65);
    background: linear-gradient(90deg, rgba(239, 68, 68, 0.12) 0%, #151c2c 60%);
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# ==========================================
# LOGIN SCREEN
# ==========================================
def check_password():
    if st.session_state.authenticated:
        return True

    st.markdown("<h2 style='text-align: center; margin-top:50px; color:#ffffff; font-weight:800;'>🔒 Video Creator Hub</h2>", unsafe_allow_html=True)
    st.markdown("<p style='text-align: center; color: #38bdf8; font-weight:800;'>Βάλτε τον κωδικό πρόσβασης για να ξεκλειδώσετε το εργαλείο.</p>", unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 1.2, 1])
    with col2:
        pw_input = st.text_input("Κωδικός", type="password", key="login_pw")
        if st.button("🔓 Είσοδος", use_container_width=True):
            entered_hash = hashlib.sha256(pw_input.encode()).hexdigest()
            stored_hash = st.session_state.db.get("password_hash")
            if entered_hash == stored_hash:
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("❌ Λάθος κωδικός πρόσβασης! (Προεπιλεγμένος: 1234)")
        st.caption("ℹ️ Προεπιλεγμένος κωδικός: `1234`")
    return False

if not check_password():
    st.stop()

# ==========================================
# GOOGLE OAUTH CALLBACK HANDLER
# ==========================================
if GOOGLE_AUTH_AVAILABLE and "code" in st.query_params:
    client_cfg = get_oauth_client_config(st.session_state.db)
    if client_cfg:
        try:
            oauth_code = st.query_params.get("code")
            oauth_state = st.query_params.get("state")
            flow = Flow.from_client_config(
                client_cfg,
                scopes=ANALYTICS_SCOPES,
                redirect_uri=APP_REDIRECT_URI,
                autogenerate_code_verifier=False
            )
            if oauth_state:
                flow.code_verifier = oauth_state
            flow.fetch_token(code=oauth_code)
            if flow.credentials and flow.credentials.refresh_token:
                st.session_state.db["google_refresh_token"] = flow.credentials.refresh_token
                save_data(st.session_state.db)
                st.toast("✅ Το YouTube Analytics συνδέθηκε επιτυχώς!")
            st.query_params.clear()
            st.rerun()
        except Exception as e:
            st.error(f"❌ Σφάλμα σύνδεσης Google OAuth: {e}")
            st.query_params.clear()

# ==========================================
# SIDEBAR
# ==========================================
with st.sidebar:
    st.markdown("<h2 style='color:#38bdf8; font-weight:800; text-align:center;'>🎬 Creator Hub</h2>", unsafe_allow_html=True)

    if GITHUB_TOKEN and GITHUB_REPO:
        st.success("🟢 **Cloud Sync: Ενεργό**\n\nΌλα αποθηκεύονται & επαναφέρονται αυτόματα από το GitHub!")
    else:
        if "gh_sync_msg" in st.session_state:
        st_type, st_msg = st.session_state["gh_sync_msg"]
        if st_type == "ok":
            st.info(f"☁️ {st_msg}")
        elif st_type == "err":
            st.error(f"❌ GitHub Save Απέτυχε: {st_msg}")

    try:
        has_yt_secret = bool(st.secrets.get("YOUTUBE_API_KEY", ""))
    except Exception:
        has_yt_secret = False
    if not has_yt_secret:
        st.info("🔐 Συμβουλή: Βάλτε το `YOUTUBE_API_KEY` στα `st.secrets` ώστε να μην εκτίθεται στον κώδικα.")

    st.markdown("---")
    st.markdown("<h4 style='color:#38bdf8; font-weight:800;'>💾 Backup & Επαναφορά</h4>", unsafe_allow_html=True)

    json_str = json.dumps(st.session_state.db, ensure_ascii=False, indent=2)
    st.download_button(
        label="⬇️ Export Backup (JSON)",
        data=json_str,
        file_name=f"creator_hub_backup_{datetime.date.today()}.json",
        mime="application/json",
        use_container_width=True
    )

    uploaded_backup = st.file_uploader("⬆️ Import Backup", type=["json"])
    if uploaded_backup is not None:
        try:
            imported_data = ensure_schema(json.load(uploaded_backup))
            st.session_state.db = imported_data
            save_data(st.session_state.db)
            st.success("✅ Το Backup ανακτήθηκε!")
            st.rerun()
        except Exception as e:
            st.error(f"Σφάλμα αρχείου: {e}")

    st.markdown("---")
    if st.button("🔄 Επαναφορά 24 GR + 2 Intl", use_container_width=True):
        st.session_state.db["competitors_gr"] = [{**c, **blank_stats()} for c in SEED_COMPETITORS_GR]
        st.session_state.db["competitors_intl"] = [{**c, **blank_stats()} for c in SEED_COMPETITORS_INTL]
        save_data(st.session_state.db)
        st.success("Φορτώθηκαν όλα τα κανάλια!")
        st.rerun()

# ==========================================
# ΚΥΡΙΩΣ TABS (16 TABS)
# ==========================================
st.markdown("<h1 style='text-align: center; color:#ffffff; font-weight:800; margin-bottom: 25px;'>🎬 Video Creator Hub & Competitor Intelligence</h1>", unsafe_allow_html=True)

all_new_badge_count = sum(
    1
    for grp in ["competitors_gr", "competitors_intl"]
    for c in st.session_state.db.get(grp, [])
    for v in c.get("latest_videos", [])
    if v.get("is_new")
)
new_tab_label = f"🚨 Νέα Βίντεο ({all_new_badge_count})" if all_new_badge_count > 0 else "🚨 Νέα Βίντεο"

tabs = st.tabs([
    "📊 Dashboard", "🎬 YouTube Long-Form", "📱 YouTube Shorts", "📸 FB & IG Reels",
    "🎵 TikTok", "📅 Πρόγραμμα", "🇬🇷 Έλληνες Competitors", "🌐 Ξένοι Competitors",
    "📈 Ιστορικό & Analytics", "🔑 Keywords", "💡 Ιδέες", "🎯 Στόχοι",
    "📜 Prompts Library", "🖼️ Thumbnail AI Editor", "📝 Transcript Extractor",
    new_tab_label
])

# ------------------------------------------
# 1. DASHBOARD
# ------------------------------------------
with tabs[0]:
    st.markdown("<h3 style='color:#38bdf8; font-weight:800;'>🏠 Επισκόπηση Καναλιού & Ελληνικού Ανταγωνισμού</h3>", unsafe_allow_html=True)
    my_ch = st.session_state.db.get("my_channel", {})
    comps_gr = st.session_state.db.get("competitors_gr", [])

    synced_gr = [c for c in comps_gr if c.get("subs", 0) > 0]
    avg_subs_gr = round(sum(c.get("subs", 0) for c in synced_gr) / len(synced_gr)) if synced_gr else 0
    avg_views_gr = round(sum(c.get("avgViews", 0) for c in synced_gr) / len(synced_gr)) if synced_gr else 0

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("📺 Το Κανάλι Μου (Subs)", fmt(my_ch.get('subs', 0)), f"{my_ch.get('name', 'Tsouros Marine')}")
    with c2:
        st.metric("👥 Μ.Ο. Subs (Ελληνικά)", fmt(avg_subs_gr), f"{len(comps_gr)} ελληνικά κανάλια")
    with c3:
        st.metric("👀 Μ.Ο. Avg Views (Ελληνικά)", fmt(avg_views_gr))
    with c4:
        st.metric("🚨 Νέα Βίντεο Ανταγωνιστών", all_new_badge_count, f"💡 {len(st.session_state.db.get('ideas', []))} ιδέες")

    st.markdown("---")

    curr_month_str = datetime.date.today().strftime("%Y-%m")
    goals_list = st.session_state.db.get("goals", [])
    curr_goal = next((g for g in goals_list if g.get("month", "").startswith(curr_month_str) or g.get("month", "") == curr_month_str), None)

    col_dash_left, col_dash_right = st.columns(2)
    with col_dash_left:
        st.markdown(f"<h4 style='color:#38bdf8; font-weight:800;'>🎯 Στόχος Τρέχοντος Μήνα ({curr_month_str})</h4>", unsafe_allow_html=True)
        if curr_goal:
            sched_items = st.session_state.db.get("schedule", [])
            published_month = len([s for s in sched_items if s.get("status") == "Published" and s.get("date", "").startswith(curr_month_str)])

            t_subs = int(curr_goal.get("subs", 0))
            t_views = int(curr_goal.get("views", 0))
            t_uploads = int(curr_goal.get("uploads", 0))

            st.markdown(f"**➕ Στόχος Subs:** `{t_subs:,}`", unsafe_allow_html=True)
            st.markdown('<div class="goal-bar-track"><div class="goal-bar-fill" style="width:100%; background:linear-gradient(90deg, #ec4899, #a855f7);"></div></div>', unsafe_allow_html=True)

            st.markdown(f"**👀 Στόχος Views:** `{t_views:,}`", unsafe_allow_html=True)
            st.markdown('<div class="goal-bar-track"><div class="goal-bar-fill" style="width:100%; background:linear-gradient(90deg, #3b82f6, #06b6d4);"></div></div>', unsafe_allow_html=True)

            up_pct = min(100, round((published_month / t_uploads) * 100)) if t_uploads > 0 else 0
            st.markdown(f"**🎬 Δημοσιεύσεις (Uploads):** `{published_month}` / `{t_uploads}` ({up_pct}%)", unsafe_allow_html=True)
            st.markdown(f'<div class="goal-bar-track"><div class="goal-bar-fill" style="width:{up_pct}%; background:linear-gradient(90deg, #10b981, #22c55e);"></div></div>', unsafe_allow_html=True)
        else:
            st.info(f"ℹ️ Δεν έχει οριστεί στόχος για τον μήνα {curr_month_str}. Ορίστε έναν στην καρτέλα 🎯 Στόχοι!")

        st.markdown("<h4 style='color:#38bdf8; font-weight:800; margin-top:15px;'>📅 Επόμενα Προγραμματισμένα</h4>", unsafe_allow_html=True)
        sched = st.session_state.db.get("schedule", [])
        if sched:
            today_s = datetime.date.today().isoformat()
            upcoming_s = [s for s in sched if s.get("date", "") >= today_s and s.get("status") != "Published"][:4]
            if upcoming_s:
                df_sched = pd.DataFrame(upcoming_s)
                st.dataframe(df_sched[["date", "platform", "title", "status"]], use_container_width=True, hide_index=True)
            else:
                st.info("Δεν υπάρχουν επερχόμενα προγραμματισμένα βίντεο.")
        else:
            st.info("Δεν υπάρχουν προγραμματισμένα βίντεο.")

    with col_dash_right:
        st.markdown("<h4 style='color:#38bdf8; font-weight:800;'>⚖️ Benchmark vs Ελληνικός Ανταγωνισμός</h4>", unsafe_allow_html=True)
        my_avg_v = my_ch.get("avgViews", 0)
        if avg_views_gr > 0:
            diff_pct = round(((my_avg_v - avg_views_gr) / avg_views_gr) * 100, 1)
            st.write(f"**Τα Avg Views σου vs Μέσος Όρος Ελλήνων Ανταγωνιστών:** `{diff_pct:+}%`")
            fig = go.Figure(go.Bar(
                x=["Το Κανάλι Μου", "Μέσος Όρος (GR)"],
                y=[my_avg_v, avg_views_gr],
                marker_color=["#facc15", "#3b82f6"]
            ))
            fig.update_layout(height=280, margin=dict(l=20, r=20, t=20, b=20), paper_bgcolor="#151c2c", plot_bgcolor="#151c2c", font=dict(color="#fff"))
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Κάντε **Sync API** στην καρτέλα 🇬🇷 Έλληνες Competitors για να εμφανιστεί το benchmark.")

    dash_vids = []
    for c in comps_gr:
        for v in c.get("latest_videos", []):
            dash_vids.append({**v, "channel": c["name"]})
    dash_vids.sort(key=lambda x: parse_yt_date(x.get("publishedAt", "")), reverse=True)
    if dash_vids:
        st.markdown("<h4 style='color:#38bdf8; font-weight:800; margin-top:15px;'>🚨 Πιο Πρόσφατα Uploads Ελλήνων Ανταγωνιστών</h4>", unsafe_allow_html=True)
        for v in dash_vids[:5]:
            badge_n = "🆕 " if v.get("is_new") else ""
            yt_u = f"https://www.youtube.com/watch?v={v['videoId']}"
            st.markdown(
                f"<div class='video-feed-card {'is-new' if v.get('is_new') else ''}'>"
                f"{badge_n}<strong style='color:#38bdf8;'>{html.escape(v['channel'])}</strong> • "
                f"<span style='color:#94a3b8;'>{time_ago_gr(v.get('publishedAt'))}</span> • "
                f"<a href='{yt_u}' target='_blank' style='color:#ffffff; font-weight:800;'>{html.escape(v['title'])} ↗</a> "
                f"<span style='color:#10b981; font-weight:700;'>({fmt(v.get('views', 0))} views)</span>"
                f"</div>",
                unsafe_allow_html=True
            )

# ------------------------------------------
# 2-5. STRATEGY TABS
# ------------------------------------------
strat_map = [("yt", tabs[1], "🎬 YouTube Long-Form"), ("shorts", tabs[2], "📱 YouTube Shorts"), ("meta", tabs[3], "📸 FB & IG Reels"), ("tiktok", tabs[4], "🎵 TikTok")]
for key, t_view, t_title in strat_map:
    with t_view:
        st.markdown(f"<h3 style='color:#38bdf8; font-weight:800;'>{t_title} Strategy</h3>", unsafe_allow_html=True)
        items = st.session_state.db.get("strategies", {}).get(key, [])
        for idx, item in enumerate(items):
            col_s1, col_s2 = st.columns([5.5, 1])
            with col_s1:
                with st.expander(f"📌 {item['step']}", expanded=True):
                    with st.form(f"edit_step_form_{key}_{idx}"):
                        edit_title = st.text_input("Τίτλος Βήματος", value=item["step"], key=f"edit_t_{key}_{idx}")
                        edit_desc = st.text_area("Περιγραφή Βήματος", value=item["desc"], height=90, key=f"edit_d_{key}_{idx}")
                        if st.form_submit_button("💾 Αποθήκευση Αλλαγών Βήματος", use_container_width=True):
                            item["step"] = edit_title
                            item["desc"] = edit_desc
                            save_data(st.session_state.db)
                            st.success("✅ Το βήμα ενημερώθηκε!")
                            st.rerun()
            with col_s2:
                if st.button("🗑️ Διαγραφή", key=f"del_step_{key}_{idx}", type="primary"):
                    st.session_state.db["strategies"][key].pop(idx)
                    save_data(st.session_state.db)
                    st.rerun()

        with st.form(f"add_step_form_{key}", clear_on_submit=True):
            st.markdown("<h4 style='color:#38bdf8; font-weight:800;'>➕ Προσθήκη Νέου Βήματος</h4>", unsafe_allow_html=True)
            s_title = st.text_input("Τίτλος Βήματος (π.χ. 4. SEO & Distribution)", key=f"inp_t_{key}")
            s_desc = st.text_area("Περιγραφή Βήματος", height=100, key=f"inp_d_{key}")
            if st.form_submit_button("➕ Προσθήκη Βήματος", use_container_width=True):
                if s_title and s_desc:
                    st.session_state.db.setdefault("strategies", {}).setdefault(key, []).append({"step": s_title, "desc": s_desc})
                    save_data(st.session_state.db)
                    st.success("Το βήμα προστέθηκε επιτυχώς!")
                    st.rerun()

# ------------------------------------------
# 6. SCHEDULE
# ------------------------------------------
with tabs[5]:
    st.markdown("<h3 style='color:#38bdf8; font-weight:800;'>📅 Πρόγραμμα Δημοσιεύσεων</h3>", unsafe_allow_html=True)
    sched_list = st.session_state.db.get("schedule", [])

    col_sc_add, col_sc_edit, col_sc_del = st.columns(3)
    with col_sc_add:
        with st.expander("➕ Προσθήκη Νέου Βίντεο"):
            with st.form("sched_form", clear_on_submit=True):
                sc_date = st.date_input("Ημερομηνία", datetime.date.today())
                sc_time = st.time_input("Ώρα", datetime.time(18, 0))
                sc_plat = st.selectbox("Πλατφόρμα", ["YouTube Long", "YouTube Shorts", "Facebook Reel", "Instagram Reel", "TikTok"])
                sc_title = st.text_input("Τίτλος Βίντεο")
                sc_status = st.selectbox("Status", ["Ιδέα", "Script", "Filming", "Editing", "Ready", "Published"])
                if st.form_submit_button("➕ Προσθήκη"):
                    if sc_title:
                        st.session_state.db.setdefault("schedule", []).append({
                            "id": str(datetime.datetime.now().timestamp()), "date": str(sc_date),
                            "time": str(sc_time)[:5], "platform": sc_plat, "title": sc_title, "status": sc_status
                        })
                        save_data(st.session_state.db)
                        st.success("Το βίντεο προστέθηκε!")
                        st.rerun()

    with col_sc_edit:
        with st.expander("✏️ Επεξεργασία Βίντεο"):
            if sched_list:
                s_titles = [s.get("title", "Βίντεο") for s in sched_list]
                sel_sc_edit = st.selectbox("Επιλέξτε Βίντεο:", s_titles, key="sel_sc_edit")
                target_sc = next((s for s in sched_list if s.get("title") == sel_sc_edit), None)
                if target_sc:
                    with st.form("edit_sched_form"):
                        e_sc_title = st.text_input("Τίτλος", value=target_sc.get("title", ""))
                        e_sc_date = st.text_input("Ημερομηνία (YYYY-MM-DD)", value=target_sc.get("date", ""))
                        statuses = ["Ιδέα", "Script", "Filming", "Editing", "Ready", "Published"]
                        cur_st = target_sc.get("status", "Ιδέα")
                        e_sc_status = st.selectbox("Status", statuses, index=statuses.index(cur_st) if cur_st in statuses else 0)
                        if st.form_submit_button("💾 Αποθήκευση Αλλαγών"):
                            target_sc["title"] = e_sc_title
                            target_sc["date"] = e_sc_date
                            target_sc["status"] = e_sc_status
                            save_data(st.session_state.db)
                            st.success("Ενημερώθηκε!")
                            st.rerun()

    with col_sc_del:
        with st.expander("🗑️ Διαγραφή Βίντεο"):
            if sched_list:
                s_titles = [s.get("title", "Βίντεο") for s in sched_list]
                sel_sc_del = st.selectbox("Επιλέξτε για διαγραφή:", s_titles, key="sel_sc_del")
                if st.button("🗑️ Διαγραφή Επιλεγμένου", key="btn_del_sc", type="primary"):
                    st.session_state.db["schedule"] = [s for s in sched_list if s.get("title") != sel_sc_del]
                    save_data(st.session_state.db)
                    st.success("Διαγράφηκε!")
                    st.rerun()

    if sched_list:
        rows_sc_list = []
        for s in sched_list:
            st_val = s.get("status", "Ιδέα")
            st_color = {"Published": "#10b981", "Ready": "#38bdf8", "Editing": "#facc15", "Filming": "#a855f7", "Script": "#60a5fa"}.get(st_val, "#f43f5e")
            st_badge = f'<span style="background:{st_color}25; color:{st_color}; border:1px solid {st_color}50; padding:3px 10px; border-radius:12px; font-weight:800;">{html.escape(st_val)}</span>'

            row_sc = (
                f'<tr>'
                f'<td style="font-weight:700; color:#38bdf8;">{html.escape(str(s.get("date", "—")))}</td>'
                f'<td style="text-align:center;">{html.escape(str(s.get("time", "—")))}</td>'
                f'<td style="text-align:center; font-weight:700;">{html.escape(str(s.get("platform", "—")))}</td>'
                f'<td style="font-weight:700; color:#ffffff;">{html.escape(str(s.get("title", "—")))}</td>'
                f'<td style="text-align:center;">{st_badge}</td>'
                f'</tr>'
            )
            rows_sc_list.append(row_sc)

        table_sc_html = (
            '<div class="data-table-container"><table class="custom-table"><thead><tr>'
            '<th style="text-align:left;">ΗΜΕΡΟΜΗΝΙΑ</th><th style="text-align:center;">ΩΡΑ</th>'
            '<th style="text-align:center;">ΠΛΑΤΦΟΡΜΑ</th><th style="text-align:left;">ΤΙΤΛΟΣ ΒΙΝΤΕΟ</th><th style="text-align:center;">STATUS</th>'
            '</tr></thead><tbody>' + "".join(rows_sc_list) + '</tbody></table></div>'
        )
        st.markdown(table_sc_html, unsafe_allow_html=True)
    else:
        st.markdown("<div style='text-align: center; color: #38bdf8; font-weight:800; padding: 40px 0;'>Δεν υπάρχουν προγραμματισμένα βίντεο. Προσθέστε ένα παραπάνω!</div>", unsafe_allow_html=True)

# ------------------------------------------
# 7. GREEK COMPETITORS
# ------------------------------------------
with tabs[6]:
    comps = st.session_state.db.get("competitors_gr", [])
    st.markdown(f"<h3 style='color:#38bdf8; font-weight:800;'>🇬🇷 Έλληνες Competitors ({len(comps)} Κανάλια)</h3>", unsafe_allow_html=True)

    col_btn1, col_btn2 = st.columns([1.4, 3.6])
    with col_btn1:
        if st.button("🔄 Ανανέωση Όλων (Sync API)", key="sync_gr_btn", use_container_width=True):
            with st.spinner("⏳ Συγχρονισμός καναλιών..."):
                ids = []
                for c in comps:
                    cid = c.get("resolvedId") or resolve_handle(YOUTUBE_API_KEY, c["handle"])
                    c["resolvedId"] = cid
                    if cid:
                        ids.append(cid)

                my_c = st.session_state.db["my_channel"]
                my_id = my_c.get("resolvedId") or resolve_handle(YOUTUBE_API_KEY, my_c["handle"])
                my_c["resolvedId"] = my_id
                if my_id:
                    ids.append(my_id)

                stats_map = fetch_channel_stats(YOUTUBE_API_KEY, ids)
                now_iso = datetime.date.today().isoformat()

                for c in comps:
                    cid = c.get("resolvedId")
                    if cid and cid in stats_map:
                        prev_subs = c.get("subs", 0)
                        c.update(stats_map[cid])
                        curr_subs = c.get("subs", 0)
                        c.setdefault("history", [])
                        if prev_subs > 0:
                            c["growth"] = round(((curr_subs - prev_subs) / prev_subs) * 100, 2)
                        c["history"].append({"date": now_iso, "subs": curr_subs})

                if my_id and my_id in stats_map:
                    my_c.update(stats_map[my_id])

                save_data(st.session_state.db)
                st.success("✅ Όλα τα κανάλια ανανεώθηκαν και αποθηκεύτηκαν!")
                st.rerun()

    col_add, col_edit, col_del = st.columns(3)
    with col_add:
        with st.expander("➕ Προσθήκη Νέου Καναλιού"):
            with st.form("add_comp_gr", clear_on_submit=True):
                c_name = st.text_input("Όνομα Καναλιού")
                c_handle = st.text_input("@handle ή Channel ID (UC...)")
                if st.form_submit_button("➕ Προσθήκη"):
                    if c_name and c_handle:
                        st.session_state.db["competitors_gr"].append({"name": c_name, "handle": c_handle, **blank_stats()})
                        save_data(st.session_state.db)
                        st.rerun()

    with col_edit:
        with st.expander("✏️ Επεξεργασία Καναλιού"):
            comp_names = [c["name"] for c in comps]
            if comp_names:
                selected_edit = st.selectbox("Επιλέξτε κανάλι:", comp_names, key="sel_edit_gr")
                target_comp = next((c for c in comps if c["name"] == selected_edit), None)
                if target_comp:
                    with st.form("edit_comp_gr_form"):
                        new_name = st.text_input("Όνομα", value=target_comp.get("name", ""))
                        new_handle = st.text_input("@handle ή UC ID", value=target_comp.get("handle", ""))
                        if st.form_submit_button("💾 Αποθήκευση Αλλαγών"):
                            if new_handle != target_comp.get("handle"):
                                target_comp["resolvedId"] = ""
                                target_comp["uploadsPlaylistId"] = ""
                            target_comp["name"] = new_name
                            target_comp["handle"] = new_handle
                            save_data(st.session_state.db)
                            st.success("Οι αλλαγές αποθηκεύτηκαν!")
                            st.rerun()

    with col_del:
        with st.expander("🗑️ Διαγραφή Καναλιού"):
            comp_names = [c["name"] for c in comps]
            if comp_names:
                selected_del = st.selectbox("Επιλέξτε κανάλι για διαγραφή:", comp_names, key="sel_del_gr")
                if st.button("🗑️ Διαγραφή Επιλεγμένου", key="btn_del_gr", type="primary"):
                    st.session_state.db["competitors_gr"] = [c for c in comps if c["name"] != selected_del]
                    save_data(st.session_state.db)
                    st.success(f"Το κανάλι '{selected_del}' διαγράφηκε!")
                    st.rerun()

    col_sort1, col_sort2, _ = st.columns([2, 1.8, 1.5])
    with col_sort1:
        sort_by_gr = st.selectbox("📊 Ταξινόμηση κατά:", ["Subscribers", "Total Views", "Videos", "Avg Views", "Views/Sub", "Efficiency", "Growth", "Όνομα (Α-Ω)"], key="sort_by_gr")
    with col_sort2:
        sort_dir_gr = st.radio("Σειρά:", ["Φθίνουσα ⬇️", "Αύξουσα ⬆️"], horizontal=True, key="sort_dir_gr")

    sorted_comps = sort_channels(comps, sort_by_gr, sort_dir_gr)

    rows_list = []
    for c in sorted_comps:
        is_my = "tsouros" in c["name"].lower()
        row_cls = "my-row" if is_my else ""
        badge = '<span class="badge-you">Εσύ</span>' if is_my else ""
        growth = c.get("growth", 0.0)
        growth_html = f'<span class="growth-up">+{growth}%</span>' if growth > 0 else (f'<span class="growth-down">{growth}%</span>' if growth < 0 else '<span class="growth-flat">0%</span>')

        vids = c.get("latest_videos", [])
        if vids:
            newest_v = vids[0]
            new_tag = '<span style="background:#ef4444; color:#fff; padding:1px 6px; border-radius:6px; font-size:0.7rem; font-weight:800; margin-right:5px;">🆕</span>' if newest_v.get("is_new") else ""
            short_t = html.escape(newest_v.get("title", "")[:34]) + ("..." if len(newest_v.get("title", "")) > 34 else "")
            yt_link = f"https://www.youtube.com/watch?v={newest_v['videoId']}"
            last_vid_html = f'{new_tag}<a href="{yt_link}" target="_blank" style="color:#38bdf8; text-decoration:none; font-weight:700;">{short_t}</a><br><small style="color:#94a3b8;">{time_ago_gr(newest_v.get("publishedAt"))} • {fmt(newest_v.get("views", 0))} views</small>'
        else:
            last_vid_html = '<span style="color:#64748b;">—</span>'

        row = (
            f'<tr class="{row_cls}">'
            f'<td style="font-weight:700;">{html.escape(c["name"])} {badge}</td>'
            f'<td style="text-align:right; font-weight:800; color:#ffffff;">{fmt(c.get("subs", 0))}</td>'
            f'<td style="text-align:right;">{fmt(c.get("totalViews", 0))}</td>'
            f'<td style="text-align:right;">{fmt(c.get("videos", 0))}</td>'
            f'<td style="text-align:right;">{fmt(c.get("avgViews", 0))}</td>'
            f'<td style="text-align:right;">{c.get("viewsPerSub", 0.0)}</td>'
            f'<td style="text-align:right;">{c.get("efficiency", 0.0)}</td>'
            f'<td style="text-align:center;">{growth_html}</td>'
            f'<td style="min-width:210px;">{last_vid_html}</td>'
            f'</tr>'
        )
        rows_list.append(row)

    table_html = (
        '<div class="data-table-container"><table class="custom-table"><thead><tr>'
        '<th style="text-align:left;">CHANNEL</th><th style="text-align:right;">SUBSCRIBERS</th>'
        '<th style="text-align:right;">TOTAL VIEWS</th><th style="text-align:right;">VIDEOS</th>'
        '<th style="text-align:right;">AVG VIEWS</th><th style="text-align:right;">VIEWS/SUB</th>'
        '<th style="text-align:right;">EFFICIENCY</th><th style="text-align:center;">GROWTH</th>'
        '<th style="text-align:left;">ΤΕΛΕΥΤΑΙΟ UPLOAD</th>'
        '</tr></thead><tbody>' + "".join(rows_list) + '</tbody></table></div>'
    )
    st.markdown(table_html, unsafe_allow_html=True)

# ------------------------------------------
# 8. INTL COMPETITORS
# ------------------------------------------
with tabs[7]:
    comps_intl = st.session_state.db.get("competitors_intl", [])
    st.markdown(f"<h3 style='color:#38bdf8; font-weight:800;'>🌐 Ξένοι Competitors ({len(comps_intl)} Κανάλια)</h3>", unsafe_allow_html=True)

    col_ibtn1, col_ibtn2 = st.columns([1.4, 3.6])
    with col_ibtn1:
        if st.button("🔄 Ανανέωση Όλων (Sync API)", key="sync_intl_btn", use_container_width=True):
            with st.spinner("⏳ Συγχρονισμός ξένων καναλιών..."):
                ids = []
                for c in comps_intl:
                    cid = c.get("resolvedId") or resolve_handle(YOUTUBE_API_KEY, c["handle"])
                    c["resolvedId"] = cid
                    if cid:
                        ids.append(cid)

                stats_map = fetch_channel_stats(YOUTUBE_API_KEY, ids)
                for c in comps_intl:
                    cid = c.get("resolvedId")
                    if cid and cid in stats_map:
                        prev_subs = c.get("subs", 0)
                        c.update(stats_map[cid])
                        curr_subs = c.get("subs", 0)
                        if prev_subs > 0:
                            c["growth"] = round(((curr_subs - prev_subs) / prev_subs) * 100, 2)

                save_data(st.session_state.db)
                st.success("✅ Όλοι οι ξένοι competitors ανανεώθηκαν!")
                st.rerun()

    col_iadd, col_iedit, col_idel = st.columns(3)
    with col_iadd:
        with st.expander("➕ Προσθήκη Ξένου Καναλιού"):
            with st.form("add_comp_intl", clear_on_submit=True):
                ci_name = st.text_input("Όνομα Καναλιού")
                ci_country = st.text_input("Χώρα (π.χ. USA, Japan)")
                ci_handle = st.text_input("@handle ή Channel ID")
                if st.form_submit_button("➕ Προσθήκη"):
                    if ci_name and ci_handle:
                        st.session_state.db["competitors_intl"].append({"name": ci_name, "country": ci_country, "handle": ci_handle, **blank_stats()})
                        save_data(st.session_state.db)
                        st.rerun()

    with col_iedit:
        with st.expander("✏️ Επεξεργασία Ξένου Καναλιού"):
            comp_intl_names = [c["name"] for c in comps_intl]
            if comp_intl_names:
                selected_iedit = st.selectbox("Επιλέξτε κανάλι:", comp_intl_names, key="sel_iedit")
                target_icomp = next((c for c in comps_intl if c["name"] == selected_iedit), None)
                if target_icomp:
                    with st.form("edit_comp_intl_form"):
                        new_iname = st.text_input("Όνομα", value=target_icomp.get("name", ""))
                        new_icountry = st.text_input("Χώρα", value=target_icomp.get("country", ""))
                        new_ihandle = st.text_input("@handle ή Channel ID", value=target_icomp.get("handle", ""))
                        if st.form_submit_button("💾 Αποθήκευση Αλλαγών"):
                            if new_ihandle != target_icomp.get("handle"):
                                target_icomp["resolvedId"] = ""
                                target_icomp["uploadsPlaylistId"] = ""
                            target_icomp["name"] = new_iname
                            target_icomp["country"] = new_icountry
                            target_icomp["handle"] = new_ihandle
                            save_data(st.session_state.db)
                            st.success("Οι αλλαγές αποθηκεύτηκαν!")
                            st.rerun()

    with col_idel:
        with st.expander("🗑️ Διαγραφή Ξένου Καναλιού"):
            comp_intl_names = [c["name"] for c in comps_intl]
            if comp_intl_names:
                selected_del_intl = st.selectbox("Επιλέξτε κανάλι για διαγραφή:", comp_intl_names, key="sel_del_intl")
                if st.button("🗑️ Διαγραφή Επιλεγμένου", key="btn_del_intl", type="primary"):
                    st.session_state.db["competitors_intl"] = [c for c in comps_intl if c["name"] != selected_del_intl]
                    save_data(st.session_state.db)
                    st.success(f"Το κανάλι '{selected_del_intl}' διαγράφηκε!")
                    st.rerun()

    col_isort1, col_isort2, _ = st.columns([2, 1.8, 1.5])
    with col_isort1:
        sort_by_intl = st.selectbox("📊 Ταξινόμηση κατά:", ["Subscribers", "Total Views", "Videos", "Avg Views", "Views/Sub", "Efficiency", "Growth", "Όνομα (Α-Ω)"], key="sort_by_intl")
    with col_isort2:
        sort_dir_intl = st.radio("Σειρά:", ["Φθίνουσα ⬇️", "Αύξουσα ⬆️"], horizontal=True, key="sort_dir_intl")

    sorted_intl = sort_channels(comps_intl, sort_by_intl, sort_dir_intl)

    rows_intl_list = []
    for c in sorted_intl:
        growth = c.get("growth", 0.0)
        growth_html = f'<span class="growth-up">+{growth}%</span>' if growth > 0 else (f'<span class="growth-down">{growth}%</span>' if growth < 0 else '<span class="growth-flat">0%</span>')

        vids = c.get("latest_videos", [])
        if vids:
            newest_v = vids[0]
            new_tag = '<span style="background:#ef4444; color:#fff; padding:1px 6px; border-radius:6px; font-size:0.7rem; font-weight:800; margin-right:5px;">🆕</span>' if newest_v.get("is_new") else ""
            short_t = html.escape(newest_v.get("title", "")[:34]) + ("..." if len(newest_v.get("title", "")) > 34 else "")
            yt_link = f"https://www.youtube.com/watch?v={newest_v['videoId']}"
            last_vid_html = f'{new_tag}<a href="{yt_link}" target="_blank" style="color:#38bdf8; text-decoration:none; font-weight:700;">{short_t}</a><br><small style="color:#94a3b8;">{time_ago_gr(newest_v.get("publishedAt"))} • {fmt(newest_v.get("views", 0))} views</small>'
        else:
            last_vid_html = '<span style="color:#64748b;">—</span>'

        row_intl = (
            f'<tr>'
            f'<td style="font-weight:700;">{html.escape(c["name"])}</td><td>{html.escape(str(c.get("country", "—")))}</td>'
            f'<td style="text-align:right; font-weight:800; color:#ffffff;">{fmt(c.get("subs", 0))}</td>'
            f'<td style="text-align:right;">{fmt(c.get("totalViews", 0))}</td>'
            f'<td style="text-align:right;">{fmt(c.get("videos", 0))}</td>'
            f'<td style="text-align:right;">{fmt(c.get("avgViews", 0))}</td>'
            f'<td style="text-align:right;">{c.get("viewsPerSub", 0.0)}</td>'
            f'<td style="text-align:right;">{c.get("efficiency", 0.0)}</td>'
            f'<td style="text-align:center;">{growth_html}</td>'
            f'<td style="min-width:210px;">{last_vid_html}</td>'
            f'</tr>'
        )
        rows_intl_list.append(row_intl)

    table_intl_html = (
        '<div class="data-table-container"><table class="custom-table"><thead><tr>'
        '<th style="text-align:left;">CHANNEL</th><th style="text-align:left;">ΧΩΡΑ</th>'
        '<th style="text-align:right;">SUBSCRIBERS</th><th style="text-align:right;">TOTAL VIEWS</th>'
        '<th style="text-align:right;">VIDEOS</th><th style="text-align:right;">AVG VIEWS</th>'
        '<th style="text-align:right;">VIEWS/SUB</th><th style="text-align:right;">EFFICIENCY</th>'
        '<th style="text-align:center;">GROWTH</th><th style="text-align:left;">ΤΕΛΕΥΤΑΙΟ UPLOAD</th>'
        '</tr></thead><tbody>' + "".join(rows_intl_list) + '</tbody></table></div>'
    )
    st.markdown(table_intl_html, unsafe_allow_html=True)

# ------------------------------------------
# 9. ANALYTICS & VIDEO HISTORY
# ------------------------------------------
with tabs[8]:
    st.markdown("<h3 style='color:#38bdf8; font-weight:800;'>📈 Analytics & Video History</h3>", unsafe_allow_html=True)
    analytics_list = st.session_state.db.get("analytics", [])
    my_ch_obj = st.session_state.db.get("my_channel", {})
    oauth_refresh = st.session_state.db.get("google_refresh_token")
    oauth_client_cfg = get_oauth_client_config(st.session_state.db)

    col_sync_main, col_sync_src, col_sync_oauth = st.columns([1.4, 1.4, 1.6])
    with col_sync_main:
        if st.button("🔄 Sync Όλων των Βίντεο & Stats (Auto)", key="btn_sync_all_my_vids", use_container_width=True):
            try:
                with st.spinner("⏳ Βήμα 1-3: Ανάκτηση όλων των βίντεο από το YouTube..."):
                    fetched_vids, pages_n = fetch_all_my_videos_3step(YOUTUBE_API_KEY, my_ch_obj)

                analytics_map = {}
                if oauth_refresh and oauth_client_cfg and GOOGLE_AUTH_AVAILABLE:
                    with st.spinner("📊 Βήμα 4: Ανάκτηση Engaged Views, Watch Time, Retention & AVD (OAuth)..."):
                        try:
                            creds = build_oauth_credentials(oauth_client_cfg, oauth_refresh)
                            if creds:
                                all_ids = [v["videoId"] for v in fetched_vids]
                                analytics_map = fetch_youtube_analytics_for_videos(creds, all_ids)
                        except Exception as oe:
                            st.warning(f"⚠️ Το Data API ολοκληρώθηκε, αλλά το OAuth Analytics έδωσε σφάλμα: {oe}")

                added_n, updated_n = merge_synced_videos_into_analytics(st.session_state.db, fetched_vids, analytics_map)
                save_data(st.session_state.db)
                extra_msg = f" + Engaged Views για {len(analytics_map)} βίντεο!" if analytics_map else " (συνδέστε OAuth για Engaged Views & Retention)."
                st.success(f"✅ Συγχρονίστηκαν {len(fetched_vids)} βίντεο ({added_n} νέα, {updated_n} ενημερώθηκαν) σε {pages_n} σελίδες!{extra_msg}")
                st.rerun()
            except Exception as e:
                st.error(f"❌ Σφάλμα συγχρονισμού: {e}")

    with col_sync_src:
        if st.button("📡 Sync Πηγών Επισκεψιμότητας (OAuth)", key="btn_sync_traffic_sources", use_container_width=True):
            if not (oauth_refresh and oauth_client_cfg and GOOGLE_AUTH_AVAILABLE):
                st.warning("⚠️ Πρέπει να είναι συνδεδεμένο το YouTube Analytics OAuth δίπλα.")
            elif not analytics_list:
                st.warning("⚠️ Πάτα πρώτα το 'Sync Όλων των Βίντεο' για να φορτώσουν τα βίντεο.")
            else:
                try:
                    creds = build_oauth_credentials(oauth_client_cfg, oauth_refresh)
                    pbar = st.progress(0.0, text="📡 Έναρξη ανάκτησης πηγών...")
                    cnt = fetch_traffic_sources_for_videos(creds, analytics_list, progress_bar=pbar)
                    pbar.empty()
                    save_data(st.session_state.db)
                    st.success(f"✅ Ενημερώθηκαν αυτόματα οι Top 3 Πηγές (ώρες & %) για {cnt} βίντεο!")
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Σφάλμα ανάκτησης πηγών: {e}")

    with col_sync_oauth:
        oauth_status_lbl = "🟢 OAuth Συνδεδεμένο (Ενεργό)" if (oauth_refresh and oauth_client_cfg) else "🔐 Σύνδεση OAuth (Engaged Views & Πηγές)"
        with st.expander(oauth_status_lbl):
            if not GOOGLE_AUTH_AVAILABLE:
                st.warning("Προσθέστε `google-auth-oauthlib` και `google-api-python-client` στο `requirements.txt`.")
            else:
                st.caption("Τα **Engaged Views**, Watch Time, Retention, AVD & Πηγές Επισκεψιμότητας παρέχονται δωρεάν από το YouTube Analytics API μέσω OAuth.")
                up_secret = st.file_uploader("Ανέβασε το `client_secret.json`:", type=["json"], key="oauth_secret_uploader")
                if up_secret is not None:
                    try:
                        parsed_sec = json.load(up_secret)
                        st.session_state.db["client_secret_dict"] = parsed_sec
                        save_data(st.session_state.db)
                        oauth_client_cfg = parsed_sec
                        st.success("✅ Το client_secret αποθηκεύτηκε!")
                    except Exception as e:
                        st.error(f"Μη έγκυρο JSON: {e}")

                if oauth_client_cfg:
                    try:
                        chars = string.ascii_letters + string.digits
                        verifier = "".join(secrets.choice(chars) for _ in range(64))
                        flow = Flow.from_client_config(
                            oauth_client_cfg,
                            scopes=ANALYTICS_SCOPES,
                            redirect_uri=APP_REDIRECT_URI,
                            autogenerate_code_verifier=False
                        )
                        flow.code_verifier = verifier
                        auth_url, _ = flow.authorization_url(
                            access_type="offline",
                            include_granted_scopes="true",
                            prompt="consent",
                            state=verifier
                        )
                        st.link_button("🔗 Εξουσιοδότηση Καναλιού στο Google ↗", auth_url, use_container_width=True)
                        st.caption(f"Redirect URI στο Google Console: `{APP_REDIRECT_URI}`")
                    except Exception as e:
                        st.error(f"Σφάλμα δημιουργίας OAuth συνδέσμου: {e}")

                if oauth_refresh:
                    if st.button("🔌 Αποσύνδεση OAuth", key="btn_disconnect_oauth"):
                        st.session_state.db["google_refresh_token"] = None
                        save_data(st.session_state.db)
                        st.rerun()

    with st.expander("📥 Import CTR (%) & Μοναδικών Θεατών (CSV ή ZIP από YouTube Studio)"):
        st.markdown(
            "1. Στο **YouTube Studio** πήγαινε **Analytics $\\rightarrow$ Σύνθετη λειτουργία**.<br>"
            "2. Σιγουρέψου ότι στον πίνακα φαίνονται οι στήλες **Αναλογία κλικ προς αριθμό εμφανίσεων μικρογραφίας** και/ή **Μοναδικοί θεατές**.<br>"
            "3. Πάτα **Εξαγωγή (CSV)** πάνω δεξιά και ρίξε εδώ το `.zip` (ή το `.csv`).",
            unsafe_allow_html=True
        )
        studio_file = st.file_uploader("⬆️ Ανέβασε CSV ή ZIP από YouTube Studio:", type=["csv", "zip"], key="yt_studio_csv_up")
        if studio_file is not None:
            if st.button("✅ Εφαρμογή CTR & Μον. Θεατών στα Βίντεο", key="btn_apply_studio_csv", use_container_width=True):
                try:
                    matched_n, has_ctr, has_uniq = import_yt_studio_csv_or_zip(studio_file, st.session_state.db)
                    save_data(st.session_state.db)
                    cols_msg = []
                    if has_ctr: cols_msg.append("CTR (%)")
                    if has_uniq: cols_msg.append("Μοναδικοί Θεατές")
                    st.success(f"✅ Ενημερώθηκαν {' & '.join(cols_msg)} για **{matched_n}** βίντεο!")
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Σφάλμα Import: {e}")

    col_a_add, col_a_edit, col_a_del = st.columns(3)
    with col_a_add:
        with st.expander("➕ Καταγραφή Νέου Βίντεο"):
            with st.form("an_form_add", clear_on_submit=True):
                a_c1, a_c2, a_c3 = st.columns(3)
                with a_c1:
                    t = st.text_input("Τίτλος Βίντεο")
                    typ = st.selectbox("Τύπος Βίντεο", ["Long-form (16:9)", "Shorts (9:16)"])
                    u_date = st.date_input("📅 Ημερομηνία Δημοσίευσης", datetime.date.today(), key="an_u_date")
                    views = st.number_input("👁️ Προβολές (Views)", min_value=0, step=100)
                    engaged_v = st.number_input("🎯 Engaged Views", min_value=0, step=100)
                    unique_viewers = st.number_input("👥 Μοναδικοί Θεατές", min_value=0, step=50)

                with a_c2:
                    ctr = st.number_input("CTR (%)", min_value=0.0, max_value=100.0, step=0.1)
                    ret = st.number_input("Retention / Avg Viewed (%)", min_value=0.0, max_value=100.0, step=0.1)
                    avd = st.text_input("⏱️ Μέση Διάρκεια (AVD)", placeholder="π.χ. 03:45")
                    new_subs = st.number_input("➕ New Subs", step=1)
                    wt = st.number_input("Συνολικό Watch Time (Ώρες)", min_value=0.0, step=0.1)

                with a_c3:
                    likes = st.number_input("👍 YT Likes", min_value=0, step=10)
                    comments = st.number_input("💬 YT Comments", min_value=0, step=5)
                    d_links = st.number_input("🔗 Desc Link Count", min_value=0, step=1)
                    d_words = st.number_input("📝 Desc Word Count", min_value=0, step=10)

                    st.markdown("<p style='color:#38bdf8; font-weight:800; margin-bottom:2px;'>📊 Πηγές Επισκεψιμότητας & Ώρες</p>", unsafe_allow_html=True)
                    src_1 = st.selectbox("1η Κύρια Πηγή:", ["— Καμία —"] + TRAFFIC_SOURCE_OPTIONS, key="an_src1")
                    hours_1 = st.number_input("Ώρες 1ης Πηγής (h)", min_value=0.0, step=0.1, key="an_h1")
                    src_2 = st.selectbox("2η Πηγή (προαιρετικά):", ["— Καμία —"] + TRAFFIC_SOURCE_OPTIONS, key="an_src2")
                    hours_2 = st.number_input("Ώρες 2ης Πηγής (h)", min_value=0.0, step=0.1, key="an_h2")

                if st.form_submit_button("➕ Αποθήκευση Βίντεο", use_container_width=True):
                    if t:
                        sources_list = []
                        if wt > 0:
                            if src_1 != "— Καμία —" and hours_1 > 0:
                                sources_list.append(f"{src_1}: {hours_1}h ({round((hours_1 / wt) * 100, 1)}%)")
                            elif src_1 != "— Καμία —":
                                sources_list.append(src_1)
                            if src_2 != "— Καμία —" and hours_2 > 0:
                                sources_list.append(f"{src_2}: {hours_2}h ({round((hours_2 / wt) * 100, 1)}%)")
                            elif src_2 != "— Καμία —":
                                sources_list.append(src_2)
                        else:
                            if src_1 != "— Καμία —":
                                sources_list.append(src_1)
                            if src_2 != "— Καμία —":
                                sources_list.append(src_2)

                        sources_str = ", ".join(sources_list) if sources_list else "—"
                        st.session_state.db.setdefault("analytics", []).append({
                            "id": str(datetime.datetime.now().timestamp()), "title": t, "type": typ,
                            "upload_date": str(u_date), "views": int(views), "engaged_views": int(engaged_v),
                            "unique_viewers": int(unique_viewers),
                            "ctr": float(ctr), "retention": float(ret), "avd": avd or "—", "new_subs": int(new_subs),
                            "likes": int(likes), "comments": int(comments), "desc_links": int(d_links),
                            "desc_words": int(d_words), "watchTime": float(wt), "sources": sources_str,
                            "date": str(datetime.date.today())
                        })
                        save_data(st.session_state.db)
                        st.success("✅ Τα αναλυτικά στατιστικά του βίντεο αποθηκεύτηκαν!")
                        st.rerun()

    with col_a_edit:
        with st.expander("✏️ Επεξεργασία Βίντεο"):
            if analytics_list:
                an_titles = [a.get("title", "Βίντεο") for a in analytics_list]
                selected_a_edit = st.selectbox("Επιλέξτε βίντεο:", an_titles, key="sel_a_edit")
                target_an = next((a for a in analytics_list if a.get("title") == selected_a_edit), None)
                if target_an:
                    with st.form("edit_an_form"):
                        e_title = st.text_input("Τίτλος", value=target_an.get("title", ""))
                        e_views = st.number_input("Προβολές", value=int(target_an.get("views", 0)), step=100)
                        e_eng = st.number_input("Engaged Views", value=int(target_an.get("engaged_views", 0)), step=100)
                        e_uniq = st.number_input("Μοναδικοί Θεατές", value=int(target_an.get("unique_viewers", 0)), step=50)
                        e_ctr = st.number_input("CTR (%)", value=float(target_an.get("ctr", 0.0)), step=0.1)
                        e_ret = st.number_input("Retention (%)", value=float(target_an.get("retention", 0.0)), step=0.1)
                        e_avd = st.text_input("AVD", value=str(target_an.get("avd", "")))
                        e_subs = st.number_input("New Subs", value=int(target_an.get("new_subs", 0)), step=1)
                        e_likes = st.number_input("YT Likes", value=int(target_an.get("likes", 0)), step=10)
                        e_comm = st.number_input("YT Comments", value=int(target_an.get("comments", 0)), step=5)
                        e_dlinks = st.number_input("Desc Links", value=int(target_an.get("desc_links", 0)), step=1)
                        e_dwords = st.number_input("Desc Words", value=int(target_an.get("desc_words", 0)), step=10)
                        e_wt = st.number_input("Watch Time (h)", value=float(target_an.get("watchTime", 0.0)), step=0.1)
                        if st.form_submit_button("💾 Αποθήκευση Αλλαγών"):
                            target_an["title"] = e_title
                            target_an["views"] = int(e_views)
                            target_an["engaged_views"] = int(e_eng)
                            target_an["unique_viewers"] = int(e_uniq)
                            target_an["ctr"] = float(e_ctr)
                            target_an["retention"] = float(e_ret)
                            target_an["avd"] = e_avd
                            target_an["new_subs"] = int(e_subs)
                            target_an["likes"] = int(e_likes)
                            target_an["comments"] = int(e_comm)
                            target_an["desc_links"] = int(e_dlinks)
                            target_an["desc_words"] = int(e_dwords)
                            target_an["watchTime"] = float(e_wt)
                            save_data(st.session_state.db)
                            st.success("Οι αλλαγές αποθηκεύτηκαν!")
                            st.rerun()

    with col_a_del:
        with st.expander("🗑️ Διαγραφή Εγγραφής"):
            if analytics_list:
                an_titles = [a.get("title", "Βίντεο") for a in analytics_list]
                selected_an_del = st.selectbox("Επιλέξτε βίντεο:", an_titles, key="sel_del_an")
                if st.button("🗑️ Διαγραφή Επιλεγμένου", key="btn_del_an", type="primary"):
                    st.session_state.db["analytics"] = [a for a in analytics_list if a.get("title") != selected_an_del]
                    save_data(st.session_state.db)
                    st.success("Η εγγραφή διαγράφηκε!")
                    st.rerun()

    col_fil, col_asort1, col_asort2 = st.columns([1.5, 2, 1.5])
    with col_fil:
        filter_type = st.selectbox("🎬 Φίλτρο Τύπου:", ["Όλα τα Βίντεο", "Long-form (16:9)", "Shorts (9:16)"], key="an_filter_type")
    with col_asort1:
        sort_by_an = st.selectbox("📊 Ταξινόμηση κατά:", ["Ημερομηνία Δημοσίευσης", "Προβολές (Views)", "Engaged Views", "Watch Time", "Likes", "Σχόλια", "CTR (%)", "Retention (%)", "New Subs", "Μοναδικοί Θεατές", "Τίτλος (Α-Ω)"], key="sort_by_an")
    with col_asort2:
        sort_dir_an = st.radio("Σειρά:", ["Φθίνουσα ⬇️", "Αύξουσα ⬆️"], horizontal=True, key="sort_dir_an")

    filtered_analytics = list(analytics_list)
    if filter_type == "Long-form (16:9)":
        filtered_analytics = [a for a in filtered_analytics if "Long" in a.get("type", "")]
    elif filter_type == "Shorts (9:16)":
        filtered_analytics = [a for a in filtered_analytics if "Shorts" in a.get("type", "")]

    is_a_desc = "Φθίνουσα" in sort_dir_an
    if "Προβολές" in sort_by_an: sorted_analytics = sorted(filtered_analytics, key=lambda x: x.get("views", 0), reverse=is_a_desc)
    elif "Engaged" in sort_by_an: sorted_analytics = sorted(filtered_analytics, key=lambda x: x.get("engaged_views", 0), reverse=is_a_desc)
    elif "Watch Time" in sort_by_an: sorted_analytics = sorted(filtered_analytics, key=lambda x: x.get("watchTime", 0.0), reverse=is_a_desc)
    elif "Likes" in sort_by_an: sorted_analytics = sorted(filtered_analytics, key=lambda x: x.get("likes", 0), reverse=is_a_desc)
    elif "Σχόλια" in sort_by_an: sorted_analytics = sorted(filtered_analytics, key=lambda x: x.get("comments", 0), reverse=is_a_desc)
    elif "CTR" in sort_by_an: sorted_analytics = sorted(filtered_analytics, key=lambda x: x.get("ctr", 0.0), reverse=is_a_desc)
    elif "Retention" in sort_by_an: sorted_analytics = sorted(filtered_analytics, key=lambda x: x.get("retention", 0.0), reverse=is_a_desc)
    elif "New Subs" in sort_by_an: sorted_analytics = sorted(filtered_analytics, key=lambda x: x.get("new_subs", 0), reverse=is_a_desc)
    elif "Μοναδικοί" in sort_by_an: sorted_analytics = sorted(filtered_analytics, key=lambda x: x.get("unique_viewers", 0), reverse=is_a_desc)
    elif "Ημερομηνία" in sort_by_an: sorted_analytics = sorted(filtered_analytics, key=lambda x: str(x.get("upload_date", "")), reverse=is_a_desc)
    elif "Τίτλος" in sort_by_an: sorted_analytics = sorted(filtered_analytics, key=lambda x: x.get("title", "").lower(), reverse=not is_a_desc)
    else: sorted_analytics = filtered_analytics

    if sorted_analytics:
        rows_an_list = []
        for a in sorted_analytics:
            typ_label = a.get("type", "Long-form")
            typ_badge = '<span style="background:rgba(244,63,94,0.25); color:#f43f5e; border:1px solid rgba(244,63,94,0.4); padding:4px 12px; border-radius:12px; font-weight:800; white-space:nowrap; display:inline-block; min-width:95px; text-align:center;">Shorts</span>' if "Shorts" in typ_label else '<span style="background:rgba(59,130,246,0.25); color:#60a5fa; border:1px solid rgba(59,130,246,0.4); padding:4px 12px; border-radius:12px; font-weight:800; white-space:nowrap; display:inline-block; min-width:95px; text-align:center;">Long-form</span>'
            ctr_val = a.get("ctr", 0.0)
            ctr_badge = f'<span style="background:rgba(16,185,129,0.2); color:#10b981; padding:3px 8px; border-radius:8px; font-weight:800; white-space:nowrap;">{ctr_val}%</span>' if ctr_val >= 5.0 else f'<span style="background:rgba(234,179,8,0.2); color:#fde047; padding:3px 8px; border-radius:8px; font-weight:800; white-space:nowrap;">{ctr_val}%</span>'
            ret_val = a.get("retention", 0.0)
            ret_badge = f'<span style="background:rgba(16,185,129,0.2); color:#10b981; padding:3px 8px; border-radius:8px; font-weight:800; white-space:nowrap;">{ret_val}%</span>' if ret_val >= 40.0 else f'<span style="background:rgba(234,179,8,0.2); color:#fde047; padding:3px 8px; border-radius:8px; font-weight:800; white-space:nowrap;">{ret_val}%</span>'
            subs_count = a.get("new_subs", 0)
            subs_badge = f'<span style="background:rgba(16,185,129,0.2); color:#10b981; padding:3px 8px; border-radius:8px; font-weight:800; white-space:nowrap;">+{subs_count}</span>' if subs_count > 0 else f'<span style="color:#94a3b8; white-space:nowrap;">{subs_count}</span>'
            src_str = a.get("sources", "—")
            src_html = '<div style="display:flex; flex-direction:column; gap:4px; align-items:flex-start;">' + "".join([f'<span class="source-badge">{html.escape(p)}</span>' for p in [s.strip() for s in src_str.split(",") if s.strip()]]) + '</div>' if src_str != "—" else '<span style="color:#94a3b8;">—</span>'

            eng_val = a.get("engaged_views", 0)
            eng_str = fmt(eng_val) if eng_val > 0 else '<span style="color:#64748b;">—</span>'
            vid_link = f'https://www.youtube.com/watch?v={a["videoId"]}' if a.get("videoId") else ""
            title_cell = f'<a href="{vid_link}" target="_blank" style="color:#ffffff; text-decoration:none;">{html.escape(str(a.get("title", "—")))} ↗</a>' if vid_link else html.escape(str(a.get("title", "—")))

            row_an = (
                f'<tr>'
                f'<td style="font-weight:700; color:#ffffff; font-size:0.95rem; min-width:240px;">{title_cell}</td>'
                f'<td style="text-align:center; color:#cbd5e1; font-weight:700; min-width:110px; white-space:nowrap;">{html.escape(str(a.get("upload_date", "—")))}</td>'
                f'<td style="text-align:center; min-width:115px; white-space:nowrap;">{typ_badge}</td>'
                f'<td style="text-align:right; font-weight:800; color:#ffffff; min-width:95px;">{fmt(a.get("views", 0))}</td>'
                f'<td style="text-align:right; font-weight:800; color:#38bdf8; min-width:105px;">{eng_str}</td>'
                f'<td style="text-align:right; font-weight:700; color:#cbd5e1; min-width:95px;">{fmt(a.get("unique_viewers", 0))}</td>'
                f'<td style="text-align:center; min-width:85px;">{ctr_badge}</td>'
                f'<td style="text-align:center; min-width:95px;">{ret_badge}</td>'
                f'<td style="text-align:center; font-weight:700; color:#38bdf8; min-width:105px; white-space:nowrap;">{html.escape(str(a.get("avd", "—")))}</td>'
                f'<td style="text-align:center; min-width:85px;">{subs_badge}</td>'
                f'<td style="text-align:right; font-weight:700; color:#10b981; min-width:85px;">{fmt(a.get("likes", 0))}</td>'
                f'<td style="text-align:right; font-weight:700; color:#facc15; min-width:85px;">{fmt(a.get("comments", 0))}</td>'
                f'<td style="text-align:center; font-weight:700; color:#cbd5e1; min-width:85px;">{a.get("desc_links", 0)}</td>'
                f'<td style="text-align:right; font-weight:700; color:#cbd5e1; min-width:90px;">{fmt(a.get("desc_words", 0))}</td>'
                f'<td style="text-align:right; font-weight:800; color:#38bdf8; min-width:100px; white-space:nowrap;">{a.get("watchTime", 0.0)} h</td>'
                f'<td style="text-align:left; min-width:230px;">{src_html}</td>'
                f'</tr>'
            )
            rows_an_list.append(row_an)

        table_an_html = (
            '<div class="data-table-container"><table class="custom-table"><thead><tr>'
            '<th style="text-align:left;">ΤΙΤΛΟΣ ΒΙΝΤΕΟ</th><th style="text-align:center;">ΗΜΕΡΟΜΗΝΙΑ</th>'
            '<th style="text-align:center;">ΤΥΠΟΣ</th><th style="text-align:right;">ΠΡΟΒΟΛΕΣ</th>'
            '<th style="text-align:right;">ENGAGED VIEWS</th>'
            '<th style="text-align:right;">ΜΟΝ. ΘΕΑΤΕΣ</th><th style="text-align:center;">CTR (%)</th>'
            '<th style="text-align:center;">RETENTION (%)</th><th style="text-align:center;">ΜΕΣΗ ΔΙΑΡΚΕΙΑ (AVD)</th>'
            '<th style="text-align:center;">NEW SUBS</th><th style="text-align:right;">LIKES</th>'
            '<th style="text-align:right;">ΣΧΟΛΙΑ</th><th style="text-align:center;">DESC LINKS</th>'
            '<th style="text-align:right;">DESC WORDS</th><th style="text-align:right;">WATCH TIME</th>'
            '<th style="text-align:left;">ΠΗΓΕΣ (ΩΡΕΣ & %)</th></tr></thead><tbody>' + "".join(rows_an_list) + '</tbody></table></div>'
        )
        st.markdown(table_an_html, unsafe_allow_html=True)
    else:
        st.markdown("<div style='text-align: center; color: #38bdf8; font-weight:800; padding: 40px 0;'>Δεν βρέθηκαν στατιστικά βίντεο. Πάτησε <b>🔄 Sync Όλων των Βίντεο & Stats (Auto)</b> παραπάνω!</div>", unsafe_allow_html=True)

# ------------------------------------------
# 10. KEYWORDS & TAG SCORE INTELLIGENCE (IMPORT CSV + AUTO TAGS + AUTOCOMPLETE + RANK)
# ------------------------------------------
with tabs[9]:
    st.markdown("<h3 style='color:#38bdf8; font-weight:800;'>🔑 YouTube Keywords & Tag Score Intelligence</h3>", unsafe_allow_html=True)
    keywords_list = st.session_state.db.get("keywords", [])

    # --- ΓΡΗΓΟΡΗ ΕΡΕΥΝΑ + AUTOCOMPLETE ---
    col_q1, col_q2, col_q3, col_q4 = st.columns([2.3, 1.0, 1.0, 1.2])
    with col_q1:
        quick_kw = st.text_input("🔎 Γρήγορη Έρευνα Tag / Keyword:", placeholder="π.χ. Spinning για Λαβράκια...")
    with col_q2:
        st.write(""); st.write("")
        if quick_kw:
            st.link_button("🔴 YouTube Search", f"https://www.youtube.com/results?search_query={urllib.parse.quote(quick_kw)}", use_container_width=True)
        else:
            st.button("🔴 YouTube Search", disabled=True, use_container_width=True, key="yt_s_dis")
    with col_q3:
        st.write(""); st.write("")
        if quick_kw:
            st.link_button("📈 Google Trends", f"https://trends.google.com/trends/explore?q={urllib.parse.quote(quick_kw)}&geo=GR", use_container_width=True)
        else:
            st.button("📈 Google Trends", disabled=True, use_container_width=True, key="gt_dis")
    with col_q4:
        st.write(""); st.write("")
        if st.button("💡 Autocomplete", use_container_width=True, key="btn_yt_auto"):
            if quick_kw:
                sugg = fetch_youtube_autocomplete(quick_kw)
                st.session_state.kw_autocomplete_res = sugg
                if not sugg:
                    st.toast("⚠️ Δεν βρέθηκαν προτάσεις.")
            else:
                st.toast("⚠️ Γράψε πρώτα μια λέξη-κλειδί αριστερά.")

    if st.session_state.get("kw_autocomplete_res"):
        with st.expander(f"💡 Προτάσεις Αναζήτησης YouTube για '{quick_kw}' (0 Quota)", expanded=True):
            sugg_list = st.session_state.kw_autocomplete_res
            sel_sugg = st.multiselect("Επίλεξε όσα θες να αποθηκευτούν:", sugg_list, default=sugg_list[:5], key="sel_auto_sugg")
            col_au1, col_au2 = st.columns([1.5, 4])
            with col_au1:
                if st.button("➕ Αποθήκευση Επιλεγμένων", key="btn_save_sugg", use_container_width=True):
                    existing_low = {str(k.get("tag", "")).strip().lower() for k in st.session_state.db.setdefault("keywords", [])}
                    added_s = 0
                    for sg in sel_sugg:
                        if sg.strip().lower() not in existing_low:
                            st.session_state.db["keywords"].append({
                                "id": str(datetime.datetime.now().timestamp()) + f"_ac_{added_s}",
                                "tag": sg.strip(), "target": "—", "my_rank": "—", "google_rank": "—",
                                "tb_rank": "—", "monthly": 0, "score": 0, "volume": "Μέτριος",
                                "competition": "Μέτριος", "optimization": "Καλή (70-89%)",
                                "priority": "Μεσαία", "status": "Νέα", "date": str(datetime.date.today())
                            })
                            existing_low.add(sg.strip().lower())
                            added_s += 1
                    save_data(st.session_state.db)
                    st.session_state.kw_autocomplete_res = []
                    st.success(f"✅ Προστέθηκαν {added_s} νέα keywords!")
                    st.rerun()
            with col_au2:
                if st.button("✖️ Κλείσιμο Προτάσεων", key="btn_close_sugg"):
                    st.session_state.kw_autocomplete_res = []
                    st.rerun()

    # --- ΜΠΑΡΑ ΑΥΤΟΜΑΤΩΝ ΕΡΓΑΛΕΙΩΝ & IMPORT CSV ---
    col_kw_t1, col_kw_t2, col_kw_t3 = st.columns([1.6, 1.5, 1.5])
    with col_kw_t1:
        if st.button("🔄 Εισαγωγή Tags από τα Βίντεό μου", key="btn_pull_my_tags", use_container_width=True):
            try:
                with st.spinner("⏳ Ανάκτηση tags από όλα τα βίντεό σου..."):
                    add_t, upd_t = fetch_my_video_tags_into_keywords(YOUTUBE_API_KEY, st.session_state.db)
                    save_data(st.session_state.db)
                    st.success(f"✅ Εισήχθησαν {add_t} νέα tags (και ενημερώθηκαν {upd_t}) από τα βίντεό σου!")
                    st.rerun()
            except Exception as e:
                st.error(f"❌ Σφάλμα: {e}")

    with col_kw_t2:
        if st.button("🔎 Έλεγχος 🟢 YouTube Rank (Top 15)", key="btn_check_kw_rank", use_container_width=True):
            if not keywords_list:
                st.warning("⚠️ Δεν υπάρχουν keywords για έλεγχο.")
            else:
                my_cid = st.session_state.db.get("my_channel", {}).get("resolvedId") or resolve_handle(
                    YOUTUBE_API_KEY, st.session_state.db.get("my_channel", {}).get("handle", "")
                )
                if not my_cid:
                    st.error("❌ Δεν βρέθηκε το Channel ID σου.")
                else:
                    # Προτεραιότητα σε όσα δεν έχουν ακόμα YouTube Rank
                    to_check = [k for k in keywords_list if str(k.get("my_rank", "—")).strip() in ["", "—", "-"]]
                    if not to_check:
                        to_check = keywords_list
                    with st.spinner("🔎 Έλεγχος θέσης στο YouTube Search (GR)..."):
                        chk_n = check_youtube_ranks(YOUTUBE_API_KEY, my_cid, to_check)
                        save_data(st.session_state.db)
                        st.success(f"✅ Ελέγχθηκε η θέση στο YouTube για {chk_n} keywords!")
                        st.rerun()

    with col_kw_t3:
        template_csv = (
            "Tag,YouTube Rank,Google Rank,TubeBuddy #,Overall Score,Μηνιαίες Αναζητήσεις,Competition,Optimization,Target Βίντεο,Προτεραιότητα,Status\n"
            "LRF,#3,#4,#79,73,98056,Χαμηλός,Εξαιρετική (90-100%),LRF: 3 Σιλικόνες...,Υψηλή,Ολοκληρώθηκε\n"
        )
        st.download_button(
            label="⬇️ Template CSV (Excel)",
            data=template_csv.encode("utf-8-sig"),
            file_name="keywords_template.csv",
            mime="text/csv",
            use_container_width=True
        )

    # --- IMPORT CSV / ZIP EXPANDER ---
    with st.expander("📥 Import Keywords από CSV / ZIP (YouTube Studio • Google Keyword Planner • TubeBuddy / Excel)"):
        st.markdown(
            "Υποστηρίζει αυτόματα:<br>"
            "• **YouTube Studio** (*Analytics $\\rightarrow$ Σύνθετη λειτουργία $\\rightarrow$ Πηγή: Αναζήτηση YouTube $\\rightarrow$ Εξαγωγή .csv / .zip*)<br>"
            "• **Google Ads Keyword Planner** (*Download Keyword Ideas .csv* — φέρνει **Μηνιαίες Αναζητήσεις** & **Competition**)<br>"
            "• **TubeBuddy / Excel** (*με βάση το Template CSV* — φέρνει **Score, Ranks, Optimization, Target**)",
            unsafe_allow_html=True
        )
        kw_csv_file = st.file_uploader("⬆️ Ανέβασε αρχείο (.csv, .tsv ή .zip):", type=["csv", "tsv", "zip"], key="kw_csv_uploader")
        if kw_csv_file is not None:
            if st.button("✅ Εισαγωγή & Smart Merge Keywords", key="btn_import_kw_csv", use_container_width=True):
                try:
                    add_k, upd_k = import_keywords_csv_or_zip(kw_csv_file, st.session_state.db)
                    save_data(st.session_state.db)
                    st.success(f"✅ Ολοκληρώθηκε! Προστέθηκαν **{add_k}** νέα keywords & ενημερώθηκαν **{upd_k}** υπάρχοντα!")
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Σφάλμα Import CSV: {e}")

    col_k_add, col_k_edit, col_k_del = st.columns(3)
    with col_k_add:
        with st.expander("➕ Προσθήκη Νέου Tag"):
            with st.form("kw_advanced_form", clear_on_submit=True):
                k_c1, k_c2 = st.columns(2)
                with k_c1:
                    kw_tag = st.text_input("Λέξη-Κλειδί / Tag (π.χ. LRF τεχνική)")
                    kw_target = st.text_input("Target Βίντεο (προαιρετικό)")
                    kw_my_rank = st.text_input("🟢 Θέση στο YouTube (π.χ. #3)")
                    kw_google_rank = st.text_input("🟠 Θέση στο Google (π.χ. #1)")
                    kw_tb_rank = st.text_input("🔵 TubeBuddy Rank (π.χ. #1)")
                with k_c2:
                    kw_monthly = st.number_input("📅 Μηνιαίες Αναζητήσεις", min_value=0, step=100)
                    kw_overall_score = st.number_input("📊 Overall Score (0-100)", min_value=0, max_value=100, value=60, step=1)
                    kw_volume = st.selectbox("📊 Search Volume", ["Πολύ Υψηλός", "Υψηλός", "Μέτριος", "Χαμηλός"])
                    kw_comp = st.selectbox("⚔️ Competition", ["Πολύ Χαμηλός", "Χαμηλός", "Μέτριος", "Υψηλός", "Πολύ Υψηλός"])
                    kw_opt = st.selectbox("🎯 Optimization", ["Εξαιρετική (90-100%)", "Καλή (70-89%)", "Μέτρια (50-69%)", "Χαμηλή (<50%)"])

                k_c3, k_c4 = st.columns(2)
                with k_c3: kw_priority = st.selectbox("Προτεραιότητα", ["Υψηλή", "Μεσαία", "Χαμηλή"])
                with k_c4: kw_status = st.selectbox("Status", ["Νέα", "Σε χρήση", "Ολοκληρώθηκε"])

                if st.form_submit_button("➕ Αποθήκευση Tag & Σκορ", use_container_width=True):
                    if kw_tag:
                        st.session_state.db.setdefault("keywords", []).append({
                            "id": str(datetime.datetime.now().timestamp()), "tag": kw_tag, "target": kw_target or "—",
                            "my_rank": kw_my_rank or "—", "google_rank": kw_google_rank or "—", "tb_rank": kw_tb_rank or "—",
                            "monthly": int(kw_monthly), "score": int(kw_overall_score), "volume": kw_volume,
                            "competition": kw_comp, "optimization": kw_opt, "priority": kw_priority,
                            "status": kw_status, "date": str(datetime.date.today())
                        })
                        save_data(st.session_state.db)
                        st.success("✅ Το Tag αποθηκεύτηκε!")
                        st.rerun()

    with col_k_edit:
        with st.expander("✏️ Επεξεργασία Tag"):
            if keywords_list:
                kw_names = [k.get("tag", "Tag") for k in keywords_list]
                selected_k_edit = st.selectbox("Επιλέξτε Tag:", kw_names, key="sel_k_edit")
                target_k = next((k for k in keywords_list if k.get("tag") == selected_k_edit), None)
                if target_k:
                    with st.form("edit_kw_form"):
                        ek_tag = st.text_input("Tag", value=target_k.get("tag", ""))
                        ek_target = st.text_input("Target Βίντεο", value=target_k.get("target", ""))
                        ek_my = st.text_input("🟢 Θέση YouTube", value=str(target_k.get("my_rank", "")))
                        ek_google = st.text_input("🟠 Θέση Google", value=str(target_k.get("google_rank", "")))
                        ek_tb = st.text_input("🔵 TubeBuddy Rank", value=str(target_k.get("tb_rank", "")))
                        ek_monthly = st.number_input("📅 Μηνιαίες Αναζητήσεις", value=int(target_k.get("monthly", 0)), step=100)
                        ek_score = st.number_input("📊 Score", value=int(target_k.get("score", 60)), min_value=0, max_value=100)
                        if st.form_submit_button("💾 Αποθήκευση Αλλαγών"):
                            target_k["tag"] = ek_tag
                            target_k["target"] = ek_target
                            target_k["my_rank"] = ek_my
                            target_k["google_rank"] = ek_google
                            target_k["tb_rank"] = ek_tb
                            target_k["monthly"] = int(ek_monthly)
                            target_k["score"] = int(ek_score)
                            save_data(st.session_state.db)
                            st.success("Οι αλλαγές αποθηκεύτηκαν!")
                            st.rerun()

    with col_k_del:
        with st.expander("🗑️ Διαγραφή Tag"):
            if keywords_list:
                kw_names = [k.get("tag", "Tag") for k in keywords_list]
                selected_kw_del = st.selectbox("Επιλέξτε Tag:", kw_names, key="sel_del_kw")
                if st.button("🗑️ Διαγραφή Επιλεγμένου", key="btn_del_kw", type="primary"):
                    st.session_state.db["keywords"] = [k for k in keywords_list if k.get("tag") != selected_kw_del]
                    save_data(st.session_state.db)
                    st.success("Το Tag διαγράφηκε!")
                    st.rerun()

    col_ksort1, col_ksort2, _ = st.columns([2, 1.8, 1.5])
    with col_ksort1:
        sort_by_kw = st.selectbox("📊 Ταξινόμηση κατά:", ["Overall Score", "📅 Μηνιαίες Αναζητήσεις", "🟢 Θέση YouTube", "🟠 Θέση Google", "🔵 TubeBuddy #", "Tag (Α-Ω)", "Προτεραιότητα", "Status"], key="sort_by_kw")
    with col_ksort2:
        sort_dir_kw = st.radio("Σειρά:", ["Φθίνουσα ⬇️", "Αύξουσα ⬆️"], horizontal=True, key="sort_dir_kw")

    is_k_desc = "Φθίνουσα" in sort_dir_kw
    sorted_keywords = list(keywords_list)
    if sort_by_kw == "Overall Score": sorted_keywords = sorted(sorted_keywords, key=lambda x: x.get("score", 0), reverse=is_k_desc)
    elif "Μηνιαίες" in sort_by_kw: sorted_keywords = sorted(sorted_keywords, key=lambda x: x.get("monthly", 0), reverse=is_k_desc)
    elif "🟢" in sort_by_kw: sorted_keywords = sorted(sorted_keywords, key=lambda x: str(x.get("my_rank", "")), reverse=not is_k_desc)
    elif "🟠" in sort_by_kw: sorted_keywords = sorted(sorted_keywords, key=lambda x: str(x.get("google_rank", "")), reverse=not is_k_desc)
    elif "🔵" in sort_by_kw: sorted_keywords = sorted(sorted_keywords, key=lambda x: str(x.get("tb_rank", "")), reverse=not is_k_desc)
    elif "Tag" in sort_by_kw: sorted_keywords = sorted(sorted_keywords, key=lambda x: x.get("tag", "").lower(), reverse=not is_k_desc)
    elif "Προτεραιότητα" in sort_by_kw: sorted_keywords = sorted(sorted_keywords, key=lambda x: x.get("priority", ""), reverse=is_k_desc)
    elif "Status" in sort_by_kw: sorted_keywords = sorted(sorted_keywords, key=lambda x: x.get("status", ""), reverse=is_k_desc)

    if sorted_keywords:
        rows_kw_list = []
        for k in sorted_keywords:
            prio = k.get("priority", "Μεσαία")
            prio_html = '<span style="background:rgba(239,68,68,0.25); color:#fca5a5; padding:3px 9px; border-radius:12px; font-weight:800;">Υψηλή</span>' if prio == "Υψηλή" else ('<span style="background:rgba(234,179,8,0.25); color:#fde047; padding:3px 9px; border-radius:12px; font-weight:800;">Μεσαία</span>' if prio == "Μεσαία" else '<span style="background:rgba(59,130,246,0.25); color:#93c5fd; padding:3px 9px; border-radius:12px; font-weight:800;">Χαμηλή</span>')
            monthly_val = k.get("monthly", 0)
            monthly_str = fmt(monthly_val) if monthly_val > 0 else "—"

            row_kw = (
                f'<tr>'
                f'<td style="font-weight:800; color:#38bdf8; font-size:1rem; min-width:180px;">{html.escape(str(k.get("tag", "—")))}</td>'
                f'<td style="text-align:center;">{rank_badge(k.get("my_rank"), is_my=True)}</td>'
                f'<td style="text-align:center;">{google_rank_badge(k.get("google_rank"))}</td>'
                f'<td style="text-align:center;">{rank_badge(k.get("tb_rank"), is_my=False)}</td>'
                f'<td style="text-align:center;">{score_badge(k.get("score"))}</td>'
                f'<td style="text-align:right; font-weight:800; color:#ffffff;">{monthly_str}</td>'
                f'<td style="text-align:center; font-weight:700;">{html.escape(str(k.get("volume", "—")))}</td>'
                f'<td style="text-align:center; font-weight:700;">{html.escape(str(k.get("competition", "—")))}</td>'
                f'<td style="text-align:center; font-weight:700;">{html.escape(str(k.get("optimization", "—")))}</td>'
                f'<td style="font-weight:600; color:#cbd5e1; min-width:160px;">{html.escape(str(k.get("target", "—")))}</td>'
                f'<td style="text-align:center;">{prio_html}</td>'
                f'<td style="text-align:center; font-weight:700; color:#ffffff;">{html.escape(str(k.get("status", "Νέα")))}</td>'
                f'</tr>'
            )
            rows_kw_list.append(row_kw)

        table_kw_html = (
            '<div class="data-table-container"><table class="custom-table"><thead><tr>'
            '<th style="text-align:left;">TAG / KEYWORD</th><th style="text-align:center;">🟢 YOUTUBE RANK</th>'
            '<th style="text-align:center;">🟠 GOOGLE RANK</th><th style="text-align:center;">🔵 TUBEBUDDY #</th>'
            '<th style="text-align:center;">📊 OVERALL SCORE</th><th style="text-align:right;">📅 ΜΗΝ. ΑΝΑΖΗΤΗΣΕΙΣ</th>'
            '<th style="text-align:center;">📈 SEARCH VOL.</th><th style="text-align:center;">⚔️ COMPETITION</th>'
            '<th style="text-align:center;">🎯 OPTIMIZATION</th><th style="text-align:left;">TARGET ΒΙΝΤΕΟ</th>'
            '<th style="text-align:center;">ΠΡΟΤΕΡΑΙΟΤΗΤΑ</th><th style="text-align:center;">STATUS</th>'
            '</tr></thead><tbody>' + "".join(rows_kw_list) + '</tbody></table></div>'
        )
        st.markdown(table_kw_html, unsafe_allow_html=True)
    else:
        st.markdown("<div style='text-align: center; color: #38bdf8; font-weight:800; padding: 40px 0;'>Δεν έχετε καταχωρήσει Tags / Keywords ακόμα. Κάντε Import CSV ή Εισαγωγή Tags από τα βίντεό σας!</div>", unsafe_allow_html=True)

# ------------------------------------------
# 11. IDEAS
# ------------------------------------------
with tabs[10]:
    st.markdown("<h3 style='color:#38bdf8; font-weight:800;'>💡 Ιδέες για Βίντεο</h3>", unsafe_allow_html=True)
    ideas_list = st.session_state.db.get("ideas", [])

    col_i_add, col_i_edit, col_i_del = st.columns(3)
    with col_i_add:
        with st.expander("➕ Προσθήκη Νέας Ιδέας"):
            with st.form("idea_form_add", clear_on_submit=True):
                txt = st.text_area("Περιγραφή Ιδέας", height=90)
                tags = st.text_input("Tags (χωρισμένα με κόμμα)")
                if st.form_submit_button("➕ Προσθήκη"):
                    if txt:
                        st.session_state.db.setdefault("ideas", []).append({
                            "id": str(datetime.datetime.now().timestamp()), "text": txt,
                            "tags": [t.strip() for t in tags.split(",") if t.strip()], "date": str(datetime.date.today())
                        })
                        save_data(st.session_state.db)
                        st.success("✅ Η ιδέα προστέθηκε!")
                        st.rerun()

    with col_i_edit:
        with st.expander("✏️ Επεξεργασία Ιδέας"):
            if ideas_list:
                i_titles = [i.get("text", "Ιδέα")[:45] + "..." for i in ideas_list]
                sel_i_edit = st.selectbox("Επιλέξτε Ιδέα:", i_titles, key="sel_i_edit")
                target_i = next((i for i in ideas_list if (i.get("text", "")[:45] + "...") == sel_i_edit), None)
                if target_i:
                    with st.form("edit_idea_form"):
                        e_itxt = st.text_area("Ιδέα", value=target_i.get("text", ""), height=90)
                        e_itags = st.text_input("Tags", value=", ".join(target_i.get("tags", [])))
                        if st.form_submit_button("💾 Αποθήκευση Αλλαγών"):
                            target_i["text"] = e_itxt
                            target_i["tags"] = [t.strip() for t in e_itags.split(",") if t.strip()]
                            save_data(st.session_state.db)
                            st.success("Η ιδέα ενημερώθηκε!")
                            st.rerun()

    with col_i_del:
        with st.expander("🗑️ Διαγραφή Ιδέας"):
            if ideas_list:
                i_titles = [i.get("text", "Ιδέα")[:45] + "..." for i in ideas_list]
                sel_i_del = st.selectbox("Επιλέξτε για διαγραφή:", i_titles, key="sel_i_del")
                if st.button("🗑️ Διαγραφή Επιλεγμένης", key="btn_del_i", type="primary"):
                    st.session_state.db["ideas"] = [i for i in ideas_list if (i.get("text", "")[:45] + "...") != sel_i_del]
                    save_data(st.session_state.db)
                    st.success("Η ιδέα διαγράφηκε!")
                    st.rerun()

    if ideas_list:
        rows_ideas_list = []
        for i in ideas_list:
            tags_arr = i.get("tags", [])
            tags_badges = "".join([f'<span class="source-badge">#{html.escape(t)}</span> ' for t in tags_arr]) if tags_arr else '<span style="color:#94a3b8;">—</span>'

            row_i = (
                f'<tr>'
                f'<td style="font-weight:700; color:#ffffff; font-size:0.95rem; min-width:300px;">{html.escape(str(i.get("text", "—")))}</td>'
                f'<td style="min-width:180px;">{tags_badges}</td>'
                f'<td style="text-align:center; color:#38bdf8; font-weight:700; min-width:110px; white-space:nowrap;">{html.escape(str(i.get("date", "—")))}</td>'
                f'</tr>'
            )
            rows_ideas_list.append(row_i)

        table_ideas_html = (
            '<div class="data-table-container"><table class="custom-table"><thead><tr>'
            '<th style="text-align:left;">ΤΙΤΛΟΣ / ΠΕΡΙΓΡΑΦΗ ΙΔΕΑΣ</th>'
            '<th style="text-align:left;">TAGS</th>'
            '<th style="text-align:center;">ΗΜΕΡΟΜΗΝΙΑ</th>'
            '</tr></thead><tbody>' + "".join(rows_ideas_list) + '</tbody></table></div>'
        )
        st.markdown(table_ideas_html, unsafe_allow_html=True)
    else:
        st.markdown("<div style='text-align: center; color: #38bdf8; font-weight:800; padding: 40px 0;'>Δεν έχετε καταχωρήσει ιδέες ακόμα. Προσθέστε μία παραπάνω!</div>", unsafe_allow_html=True)

# ------------------------------------------
# 12. GOALS
# ------------------------------------------
with tabs[11]:
    st.markdown("<h3 style='color:#38bdf8; font-weight:800;'>🎯 Μηνιαίοι Στόχοι & Παρακολούθηση</h3>", unsafe_allow_html=True)
    goals_list = st.session_state.db.get("goals", [])
    sched_items = st.session_state.db.get("schedule", [])

    col_g_add, col_g_edit, col_g_del = st.columns(3)
    with col_g_add:
        with st.expander("➕ Προσθήκη Νέου Στόχου"):
            with st.form("goal_form_add", clear_on_submit=True):
                m = st.text_input("Μήνας (π.χ. 2026-12)")
                s = st.number_input("Στόχος Νέων Subs", step=10, min_value=0)
                v = st.number_input("Στόχος Views", step=1000, min_value=0)
                u = st.number_input("Στόχος Uploads", step=1, min_value=0)
                if st.form_submit_button("➕ Αποθήκευση"):
                    if m:
                        st.session_state.db.setdefault("goals", []).append({
                            "id": str(datetime.datetime.now().timestamp()),
                            "month": m.strip(), "subs": int(s), "views": int(v), "uploads": int(u)
                        })
                        save_data(st.session_state.db)
                        st.success("✅ Ο στόχος αποθηκεύτηκε!")
                        st.rerun()

    with col_g_edit:
        with st.expander("✏️ Επεξεργασία Στόχου"):
            if goals_list:
                g_months = [g.get("month", "Μήνας") for g in goals_list]
                sel_g_edit = st.selectbox("Επιλέξτε Μήνα:", g_months, key="sel_g_edit")
                target_g = next((g for g in goals_list if g.get("month") == sel_g_edit), None)
                if target_g:
                    with st.form("edit_goal_form"):
                        eg_month = st.text_input("Μήνας", value=target_g.get("month", ""))
                        eg_subs = st.number_input("Στόχος Subs", value=int(target_g.get("subs", 0)), step=10)
                        eg_views = st.number_input("Στόχος Views", value=int(target_g.get("views", 0)), step=1000)
                        eg_uploads = st.number_input("Στόχος Uploads", value=int(target_g.get("uploads", 0)), step=1)
                        if st.form_submit_button("💾 Αποθήκευση Αλλαγών"):
                            target_g["month"] = eg_month
                            target_g["subs"] = int(eg_subs)
                            target_g["views"] = int(eg_views)
                            target_g["uploads"] = int(eg_uploads)
                            save_data(st.session_state.db)
                            st.success("Ενημερώθηκε!")
                            st.rerun()

    with col_g_del:
        with st.expander("🗑️ Διαγραφή Στόχου"):
            if goals_list:
                g_months = [g.get("month", "Μήνας") for g in goals_list]
                sel_g_del = st.selectbox("Επιλέξτε Στόχο για Διαγραφή:", g_months, key="sel_g_del")
                if st.button("🗑️ Διαγραφή Επιλεγμένου", key="btn_del_g", type="primary"):
                    st.session_state.db["goals"] = [g for g in goals_list if g.get("month") != sel_g_del]
                    save_data(st.session_state.db)
                    st.success("Ο στόχος διαγράφηκε!")
                    st.rerun()

    if goals_list:
        st.markdown("<h4 style='color:#38bdf8; font-weight:800; margin-top:20px;'>📊 Κάρτες Προόδου Στόχων</h4>", unsafe_allow_html=True)
        for g in goals_list:
            m_str = g.get("month", "")
            t_subs = int(g.get("subs", 0))
            t_views = int(g.get("views", 0))
            t_uploads = int(g.get("uploads", 0))

            published_month = len([s for s in sched_items if s.get("status") == "Published" and s.get("date", "").startswith(m_str)])
            up_pct = min(100, round((published_month / t_uploads) * 100)) if t_uploads > 0 else 0

            card_html = (
                '<div class="goal-card-box">'
                f'<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">'
                f'<h3 style="margin:0; color:#38bdf8; font-weight:800;">🎯 Μήνας: {html.escape(m_str)}</h3>'
                f'</div>'
                f'<div style="display:flex; justify-content:space-between; font-weight:700; font-size:0.92rem; margin-bottom:2px;">'
                f'<span>➕ Στόχος Subs:</span><span>{t_subs:,}</span>'
                f'</div>'
                f'<div class="goal-bar-track"><div class="goal-bar-fill" style="width:100%; background:linear-gradient(90deg, #ec4899, #a855f7);"></div></div>'
                f'<div style="display:flex; justify-content:space-between; font-weight:700; font-size:0.92rem; margin-bottom:2px;">'
                f'<span>👀 Στόχος Views:</span><span>{t_views:,}</span>'
                f'</div>'
                f'<div class="goal-bar-track"><div class="goal-bar-fill" style="width:100%; background:linear-gradient(90deg, #3b82f6, #06b6d4);"></div></div>'
                f'<div style="display:flex; justify-content:space-between; font-weight:700; font-size:0.92rem; margin-bottom:2px;">'
                f'<span>🎬 Δημοσιεύσεις (Uploads):</span><span>{published_month} / {t_uploads} ({up_pct}%)</span>'
                f'</div>'
                f'<div class="goal-bar-track"><div class="goal-bar-fill" style="width:{up_pct}%; background:linear-gradient(90deg, #10b981, #22c55e);"></div></div>'
                f'</div>'
            )
            st.markdown(card_html, unsafe_allow_html=True)

        rows_g_list = []
        for g in goals_list:
            row_g = (
                f'<tr>'
                f'<td style="font-weight:800; color:#38bdf8; font-size:1rem;">{html.escape(str(g.get("month", "—")))}</td>'
                f'<td style="text-align:right; font-weight:800; color:#ffffff;">{fmt(g.get("subs", 0))}</td>'
                f'<td style="text-align:right; font-weight:800; color:#ffffff;">{fmt(g.get("views", 0))}</td>'
                f'<td style="text-align:right; font-weight:800; color:#38bdf8;">{fmt(g.get("uploads", 0))}</td>'
                f'</tr>'
            )
            rows_g_list.append(row_g)

        table_g_html = (
            '<div class="data-table-container"><table class="custom-table"><thead><tr>'
            '<th style="text-align:left;">ΜΗΝΑΣ</th><th style="text-align:right;">ΣΤΟΧΟΣ SUBS</th>'
            '<th style="text-align:right;">ΣΤΟΧΟΣ VIEWS</th><th style="text-align:right;">ΣΤΟΧΟΣ UPLOADS</th>'
            '</tr></thead><tbody>' + "".join(rows_g_list) + '</tbody></table></div>'
        )
        st.markdown(table_g_html, unsafe_allow_html=True)
    else:
        st.markdown("<div style='text-align: center; color: #38bdf8; font-weight:800; padding: 40px 0;'>Δεν έχετε ορίσει στόχους ακόμα. Προσθέστε έναν παραπάνω!</div>", unsafe_allow_html=True)

# ------------------------------------------
# 13. PROMPTS LIBRARY
# ------------------------------------------
with tabs[12]:
    st.markdown("<h3 style='color:#38bdf8; font-weight:800;'>📜 Prompts Library</h3>", unsafe_allow_html=True)
    with st.form("add_prompt_main_form", clear_on_submit=True):
        p_title = st.text_input("Τίτλος Prompt", placeholder="Τίτλος Prompt (π.χ. Midjourney Fishing Action)", label_visibility="collapsed")
        p_body = st.text_area("Κείμενο Prompt", placeholder="Επικολλήστε το prompt εδώ...", height=120, label_visibility="collapsed")
        if st.form_submit_button("➕ Προσθήκη Prompt", use_container_width=True):
            if p_title and p_body:
                st.session_state.db.setdefault("prompts", []).append({
                    "id": str(datetime.datetime.now().timestamp()), "title": p_title, "body": p_body, "date": str(datetime.date.today())
                })
                save_data(st.session_state.db)
                st.success("✅ Το Prompt προστέθηκε επιτυχώς!")
                st.rerun()

    st.markdown("<br>", unsafe_allow_html=True)
    prompts = st.session_state.db.get("prompts", [])
    if prompts:
        for p in prompts:
            col_pr1, col_pr2 = st.columns([5.5, 1])
            with col_pr1:
                st.markdown(f"<div class='prompt-card-box'><h4>{html.escape(p['title'])}</h4><p style='font-family:monospace; color:#38bdf8;'>{html.escape(p['body'])}</p><small style='color:#94a3b8;'>📅 {html.escape(p.get('date', ''))}</small></div>", unsafe_allow_html=True)
            with col_pr2:
                if st.button("🗑️ Διαγραφή", key=f"del_pr_{p['id']}", type="primary"):
                    st.session_state.db["prompts"] = [x for x in prompts if x["id"] != p["id"]]
                    save_data(st.session_state.db)
                    st.rerun()
    else:
        st.markdown("<div style='text-align: center; color: #38bdf8; font-weight:800; padding: 40px 0;'>Δεν υπάρχουν αποθηκευμένα prompts. Πρόσθεσε ένα παραπάνω.</div>", unsafe_allow_html=True)

# ------------------------------------------
# 14. THUMBNAIL AI EDITOR
# ------------------------------------------
with tabs[13]:
    st.markdown("<h3 style='color:#38bdf8; font-weight:800;'>🖼️ Thumbnail AI Editor</h3>", unsafe_allow_html=True)
    img_file = st.file_uploader("Ανεβάστε thumbnail ανταγωνιστή", type=["png", "jpg", "jpeg", "webp"])
    if img_file:
        st.image(img_file, caption="Competitor Thumbnail", width=400)
        st.code("High-impact YouTube thumbnail, dramatic lighting, intense composition, vivid neon highlights (#facc15, #ef4444), photorealistic detail, 8k resolution, cinematic depth of field, bold text safe zone on left third --ar 16:9 --v 6.0", language="text")

# ------------------------------------------
# 15. TRANSCRIPT EXTRACTOR
# ------------------------------------------
with tabs[14]:
    st.markdown("<h3 style='color:#38bdf8; font-weight:800;'>📝 YouTube Transcript Extractor</h3>", unsafe_allow_html=True)
    st.markdown("<p style='color:#cbd5e1;'>Εξάγετε άμεσα όλους τους υποτίτλους / ομιλία από οποιοδήποτε βίντεο YouTube (Ελληνικά ή Αγγλικά) για δημιουργία περιλήψεων, άρθρων ή scripts.</p>", unsafe_allow_html=True)

    if not TRANSCRIPT_AVAILABLE:
        st.warning("⚠️ Προσθέστε στο `requirements.txt` το `youtube-transcript-api` για να ενεργοποιηθεί η ανάκτηση υποτίτλων.")
    else:
        video_input = st.text_input("🔗 Εισαγωγή YouTube Video URL ή Video ID:", placeholder="π.χ. https://www.youtube.com/watch?v=dQw4w9WgXcQ ή απλό ID")

        c_tr1, _ = st.columns([1.5, 4])
        with c_tr1:
            fetch_tr_btn = st.button("🎙️ Ανάκτηση Υποτίτλων", use_container_width=True)

        if fetch_tr_btn:
            if video_input:
                vid_id = extract_video_id(video_input)
                try:
                    with st.spinner("⏳ Ανάκτηση υποτίτλων από το YouTube..."):
                        transcript_data = fetch_transcript_safe(vid_id)
                        full_text = format_transcript_text(transcript_data)

                        words_count = len(full_text.split())
                        reading_time = max(1, round(words_count / 200))

                        st.session_state.last_transcript = full_text
                        st.session_state.last_tr_meta = {"words": words_count, "time": reading_time, "vid": vid_id}
                        st.success(f"✅ Οι υπότιτλοι ανακτήθηκαν επιτυχώς ({words_count:,} λέξεις • ~{reading_time} λεπτά ανάγνωση)!")
                except Exception as e:
                    st.error(f"❌ Σφάλμα κατά την ανάκτηση: {e}. Βεβαιωθείτε ότι το βίντεο διαθέτει υποτίτλους/transcript.")
            else:
                st.warning("⚠️ Παρακαλώ εισάγετε ένα έγκυρο YouTube URL ή ID.")

        if "last_transcript" in st.session_state and st.session_state.last_transcript:
            tr_text = st.session_state.last_transcript
            meta = st.session_state.get("last_tr_meta", {})

            st.markdown("---")
            st.text_area("📄 Πλήρες Κείμενο Υποτίτλων (Full Transcript):", tr_text, height=320)

            c_d1, c_d2 = st.columns(2)
            with c_d1:
                st.download_button(
                    label="⬇️ Λήψη Υποτίτλων (.txt)",
                    data=tr_text.encode('utf-8'),
                    file_name=f"transcript_{meta.get('vid', 'video')}.txt",
                    mime="text/plain",
                    use_container_width=True
                )
            with c_d2:
                with st.expander("🤖 Δημιουργία AI Prompt για Περίληψη"):
                    ai_prompt = f"Παρακαλώ διάβασε το παρακάτω transcript από βίντεο YouTube και δώσε μου:\n1. Σύντομη περίληψη 3 προτάσεων\n2. Τα 5 σημαντικότερα βασικά συμπεράσματα (bullet points)\n3. 3 ιδέες για τίτλους YouTube βίντεο με βάση το περιεχόμενο\n\nTranscript:\n\"\"\"\n{tr_text[:3000]}...\n\"\"\""
                    st.code(ai_prompt, language="text")

# ------------------------------------------
# 16. COMPETITOR NEW UPLOADS MONITOR
# ------------------------------------------
with tabs[15]:
    st.markdown("<h3 style='color:#38bdf8; font-weight:800;'>🚨 Παρακολούθηση Νέων Βίντεο Ανταγωνιστών</h3>", unsafe_allow_html=True)
    st.markdown("<p style='color:#cbd5e1;'>Τραβάει το Uploads Playlist (<code>UC → UU</code>) με <code>playlistItems.list</code> (μόλις 1 API unit/κανάλι) και συγκρίνει με το τελευταίο αποθηκευμένο <code>videoId</code> & <code>publishedAt</code>.</p>", unsafe_allow_html=True)

    comps_gr = st.session_state.db.get("competitors_gr", [])
    comps_intl = st.session_state.db.get("competitors_intl", [])

    col_m1, col_m2, col_m3, col_m4 = st.columns([1.6, 1.3, 1.3, 1.8])
    with col_m1:
        scan_scope = st.selectbox("🎯 Κανάλια για έλεγχο:", ["Όλους (GR + Intl)", "Μόνο Έλληνες (GR)", "Μόνο Ξένους (Intl)"], key="scan_scope")
    with col_m2:
        max_res = st.selectbox("🔢 Πρόσφατα/κανάλι:", [3, 5, 10], index=1, key="scan_max_res")
    with col_m3:
        st.write(""); st.write("")
        if st.button("🔍 Έλεγχος Τώρα", use_container_width=True, key="btn_scan_uploads"):
            targets = []
            if "Όλους" in scan_scope or "GR" in scan_scope:
                targets.extend(comps_gr)
            if "Όλους" in scan_scope or "Intl" in scan_scope:
                targets.extend(comps_intl)
            with st.spinner("⏳ Έλεγχος uploads playlists..."):
                found_new = scan_competitors_uploads(YOUTUBE_API_KEY, targets, max_results=max_res)
                save_data(st.session_state.db)
                if found_new > 0:
                    st.success(f"🚨 Εντοπίστηκαν {found_new} ΝΕΑ βίντεο!")
                else:
                    st.info("✅ Ολοκληρώθηκε ο έλεγχος — δεν υπάρχουν νέα βίντεο από τον τελευταίο έλεγχο.")
                st.rerun()
    with col_m4:
        st.write(""); st.write("")
        if st.button("✅ Σήμανση Όλων ως Αναγνωσμένα", use_container_width=True, key="btn_mark_seen"):
            mark_all_videos_as_seen(comps_gr)
            mark_all_videos_as_seen(comps_intl)
            save_data(st.session_state.db)
            st.success("✅ Όλα τα βίντεο σημειώθηκαν ως αναγνωσμένα!")
            st.rerun()

    all_feed = []
    for c in comps_gr:
        for v in c.get("latest_videos", []):
            all_feed.append({**v, "channel": c["name"], "group": "🇬🇷 GR"})
    for c in comps_intl:
        for v in c.get("latest_videos", []):
            all_feed.append({**v, "channel": c["name"], "group": "🌐 Intl"})

    new_only_count = sum(1 for v in all_feed if v.get("is_new"))
    top_vph = max((v.get("viewsPerHour", 0.0) for v in all_feed), default=0.0)

    c_f1, c_f2, c_f3 = st.columns(3)
    with c_f1:
        st.metric("🚨 Νέα / Αδιάβαστα Βίντεο", new_only_count)
    with c_f2:
        st.metric("🎞️ Σύνολο Πρόσφατων στη Βάση", len(all_feed))
    with c_f3:
        st.metric("🔥 Μέγιστη Ταχύτητα (Views/ώρα)", f"{top_vph:,.1f}".replace(",", "."))

    col_ff1, col_ff2, col_ff3 = st.columns([2, 1.5, 1.5])
    with col_ff1:
        filter_feed = st.radio("Φίλτρο Κατάστασης:", ["Όλα", "Μόνο 🆕 ΝΕΑ", "Μόνο Long-Form", "Μόνο Shorts"], horizontal=True, key="feed_filter")
    with col_ff2:
        filter_group = st.selectbox("Ομάδα:", ["Όλοι", "🇬🇷 GR", "🌐 Intl"], key="feed_group_filter")
    with col_ff3:
        sort_feed = st.selectbox("Ταξινόμηση:", ["Πιο Πρόσφατα", "Views/Ώρα 🔥", "Συνολικά Views"], key="feed_sort")

    display_feed = list(all_feed)
    if filter_feed == "Μόνο 🆕 ΝΕΑ":
        display_feed = [v for v in display_feed if v.get("is_new")]
    elif filter_feed == "Μόνο Long-Form":
        display_feed = [v for v in display_feed if not v.get("isShort")]
    elif filter_feed == "Μόνο Shorts":
        display_feed = [v for v in display_feed if v.get("isShort")]

    if filter_group != "Όλοι":
        display_feed = [v for v in display_feed if v.get("group") == filter_group]

    if sort_feed == "Πιο Πρόσφατα":
        display_feed.sort(key=lambda x: parse_yt_date(x.get("publishedAt", "")), reverse=True)
    elif "Views/Ώρα" in sort_feed:
        display_feed.sort(key=lambda x: x.get("viewsPerHour", 0.0), reverse=True)
    else:
        display_feed.sort(key=lambda x: x.get("views", 0), reverse=True)

    if display_feed:
        st.markdown("---")
        for idx, v in enumerate(display_feed[:50]):
            vid_id = v["videoId"]
            yt_url = f"https://www.youtube.com/watch?v={vid_id}"
            pub_clean = v.get("publishedAt", "")[:16].replace("T", " ")
            new_badge = '<span style="background:#ef4444; color:#fff; padding:2px 8px; border-radius:6px; font-weight:800; font-size:0.75rem; margin-right:6px;">🆕 ΝΕΟ</span>' if v.get("is_new") else ""
            fmt_badge = '<span style="background:rgba(244,63,94,0.25); color:#fda4af; border:1px solid rgba(244,63,94,0.4); padding:2px 8px; border-radius:6px; font-weight:800; font-size:0.75rem; margin-right:6px;">📱 Short</span>' if v.get("isShort") else '<span style="background:rgba(59,130,246,0.25); color:#93c5fd; border:1px solid rgba(59,130,246,0.4); padding:2px 8px; border-radius:6px; font-weight:800; font-size:0.75rem; margin-right:6px;">🎬 Long</span>'
            vph = v.get("viewsPerHour", 0.0)
            viral_badge = f'<span style="background:rgba(249,115,22,0.25); color:#fb923c; padding:2px 8px; border-radius:6px; font-weight:800; font-size:0.8rem;">🔥 {vph} views/ώρα</span>'

            col_th, col_info, col_act = st.columns([1.2, 3.8, 1.3])
            with col_th:
                if v.get("thumbnail"):
                    st.image(v["thumbnail"], use_container_width=True)
            with col_info:
                st.markdown(
                    f"{new_badge}{fmt_badge}"
                    f"<span style='color:#38bdf8; font-weight:800;'>{html.escape(v['group'])} {html.escape(v['channel'])}</span> • "
                    f"<span style='color:#94a3b8; font-size:0.85rem;'>🕒 {time_ago_gr(v.get('publishedAt'))} ({pub_clean} UTC) • ⏱️ {html.escape(str(v.get('duration', '—')))}</span><br>"
                    f"<a href='{yt_url}' target='_blank' style='color:#ffffff; font-weight:800; font-size:1.05rem; text-decoration:none;'>{html.escape(v['title'])} ↗</a><br>"
                    f"<span style='color:#10b981; font-weight:700;'>👁️ {fmt(v.get('views', 0))} views</span> &nbsp;|&nbsp; "
                    f"{viral_badge} &nbsp;|&nbsp; "
                    f"<span style='color:#facc15; font-weight:700;'>👍 {fmt(v.get('likes', 0))}</span> &nbsp;|&nbsp; "
                    f"<span style='color:#cbd5e1; font-weight:700;'>💬 {fmt(v.get('comments', 0))}</span>",
                    unsafe_allow_html=True
                )
            with col_act:
                if st.button("💡 Στις Ιδέες", key=f"feed_idea_{vid_id}_{idx}", use_container_width=True):
                    st.session_state.db.setdefault("ideas", []).append({
                        "id": str(datetime.datetime.now().timestamp()),
                        "text": f"[Έμπνευση από {v['channel']}] {v['title']} ({yt_url})",
                        "tags": ["competitor", v["channel"]],
                        "date": str(datetime.date.today())
                    })
                    save_data(st.session_state.db)
                    st.toast("✅ Προστέθηκε στις Ιδέες!")
                if st.button("📝 Transcript", key=f"feed_tr_{vid_id}_{idx}", use_container_width=True):
                    if TRANSCRIPT_AVAILABLE:
                        try:
                            tr_data = fetch_transcript_safe(vid_id)
                            tr_txt = format_transcript_text(tr_data)
                            st.session_state.last_transcript = tr_txt
                            st.session_state.last_tr_meta = {"words": len(tr_txt.split()), "time": max(1, round(len(tr_txt.split())/200)), "vid": vid_id}
                            st.toast("✅ Το Transcript φορτώθηκε στην καρτέλα Transcript Extractor!")
                        except Exception as e:
                            st.toast(f"❌ {e}")
                    else:
                        st.toast("⚠️ Λείπει η βιβλιοθήκη youtube-transcript-api")
            st.markdown("<hr style='border-color:rgba(255,255,255,0.08); margin:8px 0;'>", unsafe_allow_html=True)
    else:
        st.info("ℹ️ Πάτησε **🔍 Έλεγχος Τώρα** για να φορτώσεις τα τελευταία βίντεο των ανταγωνιστών.")
