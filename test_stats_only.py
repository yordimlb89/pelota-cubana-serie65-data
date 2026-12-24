"""Exercise the offseason job offline against a copy of the committed archive."""
import contextlib, io, json, os, runpy, shutil, signal, sys, tempfile, unittest
from html import escape
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse
from merge import merge

ROOT = Path(__file__).resolve().parent


def page(tables, team):
    html = ['<html><meta charset="utf-8"><body>LXV SERIE NACIONAL']
    for table in tables:
        columns = table['columns']
        keep = [i for i, name in enumerate(columns) if not team or name != 'Equipo']
        kind = table['group'].replace('Defensa', 'Fildeo')
        html.append(f'<table id="{kind}"><tr>')
        html.extend('<th>' + escape(columns[i]) + '</th>' for i in keep)
        html.append('</tr>')
        for row in table['rows']:
            if team and row[columns.index('Equipo')] != team:
                continue
            html.append('<tr class="dxgvDataRow">')
            html.extend('<td>' + escape(str(row[i])) + '</td>' for i in keep)
            html.append('</tr>')
        html.append('</table>')
    return io.BytesIO(''.join(html).encode())


class WeeklyStats(unittest.TestCase):
    def check_refresh(self, offline):
        initial = json.loads((ROOT / 'data.json').read_text())
        stats = {r['title'].split()[1]: initial['reports'][r['id']]['structured']
                 for r in initial['records'] if r['kind'] == 'Estadísticas'}
        calls = []

        def request(url, **kwargs):
            calls.append(url)
            if offline:
                raise TimeoutError('offline test')
            team = parse_qs(urlparse(url).query)['eq'][0]
            if team == 'snb':
                return page(stats['colectivas'], None)
            return page(stats['individuales'], team)

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ('data.json', 'update.py'):
                shutil.copyfile(ROOT / name, root / name)
            cache = root / 'cache'
            cache.mkdir()
            (cache / 'checkpoint.json').write_text(json.dumps({
                'schema': 1, 'snapshot': {'edition': 65, 'updatedAt': '9999'}, 'reports': {}}))
            previous = signal.getsignal(signal.SIGTERM)
            try:
                with patch.dict(os.environ, SERIE65_CACHE_DIR=str(cache), GITHUB_STEP_SUMMARY=''), \
                     patch.object(sys, 'argv', ['update.py', '--stats-only']), \
                     patch('urllib.request.urlopen', side_effect=request), patch('time.sleep'), \
                     contextlib.redirect_stdout(io.StringIO()):
                    try:
                        runpy.run_path(str(root / 'update.py'))
                    except SystemExit as exc:
                        self.assertEqual(exc.code, 2)
                        self.assertTrue(offline or initial['verification']['differences'])
            finally:
                signal.signal(signal.SIGTERM, previous)
            candidate = json.loads((root / 'data.json').read_text())
        self.assertEqual(len(calls), 34 if offline else 17)
        self.assertEqual({urlparse(url).path for url in calls}, {'/estadisticas/estadisticas'})
        self.assertEqual(len({parse_qs(urlparse(url).query)['eq'][0] for url in calls}), 17)
        for out in (candidate, merge(initial, candidate)):
            self.assertEqual(out['snapshot']['games'], initial['snapshot']['games'])
            self.assertEqual(out['snapshot']['completed'], initial['snapshot']['completed'])
            self.assertEqual(out['sources'], initial['sources'])
            self.assertEqual(out['verification']['validatedBoxscores'], initial['verification']['validatedBoxscores'])
            for record in initial['records']:
                if record['kind'] != 'Estadísticas':
                    self.assertEqual(out['reports'][record['id']], initial['reports'][record['id']])
            self.assertEqual(len(out['updateStatus']['staleTeams']), 16 if offline else 0)
            self.assertEqual(out['verification']['differences'], initial['verification']['differences'])

    def test_totals_only(self):
        self.check_refresh(False)

    def test_offline_preserves_archive(self):
        self.check_refresh(True)
