"""Whether a newer Ynote is out, and what each newer release changed.

GitHub is asked only when Help's Check for updates is clicked, never by
itself: Ynote does not reach the network unasked. Nothing is installed; the
release page, which the result offers, has the package.
"""
import json
import os
import re
import urllib.request

from . import __version__

# The project's releases, newest first. YNOTE_RELEASES_URL asks another
# place, as the end-to-end tests do, which serve releases of their own.
RELEASES_URL = 'https://api.github.com/repos/vacu9708/ynote/releases?per_page=30'
# The release notes shown, at most: enough for any release.
NOTES_CHARS = 4000


def version_of(text):
    """2.9.0 in Release_2.9.0, as (2, 9, 0), or None."""
    match = re.search(r'(\d+)\.(\d+)\.(\d+)', text or '')
    return tuple(int(n) for n in match.groups()) if match else None


def newer_releases(releases, current=None):
    """The releases after the current version, this Ynote's by default,
    newest first, as [{'version', 'notes'}]; drafts and pre-releases left
    out."""
    mine = version_of(current or __version__) or (0, 0, 0)
    found = []
    for release in releases if isinstance(releases, list) else []:
        if not isinstance(release, dict) or release.get('draft') or release.get('prerelease'):
            continue
        version = version_of(release.get('tag_name'))
        if version and version > mine:
            notes = release.get('body') if isinstance(release.get('body'), str) else ''
            found.append((version, notes.strip()[:NOTES_CHARS]))
    found.sort(reverse=True)
    return [{'version': '.'.join(map(str, v)), 'notes': notes} for v, notes in found]


def check(timeout=10):
    """{'state': 'new', 'releases': [...]}, {'state': 'latest'}, or
    {'state': 'error'} when the releases cannot be had."""
    url = os.environ.get('YNOTE_RELEASES_URL') or RELEASES_URL
    request = urllib.request.Request(url, headers={
        'Accept': 'application/vnd.github+json', 'User-Agent': 'Ynote'})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            releases = json.load(response)
    except (OSError, ValueError):
        return {'state': 'error'}
    if not isinstance(releases, list):
        return {'state': 'error'}
    newer = newer_releases(releases)
    return {'state': 'new', 'releases': newer} if newer else {'state': 'latest'}
