"""peanuts/scripts/bump_version.py: the next version by RELEASING.md's rules, the limits of the version code, and the check of peanuts/VERSION."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import bump_version as bv


def run(argv, root):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = bv.main(argv, root)
    return code, out.getvalue().strip(), err.getvalue().strip()


class Bump(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(bv.bump('0.1.11', 'patch'), '0.1.12')
        self.assertEqual(bv.bump('0.1.11.3', 'patch'), '0.1.12', 'a regular release drops the hotfix number')
        self.assertEqual(bv.bump('0.1.11', 'minor'), '0.2.0')
        self.assertEqual(bv.bump('0.1.11.1', 'minor'), '0.2.0')
        self.assertEqual(bv.bump('0.1.11', 'major'), '1.0.0')
        self.assertEqual(bv.bump('0.1.11', 'hotfix'), '0.1.11.1')
        self.assertEqual(bv.bump('0.1.11.1', 'hotfix'), '0.1.11.2')

    def test_writing(self):
        self.assertEqual(bv.fmt((0, 1, 11, 0)), '0.1.11', 'a hotfix 0 is not written')
        self.assertEqual(bv.fmt((0, 1, 11, 1)), '0.1.11.1')

    def test_version_code_is_the_builds(self):
        # android/app/build.gradle and RELEASING.md: 0.1.11 is 101100, 0.1.11.1 is 101101, 0.2.0 is 200000
        self.assertEqual(bv.version_code(bv.parse('0.1.11')), 101100)
        self.assertEqual(bv.version_code(bv.parse('0.1.11.1')), 101101)
        self.assertEqual(bv.version_code(bv.parse('0.2.0')), 200000)

    def test_limits(self):
        with self.assertRaises(bv.VersionError):
            bv.parse('0.100.0')
        with self.assertRaises(bv.VersionError):
            bv.bump('0.1.999', 'patch')
        with self.assertRaises(bv.VersionError):
            bv.bump('0.99.5', 'minor')
        with self.assertRaises(bv.VersionError):
            bv.bump('0.1.1.99', 'hotfix')
        self.assertEqual(bv.bump('0.1.998', 'patch'), '0.1.999')

    def test_not_a_release_version(self):
        for bad in ('0.1', '0.1.x', '0.1.11-test', 'v0.1.11', '', '0.1.11.1.1'):
            with self.assertRaises(bv.VersionError, msg=bad):
                bv.parse(bad)


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'peanuts').mkdir()
        (self.root / bv.VERSION_FILE).write_text('0.1.11\n')

    def tearDown(self):
        self.tmp.cleanup()

    def version(self):
        return (self.root / bv.VERSION_FILE).read_text()

    def test_dry_run_changes_nothing(self):
        self.assertEqual(run(['patch'], self.root), (0, '0.1.11 0.1.12 101200', ''))
        self.assertEqual(self.version(), '0.1.11\n')

    def test_write(self):
        self.assertEqual(run(['hotfix', '--write'], self.root)[0], 0)
        self.assertEqual(self.version(), '0.1.11.1\n')

    def test_set_must_go_up(self):
        self.assertEqual(run(['--set', '0.1.20', '--write'], self.root)[:2], (0, '0.1.11 0.1.20 102000'))
        self.assertEqual(self.version(), '0.1.20\n')
        code, _, err = run(['--set', '0.1.20'], self.root)
        self.assertEqual(code, 1)
        self.assertIn('not above', err)
        self.assertEqual(run(['--set', '0.1.3'], self.root)[0], 1, 'a lower version is refused')

    def test_needs_one_choice(self):
        self.assertEqual(run([], self.root)[0], 1)
        self.assertEqual(run(['patch', '--set', '0.2.0'], self.root)[0], 1)

    def test_check(self):
        self.assertEqual(run(['--check'], self.root), (0, 'OK: peanuts/VERSION is 0.1.11 (version code 101100)', ''))
        (self.root / bv.VERSION_FILE).write_text('0.1.11-test\n')
        code, _, err = run(['--check'], self.root)
        self.assertEqual(code, 1)
        self.assertIn('is not X.Y.Z', err)

    def test_workflow_uses_the_script(self):
        wf = (Path(__file__).resolve().parents[2] / '.github/workflows/bump-version.yml').read_text(encoding='utf-8')
        self.assertIn('peanuts/scripts/bump_version.py', wf)
        for line in wf.splitlines():
            if 'inputs.' in line and not line.lstrip().startswith('#'):
                self.assertRegex(line, r'^\s+[A-Z_]+: \$\{\{ inputs\.\w+ \}\}$', 'an input only goes into an env value, never into a shell line')


if __name__ == '__main__':
    unittest.main()
