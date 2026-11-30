"""Makes the snap's WebKit run its helper processes from the snap.

WebKit starts its web and network processes from a folder whose path is
built into the library, /usr/lib/<triplet>/webkit2gtk-4.1, with no setting
to change it. A classic snap runs on the host's files, where that folder is
the host's WebKit, of another version, or missing. So the path in the
library is overwritten with one of the same length that leads into the
snap: <snap>////…/wk, where wk links to the snap's folder.

    python3 relocate.py <part install folder> <the snap's path when installed>
"""
import glob
import os
import subprocess
import sys

TRIPLET = 'x86_64-linux-gnu'


def main(prime, installed):
    old = f'/usr/lib/{TRIPLET}/webkit2gtk-4.1'.encode()
    pad = len(old) - len(installed) - len('/wk')
    if pad < 1:
        sys.exit(f'relocate: {installed} is too long to stand for {old.decode()}')
    new = (installed + '/' * pad + '/wk').encode()
    assert len(new) == len(old)

    libs = glob.glob(f'{prime}/usr/lib/{TRIPLET}/libwebkit2gtk-4.1.so.0.*')
    if len(libs) != 1:
        sys.exit(f'relocate: expected one WebKit library, found {libs}')
    with open(libs[0], 'rb') as f:
        data = f.read()
    # The folder itself, and its injected-bundle/ inside.
    count = data.count(old + b'\0') + data.count(old + b'/')
    if count != data.count(old) or count == 0:
        sys.exit(f'relocate: {old.decode()} appears in an unexpected form')
    # A new file, as the primed one may be a hard link to the staged one.
    with open(libs[0] + '.new', 'wb') as f:
        f.write(data.replace(old, new))
    os.chmod(libs[0] + '.new', os.stat(libs[0]).st_mode)
    os.replace(libs[0] + '.new', libs[0])

    link = os.path.join(prime, 'wk')
    if os.path.lexists(link):
        os.remove(link)
    os.symlink(f'usr/lib/{TRIPLET}/webkit2gtk-4.1', link)

    # GSettings schemas, compiled once here since their file holds no paths.
    subprocess.run(['glib-compile-schemas', f'{prime}/usr/share/glib-2.0/schemas'],
                   check=True)
    print(f'relocate: WebKit runs its processes from {new.decode()} ({count} places)')


if __name__ == '__main__':
    main(*sys.argv[1:])
