"""How the Discover page arranges the apps for every computer.

GitHub still decides what can be installed: an app on a shelf shows up once its
repo has a release with a .deb. Apps marked `later` are not out yet and show as
"Coming later" until they are. Anything GitHub lists that is not on a shelf goes
to "For your Linux desktop"."""
import os
from dataclasses import dataclass

SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sedge', 'shots')


@dataclass(frozen=True)
class Shelf:
    repo: str
    name: str
    kind: str
    pitch: str
    later: bool = False

    @property
    def picture(self):
        path = os.path.join(SHOTS, f'{self.repo}.jpg')
        return path if os.path.exists(path) else None


GROUPS = (
    ('For work and school', (
        Shelf('quill', 'Quill', 'Documents', 'Write anything, from a letter to a book. Templates, drag-in blocks and the files you already have.'),
        Shelf('plot', 'Plot', 'Spreadsheets', 'Budgets, gradebooks and invoices, with formulas that explain themselves and charts that keep up.'),
        Shelf('dais', 'Dais', 'Slides', 'Slides for talks, lessons and pitches. Ten designs, charts from your numbers, and a recording of your talk.'),
        Shelf('folio', 'Folio', 'PDFs', 'Read, mark up, fill in and sign PDFs, all on this computer without uploading anything.'),
        Shelf('leaf', 'Leaf', 'Notes', 'Sticky notes that live on your desktop, in seven colors.'),
    )),
    ('For making things', (
        Shelf('current', 'Current', 'Video', 'Make a video from a ready-made template, with titles, transitions, effects and music.'),
        Shelf('fathom', 'Fathom', 'Pro video', 'Professional video editing, frame by frame, with color grading and a full audio mix.', later=True),
        Shelf('glint', 'Glint', 'Photos', 'Sort, fix and finish your photos. Your originals are never changed.', later=True),
        Shelf('bramble', 'Bramble', 'Design', 'Posters, posts and pictures, from a blank page or a template.', later=True),
        Shelf('thrum', 'Thrum', 'Audio', 'Record, clean up and edit sound, with effects you hear as you change them.'),
        Shelf('rustle', 'Rustle', 'Music making', 'Make music with loops, beats and instruments.', later=True),
    )),
    ('For every day', (
        Shelf('fireside', 'Fireside', 'Media player', 'Videos, music, streams and free live TV, with folders shown as thumbnails.'),
        Shelf('finch', 'Finch', 'Podcasts', 'Podcasts and internet radio, with offline downloads and an Up Next list.'),
        Shelf('cocoon', 'Cocoon', 'File converter', 'Convert videos, music, pictures, documents and PDFs, all at once and all on this computer.'),
        Shelf('fleece', 'Fleece', 'Local AI', 'Chat with AI models that run on your own computer, or write code with an assistant.'),
    )),
)

ALL = {s.repo: s for _, shelves in GROUPS for s in shelves}

# The order the Spotlight banner goes through. Apps that are not out yet are
# skipped until they are, except the ones listed in SPOTLIGHT_LATER.
SPOTLIGHT = ('quill', 'plot', 'dais', 'folio', 'thrum', 'fireside', 'cocoon', 'finch', 'current')
SPOTLIGHT_LATER = ('fathom', 'glint')
