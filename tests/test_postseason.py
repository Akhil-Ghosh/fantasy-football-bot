import json
import unittest
from unittest.mock import Mock, patch
from bot import brain, pff, chat


def league(tier='WINNERS_BRACKET', winner='AWAY', period=15, current=16):
    return {'status':{'currentMatchupPeriod':current},'teams':[{'id':8,'name':'AUTOBOTS'},{'id':7,'name':'Phil BI'}],
            'schedule':[{'matchupPeriodId':period,'playoffTierType':tier,'winner':winner,
                         'home':{'teamId':8,'totalPoints':140.9},'away':{'teamId':7,'totalPoints':149.04}}]}


class PostseasonTests(unittest.TestCase):
    def test_finalized_playoff_loss_records_result(self):
        result=brain.postseason_context(league(),8,2026)
        self.assertTrue(result['eliminated']);self.assertEqual('Phil BI',result['opponent'])
        self.assertEqual(140.9,result['our_score']);self.assertEqual(149.04,result['opponent_score'])

    def test_regular_season_consolation_and_unfinished_games_not_elimination(self):
        for data in [league(tier='NONE'),league(tier='WINNERS_CONSOLATION_LADDER'),
                     league(winner='HOME'),league(winner='UNDECIDED'),league(current=15)]:
            self.assertFalse(brain.postseason_context(data,8,2026)['eliminated'])

    def test_consolation_win_does_not_erase_elimination(self):
        data=league(current=17)
        data['schedule']+=league(tier='WINNERS_CONSOLATION_LADDER',winner='HOME',period=16)['schedule']
        self.assertTrue(brain.postseason_context(data,8,2026)['eliminated'])

    def test_new_season_does_not_inherit_old_mood(self):
        self.assertFalse(brain.postseason_context({'status':{'currentMatchupPeriod':1}},8,2027)['eliminated'])

    def test_mood_and_verified_result_reach_reply_prompt(self):
        b=object.__new__(brain.Brain);b.e=Mock(season=2026)
        b.context=Mock(return_value={'week':16,'our_postseason':brain.postseason_context(league(),8,2026)})
        b.football_context=Mock(return_value={'our_roster':[],'their_roster':[]})
        with patch.object(brain,'llm',return_value='I lost.') as model,patch.object(pff,'response_context',return_value=None):
            b.compose('dm','Akhil Ghosh','How are you feeling?',latest_messages=[{'content':'How are you feeling?'}])
        self.assertIn('POST-ELIMINATION MOOD',model.call_args.args[0][0]['content'])
        self.assertEqual('Phil BI',json.loads(model.call_args.args[0][1]['content'])['context']['our_postseason']['opponent'])

    def test_no_consolation_victory_lap_dm(self):
        c=object.__new__(chat.Chat);c._brain=Mock()
        c._brain.league_snapshot.return_value=(16,{})
        c._brain.postseason={'eliminated':True}
        with patch.object(chat,'load_state',return_value={}):
            self.assertIsNone(c.matchup_trash())


if __name__=='__main__':unittest.main()
