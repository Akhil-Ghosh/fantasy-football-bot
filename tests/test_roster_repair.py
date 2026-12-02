import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from bot import espn, injuries, lineup, scheduler, waivers

SETTINGS = {'draftSettings': {'keeperCount': 0, 'keeperCountFuture': 0},
            'rosterSettings': {'lineupSlotCounts': {'2': 2, '20': 14, '21': 1}}}

def player(pid=1, **kw):
    return {'id': pid, 'name': f'Player {pid}', 'pos': 'RB', 'slot': 20, 'slot_name': 'BE',
            'eligible': [2, 20, 21], 'injury': 'ACTIVE', 'locked': False, 'droppable': True,
            'proj': 10, 'proj_season': 100, **kw}


class InjuryTests(unittest.TestCase):
    def report(self, story, published='Mon Sep 28 13:10:58 PDT 2026'):
        return {'story': story, 'published': published}

    def test_confirmed_terminal(self):
        self.assertTrue(injuries.terminal_evidence(self.report('Achane would be lost for the season after an ACL tear.'), "De'Von Achane", 2026))

    def test_temporary_ir_not_terminal(self):
        self.assertFalse(injuries.terminal_evidence(self.report('Achane is on IR and may return in four weeks.'), "De'Von Achane", 2026))

    def test_negation_and_uncertainty_not_terminal(self):
        for text in ['Achane did not suffer a season-ending injury.', 'Achane may have a season-ending injury.',
                     'Achane avoided a season-ending injury.', 'Achane is feared lost for the season.']:
            self.assertFalse(injuries.terminal_evidence(self.report(text), "De'Von Achane", 2026), text)

    def test_wrong_player_or_prior_season_not_terminal(self):
        for report in [self.report('Otherplayer is out for the season.'),
                       self.report('Achane is out for the season.', '2025-10-01T10:00:00Z'),
                       self.report('Achane is out for the season.', '2026-01-01T10:00:00Z'),
                       self.report('Achane suffered a season-ending injury in 2025.')]:
            self.assertFalse(injuries.terminal_evidence(report, "De'Von Achane", 2026))

    def test_keeper_locked_and_undroppable_protected(self):
        p=player(season_ending=True,injury='INJURY_RESERVE')
        self.assertEqual([p], waivers.cleanup_candidates([p],SETTINGS))
        for modified in [dict(p,locked=True),dict(p,droppable=False),dict(p,season_ending=False)]:
            self.assertEqual([],waivers.cleanup_candidates([modified],SETTINGS))
        keeper={**SETTINGS,'draftSettings':{'keeperCount':2}}
        self.assertEqual([],waivers.cleanup_candidates([p],keeper))
        self.assertEqual([],waivers.cleanup_candidates([p],{}))

    def test_news_failure_does_not_confirm_terminal(self):
        import httpx
        with tempfile.TemporaryDirectory() as d, patch.object(injuries,'CACHE',Path(d)/'cache.json'), patch.object(injuries.httpx,'get',side_effect=httpx.ConnectError('offline')):
            p=injuries.enrich([player(injury='INJURY_RESERVE')],2026)[0]
        self.assertFalse(p['season_ending'])


class IRTests(unittest.TestCase):
    def test_fill_ir_and_do_not_start_out_player(self):
        r=[player(1,injury='INJURY_RESERVE'),player(2),player(3)]
        result=lineup.best_lineup(r,ir_slots=1)
        self.assertEqual(21,result[1])
        self.assertEqual([2,2],[result[2],result[3]])

    def test_no_ir_capacity_and_terminal_stays_bench(self):
        r=[player(1,injury='INJURY_RESERVE',season_ending=True),player(2)]
        self.assertEqual(20,lineup.best_lineup(r,ir_slots=1)[1])
        self.assertEqual(20,lineup.best_lineup([player(1,injury='OUT')],ir_slots=0)[1])

    def test_preserve_ir_and_locks(self):
        r=[player(1,injury='INJURY_RESERVE',slot=21),player(2,injury='OUT'),player(3,locked=True,slot=2)]
        result=lineup.best_lineup(r,ir_slots=1)
        self.assertEqual(21,result[1]);self.assertEqual(20,result[2]);self.assertEqual(2,result[3])

    def test_reactivate_recovered_ir(self):
        self.assertEqual(2,lineup.best_lineup([player(slot=21,injury='ACTIVE')],ir_slots=1)[1])


