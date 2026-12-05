import unittest

from intent.rules import keyword_intent
from entities.extract import missing_slots
from retrieval.retrieve import select_template
from retrieval.templates import TEMPLATES


class SeasonIntentTests(unittest.TestCase):
    def test_transfer_phrases_route_to_driver_transfers(self):
        questions = (
            "Which drivers changed teams between 2020 and 2021?",
            "Did Ricciardo change teams between 2018 and 2019?",
            "Which drivers switched constructors from 2017 to 2018?",
            "Was Kvyat still at Red Bull or did he join another team between 2015 and 2016?",
        )
        for question in questions:
            with self.subTest(question=question):
                self.assertEqual(keyword_intent(question), "driver_transfers")

    def test_standings_phrases_route_to_season_standings(self):
        questions = (
            "Who scored the most points in the 2017 season?",
            "How many different drivers raced in the 2015 season?",
            "Who led the 2012 championship on points?",
            "How many drivers took part in the 2020 season?",
        )
        for question in questions:
            with self.subTest(question=question):
                self.assertEqual(keyword_intent(question), "season_standings")

    def test_each_new_intent_selects_its_existing_template_family(self):
        two_years = {"year_from": 2020, "year_to": 2021}
        one_year = {"year": 2017}
        self.assertEqual(
            select_template("driver_transfers", "Which drivers changed teams?", two_years),
            "team_changes",
        )
        self.assertEqual(
            select_template("season_standings", "Who scored the most points?", one_year),
            "season_leader",
        )
        self.assertEqual(
            select_template("season_standings", "How many drivers raced?", one_year),
            "drivers_in_season",
        )
        self.assertEqual(TEMPLATES["team_changes"]["intent"], "driver_transfers")
        self.assertEqual(TEMPLATES["season_leader"]["intent"], "season_standings")
        self.assertEqual(missing_slots("driver_transfers", {"year_from": 2020, "year_to": 2021}), [])
        self.assertEqual(missing_slots("season_standings", {"year": 2017}), [])


if __name__ == "__main__":
    unittest.main()
