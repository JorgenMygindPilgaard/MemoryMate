import hashlib
import json
import os
import re
import threading
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

from configuration.paths import Paths
from configuration.settings import Settings


GITHUB_RELEASE_API = "https://api.github.com/repos/JorgenMygindPilgaard/MemoryMate/releases/tags/{}"
_CHUNK_SIZE = 64 * 1024
_download_lock = threading.Lock()
_active_downloader_lock = threading.Lock()
_active_downloader = None


class _DownloadCancelled(Exception):
    pass


def _partial_path(target_path, tag):
    tag_hash = hashlib.sha256(tag.encode("utf-8")).hexdigest()[:16]
    return type(target_path)(f"{os.fspath(target_path)}.{tag_hash}.part")


def _request(url, headers=None):
    request_headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "MemoryMate"
    }
    if headers:
        request_headers.update(headers)
    return Request(url, headers=request_headers)


def _get_release_asset(tag):
    if not isinstance(tag, str) or not tag:
        raise ValueError("A release tag is required")

    release_api_url = GITHUB_RELEASE_API.format(quote(tag, safe=""))
    with urlopen(_request(release_api_url), timeout=15) as response:
        release = json.loads(response.read().decode("utf-8"))

    if not isinstance(release, dict):
        raise ValueError("GitHub returned an invalid release")

    for asset in release.get("assets", []):
        if isinstance(asset, dict) and asset.get("name") == "install.exe":
            asset_url = asset.get("browser_download_url")
            asset_size = asset.get("size")
            parsed_url = urlparse(asset_url) if isinstance(asset_url, str) else None
            if (parsed_url is None or parsed_url.scheme != "https"
                    or parsed_url.hostname != "github.com"):
                raise ValueError("GitHub release contains an invalid installer URL")
            if not isinstance(asset_size, int) or isinstance(asset_size, bool) or asset_size <= 0:
                raise ValueError("GitHub release contains an invalid installer size")
            return asset_url, asset_size

    raise ValueError(f"Release {tag} does not contain install.exe")


def _response_status(response):
    status = getattr(response, "status", None)
    return status if status is not None else response.getcode()


def _download_release(tag, target_path=None, cancel_event=None, response_callback=None):
    if not isinstance(tag, str) or not tag:
        raise ValueError("A release tag is required")

    target_path = os.fspath(target_path or Paths.paths["installation_file"])
    partial_path = _partial_path(target_path, tag)

    with _download_lock:
        if cancel_event is not None and cancel_event.is_set():
            raise _DownloadCancelled()
        asset_url, asset_size = _get_release_asset(tag)
        if cancel_event is not None and cancel_event.is_set():
            raise _DownloadCancelled()
        os.makedirs(os.path.dirname(os.path.abspath(target_path)), exist_ok=True)

        partial_size = os.path.getsize(partial_path) if os.path.exists(partial_path) else 0
        if partial_size == asset_size:
            if cancel_event is not None and cancel_event.is_set():
                raise _DownloadCancelled()
            os.replace(partial_path, target_path)
            return target_path
        if partial_size > asset_size:
            partial_size = 0

        headers = {"Range": f"bytes={partial_size}-"} if partial_size else None
        response = urlopen(_request(asset_url, headers), timeout=60)
        if response_callback is not None:
            response_callback(response)
        if cancel_event is not None and cancel_event.is_set():
            response.close()
            raise _DownloadCancelled()
        status = _response_status(response)
        if partial_size and status == 416:
            response.close()
            if response_callback is not None:
                response_callback(None)
            partial_size = 0
            response = urlopen(_request(asset_url), timeout=60)
            if response_callback is not None:
                response_callback(response)
            if cancel_event is not None and cancel_event.is_set():
                response.close()
                raise _DownloadCancelled()
            status = _response_status(response)

        with response:
            if partial_size and status == 206:
                content_range = response.headers.get("Content-Range", "")
                match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", content_range)
                if (match is None or int(match.group(1)) != partial_size
                        or int(match.group(2)) >= asset_size
                        or int(match.group(3)) != asset_size):
                    raise ValueError("GitHub returned an invalid resumed download")
                mode = "ab"
            elif status == 200:
                partial_size = 0
                mode = "wb"
            else:
                raise ValueError(f"Unexpected HTTP status while downloading installer: {status}")

            downloaded_size = partial_size
            if cancel_event is not None and cancel_event.is_set():
                raise _DownloadCancelled()
            with open(partial_path, mode) as installer_file:
                while True:
                    if cancel_event is not None and cancel_event.is_set():
                        raise _DownloadCancelled()
                    chunk = response.read(_CHUNK_SIZE)
                    if cancel_event is not None and cancel_event.is_set():
                        raise _DownloadCancelled()
                    if not chunk:
                        break
                    if downloaded_size + len(chunk) > asset_size:
                        raise ValueError("Downloaded installer is larger than expected")
                    installer_file.write(chunk)
                    downloaded_size += len(chunk)
                    installer_file.flush()
                    os.fsync(installer_file.fileno())

        if downloaded_size != asset_size:
            raise OSError("Installer download was interrupted; it can be resumed later")

        if cancel_event is not None and cancel_event.is_set():
            raise _DownloadCancelled()
        os.replace(partial_path, target_path)
        return target_path


class _ReleaseDownloadThread(threading.Thread):
    def __init__(self, tag):
        super().__init__(name=f"release-download-{tag}", daemon=True)
        self.tag = tag
        self.error = None
        self.target_path = None
        self.cancel_event = threading.Event()
        self.response = None
        self.response_lock = threading.Lock()

    def _set_response(self, response):
        with self.response_lock:
            self.response = response

    def cancel(self):
        self.cancel_event.set()
        with self.response_lock:
            if self.response is not None:
                self.response.close()

    def run(self):
        try:
            self.target_path = _download_release(
                self.tag,
                cancel_event=self.cancel_event,
                response_callback=self._set_response
            )
            with _active_downloader_lock:
                if (not self.cancel_event.is_set()
                        and Settings.get("downloading_version") == self.tag):
                    Settings.set("downloaded_version", self.tag)
                    Settings.set("downloading_version", None)
                    Settings.writeSettingsFile()
        except Exception as error:
            self.error = error


def releaseDownloader(tag):
    """Start downloading a release's install.exe without blocking the caller."""
    if not isinstance(tag, str) or not tag:
        raise ValueError("A release tag is required")

    global _active_downloader
    with _active_downloader_lock:
        if _active_downloader is not None and _active_downloader.is_alive():
            if _active_downloader.tag == tag:
                return _active_downloader
            _active_downloader.cancel()

        Settings.set("downloading_version", tag)
        Settings.writeSettingsFile()
        downloader = _ReleaseDownloadThread(tag)
        _active_downloader = downloader
        downloader.start()
        return downloader