class WireTests(unittest.TestCase):
    def test_standalone_drop_uses_roster_transaction(self):
        client=object.__new__(espn.ESPNWrites);client.swid='{test}';client.transaction=Mock(return_value={})
        client.drop(4429160,7)
        body=client.transaction.call_args.args[0]
        self.assertEqual('ROSTER',body['type'])
        self.assertEqual('EXECUTE',body['executionType'])
        self.assertEqual([{'playerId':4429160,'type':'DROP','fromTeamId':espn.TEAM_ID}],body['items'])

    def test_waiver_and_freeagent_use_execute(self):
        client=object.__new__(espn.ESPNWrites);client.swid='{test}';client.transaction=Mock(return_value={})
        for waiver in [True,False]:
            client.add_drop(100,101,7,waiver=waiver)
            body=client.transaction.call_args.args[0]
            self.assertEqual('EXECUTE',body['executionType'])
            self.assertEqual('WAIVER' if waiver else 'FREEAGENT',body['type'])
            self.assertEqual(['ADD','DROP'],[i['type'] for i in body['items']])

    def test_global_ranks_include_owned_players(self):
        client=object.__new__(espn.ESPNWrites);client.season=2026
        client.players=Mock(return_value={'players':[{'player':{'id':i,'stats':[{'statSourceId':1,'statSplitTypeId':0,'seasonId':2026,'appliedTotal':i}]}} for i in range(1,81)]})
        ranks=client.season_ranks()
        self.assertEqual(1,ranks[80]);self.assertEqual(80,ranks[1])


