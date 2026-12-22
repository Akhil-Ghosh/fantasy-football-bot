import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

from bot import lineup, scheduler, waivers, espn, news, chat, trades
from test_roster_repair import player, SETTINGS


class ActivationTests(unittest.TestCase):
    def fixture(self):
        return [player(1, name='Breece Hall', slot=21, proj=13, proj_season=90),
                player(2, name='Stevenson', slot=2, proj=0, proj_season=87),
                player(3, name='Douglas', pos='WR', proj=0, proj_season=55),
                player(4, name='Price', proj=0, proj_season=60)]

    def choose(self, roster, ranks=None, pending=None, settings=None):
        assignment={1:2, 2:2, 3:20, 4:20}
        return lineup.activation_drops(roster, assignment, 3, settings or SETTINGS,
                                       ranks if ranks is not None else {3:100,4:90}, pending or set())

    def test_breece_scenario_selects_only_douglas(self):
        self.assertEqual([3], [p['id'] for p in self.choose(self.fixture())])

    def test_never_drop_locked_pending_top40_unknown_or_more_valuable(self):
        for changes, ranks, pending in [({'locked':True},{},set()), ({},{3:10,4:90},set()),
                                      ({},{4:90},set()), ({},{}, {3}),
                                      ({'droppable':False},{},set()), ({'proj_season':100},{},set())]:
            r=self.fixture();r[2].update(changes)
            result=self.choose(r, ranks or {3:100,4:90}, pending)
            self.assertEqual([4],[p['id'] for p in result])

    def test_keepers_and_no_safe_drop_fail_without_writes(self):
        with self.assertRaises(RuntimeError):
            self.choose(self.fixture(),settings={'draftSettings':{'keeperCount':2}})
        with self.assertRaisesRegex(RuntimeError,'safe bench drops'):
            self.choose(self.fixture(),ranks={3:1,4:2})
        with self.assertRaises(RuntimeError):
            self.choose(self.fixture(),pending={1})

    def test_full_pipeline_dry_run_never_writes(self):
        e=Mock(season=2026);roster=self.fixture()
        roster[2]['pos']='QB'
        roster.append(player(5,pos='QB',slot=0,locked=True))
        settings={**SETTINGS,'rosterSettings':{'lineupSlotCounts':{'0':1,'2':2,'20':1,'21':1}}}
        e.league.return_value={'status':{'currentMatchupPeriod':11},'settings':settings}
        e.my_roster.return_value=roster;e.pending.return_value=[];e.season_ranks.return_value={3:100,4:90}
        with patch.object(lineup,'ESPNWrites',return_value=e),patch.object(lineup,'enrich',side_effect=lambda r,s:r),patch.object(lineup,'pff_week_points',return_value=None):
            moves=lineup.run(dry=True)
        e.drop.assert_not_called();e.set_lineup.assert_not_called()
        self.assertIn((1,21,2),moves)

    def test_live_pipeline_verifies_drop_and_activates(self):
        e=Mock(season=2026);roster=self.fixture()
        roster[2]['pos']='QB'
        roster.append(player(5,pos='QB',slot=0,locked=True))
        settings={**SETTINGS,'rosterSettings':{'lineupSlotCounts':{'0':1,'2':2,'20':1,'21':1}}}
        e.league.return_value={'status':{'currentMatchupPeriod':11},'settings':settings}
        after_drop=[p for p in roster if p['id']!=3]
        after_lineup=[{**p,'slot':2 if p['id']==1 else 23 if p['id']==4 else p['slot']} for p in after_drop]
        e.my_roster.side_effect=[roster,after_drop,after_lineup]
        e.pending.return_value=[];e.season_ranks.return_value={3:100,4:90}
        with patch.object(lineup,'ESPNWrites',return_value=e),patch.object(lineup,'enrich',side_effect=lambda r,s:r),patch.object(lineup,'pff_week_points',return_value=None),patch.object(lineup,'journal'):
            lineup.run()
        e.drop.assert_called_once_with(3,11)
        self.assertIn((1,21,2),e.set_lineup.call_args.args[0])

    def test_waivers_repair_ir_before_fetching_additions(self):
        e=Mock(season=2026);e.league.return_value={'status':{'currentMatchupPeriod':11},'settings':SETTINGS}
        e.my_roster.side_effect=[[player(slot=21)],[player(slot=2)]]
        e.pending.return_value=[];e.free_agents.return_value=[];e.season_ranks.return_value={}
        with patch.object(waivers,'ESPNWrites',return_value=e),patch.object(waivers,'enrich',side_effect=lambda r,s:r),patch.object(lineup,'run') as repair,patch.object(waivers,'decide',return_value={'moves':[]}):
            waivers.run()
        repair.assert_called_once();self.assertEqual(2,e.my_roster.call_count)


