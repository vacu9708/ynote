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
        {'version': '2.10.0', 'notes': 'ten'}, {'version': '2.9.0', 'notes': 'nine'}]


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
    assert updates.check() == {'state': 'new', 'releases': [{'version': '1.1.0', 'notes': '- a'}]}
    monkeypatch.setenv('YNOTE_RELEASES_URL', serve(b'[{"tag_name": "Release_1.0.0"}]'))
    assert updates.check() == {'state': 'latest'}
    for body, status in [(b'not json', 200), (b'{"message": "x"}', 200), (b'', 503)]:
        monkeypatch.setenv('YNOTE_RELEASES_URL', serve(body, status))
        assert updates.check() == {'state': 'error'}, body
