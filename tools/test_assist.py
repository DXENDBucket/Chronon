import contextlib
from fractions import Fraction
import io
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import adversary
import assist as client
import assist_key
import assistant_tasks as tasks


def example(role):
    return client.read_answer(tasks.ROOT / "examples" / "assist" / (role + ".json"))


def reply(answer):
    return dict(status="completed", model=client.ASTRA, service_tier="default",
                usage=dict(input_tokens=200, output_tokens=100),
                output=[dict(type="reasoning"),
                        dict(type="message", role="assistant",
                             content=[dict(type="output_text", text=json.dumps(answer))])])


class TaskTests(unittest.TestCase):
    def test_review(self):
        spec = tasks.task("review")
        result = tasks.check("review", spec, example("review"))["groups"]
        self.assertEqual(result["light"]["mean_saved_ms"], 9.143258)
        self.assertEqual(result["light"]["window_wins"], 2)
        self.assertEqual(result["jfr"]["b_wins"], 5)
        answer = example("review")
        answer["b_wins"]["light"] = 2
        self.assertFalse(tasks.check("review", spec, answer)["groups"]["light"]["agrees"])
        answer["findings"][0]["evidence"] = ["invented"]
        with self.assertRaisesRegex(ValueError, "证据"):
            tasks.check("review", spec, answer)

    def test_attachment_review(self):
        spec = tasks.task("review", "attachments")
        item = dict(evidence=["f0-30-A", "case-readonly-host"], claim="test", alternative="test", test="test")
        answer = dict(b_wins=dict(f0=10, f3=7, f4=8), findings=[item, dict(item)])
        groups = tasks.check("review", spec, answer)["groups"]
        self.assertTrue(all(x["agrees"] and x["pairs"] == 18 for x in groups.values()))
        self.assertEqual([x["window_wins"] for x in groups.values()], [12, 8, 8])
        answer["b_wins"]["f0"] = 12
        self.assertFalse(tasks.check("review", spec, answer)["groups"]["f0"]["agrees"])
        item["evidence"] = ["f0-30-C"]
        with self.assertRaisesRegex(ValueError, "证据"):
            tasks.check("review", spec, answer)

    def test_paced_review(self):
        spec = tasks.task("review", "paced")
        item = dict(evidence=["small-0-A", "detail-small-0-B"], claim="test", alternative="test", test="test")
        answer = dict(b_wins=dict(small=3, middle=3, large=3), findings=[item, dict(item)])
        groups = tasks.check("review", spec, answer)["groups"]
        self.assertTrue(all(x["agrees"] and x["pairs"] == 3 for x in groups.values()))
        self.assertEqual([x["p99_wins"] for x in groups.values()], [2, 3, 3])
        self.assertAlmostEqual(groups["large"]["mean_saved_ms"], 27.202307, places=5)
        answer["b_wins"]["small"] = 2
        self.assertFalse(tasks.check("review", spec, answer)["groups"]["small"]["agrees"])

    def test_blind_inputs(self):
        for scenario in tasks.SCENARIOS:
            spec = tasks.task("review", scenario)
            packet = client.packet("review", spec)
            self.assertFalse(packet["store"])
            self.assertNotIn("tools", packet)
            self.assertTrue(packet["text"]["format"]["strict"])
            self.assertEqual(len(spec[1]["rows"]), {"attachments": 136, "paced": 54}.get(scenario, 26))
            for bad in ("README", "原路径均值", "Chronon", "experiments/", "sk-proj-", "user.dir"):
                self.assertNotIn(bad, packet["input"])
        with tempfile.TemporaryDirectory() as tmp, patch.object(tasks, "ROOT", Path(tmp)):
            fake = Path(tmp) / "experiments/44/windows.csv"
            fake.parent.mkdir(parents=True)
            fake.write_text("not the pinned input")
            with self.assertRaisesRegex(ValueError, "输入已改变"):
                tasks.review("sync-1")

    def test_bound(self):
        spec = tasks.task("challenge")
        result = tasks.check("challenge", spec, example("challenge"))
        self.assertEqual(len(result["scores"]), 2)
        self.assertEqual(result["scores"][0]["matches"], ["block"])
        self.assertAlmostEqual(result["scores"][1]["ratio"], 1.13513386668)
        self.assertFalse(result["scores"][1]["reaches_bound"])
        best, _, word = adversary.worst(14)
        self.assertEqual(best, Fraction(*adversary.costs(word, 14)))
        self.assertEqual(result["model_bound"], float(best))

    def test_reject_bad_cases(self):
        spec = tasks.task("challenge")
        for parameters in [dict(s=True), dict(shell="ignore")]:
            answer = example("challenge")
            answer["cases"][0]["blocks"][0].update(parameters)
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                tasks.check("challenge", spec, answer)
        for parameters in [dict(s=0, d=0), dict(s=-1), dict(repeat=10**12), dict(d=255)]:
            answer = example("challenge")
            answer["cases"][0]["blocks"][0].update(parameters)
            bad, good = tasks.check("challenge", spec, answer)["scores"]
            self.assertIn("error", bad)
            self.assertIn("ratio", good)
        answer = example("challenge")
        answer["cases"][1] = answer["cases"][0]
        self.assertIn("重复", tasks.check("challenge", spec, answer)["scores"][1]["error"])

    def test_scout_is_independent(self):
        with patch.object(tasks, "source", side_effect=AssertionError("unexpected input")):
            self.assertEqual(tasks.task("scout", topic="交通网络")[1], {"topic": "交通网络"})
        for value in ["", "x"*601, "sk-"+"x"*40, "C:/Users/example"]:
            with self.assertRaises(ValueError):
                tasks.scout(value)
        with self.assertRaises(ValueError):
            tasks.task("review", topic="another input")

    def test_first_trial_regressions(self):
        review = example("review")
        review["b_wins"] = dict(bare=2, light=3, jfr=4)
        stats = tasks.check("review", tasks.task("review"), review)["groups"]
        self.assertEqual([v["agrees"] for v in stats.values()], [False, True, False])
        cases = [
            [dict(s=16, d=16, repeat=16)],
            [dict(s=8, d=8, repeat=16), dict(s=0, d=32, repeat=4)],
            [dict(s=32, d=0, repeat=8), dict(s=0, d=32, repeat=8)],
        ]
        answer = dict(cases=[dict(motive="replay", blocks=b) for b in cases])
        first, bad, last = tasks.check("challenge", tasks.task("challenge"), answer)["scores"]
        self.assertEqual((first["matches"], last["matches"]), (["periodic"], ["block"]))
        self.assertIn("128 S", bad["error"])


class ClientTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.enterContext(patch.object(client, "HOME", self.home))
        self.out = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.http = self.enterContext(patch.object(client.http.client, "HTTPSConnection"))
        self.key = "sk-" + "x"*20

    def run_args(self, *args):
        client.run(client.parser().parse_args(args))

    def test_offline_default_and_examples(self):
        with patch.object(client, "key_for_session", side_effect=AssertionError("key access")):
            self.run_args()
            self.run_args("--demo")
            self.run_args("review", "--check", str(tasks.ROOT/"examples/assist/review.json"))
        self.http.assert_not_called()
        self.assertEqual(len(list(self.home.glob("preview-*/*/request.json"))), 3)
        requests = {p.parent.name: client.read_answer(p)["model"] for p in self.home.glob("preview-*/*/request.json")}
        self.assertEqual(requests, dict(review=client.SOL, challenge=client.ASTRA, scout=client.SOL))
        self.assertEqual(len(list(self.home.glob("example-*/*/checks.json"))), 3)
        reports = list(self.home.glob("example-*/*/report.txt"))
        self.assertEqual(len(reports), 3)
        self.assertTrue(all("手写演示" in p.read_text(encoding="utf8") for p in reports))
        self.assertFalse((self.home / "budget.sqlite").exists())

    def test_malformed_credentials(self):
        with patch.object(client, "prompt_window", return_value="incorrect"):
            with self.assertRaises(ValueError):
                self.run_args("challenge", "--send", "--dialog")
        self.http.assert_not_called()

    def test_model_catalog(self):
        self.run_args("models")
        self.http.assert_not_called()
        response = self.http.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = client.encode(dict(object="list", data=[
            dict(id="z", owned_by="private"), dict(id="a", shutdown_date="2030-01-01")]))
        with patch.object(client, "prompt_window", return_value=self.key):
            self.run_args("models", "--send", "--dialog")
        call = self.http.return_value.request.call_args
        self.assertEqual(call.args, ("GET", "/v1/models"))
        saved = next(self.home.glob("models-*/models.json"))
        rows = json.loads(saved.read_text(encoding="utf8"))["models"]
        self.assertEqual(rows, [dict(id="a", shutdown_date="2030-01-01"), dict(id="z", shutdown_date=None)])
        self.assertIn("a （计划停用 2030-01-01）", self.out.getvalue())
        self.assertNotIn(self.key, self.out.getvalue())
        self.assertFalse((self.home / "budget.sqlite").exists())
        self.assertNotIn(self.key.encode(), saved.read_bytes())

    def test_mocked_response(self):
        request = self.http.return_value
        response = request.getresponse.return_value
        response.status = 200
        response.read.return_value = client.encode(reply(example("challenge")))
        with patch.object(client, "prompt_window", return_value=self.key):
            self.run_args("challenge", "--send", "--dialog")
        self.http.assert_called_once_with("api.openai.com", timeout=180)
        method, url, data, headers = request.request.call_args.args
        self.assertEqual((method, url), ("POST", "/v1/responses"))
        self.assertEqual(headers["Authorization"], "Bearer " + self.key)
        self.assertNotIn(self.key.encode(), data)
        self.assertNotIn(self.key.encode(), b"".join(p.read_bytes() for p in self.home.rglob("*") if p.is_file()))
        self.assertTrue(list(self.home.glob("api-*/challenge/checks.json")))
        with contextlib.closing(sqlite3.connect(self.home/"budget.sqlite")) as db:
            self.assertEqual(db.execute("select micro_usd from calls").fetchall(), [(6000,)])

    def test_independent_pair(self):
        response = self.http.return_value.getresponse.return_value
        response.status = 200
        response.read.side_effect = [client.encode(dict(reply(example("scout")), model=model))
                                     for model in (client.SOL, client.ASTRA + "-2026-12-01")]
        with patch.object(client, "prompt_window", return_value=self.key):
            self.run_args("scout", "--profile", "pair", "--send", "--dialog")
        packets = [json.loads(c.args[2]) for c in self.http.return_value.request.call_args_list]
        self.assertEqual([p["model"] for p in packets], [client.SOL, client.ASTRA])
        self.assertEqual(packets[0]["input"], packets[1]["input"])
        self.assertTrue(all("previous_response_id" not in p for p in packets))
        self.assertEqual(len(list(self.home.glob("api-*/scout-*/report.txt"))), 2)
        with contextlib.closing(sqlite3.connect(self.home/"budget.sqlite")) as db:
            self.assertEqual(db.execute("select sum(micro_usd) from calls").fetchone()[0], 7500)
        self.assertLess(client.price(dict(input_tokens=272000, output_tokens=16384), client.FULL), client.RESERVE)
        with self.assertRaises(ValueError):
            client.price(dict(input_tokens=272001, output_tokens=1), client.FULL)

    def test_failure_retains_reservation_across_connections(self):
        for status in [302, 429, 503]:
            with self.subTest(status=status):
                self.http.return_value.getresponse.return_value.status = status
                with self.assertRaisesRegex(ValueError, "HTTP"):
                    client.paid("scout", {}, self.key, self.home, 3)
        with self.assertRaisesRegex(ValueError, "预算"):
            client.paid("scout", {}, self.key, self.home, 3)
        self.assertEqual(self.http.call_count, 3)

    def test_refusal_and_missing_usage(self):
        data = reply({})
        with self.assertRaises(ValueError):
            client.extract(dict(data, status="incomplete"))
        data["output"][1]["content"] = [{"type": "refusal"}]
        with self.assertRaises(ValueError):
            client.extract(data)
        with self.assertRaisesRegex(ValueError, "输出达到上限"):
            client.extract(dict(status="incomplete", incomplete_details={"reason":"max_output_tokens"}))
        for model, (_, i, o, _, _) in client.RATES.items():
            self.assertLess(client.price(dict(input_tokens=i, output_tokens=o), model), client.RESERVE)
            with self.assertRaises(ValueError):
                client.price(dict(input_tokens=i+1, output_tokens=0), model)
        with self.assertRaises(ValueError):
            client.price({}, client.MINI)

    def test_catalog_and_partial_access(self):
        with patch.object(client, "key_for_session", return_value=self.key) as lookup, patch.object(
                client, "api", side_effect=[dict(object="list", data=[dict(id=client.ASTRA)]),
                                             client.ModelUnavailable("HTTP 403"), reply(example("review"))]) as api:
            with self.assertRaisesRegex(ValueError, "review-sol.*403"):
                self.run_args("review", "--send", "--catalog", "--profile", "pair")
        lookup.assert_called_once()
        self.assertEqual(api.call_count, 3)
        self.assertTrue(list(self.home.glob("api-*/review-astra/report.txt")))
        self.assertFalse(list(self.home.glob("api-*/review-sol/report.txt")))
        with self.assertRaises(ValueError):
            self.run_args("review", "--catalog")

    def test_key_precedence(self):
        with patch.dict(os.environ, OPENAI_API_KEY=self.key), patch.object(
                assist_key, "load", side_effect=AssertionError("unexpected read")), patch.object(
                client, "prompt_window", return_value=self.key+"z"):
            self.assertEqual(client.key_for_session(("review",), False), self.key)
            self.assertEqual(client.key_for_session(("review",), True), self.key+"z")
            self.run_args("--demo")

    @unittest.skipUnless(os.name == "nt", "Windows DPAPI")
    def test_dpapi_roundtrip(self):
        with patch.dict(os.environ, LOCALAPPDATA=str(self.home), OPENAI_API_KEY=""), patch.object(
                client, "prompt_window", side_effect=[self.key, self.key+"a"]):
            self.assertIsNone(assist_key.load())
            self.run_args("key-save")
            self.run_args("key-status")
            self.assertNotIn(self.key.encode(), assist_key.location().read_bytes())
            self.assertEqual(client.key_for_session(("review",), False), self.key)
            self.run_args("key-save")
            self.assertEqual(assist_key.load(), self.key+"a")
            with self.assertRaises(ValueError):
                self.run_args("key-delete", "--send")
            self.assertEqual(assist_key.load(), self.key+"a")
            self.run_args("key-delete")
            self.assertIsNone(assist_key.load())
            self.assertNotIn(self.key, self.out.getvalue())
            self.http.assert_not_called()