class RetryTests(unittest.TestCase):
    def test_real_prekick_path_retries_failed_pass(self):
        state={'post_draft_done':True,'chat':10**12,'college_pass':'2026-11-22'}
        now=datetime(2026,11,22,11,0,tzinfo=scheduler.TZ)
        client=Mock();client.league.return_value={'status':{'currentMatchupPeriod':11}}
        with tempfile.TemporaryDirectory() as d,patch.object(scheduler,'ROOT',Path(d)),patch.object(scheduler,'load',return_value=state),patch.object(scheduler,'save'),patch.object(scheduler,'log'),patch.object(scheduler,'notify_failure'),patch.object(scheduler,'datetime',wraps=datetime) as clock,patch.object(news,'check',return_value={'changes':[],'roster':[]}),patch.object(news,'week_schedule',return_value={'NE':{'kickoff':'2026-11-22T18:00Z'}}),patch.object(lineup,'run',side_effect=[RuntimeError('IR blocked'),[]]) as run,patch.object(espn,'ESPNWrites',return_value=client),patch.object(chat,'Chat'),patch.object(trades,'answer_incoming'):
            (Path(d)/'logs').mkdir();clock.now.return_value=now
            scheduler.main()
            self.assertNotIn('prekick_2026-11-22T18:00Z',state)
            scheduler.main()
        self.assertTrue(state['prekick_2026-11-22T18:00Z']);self.assertEqual(2,run.call_count)

    def test_bye_starter_triggers_review_without_injury_change(self):
        state={'post_draft_done':True,'chat':10**12,'college_pass':'2026-11-22'}
        client=Mock();client.league.return_value={'status':{'currentMatchupPeriod':11}}
        with patch.object(scheduler,'load',return_value=state),patch.object(scheduler,'save'),patch.object(scheduler,'log'),patch.object(scheduler,'datetime',wraps=datetime) as clock,patch.object(news,'check',return_value={'changes':[],'roster':[player(slot=6,pos='TE',proj=0)]}),patch.object(news,'week_schedule',return_value={}),patch.object(waivers,'run',return_value=[]) as review,patch.object(espn,'ESPNWrites',return_value=client),patch.object(chat,'Chat'),patch.object(trades,'answer_incoming'):
            clock.now.return_value=datetime(2026,11,22,11,0,tzinfo=scheduler.TZ)
            scheduler.main()
            scheduler.main()
        review.assert_called_once()
        self.assertIn('starting coverage',review.call_args.kwargs['reason'])

    def test_failed_pass_remains_retryable_then_empty_success_completes(self):
        state={}
        with tempfile.TemporaryDirectory() as d,patch.object(scheduler,'ROOT',Path(d)),patch.object(scheduler,'log'),patch.object(scheduler,'notify_failure'):
            (Path(d)/'logs').mkdir()
            self.assertFalse(scheduler.run_once('lineup(prekick)',Mock(side_effect=RuntimeError('blocked')),state,'prekick_x',True))
            self.assertNotIn('prekick_x',state)
            self.assertTrue(scheduler.run_once('lineup(prekick)',lambda: [],state,'prekick_x',True))
            self.assertTrue(state['prekick_x'])

    def test_healthy_ir_detected_even_without_status_change(self):
        state={'post_draft_done':True,'chat':10**12}
        e=Mock();e.league.return_value={'status':{'currentMatchupPeriod':11}}
        with patch.object(scheduler,'load',return_value=state),patch.object(scheduler,'save'),patch.object(scheduler,'log'),patch.object(scheduler,'notify_failure'),patch.object(news,'check',return_value={'changes':[],'roster':[player(slot=21)]}),patch.object(news,'week_schedule',return_value={}),patch.object(lineup,'run') as run,patch.object(espn,'ESPNWrites',return_value=e),patch.object(chat,'Chat'),patch.object(trades,'answer_incoming'),patch.object(trades,'propose'),patch.object(waivers,'run'):
            scheduler.main()
        self.assertTrue(any('IR' in c.kwargs.get('reason','') for c in run.call_args_list))

    def test_owner_alert_rate_limit_and_failed_delivery_retry(self):
        state={}
        with patch.dict(os.environ,{'ALERT_TELEGRAM_TARGET':'test-owner'}),patch.object(scheduler.subprocess,'run') as send:
            scheduler.notify_failure('lineup','blocked',state)
            scheduler.notify_failure('lineup','blocked',state)
            send.assert_called_once()
            self.assertIn('test-owner',send.call_args.args[0])
        state={}
        with patch.dict(os.environ,{'ALERT_TELEGRAM_TARGET':'test-owner'}),patch.object(scheduler.subprocess,'run',side_effect=RuntimeError('offline')),patch.object(scheduler,'log'):
            scheduler.notify_failure('lineup','blocked',state)
        self.assertEqual({},state['failure_notifications'])


if __name__=='__main__':unittest.main()
