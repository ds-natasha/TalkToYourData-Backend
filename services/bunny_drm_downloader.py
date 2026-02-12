import re
import sys
import requests
from hashlib import md5
from html import unescape
from random import random
from urllib.parse import urlparse
import yt_dlp

class BunnyVideoDRM:
    user_agent = {
        "sec-ch-ua": '"Google Chrome";v="107", "Chromium";v="107", "Not=A?Brand";v="24"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Linux"',
        "user-agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/107.0.0.0 Safari/537.36",
    }

    def __init__(self, referer, embed_url, name, path):
        if not referer or not embed_url:
            raise ValueError("Referer and embed_url are required.")
        
        self.referer = referer
        self.embed_url = embed_url
        self.guid = urlparse(embed_url).path.split("/")[-1]
        self.file_name = f"{name}.mp4"
        self.path = path

        self.session = requests.Session()
        self.session.headers.update(self.user_agent)

        self._setup_headers()
        self._parse_embed_page()

    def _setup_headers(self):
        self.headers = {
            "embed": {
                "authority": "iframe.mediadelivery.net",
                "accept": "*/*",
                "accept-language": "en-US,en;q=0.9",
                "cache-control": "no-cache",
                "pragma": "no-cache",
                "referer": self.referer,
                "sec-fetch-dest": "iframe",
                "sec-fetch-mode": "navigate",
                "sec-fetch-site": "cross-site",
                "upgrade-insecure-requests": "1",
            },
            "ping|activate": {
                "accept": "*/*",
                "accept-language": "en-US,en;q=0.9",
                "cache-control": "no-cache",
                "origin": "https://iframe.mediadelivery.net",
                "pragma": "no-cache",
                "referer": "https://iframe.mediadelivery.net/",
                "sec-fetch-dest": "empty",
                "sec-fetch-mode": "cors",
                "sec-fetch-site": "same-site",
            },
            "playlist": {
                "authority": "iframe.mediadelivery.net",
                "accept": "*/*",
                "accept-language": "en-US,en;q=0.9",
                "cache-control": "no-cache",
                "pragma": "no-cache",
                "referer": self.embed_url,
                "sec-fetch-dest": "empty",
                "sec-fetch-mode": "cors",
                "sec-fetch-site": "same-origin",
            },
        }

    def _parse_embed_page(self):
        response = self.session.get(self.embed_url, headers=self.headers["embed"])
        page = response.text

        match = re.search(r"https://video-(.*?)\.mediadelivery\.net", page)
        if not match:
            raise Exception("Could not find server ID in embed page. Page may not be loading or is protected.")
        self.server_id = match.group(1)
        self.headers["ping|activate"]["authority"] = f"video-{self.server_id}.mediadelivery.net"

        context_data = re.search(r'contextId=(.*?)&secret=(.*?)"', page)
        if not context_data:
            raise Exception("Could not extract contextId and secret from embed page.")
        self.context_id, self.secret = context_data.group(1), context_data.group(2)

    def _ping(self, time: float, paused: str, res: str):
        token = f"{self.secret}_{self.context_id}_{time}_{paused}_{res}"
        hashed = md5(token.encode("utf-8")).hexdigest()
        self.session.get(
            f"https://video-{self.server_id}.mediadelivery.net/.drm/{self.context_id}/ping",
            params={"hash": hashed, "time": time, "paused": paused, "chosen_res": res},
            headers=self.headers["ping|activate"]
        )

    def _activate(self):
        self.session.get(
            f"https://video-{self.server_id}.mediadelivery.net/.drm/{self.context_id}/activate",
            headers=self.headers["ping|activate"]
        )

    def _get_resolution(self) -> str:
        response = self.session.get(
            f"https://iframe.mediadelivery.net/{self.guid}/playlist.drm",
            params={"contextId": self.context_id, "secret": self.secret},
            headers=self.headers["playlist"]
        )
        resolutions = re.findall(r"\s*(.*?)\s*/video\.drm", response.text)
        return resolutions[-1] if resolutions else "1920x1080"

    def _touch_video(self, resolution):
        self.session.get(
            f"https://iframe.mediadelivery.net/{self.guid}/{resolution}/video.drm",
            params={"contextId": self.context_id},
            headers=self.headers["playlist"]
        )

    def download(self):
        resolution = self._get_resolution()
        self._activate()
        self._touch_video(resolution)

        for i in range(0, 28, 4):
            self._ping(time=i + round(random(), 6), paused="false", res=resolution.split("x")[-1])

        video_url = f"https://iframe.mediadelivery.net/{self.guid}/{resolution}/video.drm?contextId={self.context_id}"
        ydl_opts = {
            "http_headers": {
                "Referer": self.embed_url,
                "User-Agent": self.user_agent["user-agent"]
            },
            "outtmpl": f"{self.path}/{self.file_name}",
            "paths": {
                "home": self.path,
                "temp": f"{self.path}/temp"
            },
            "retries": float("inf"),
            "fragment_retries": float("inf"),
            "skip_unavailable_fragments": False,
            "quiet": True
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([video_url])
