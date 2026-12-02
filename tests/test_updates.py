import http.server
import threading

from ynote import updates


def test_newer_releases_are_those_after_the_version_newest_first():
    releases = [
        {'tag_name': 'Release_2.9.0', 'body': 'nine'},
        {'tag_name': 'Release_2.10.0', 'body': ' ten '},
        {'tag_name': 'Release_2.8.1', 'body': 'same'},
        {'tag_name': 'Release_2.11.0', 'body': 'draft', 'draft': True},
        {'tag_name': 'Release_3.0.0', 'body': 'pre', 'prerelease': True},
        {'tag_name': 'no version', 'body': 'x'},
        'not a release',
    ]
    assert updates.newer_releases(releases, '2.8.1') == [
        {'version': '2.10.0', 'notes': 'ten', 'deb': ''}, {'version': '2.9.0', 'notes': 'nine', 'deb': ''}]


def test_no_newer_release_is_none():
    assert updates.newer_releases([{'tag_name': 'Release_2.8.1'}], '2.8.1') == []
    assert updates.newer_releases({'message': 'rate limited'}, '2.8.1') == []


def serve(body, status=200):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(status)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f'http://127.0.0.1:{server.server_address[1]}/'


def test_check_says_new_latest_or_error(monkeypatch):
    monkeypatch.setattr(updates, '__version__', '1.0.0')
    monkeypatch.setenv('YNOTE_RELEASES_URL', serve(b'[{"tag_name": "Release_1.1.0", "body": "- a"}]'))
    assert updates.check() == {'state': 'new', 'releases': [{'version': '1.1.0', 'notes': '- a', 'deb': ''}],
                               'canInstall': False}
    monkeypatch.setenv('YNOTE_RELEASES_URL', serve(b'[{"tag_name": "Release_1.0.0"}]'))
    assert updates.check() == {'state': 'latest'}
    for body, status in [(b'not json', 200), (b'{"message": "x"}', 200), (b'', 503)]:
        monkeypatch.setenv('YNOTE_RELEASES_URL', serve(body, status))
        assert updates.check() == {'state': 'error'}, body


def test_check_adds_the_newest_release_the_list_lacks_yet(monkeypatch):
    monkeypatch.setattr(updates, '__version__', '1.0.0')

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            latest = self.path.endswith('/latest')
            body = b'{"tag_name": "Release_1.2.0"}' if latest else b'[{"tag_name": "Release_1.1.0"}]'
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv('YNOTE_RELEASES_URL', f'http://127.0.0.1:{server.server_address[1]}/releases?per_page=30')
    assert [r['version'] for r in updates.check()['releases']] == ['1.2.0', '1.1.0']


def test_latest_url_is_beside_the_list():
    assert updates.latest_url(updates.RELEASES_URL) == 'https://api.github.com/repos/vacu9708/ynote/releases/latest'


def test_a_package_is_taken_only_from_the_projects_releases(monkeypatch):
    monkeypatch.delenv('YNOTE_RELEASES_URL', raising=False)
    ours = 'https://github.com/vacu9708/ynote/releases/download/Release_2.9.0/ynote_2.9.0.deb'
    assert updates.deb_url({'assets': [{'browser_download_url': 'https://example.com/x.zip'},
                                       {'browser_download_url': ours}]}) == ours
    assert updates.deb_url({'assets': [{'browser_download_url': 'https://evil.example/ynote_9.deb'}]}) == ''
    assert updates.deb_url({'assets': 'none'}) == ''


def test_a_download_is_kept_only_when_it_is_a_deb(monkeypatch, tmp_path):
    monkeypatch.setattr(updates, 'downloads_folder', lambda: str(tmp_path))
    path = updates.download(serve(b'!<arch>\ndebian-binary') + 'ynote_9.0.0.deb')
    assert path == str(tmp_path / 'ynote_9.0.0.deb') and open(path, 'rb').read().startswith(b'!<arch>')
    import pytest
    with pytest.raises(OSError):
        updates.download(serve(b'<html>not found</html>') + 'ynote_9.0.1.deb')
    with pytest.raises(OSError):
        updates.download(serve(b'', 404) + 'ynote_9.0.2.deb')
    with pytest.raises(OSError):
        updates.download(serve(b'!<arch>\n') + 'evil;rm -rf.deb')
    assert sorted(p.name for p in tmp_path.iterdir()) == ['ynote_9.0.0.deb']


def test_the_install_command_quotes_the_path():
    assert updates.install_command('/home/a b/Downloads/ynote_9.deb') == \
        "sudo apt install '/home/a b/Downloads/ynote_9.deb'"
