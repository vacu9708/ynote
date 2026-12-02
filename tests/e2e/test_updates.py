"""B18-B21. Check for updates, in Help's About: see BEHAVIORS.md.

The releases are served from inside the test, in GitHub's form, at the
address Ynote is given to ask instead of GitHub's (YNOTE_RELEASES_URL).
"""
import http.server
import json
import os
import threading

from tests.e2e.driver import Atspi, center, find_all, name, role, showing, wait_until
from tests.e2e.web import fake_browser, start

RELEASES = [
    {'tag_name': 'Release_99.1.0', 'body': '- Faster startup\n- A **fixed** crash'},
    {'tag_name': 'Release_99.2.0', 'body': 'draft notes', 'draft': True},
    {'tag_name': 'Release_99.0.0', 'body': '## New\n- Big feature'},
    {'tag_name': 'Release_1.0.0', 'body': 'Long ago'},
]


def serve(app, releases, failures=0):
    """Releases served to Ynote, which then asks for them there; the first
    failures asks are answered with a server error."""
    body = json.dumps(releases).encode()
    asked = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            if len(asked) <= failures:
                self.send_error(503)
                return
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    app.env['YNOTE_RELEASES_URL'] = f'http://127.0.0.1:{server.server_address[1]}/releases'
    return asked


def help_window(app):
    def shown():
        return next((w for w in app.windows() if role(w) == 'window' and 'Ynote' in help_text(w)), None)
    return wait_until(shown, what='Help')


def help_text(window):
    texts = []
    for acc in find_all(window, lambda a: a.get_text_iface() is not None, limit=60):
        try:
            texts.append(Atspi.Text.get_text(acc, 0, Atspi.Text.get_character_count(acc)))
        except Exception:
            pass
    return ' '.join(texts)


def click_in_help(app, inp, label):
    item = wait_until(lambda: next((a for a in find_all(help_window(app), lambda a: name(a) == label)
                                    if showing(a)), None), what=f'{label!r} in Help')
    inp.click(*center(item))


def checked(app, inp, expected):
    """Help opened, Check for updates clicked, and its text once it holds
    expected."""
    start(app, 'hello')
    inp.key('F1')
    click_in_help(app, inp, 'Check for updates')
    return wait_until(lambda: expected in help_text(help_window(app)) and help_text(help_window(app)),
                      what=repr(expected))


def test_B18_a_newer_ynote_is_shown_with_what_each_newer_release_changed(app, inp):
    serve(app, RELEASES)
    opened = fake_browser(app.home)
    text = checked(app, inp, 'Ynote 99.1.0 is out')
    # Every newer release, newest first, its notes as text; no draft, no
    # older one.
    assert text.index('99.1.0') < text.index('Faster startup') < text.index('99.0.0') < text.index('Big feature')
    assert 'A fixed crash' in text
    assert '99.2.0' not in text and 'Long ago' not in text
    click_in_help(app, inp, 'Get it')
    wait_until(lambda: os.path.exists(opened), what='the release opened')
    with open(opened) as f:
        assert f.read().split() == ['https://github.com/vacu9708/ynote/releases/latest']


def test_B19_the_latest_version_says_so(app, inp):
    serve(app, [RELEASES[-1]])
    checked(app, inp, 'This is the latest version')


def test_B20_github_out_of_reach_says_so_and_try_again_asks_again(app, inp):
    asked = serve(app, [RELEASES[-1]], failures=1)
    checked(app, inp, 'Could not reach GitHub')
    click_in_help(app, inp, 'Try again')
    wait_until(lambda: 'This is the latest version' in help_text(help_window(app)), what='asked again')
    assert len(asked) == 2


def test_B21_nothing_is_asked_until_check_for_updates_is_clicked(app, inp):
    asked = serve(app, RELEASES)
    start(app, 'hello')
    inp.key('F1')
    help_window(app)
    from tests.e2e.driver import settle
    settle(1)
    assert asked == []
