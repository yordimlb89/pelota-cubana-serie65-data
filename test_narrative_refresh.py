import unittest
from unittest.mock import patch
import refresh_notes_context as reader

class RefreshTest(unittest.TestCase):
 def setUp(self):
  self.g=dict(number=1,date='2026-10-04',away='IJV',home='ART',score=[1,0],source='https://www.beisbolcubano.cu/estadisticas/BoxScore?idJuego=1')
  self.prior={**self.g,'firstScoringTeam':'ART','inningsComplete':True,'innings':[{'runs':9}],'reached':{'ART':{}},'onbaseComplete':['ART'],'lineScore':{'complete':True,'halves':[{'inning':1,'side':0,'runs':1}]}}
  self.plays=[{'inning':1,'side':0,'runs':None,'hits':None,'errors':None,'plays':['Bateador conecta jonrón.']}]
 def result(self,prior=None,parse=None,line=None):
  with patch.object(reader,'play_by_play',return_value=self.plays),patch.object(reader,'parse',side_effect=AssertionError('Missing early inning') if parse is None else None,return_value=parse),patch.object(reader,'extract_line_score',side_effect=AssertionError('Unresolved home inning') if line is None else None,return_value=line):
   return reader.refreshed_game('original source',self.g,{},self.prior if prior is None else prior)
 def test_incomplete_new_narrative_drops_stale_calculations(self):
  r=self.result()
  for k in reader.DERIVED_CONTEXT:self.assertNotIn(k,r)
  self.assertEqual(r['contextError'],'Missing early inning')
 def test_independent_scoreboard_survives_failed_refresh(self):
  r=self.result();self.assertEqual(r['lineScore'],self.prior['lineScore']);self.assertIn('lineScoreError',r)
 def test_different_identity_never_inherits_scoreboard(self):
  r=self.result(prior={**self.prior,'date':'2026-10-03'});self.assertNotIn('lineScore',r)
 def test_missing_summary_not_filled_from_scoreboard(self):
  r=self.result();h=r['narrativeAudit']['halves'][0];self.assertIsNone(h['narrativeRuns']);self.assertEqual(h['scoreboardRuns'],1);self.assertEqual(h['status'],'missing-summary')
 def test_conflict_preserves_both_sources(self):
  self.plays[0]['runs']=4;r=self.result();h=r['narrativeAudit']['halves'][0];self.assertEqual(h['status'],'conflict');self.assertEqual(h['narrativeRuns'],4);self.assertEqual(h['scoreboardRuns'],1);self.assertIn('scoreboard-half-mismatch',r['playByPlayIssues'])
 def test_valid_recheck_replaces_derived_values(self):
  r=self.result(parse={'firstScoringTeam':'IJV'},line=self.prior['lineScore']);self.assertEqual(r['firstScoringTeam'],'IJV');self.assertNotIn('contextError',r);self.assertNotIn('lineScoreError',r)
 def test_fingerprint_and_raw_events_preserved(self):
  r=self.result();self.assertEqual(len(r['sourceSha256']),64);self.assertEqual(r['playByPlay'],self.plays)
if __name__=='__main__':unittest.main()
