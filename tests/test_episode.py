import unittest
from episode import JointForecast, plates
from finance import contribution, scenario_data

class EpisodeTests(unittest.TestCase):
    def test_financial_copy_matches_the_plan(self):
        data=scenario_data()
        self.assertEqual([contribution(i) for i in (1,2,3)],[500,502,504])
        self.assertEqual(data['fifth_year_first_30_days_rub'],103470)
        self.assertEqual(data['five_year_balance_rub'],5358438.11)
        self.assertEqual(data['ten_year_balance_rub'],24249423.02)
        self.assertEqual(round(data['illustrative_daily_interest_rub'],2),.16)

    def test_plot_and_amounts_share_horizons(self):
        joint=JointForecast()
        five,ten=plates()[5:7]
        self.assertEqual(joint.points[60],five.points[-1])
        self.assertEqual(joint.points[-1],ten.points[-1])
        self.assertEqual([''.join(c.char for c in f.cells) for f in joint.rows],['5,36','24,25'])
        self.assertEqual(joint.duration,432)
