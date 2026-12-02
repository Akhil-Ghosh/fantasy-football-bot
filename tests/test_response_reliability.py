import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from bot import llm, lineup, espn, trades


def response(content, finish='stop'):
    r=Mock()
    r.json.return_value={'choices':[{'message':{'content':content},'finish_reason':finish}]}
    return r


class StructuredResponseTests(unittest.TestCase):
    def invoke(self, responses, **kwargs):
        with tempfile.TemporaryDirectory() as d,patch.object(llm,'LOG',Path(d)/'llm.jsonl'),patch.object(llm.httpx,'post',side_effect=responses) as post,patch.object(llm.time,'sleep'):
            value=llm.chat_json([{'role':'user','content':'JSON decision'}],**kwargs)
            return value,post.call_count

    def test_truncated_json_retries_with_more_room(self):
        budgets=[]
        replies=iter([response('{"proposals":[{"pitch":"cut off', 'length'), response('{"proposals":[]}')])
        def request(*a,**kw):
            budgets.append(kw['json']['max_tokens'])
            return next(replies)
        with tempfile.TemporaryDirectory() as d,patch.object(llm,'LOG',Path(d)/'log'),patch.object(llm.httpx,'post',side_effect=request),patch.object(llm.time,'sleep'):
            self.assertEqual({'proposals':[]},llm.chat_json([{'role':'user','content':'x'}],max_tokens=900))
        self.assertEqual([900,4000],budgets)

    def test_empty_null_and_invalid_json_retry_before_returning(self):
        for bad in ['', None, 'not JSON', '{"moves":[{"add":"X"}', '[]']:
            value,count=self.invoke([response(bad),response('{"moves":[]}')])
            self.assertEqual({'moves':[]},value);self.assertEqual(2,count)

    def test_exhaustion_is_explicit_and_bounded(self):
        with self.assertRaisesRegex(RuntimeError,'incomplete or malformed JSON'):
            self.invoke([response('bad'),response('bad')],retries=1)

    def test_fenced_json_valid_but_partial_nested_object_never_salvaged(self):
        self.assertEqual({'proposals':[]},llm.parse_json_object('```json\n{"proposals":[]}\n```'))
        with self.assertRaises(llm.StructuredResponseError):
            llm.parse_json_object('{"proposals":[{"team_id":9,"give":["A"],"get":["B"]},')

    def test_trade_schema_validated_before_execution(self):
        for bad in [{}, {'proposals':None}, {'proposals':[{'team_id':'9','give':['A'],'get':['B']}]},
                    {'proposals':[{'team_id':9,'give':['A','A'],'get':['B']}]}]:
            with self.assertRaises(RuntimeError):trades.validate_proposals(bad)
        self.assertEqual([],trades.validate_proposals({'proposals':[]}))


class RosterPropagationTests(unittest.TestCase):
    def test_drop_stale_reads_then_success_never_resubmits_write(self):
        e=Mock();kept={'id':1,'slot':21};dropped={'id':2,'slot':20}
        e.my_roster.side_effect=[[kept,dropped],[kept,dropped],[kept]]
        with patch.object(lineup.time,'sleep'):
            rows=lineup.verified_roster(e,13,lambda r:1 in r and 2 not in r,'Drop')
        self.assertEqual([kept],rows);self.assertEqual(3,e.my_roster.call_count)
        e.drop.assert_not_called();e.set_lineup.assert_not_called()
        self.assertTrue(all(c.kwargs['fresh'] for c in e.my_roster.call_args_list))

    def test_never_confirm_empty_or_unpropagated_roster(self):
        e=Mock();e.my_roster.return_value=[]
        with patch.object(lineup.time,'sleep'),self.assertRaisesRegex(RuntimeError,'4 fresh ESPN'):
            lineup.verified_roster(e,13,lambda r:True,'Drop')
        self.assertEqual(4,e.my_roster.call_count);e.drop.assert_not_called()

    def test_lineup_confirmation_waits_for_correct_slot(self):
        e=Mock();e.my_roster.side_effect=[[{'id':1,'slot':21}],[{'id':1,'slot':20}]]
        with patch.object(lineup.time,'sleep'):
            result=lineup.verified_roster(e,13,lambda r:r[1]['slot']==20,'Lineup')
        self.assertEqual(20,result[0]['slot'])

    def test_fresh_espn_read_bypasses_cached_url(self):
        e=object.__new__(espn.ESPNWrites);e.season=2026;e.league_id='test';e._get=Mock(return_value={})
        e.view('mRoster',extra_params={'scoringPeriodId':13},fresh=True)
        call=e._get.call_args
        self.assertIn('_',dict(call.kwargs['params']))
        self.assertEqual('no-cache',call.kwargs['headers']['Cache-Control'])


if __name__=='__main__':unittest.main()
