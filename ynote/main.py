import os
import sys

from . import __version__


def main(argv=None):
    if argv is None:
        argv = sys.argv

    if '--version' in argv[1:]:
        print(f'Ynote {__version__}')
        return 0
    # `ynote read NOTE` and the others: a request to the Ynote running.
    from . import cli
    if argv[1:2] and argv[1] in cli.COMMANDS:
        return cli.main(argv[1:])
    if argv[1:2] in (['--help'], ['-h']):
        print(cli.USAGE)
        return 0

    # Ynote needs GTK's X11 backend (see ARCHITECTURE.md). GTK reads this when
    # it loads, so set it before importing the app. Left unset, GTK prefers any
    # Wayland socket it finds, even the desktop's own from an SSH session.
    os.environ['GDK_BACKEND'] = 'x11'
    # An input method such as Korean's, through ibus, gets each key and
    # answers it with text or with the key back. Answered asynchronously, as
    # by default, a busy computer can take the keys out of order: Enter after
    # a Korean word could land after the next word has started, which then
    # starts on the line before. Ynote has ibus answer each key in turn.
    os.environ.setdefault('IBUS_ENABLE_SYNC_MODE', '1')
    # Over SSH the display names an accessibility bus of another computer,
    # which crashed Ynote.
    from . import a11y
    a11y.use_local_bus()
    from .app import PostItApp

    app = PostItApp()
    return app.run(argv)


if __name__ == '__main__':
    sys.exit(main())
