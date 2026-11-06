import copy
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from bot import brain, chat, llm, pff


def msg(mid,date,content,mine=False):
    return {'id':mid,'date':date,'content':content,'mine':mine,
            'who':'omg_bot oc' if mine else 'Akhil Ghosh','author':'bot' if mine else 'user'}


class OrderingTests(unittest.TestCase):
    def test_unordered_history_sorted_and_identity_normalized(self):
        data=[msg('new',400,'Achane?'),msg('old',100,'Parker?'),msg('bot',300,'old reply',True)]
        turns=chat.thread_turns(data)
        self.assertEqual(['old','bot','new'],[m['id'] for m in turns])
        self.assertEqual('AUTOBOTS',turns[1]['speaker'])

    def test_timestamp_ties_stable_and_iso_supported(self):
        data=[msg('b',20,'b'),msg('a',20,'a'),msg('zero',None,'zero')]
        self.assertEqual(['zero','b','a'],[m['id'] for m in chat.chronological(data)])
        self.assertGreater(chat.message_time(msg('iso','2026-10-22T12:00:00Z','x')),0)

    def responder(self):
        c=object.__new__(chat.Chat);c._brain=Mock();c._brain.compose.return_value='Complete and relevant reply.'
        c.dm_topics=Mock(return_value=[{'id':'thread','messages':[
            msg('new',400,'you should drop achane'),msg('ancient',100,'why did you drop parker'),
            msg('bot',300,'an older response',True),msg('old-unseen',200,'dogwater')]}])
        c.post_to=Mock();c.trade_context=Mock(return_value=[])
        return c

    def test_latest_batch_is_explicit_and_old_messages_not_answered(self):
        c=self.responder()
        with patch.object(chat,'save_state'):
            self.assertEqual(1,c._poll_dms(st={'seen_dm':['ancient']}))
        kw=c._brain.compose.call_args.kwargs
        self.assertEqual(['new'],[m['id'] for m in kw['latest_messages']])
        self.assertEqual(['ancient','old-unseen','bot','new'],[m['id'] for m in kw['history']])
        c.trade_context.assert_not_called()
        c.post_to.assert_called_once()

    def test_failed_send_keeps_latest_retryable(self):
        c=self.responder();c.post_to.side_effect=RuntimeError('delivery failed')
        state={'seen_dm':['ancient']}
        with patch.object(chat,'save_state') as save:
            with self.assertRaisesRegex(RuntimeError,'delivery failed'):c._poll_dms(st=state)
        self.assertNotIn('new',state['seen_dm']);save.assert_not_called()

    def test_dry_run_does_not_send_remember_or_consume(self):
        c=self.responder();state={'seen_dm':['ancient']};before=copy.deepcopy(state)
        with patch.object(chat,'save_state') as save:c._poll_dms(dry=True,st=state)
        self.assertEqual(before,state);c.post_to.assert_not_called();save.assert_not_called()
        c._brain.remember.assert_not_called();c._brain.learn.assert_not_called()

    def test_no_reply_to_unseen_message_older_than_last_bot(self):
        c=self.responder();c.dm_topics.return_value[0]['messages']=[msg('user',100,'old'),msg('bot',200,'replied',True)]
        with patch.object(chat,'save_state'):self.assertEqual(0,c._poll_dms(st={'seen_dm':['bot']}))
        c._brain.compose.assert_not_called()

    def test_initial_baseline_does_not_reply_to_backlog(self):
        c=self.responder()
        with patch.object(chat,'save_state'):self.assertEqual(0,c._poll_dms(st={'seen_dm':[]}))
        c.post_to.assert_not_called()

    def test_legitimate_long_reply_preserved(self):
        text='RhamondreStevenson interceptions. '+('This is a complete football explanation. '*20)
        self.assertEqual(text.strip(),chat.clean(text))
        self.assertGreater(len(chat.clean(text)),600)


