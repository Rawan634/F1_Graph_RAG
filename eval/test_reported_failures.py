import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from entities.extract import extract_entities
from intent.rules import keyword_intent
from llm.answer import answer_question
from llm.client import call_llm
from pipeline.turn import process_turn
from prediction.lookup import build_prefill
from session.state import SessionState


class PitStopClarificationTests(unittest.TestCase):
    def test_race_reply_keeps_open_pit_stop_intent(self):
        retrieved = []

        def retrieve(intent, used, message, template=None):
            retrieved.append((intent, template, message))
            if not used.get("race"):
                return {
                    "template": "pit_fastest",
                    "missing": ["raceYear", "raceName or circuitId"],
                    "empty": False,
                    "rows": [],
                }
            return {
                "template": template,
                "missing": [],
                "empty": False,
                "rows": [{"driver": "Esteban Ocon", "duration": 28.276}],
            }

        deps = SimpleNamespace(
            extract_entities=extract_entities,
            route=lambda *_: ("pit_stops", "classified"),
            classify=lambda _: "race_facts",
            keyword_intent=keyword_intent,
            retrieve=retrieve,
            answer_question=lambda question, intent, ent, res, model, **_: {
                "model": model, "text": "28.276 seconds", "error": None,
            },
            log_turn=lambda *args: None,
        )
        state = SessionState()

        first = process_turn("What was the fastest pit stop?", state, ["test-model"], deps=deps)
        second = process_turn("The 2024 British Grand Prix", state, ["test-model"], deps=deps)

        self.assertEqual(first["kind"], "clarify")
        self.assertEqual(second["intent"], "pit_stops")
        self.assertEqual(second["how"], "followup")
        self.assertEqual(second["retrieval"]["template"], "pit_fastest")
        self.assertEqual(retrieved[-1], ("pit_stops", "pit_fastest", "The 2024 British Grand Prix"))
        self.assertEqual(state.awaiting, None)


class SeasonDriverListTests(unittest.TestCase):
    def test_incomplete_model_list_is_replaced_with_all_22_retrieved_drivers(self):
        drivers = [f"Driver {number:02d}" for number in range(1, 23)]
        result = {
            "template": "season_drivers_list",
            "scope": "Drivers with a Grand Prix result in that season, most races first (Grand Prix results only).",
            "rows": [{"driver": driver, "races": 22} for driver in drivers],
        }
        response = {
            "text": "Drivers 01 through 10 raced that season.",
            "latency": 1.0,
            "input_tokens": 500,
            "output_tokens": 40,
            "error": None,
        }
        with patch("llm.answer.call_llm", return_value=response):
            answer = answer_question("Who were all drivers in 2023?", "season_standings", {}, result, "test-model")

        self.assertTrue(answer["fallback"])
        self.assertEqual(answer["answer_source"], "knowledge_graph")
        for driver in drivers:
            self.assertIn(driver, answer["text"])
        self.assertIn("22 drivers", answer["text"])


class GridOnlyPrefillTests(unittest.TestCase):
    def test_grid_slot_without_qualifying_info_derives_zero_penalty(self):
        values, source = build_prefill("driver-id", None, "Will Piastri finish on the podium if he starts 5th at Monza?")

        self.assertEqual(values["grid_position"], 5.0)
        self.assertEqual(values["quali_position"], 5.0)
        self.assertEqual(values["quali_grid_penalty"], 0.0)
        self.assertEqual(source["quali_position"], "derived")
        self.assertEqual(source["quali_grid_penalty"], "derived")


class GroqTokenParameterTests(unittest.TestCase):
    def _call_with_fake_groq(self, model):
        captured = {}

        class FakeCompletions:
            def create(self, **kwargs):
                captured.update(kwargs)
                return SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content="Complete."))],
                    usage=SimpleNamespace(prompt_tokens=5, completion_tokens=2),
                )

        fake_groq = SimpleNamespace(
            Groq=lambda **_: SimpleNamespace(
                chat=SimpleNamespace(completions=FakeCompletions())
            )
        )
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}), \
                patch.dict(sys.modules, {"groq": fake_groq}):
            response = call_llm(model, "system", "user", max_tokens=1600)
        self.assertEqual(response["text"], "Complete.")
        return captured

    def test_gpt_oss_uses_completion_token_limit_parameter(self):
        request = self._call_with_fake_groq("openai/gpt-oss-120b")

        self.assertEqual(request["max_completion_tokens"], 1600)
        self.assertNotIn("max_tokens", request)

    def test_other_models_keep_max_tokens_parameter(self):
        request = self._call_with_fake_groq("qwen/qwen3.8-27b")

        self.assertEqual(request["max_tokens"], 1600)
        self.assertNotIn("max_completion_tokens", request)


if __name__ == "__main__":
    unittest.main()
