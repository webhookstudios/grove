"""How the Discover page arranges the apps for every computer: groups, kinds,
pitches, the apps still being made ("Coming later") and the Spotlight order.

The list lives on the website (grove/shelf.json), shared with Grove for Windows
and Mac, so a new app or a change of group reaches every Grove without a new
release. Grove fetches it each time it loads the library, keeps the last copy
for when it's offline, and falls back to the copy it ships with.

GitHub still decides what can be installed: an app on a shelf shows up once its
repo has a release with a .deb. Anything GitHub lists that is not on a shelf
goes to "For your Linux desktop". The file's "more" list is only for Windows
and Mac, so it is ignored here."""
import json
import os
import urllib.request
from dataclasses import dataclass

from . import __version__
from .github import CACHE_DIR, fetch_cached

HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(HERE, 'sedge', 'shots')
BUNDLED = os.path.join(HERE, 'shelf.json')
SITE = 'https://webhookstudioapps.netlify.app'
URL = os.environ.get('GROVE_SHELF_URL') or f'{SITE}/grove/shelf.json'  # the env var is for testing
SAVED = os.path.join(CACHE_DIR, 'shelf.json')


@dataclass(frozen=True)
class Shelf:
    repo: str
    name: str
    kind: str
    pitch: str
    later: bool = False

    @property
    def picture(self):
        """The card picture: the one Grove ships with, else one fetched from the website."""
        for path in (os.path.join(SHOTS, f'{self.repo}.jpg'), os.path.join(CACHE_DIR, 'images', f'shelf-{self.repo}.jpg')):
            if os.path.exists(path):
                return path
        return None


class Data:
    def __init__(self, raw):
        self.groups = [(g['title'], tuple(_shelf(a) for a in g['apps'])) for g in raw['groups']]
        self.all = {s.repo: s for _, shelves in self.groups for s in shelves}
        self.spotlight = tuple(r for r in raw.get('spotlight', ()) if r in self.all)
        self.spotlight_later = tuple(r for r in raw.get('spotlight_later', ()) if r in self.all)


def _shelf(a):
    return Shelf(a['repo'], a['name'], a.get('kind', 'App'), a.get('pitch', ''), bool(a.get('later')))


def _read(path):
    try:
        with open(path, encoding='utf-8') as handle:
            raw = json.load(handle)
        return Data(raw) if raw.get('version') == 1 else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def refresh():
    """Fetches the website's list (in a worker thread) and the pictures of apps
    Grove doesn't ship with. Problems are ignored: the saved or built-in list
    is used instead."""
    try:
        request = urllib.request.Request(URL, headers={'User-Agent': f'grove/{__version__}'})
        with urllib.request.urlopen(request, timeout=10) as response:
            body = response.read()
        raw = json.loads(body)
        if raw.get('version') != 1:
            return
        Data(raw)  # check it reads before keeping it
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(SAVED + '.new', 'wb') as handle:
            handle.write(body)
        os.replace(SAVED + '.new', SAVED)
    except Exception:
        return
    for s in current().all.values():
        if s.picture is None:
            fetch_cached(f'{SITE}/grove/pictures/{s.repo}.jpg', f'shelf-{s.repo}.jpg')


def current():
    """The newest list Grove has: the website's (as last saved), else the built-in one."""
    return _read(SAVED) or _read(BUNDLED)
