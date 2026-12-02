"""Whether a newer Ynote is out, what each newer release changed, and its
package, downloaded and installed when asked.

GitHub is asked only when Help's Check for updates is clicked, never by
itself: Ynote does not reach the network unasked. A Ynote installed from its
.deb downloads the newest one into the Downloads folder when asked, and
installs it in a terminal, where apt asks for the password, in sight; run
otherwise, as from source, it offers the release page.
"""
import json
import os
import re
import shlex
import urllib.parse
import urllib.request

from gi.repository import GLib

from . import __version__

# The project's releases, newest first. YNOTE_RELEASES_URL asks another
# place, as the end-to-end tests do, which serve releases of their own.
RELEASES_URL = 'https://api.github.com/repos/vacu9708/ynote/releases?per_page=30'
# The release notes shown, at most: enough for any release.
NOTES_CHARS = 4000
# Where the project's packages are; a package anywhere else is not taken.
PACKAGES_URL = 'https://github.com/vacu9708/ynote/releases/download/'
# Where the .deb installs Ynote.
INSTALLED_DIR = '/usr/share/ynote/'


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
            found.append((version, notes.strip()[:NOTES_CHARS], deb_url(release)))
    found.sort(reverse=True)
    return [{'version': '.'.join(map(str, v)), 'notes': notes, 'deb': deb}
            for v, notes, deb in found]


def deb_url(release):
    """The address of a release's .deb, where the project's packages are,
    or ''. The tests serve releases of their own, with packages beside them
    (YNOTE_RELEASES_URL)."""
    for asset in release.get('assets') or []:
        if not isinstance(asset, dict):
            continue
        url = asset.get('browser_download_url')
        if not isinstance(url, str) or not url.endswith('.deb'):
            continue
        if url.startswith(PACKAGES_URL) or os.environ.get('YNOTE_RELEASES_URL'):
            return url
    return ''


def installed_from_deb():
    """Whether this Ynote is the one its .deb installed."""
    return os.path.realpath(__file__).startswith(INSTALLED_DIR)


def downloads_folder():
    folder = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
    if not folder or os.path.realpath(folder) == os.path.realpath(os.path.expanduser('~')):
        folder = os.path.expanduser('~/Downloads')
    return folder


def download(url, timeout=60):
    """The package at url saved in the Downloads folder, under its own name,
    as its path; OSError when it cannot be had, or is not a .deb (an error
    page, say)."""
    name = os.path.basename(urllib.parse.urlparse(url).path)
    if not re.fullmatch(r'[\w.+-]+\.deb', name):
        raise OSError(f'not a package name: {name!r}')
    folder = downloads_folder()
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    part = path + '.part'
    request = urllib.request.Request(url, headers={'User-Agent': 'Ynote'})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response, open(part, 'wb') as f:
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                f.write(chunk)
        with open(part, 'rb') as f:
            # A .deb is an ar archive.
            if f.read(8) != b'!<arch>\n':
                raise OSError('not a .deb')
        os.replace(part, path)
    finally:
        if os.path.exists(part):
            os.remove(part)
    return path


def install_command(path):
    """What installs the package at path, run in a terminal."""
    return f'sudo apt install {shlex.quote(path)}'


def _ask(url, timeout):
    request = urllib.request.Request(url, headers={
        'Accept': 'application/vnd.github+json', 'User-Agent': 'Ynote'})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def latest_url(releases_url):
    """The newest release's address, beside the list's."""
    return releases_url.split('?')[0].rstrip('/') + '/latest'


def check(timeout=10):
    """{'state': 'new', 'releases': [...]}, {'state': 'latest'}, or
    {'state': 'error'} when the releases cannot be had.

    GitHub's list of releases can lack a new release for a while after it is
    out, 15 minutes and more for 2.9.2, while its newest release already
    names it: so the newest is asked for too, and added when the list lacks
    it. The list alone has the releases between, with what each changed."""
    url = os.environ.get('YNOTE_RELEASES_URL') or RELEASES_URL
    try:
        releases = _ask(url, timeout)
    except (OSError, ValueError):
        return {'state': 'error'}
    if not isinstance(releases, list):
        return {'state': 'error'}
    try:
        latest = _ask(latest_url(url), timeout)
    except (OSError, ValueError):
        latest = None
    if isinstance(latest, dict) and latest.get('tag_name') not in [
            r.get('tag_name') for r in releases if isinstance(r, dict)]:
        releases = [latest] + releases
    newer = newer_releases(releases)
    if not newer:
        return {'state': 'latest'}
    return {'state': 'new', 'releases': newer,
            'canInstall': bool(newer[0]['deb']) and installed_from_deb()}