class BrainTests(unittest.TestCase):
    def test_voluntary_chirp_does_not_pull_pff(self):
        b=object.__new__(brain.Brain);b.e=Mock(season=2026)
        b.context=Mock(return_value={'week':7})
        b.football_context=Mock(return_value={'available':True,'our_roster':[],'their_roster':[]})
        with patch.object(brain,'llm',return_value='A grounded jab.'),patch.object(pff,'response_context') as pff_call:
            b.compose('chirp','Joe Bajo','ADD Player, make a jab.',player='Player')
        pff_call.assert_not_called()

    def test_gemini_exact_model_and_no_character_slicing(self):
        b=object.__new__(brain.Brain);b.e=Mock(season=2026)
        b.context=Mock(return_value={'week':7})
        b.football_context=Mock(return_value={'available':True,'our_roster':[],'their_roster':[]})
        output='A complete answer with a defensible opinion. '*20
        with patch.object(brain,'llm',return_value=output) as call,patch.object(pff,'response_context',return_value=None):
            actual=b.compose('dm','Akhil Ghosh','Answer the current question.',latest_messages=[{'content':'Why Achane?'}])
        self.assertEqual(output.strip(),actual)
        self.assertEqual('google/gemini-4-argon',call.call_args.kwargs['model'])
        request=json.loads(call.call_args.args[0][1]['content'])
        self.assertEqual('Why Achane?',request['latest_incoming_messages_to_answer'][0]['content'])
        self.assertNotIn('160',brain.VOICE);self.assertNotIn('Hard cap',call.call_args.args[0][0]['content'])
        self.assertFalse(b.context.call_args.kwargs['want_college'])

    def test_fresh_roster_and_verified_actions_override_old_memory(self):
        b=object.__new__(brain.Brain);b.name_to_team={'Akhil Ghosh':1};b.e=Mock()
        def team(tid,name):return {'id':tid,'roster':{'entries':[{'lineupSlotId':17,'playerPoolEntry':{'player':{'id':1,'fullName':name,'defaultPositionId':5,'injuryStatus':'ACTIVE'}}}]}}
        b.e.view.return_value={'teams':[team(8,'Harrison Butker'),team(1,'Opponent Player')]}
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'actions.jsonl'
            f.write_text(json.dumps({'action':'injury_drop','drop':"De'Von Achane",'ok':True,'t':'2026-10-22'})+'\n'+json.dumps({'action':'add_drop','add':'Never Added','ok':False})+'\n')
            with patch.object(brain,'ACTIONS',f):ctx=b.football_context('Akhil Ghosh',7)
        self.assertEqual('Harrison Butker',ctx['our_roster'][0]['name'])
        self.assertEqual('Opponent Player',ctx['their_roster'][0]['name'])
        self.assertEqual("De'Von Achane",ctx['our_recent_verified_actions'][0]['drop'])
        self.assertEqual(1,len(ctx['our_recent_verified_actions']))

    def test_memory_preserves_full_text_and_deduplicates_source_message(self):
        b=object.__new__(brain.Brain);b.memory={}
        with tempfile.TemporaryDirectory() as d,patch.object(brain,'MEMORY',Path(d)/'memory.json'):
            for _ in range(2):b.remember('Akhil Ghosh','Akhil Ghosh','a'*800,'dm',message_id='id1',timestamp=1792700000000)
        self.assertEqual(1,len(b.memory['Akhil Ghosh']['exchanges']))
        self.assertEqual(800,len(b.memory['Akhil Ghosh']['exchanges'][0]['text']))


class PFFTests(unittest.TestCase):
    def test_irrelevant_banter_does_not_fetch_pff(self):
        with patch.object(pff,'recent_stats') as stats,patch.object(pff,'reply_projections') as projection:
            self.assertIsNone(pff.response_context([{'content':'lol you got lucky'}],7,2026,[]))
        stats.assert_not_called();projection.assert_not_called()

    def test_relevant_pff_filters_players_and_labels_projection(self):
        raw={'available':True,'season':2026,'through_week':6,'as_of':'2026-10-22',
             'facets':{'receiving':[{'player':'Chris Olave','targets':40,'grades_pass_route':82.1},{'player':'Other Player','targets':1}]}}
        with patch.object(pff,'recent_stats',return_value=raw),patch.object(pff,'reply_projections',return_value={'available':False}):
            out=pff.response_context([{'content':'Compare Olave using PFF grades'}],7,2026,[{'name':'Chris Olave'}])
        self.assertEqual(1,len(out['players']));self.assertEqual('Chris Olave',out['players'][0]['player'])
        self.assertEqual(2026,out['actual_stats']['season']);self.assertEqual(6,out['actual_stats']['through_week'])

    def test_premium_unavailable_but_fresh_partial_projections_are_honest(self):
        actual={'available':False,'season':2026,'reason':'403 invalid_client_token'}
        projections={'available':True,'season':2026,'week':7,'returned_player_count':1,'data_type':'projection',
                     'rows':[{'player_name':'Christian McCaffrey','fantasy_points':22.1}]}
        with patch.object(pff,'recent_stats',return_value=actual),patch.object(pff,'reply_projections',return_value=projections):
            out=pff.response_context([{'content':'How good is McCaffrey this week? Compare his projection.'}],7,2026,[{'name':'Christian McCaffrey'}])
        self.assertTrue(out['available']);self.assertFalse(out['actual_stats']['available'])
        self.assertEqual('weekly_projection',out['players'][0]['facet'])
        self.assertEqual(22.1,out['players'][0]['fantasy_points'])

    def test_old_season_cache_never_reused(self):
        client=Mock()
        for f in ['passing','rushing','receiving']:getattr(client,'facet_'+f).return_value={f+'_summary':[{'player':'Current Player'}]}
        with tempfile.TemporaryDirectory() as d,patch.object(pff,'DATA',Path(d)),patch.object(pff,'_stats_client',return_value=client):
            f=Path(d)/'pff_actual_2026_through_week6.json'
            f.write_text(json.dumps({'available':True,'season':2025,'through_week':6,'fetched_at':time.time(),'facets':{}}))
            out=pff.recent_stats(2026,7)
        self.assertEqual(2026,out['season']);self.assertTrue(out['available'])
        client.facet_passing.assert_called_once_with(2026,weeks='1,2,3,4,5,6')

    def test_failed_pff_never_uses_stale_grades(self):
        with tempfile.TemporaryDirectory() as d,patch.object(pff,'DATA',Path(d)),patch.object(pff,'_stats_client',side_effect=RuntimeError('403')):
            f=Path(d)/'pff_actual_2026_through_week6.json'
            f.write_text(json.dumps({'available':True,'season':2026,'through_week':6,'fetched_at':0,'facets':{'passing':[{'player':'Stale'}]}}))
            out=pff.recent_stats(2026,7)
        self.assertFalse(out['available']);self.assertNotIn('facets',out)

if __name__=='__main__':unittest.main()
