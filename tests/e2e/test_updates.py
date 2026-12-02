"""B18-B28. Check for updates, in Help's About: see BEHAVIORS.md.

The releases are served from inside the test, in GitHub's form, at the
address Ynote is given to ask instead of GitHub's (YNOTE_RELEASES_URL), with
packages beside them. The terminal an update installs in is a fake one that
only writes down what it was asked to run: the containers must not install.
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


PACKAGE = b'!<arch>\ndebian-binary   0 0 0 100644 4 `\n2.0\n'


def serve(app, releases, failures=0, package=PACKAGE, latest=None):
    """Releases served to Ynote, which then asks for them there; the first
    failures asks are answered with a server error. {base} in a release is
    where this server is, and /packages/<name> is package, or an error
    page when it is None. /releases/latest is latest, or not found, as
    GitHub answers with no release out."""
    asked = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            if self.path.startswith('/packages/'):
                body = package if package is not None else b'<html>not found</html>'
            elif self.path.endswith('/latest') and latest is None:
                self.send_error(404)
                return
            elif self.path.endswith('/latest'):
                body = json.dumps(latest).encode()
            elif len(asked) <= failures:
                self.send_error(503)
                return
            else:
                base = f'http://127.0.0.1:{server.server_address[1]}'
                body = json.dumps(releases).replace('{base}', base).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/octet-stream')
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    app.env['YNOTE_RELEASES_URL'] = f'http://127.0.0.1:{server.server_address[1]}/releases'
    return asked


def with_package(release, name='ynote_99.1.0.deb'):
    return dict(release, assets=[{'browser_download_url': '{base}/packages/' + name}])


def fake_terminal(app):
    """A terminal that keeps what it was given to run, and the commands in
    it, in ~/launcher and ~/commands, and runs none of them."""
    bin_dir = os.path.join(app.home, 'bin')
    os.makedirs(bin_dir, exist_ok=True)
    path = os.path.join(bin_dir, 'x-terminal-emulator')
    with open(path, 'w') as f:
        f.write('#!/bin/sh\nshift\ncp "$1" "$HOME/launcher"\n'
                'rc=$(sed -n "s/.*--rcfile \\([^ ]*\\) .*/\\1/p" "$1" | tr -d "\'")\n'
                'cp "$rc" "$HOME/commands"\n')
    os.chmod(path, 0o755)
    app.env['PATH'] = bin_dir + ':' + os.environ['PATH']


def downloaded(app, name='ynote_99.1.0.deb'):
    return os.path.join(app.home, 'Downloads', name)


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


def test_B28_a_release_out_but_not_yet_in_githubs_list_is_shown(app, inp):
    # GitHub's list lags behind a release just out, its newest release not.
    serve(app, [RELEASES[0], RELEASES[-1]], latest={'tag_name': 'Release_99.3.0', 'body': '- Just out'})
    text = checked(app, inp, 'Ynote 99.3.0 is out')
    assert text.index('99.3.0') < text.index('Just out') < text.index('99.1.0') < text.index('Faster startup')


def test_B20_github_out_of_reach_says_so_and_try_again_asks_again(app, inp):
    asked = serve(app, [RELEASES[-1]], failures=1)
    checked(app, inp, 'Could not reach GitHub')
    click_in_help(app, inp, 'Try again')
    wait_until(lambda: 'This is the latest version' in help_text(help_window(app)), what='asked again')
    assert len([a for a in asked if not a.endswith('/latest')]) == 2


def test_B21_nothing_is_asked_until_check_for_updates_is_clicked(app, inp):
    asked = serve(app, RELEASES)
    start(app, 'hello')
    inp.key('F1')
    help_window(app)
    from tests.e2e.driver import settle
    settle(1)
    assert asked == []


def test_B22_download_saves_the_newest_package_in_downloads(app, inp):
    serve(app, [with_package(RELEASES[0]), RELEASES[2]])
    checked(app, inp, 'Ynote 99.1.0 is out')
    click_in_help(app, inp, 'Download')
    wait_until(lambda: 'ynote_99.1.0.deb is in Downloads' in help_text(help_window(app)), what='downloaded')
    with open(downloaded(app), 'rb') as f:
        assert f.read() == PACKAGE
    assert os.listdir(os.path.dirname(downloaded(app))) == ['ynote_99.1.0.deb']


def test_B23_install_installs_what_was_downloaded_in_a_terminal(app, inp):
    serve(app, [with_package(RELEASES[0])])
    fake_terminal(app)
    checked(app, inp, 'Ynote 99.1.0 is out')
    click_in_help(app, inp, 'Download')
    click_in_help(app, inp, 'Install')
    wait_until(lambda: os.path.exists(os.path.join(app.home, 'commands')), what='the terminal')
    with open(os.path.join(app.home, 'commands')) as f:
        assert f'sudo apt install {downloaded(app)}\n' in f.read()
    wait_until(lambda: 'Installing in a terminal' in help_text(help_window(app)), what='installing')


def test_B24_a_download_that_is_not_a_package_is_dropped_and_try_again_asks_again(app, inp):
    asked = serve(app, [with_package(RELEASES[0])], package=None)
    checked(app, inp, 'Ynote 99.1.0 is out')
    click_in_help(app, inp, 'Download')
    wait_until(lambda: 'The download failed' in help_text(help_window(app)), what='the failure')
    assert not os.path.exists(os.path.join(app.home, 'Downloads')) or os.listdir(os.path.join(app.home, 'Downloads')) == []
    click_in_help(app, inp, 'Try again')
    wait_until(lambda: len([a for a in asked if a.startswith('/packages/')]) == 2, what='asked again')


def test_B25_a_release_with_no_package_offers_its_page(app, inp):
    serve(app, [RELEASES[0]])
    checked(app, inp, 'Get it')
    assert 'Download' not in help_text(help_window(app))


def test_B26_a_ynote_run_from_source_offers_the_release_page(app, inp):
    import shutil
    shutil.copytree('/usr/share/ynote', os.path.join(app.home, 'source'))
    app.command = ['python3', os.path.join(app.home, 'source', 'ynote.py')]
    serve(app, [with_package(RELEASES[0])])
    checked(app, inp, 'Get it')
    assert 'Download' not in help_text(help_window(app))


def test_B27_no_terminal_says_what_to_run(app, inp):
    # The containers have none; this holds the test to it.
    import shutil
    assert not any(shutil.which(t) for t in ('xdg-terminal-exec', 'x-terminal-emulator', 'gnome-terminal'))
    serve(app, [with_package(RELEASES[0])])
    checked(app, inp, 'Ynote 99.1.0 is out')
    click_in_help(app, inp, 'Download')
    click_in_help(app, inp, 'Install')
    # The command wraps where the line ends, in the middle of the path, as
    # the text is read: compared as the same characters, whatever the breaks.
    squeezed = lambda text: ''.join(text.split())
    wait_until(lambda: squeezed(f'Run sudo apt install {downloaded(app)}') in squeezed(help_text(help_window(app))),
               what='the command')