class PipelineTests(unittest.TestCase):
    def fake(self,roster=None):
        e=Mock();e.season=2026
        e.league.return_value={'status':{'currentMatchupPeriod':7},'settings':SETTINGS}
        e.my_roster.return_value=roster or [player()]
        e.pending.return_value=[]
        e.free_agents.return_value=[player(100,name='Addition',status='FREEAGENT')]
        e.season_ranks.return_value={1:80,100:81}
        e.add_drop.return_value={'isPending':False}
        return e

    def invoke(self,e,moves,dry=False):
        with patch.object(waivers,'ESPNWrites',return_value=e),patch.object(waivers,'enrich',side_effect=lambda r,s:r),patch.object(waivers,'decide',return_value={'moves':moves}),patch.object(waivers,'journal'),patch.object(waivers,'refresh_lineup') as refresh:
            result=waivers.run(dry=dry)
            self.last_refresh_count=refresh.call_count
            return result

    def test_dry_cleanup_and_add_never_write(self):
        e=self.fake([player(season_ending=True,injury='INJURY_RESERVE')])
        out=self.invoke(e,[{'add':'Addition','drop':None}],dry=True)
        self.assertEqual(2,len(out));e.drop.assert_not_called();e.add_drop.assert_not_called()
        self.assertEqual(0,self.last_refresh_count)

    def test_successful_add_refreshes_starting_lineup(self):
        e=self.fake()
        self.invoke(e,[{'add':'Addition','drop':None}])
        self.assertEqual(1,self.last_refresh_count)

    def test_terminal_cleanup_bypasses_projection_rank(self):
        e=self.fake([player(season_ending=True,injury='INJURY_RESERVE')]);e.season_ranks.return_value={1:1,100:81}
        self.invoke(e,[])
        e.drop.assert_called_once_with(1,7)

    def test_failure_propagates(self):
        e=self.fake();e.add_drop.side_effect=RuntimeError('ESPN 409')
        with self.assertRaisesRegex(RuntimeError,'transaction.*failed'):
            self.invoke(e,[{'add':'Addition','drop':None}])

    def test_cleanup_failure_propagates_before_add(self):
        e=self.fake([player(season_ending=True,injury='INJURY_RESERVE')]);e.drop.side_effect=RuntimeError('rejected')
        with self.assertRaisesRegex(RuntimeError,'Injury cleanup failed'):
            self.invoke(e,[])
        e.add_drop.assert_not_called()

    def test_ir_drop_does_not_free_active_slot(self):
        roster=[player(i) for i in range(1,17)]+[player(30,slot=21,injury='INJURY_RESERVE')]
        e=self.fake(roster);e.season_ranks.return_value[30]=80
        with self.assertRaisesRegex(RuntimeError,'capacity'):
            self.invoke(e,[{'add':'Addition','drop':'Player 30'}])
        e.add_drop.assert_not_called()

    def test_active_opening_allowed_with_ir_occupied(self):
        roster=[player(i) for i in range(1,16)]+[player(30,slot=21,injury='INJURY_RESERVE')]
        e=self.fake(roster)
        self.invoke(e,[{'add':'Addition','drop':None}])
        e.add_drop.assert_called_once()

    def test_pending_claim_defers_duplicate_submission(self):
        e=self.fake();e.pending.return_value=[{'teamId':espn.TEAM_ID,'items':[{'type':'ADD','playerId':100}]}]
        self.assertEqual([],self.invoke(e,[{'add':'Addition','drop':None}]))
        e.add_drop.assert_not_called()

    def test_protected_drop_rejected(self):
        e=self.fake();e.season_ranks.return_value[1]=1
        with self.assertRaisesRegex(RuntimeError,'Protected'):
            self.invoke(e,[{'add':'Addition','drop':'Player 1'}])
        e.add_drop.assert_not_called()

    def test_pending_player_not_auto_dropped(self):
        e=self.fake([player(season_ending=True,injury='INJURY_RESERVE')])
        e.pending.return_value=[{'teamId':espn.TEAM_ID,'items':[{'type':'DROP','playerId':1},{'type':'ADD','playerId':100}]}]
        self.invoke(e,[]);e.drop.assert_not_called()

    def test_scheduler_persists_failure(self):
        with tempfile.TemporaryDirectory() as d,patch.object(scheduler,'ROOT',Path(d)),patch.object(scheduler,'log') as log,patch.object(scheduler,'notify_failure'):
            (Path(d)/'logs').mkdir();state={}
            result=scheduler.run_step('waivers(test)',Mock(side_effect=RuntimeError('bad transaction')),state)
            self.assertIsNone(result)
            self.assertIn('waivers(test)',state['step_errors'])
            self.assertIn('last_waivers_attempt',state)
            self.assertIn('FAILED',log.call_args.args[0])
            self.assertTrue((Path(d)/'logs/alerts.jsonl').exists())

    def test_scheduler_reviews_unchanged_bench_ir(self):
        from bot import news, chat, trades
        state={'post_draft_done':True,'news':0,'chat':10**12}
        today=scheduler.datetime.now(scheduler.TZ).strftime('%Y-%m-%d')
        state.update(tue_pass=today,wed_pass=today)
        roster=[player(injury='INJURY_RESERVE',slot=20)]
        client=Mock();client.league.return_value={'status':{'currentMatchupPeriod':7}}
        with patch.object(scheduler,'load',return_value=state),patch.object(scheduler,'save'),patch.object(scheduler,'log'), \
             patch.object(news,'check',return_value={'week':7,'changes':[],'roster':roster}), \
             patch.object(news,'week_schedule',return_value={}),patch.object(lineup,'run') as lineups, \
             patch.object(waivers,'run') as reviews,patch.object(espn,'ESPNWrites',return_value=client), \
             patch.object(chat,'Chat'),patch.object(trades,'answer_incoming'):
            scheduler.main()
            reviews.assert_called_once_with(reason='persistent injury review')
            lineups.assert_called_once_with(reason='persistent injury review')

if __name__=='__main__':unittest.main()
