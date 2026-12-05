#!/usr/bin/env python3
"""The next app version, by the rules of peanuts/docs/RELEASING.md, and a check of peanuts/VERSION.

Versions are X.Y.Z or X.Y.Z.W (W is a hotfix; a version without it is written with three numbers):

    python3 peanuts/scripts/bump_version.py patch            # 0.1.11 -> 0.1.12 (a regular release, Z; a hotfix number is dropped)
    python3 peanuts/scripts/bump_version.py minor            # 0.1.11 -> 0.2.0 (a large release, Y)
    python3 peanuts/scripts/bump_version.py major            # 0.1.11 -> 1.0.0
    python3 peanuts/scripts/bump_version.py hotfix           # 0.1.11 -> 0.1.11.1, 0.1.11.1 -> 0.1.11.2
    python3 peanuts/scripts/bump_version.py --set 0.1.20     # an explicit version; it must be above the current one
    python3 peanuts/scripts/bump_version.py patch --write    # also write peanuts/VERSION
    python3 peanuts/scripts/bump_version.py --check          # exit 1 if peanuts/VERSION is not a valid version
    python3 peanuts/scripts/bump_version.py --check --base origin/main   # and it is above the version on that ref

A bump prints "<old> <new> <version code>" (the code android/app/build.gradle computes from the version). The limits are the build's: Y up to 99,
Z up to 999 and W up to 99 fit the version code; X is kept to 99 as well. After a bump, run games_catalog.py and issue_forms.py (RELEASING.md);
.github/workflows/bump-version.yml does, and opens the pull request.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION_FILE = 'peanuts/VERSION'
VERSION = re.compile(r'^(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?$')
LIMITS = (99, 99, 999, 99)   # X, Y, Z, W
KINDS = ('patch', 'minor', 'major', 'hotfix')


class VersionError(Exception):
    pass


def parse(text):
    """(X, Y, Z, W) of "X.Y.Z" or "X.Y.Z.W"; a missing W is 0. A suffix ("0.1.1-test") is not a release version"""
    m = VERSION.match(text.strip())
    if not m:
        raise VersionError(f'"{text.strip()}" is not X.Y.Z or X.Y.Z.W')
    v = tuple(int(g or 0) for g in m.groups())
    for name, n, top in zip('XYZW', v, LIMITS):
        if n > top:
            raise VersionError(f'{name} is {n} in "{text.strip()}", the version code has room for up to {top}: pass -PnxVersionCode to build it')
    return v


def fmt(v):
    """Three numbers, or four with a hotfix (W = 0 is not written)"""
    return '.'.join(str(n) for n in (v if v[3] else v[:3]))


def version_code(v):
    """What android/app/build.gradle makes of the version: X*10^7 + Y*10^5 + Z*10^2 + W"""
    return v[0] * 10**7 + v[1] * 10**5 + v[2] * 10**2 + v[3]


def bump(current, kind):
    x, y, z, w = parse(current)
    if kind == 'patch':
        new = (x, y, z + 1, 0)
    elif kind == 'minor':
        new = (x, y + 1, 0, 0)
    elif kind == 'major':
        new = (x + 1, 0, 0, 0)
    elif kind == 'hotfix':
        new = (x, y, z, w + 1)
    else:
        raise VersionError(f'unknown bump "{kind}" (one of {", ".join(KINDS)})')
    return fmt(parse(fmt(new)))   # parsed again: the limits apply to the new version


def read_version(root=ROOT):
    return (Path(root) / VERSION_FILE).read_text(encoding='utf-8').strip()


def version_on(ref, root=ROOT):
    out = subprocess.run(['git', 'show', f'{ref}:{VERSION_FILE}'], cwd=root, capture_output=True, text=True)
    if out.returncode:
        raise VersionError(f'no {VERSION_FILE} on {ref}: {out.stderr.strip()}')
    return out.stdout.strip()


def check(root=ROOT, base=None):
    """The current version as a tuple; with a base ref it must be above that ref's version (equal is fine: the file is not changed)"""
    v = parse(read_version(root))
    if base:
        b = parse(version_on(base, root))
        if v < b:
            raise VersionError(f'{fmt(v)} is below {fmt(b)} on {base}: a version only goes up')
    return v


def main(argv, root=ROOT):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('kind', nargs='?', choices=KINDS, help='which number to raise')
    p.add_argument('--set', dest='explicit', metavar='X.Y.Z[.W]', help='an explicit version, above the current one')
    p.add_argument('--write', action='store_true', help=f'write {VERSION_FILE}')
    p.add_argument('--check', action='store_true', help=f'check {VERSION_FILE} instead of bumping')
    p.add_argument('--base', metavar='REF', help='with --check: the version must not be below the one on this git ref')
    a = p.parse_args(argv)
    try:
        if a.check:
            v = check(root, a.base)
            print(f'OK: {VERSION_FILE} is {fmt(v)} (version code {version_code(v)})')
            return 0
        if bool(a.kind) == bool(a.explicit):
            raise VersionError('give one of patch, minor, major, hotfix, or --set X.Y.Z')
        old = read_version(root)
        new = fmt(parse(a.explicit)) if a.explicit else bump(old, a.kind)
        if parse(new) <= parse(old):
            raise VersionError(f'{new} is not above {old}')
        if a.write:
            (Path(root) / VERSION_FILE).write_text(new + '\n', encoding='utf-8')
        print(old, new, version_code(parse(new)))
        return 0
    except VersionError as e:
        print(f'bump_version.py: {e}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
