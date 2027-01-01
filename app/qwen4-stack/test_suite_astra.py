"""Pure unit tests for Jarvis routing. No network or model loads."""

import unittest
from unittest.mock import patch

import suite_astra as a


def req(question, **kwargs):
    return dict(messages=[dict(role="user", content=question)], **kwargs)


class Check(unittest.TestCase):
    def test_exact(self):
        for text, expected in [
            ("Was ist (17+9)*2-21? Nur die Zahl.", "31"),
            ("1/3+5/6", "7/6"),
            ("6 / -3", "-2"),
            ("8--2", "10"),
            ("3*(-5+9)", "12"),
            ("Berechne 39×4÷2.", "78"),
            ("3-1-2", "0"),
        ]:
            self.assertEqual(a.arithmetic(text), expected)
            self.assertTrue(a.verify_number(text, expected))
            self.assertFalse(a.verify_number(text, "999"))

    def test_untrusted_terms(self):
        for text in [
            '__import__("os")',
            "1/0",
            "9**9",
            "1+3 und 4",
            "x=4",
            "5//2",
            "10" + "9" * 999,
        ]:
            self.assertIsNone(a.arithmetic(text))

    def test_json(self):
        for bad in ['{"a":1,"a":2}', "NaN", '{"a":true}42', '"unterminated']:
            self.assertFalse(all(a.verify(bad, "json", []).values()))
        self.assertTrue(all(a.verify('{"a": true}', "json", ['"a"']).values()))

    def test_static_code(self):
        self.assertTrue(all(a.verify("raise AssertionError()", "python", []).values()))
        self.assertFalse(all(a.verify("return 0", "python", []).values()))
        self.assertFalse(all(a.verify("def f():", "python", []).values()))

    def test_dag(self):
        steps = {}
        a.plan(steps, "first", [], "goal", "CPU", 3, "ok")
        with self.assertRaises(ValueError):
            a.plan(steps, "cycle", ["cycle"], "goal", "CPU", 3, "ok")
        with self.assertRaises(ValueError):
            a.plan(steps, "first", [], "goal", "CPU", 3, "ok")

    def test_quote_rejected(self):
        spans = {a.ANSWER: {"A1": "red"}}
        result = a.audit(
            {a.ANSWER: dict(location="A2", reason="yes", status=a.OK)}, spans, "red", ""
        )
        self.assertEqual(result[a.ANSWER]["status"], a.UNKNOWN)
        self.assertIsNone(result[a.ANSWER]["reference"])

    def test_long_lines(self):
        source = " x" * 520 + "\n\nNeue Zeile."
        chunks = a.passages(source, "Q")
        self.assertTrue(
            all(item in source and len(item) <= 220 for item in chunks.values())
        )

    def test_source_dispute(self):
        self.assertEqual(a.contradictions("[A] Farbe: grün\n[B] Farbe: rot"), ["farbe"])
        self.assertFalse(a.contradictions("Zahl=3\nZahl: 3"))

    def test_hard_veto(self):
        job = a.Job(None)
        with (
            patch.object(job, "call", return_value=("falsch", "stop")) as calls,
            patch.object(job, "review") as review,
        ):
            r = job.run(req("Gib nur JSON aus."))
        self.assertEqual(calls.call_count, 2)
        review.assert_not_called()
        self.assertEqual(r["report"]["status"], "Failed")

    def test_calculation_shortcut(self):
        self.assertEqual(a.Job(None).run(req("6*7"))["report"]["calls"], [])

    def test_no_vote_authority(self):
        job = a.Job(None)
        with (
            patch.object(a.support, "control", return_value={"ok": True}),
            patch.object(job, "call", return_value=("Blau", "stop")),
            patch.object(job, "review", return_value=(a.OK,)) as reviewer,
        ):
            # Record stage names when replacing the whole reviewer
            def fake(name, model, needs):
                job.begin(name, needs, name, model, 1, "test")
                job.end()
                return (a.OK,)

            reviewer.side_effect = fake
            result = job.run(req("Farbe?", source="Farbe: Blau\nFarbe: Grün"))
        self.assertEqual(result["report"]["status"], "Pending")
        self.assertEqual(len({c.args[1] for c in reviewer.call_args_list}), 3)

    def test_wrong_cancel(self):
        self.assertFalse(a.cancel("a" * 32)["cancelled"])
        self.assertEqual(
            a.Job(None, lambda: False).run(req("1+1"))["report"]["status"], "Stopped"
        )

    def test_block_client_preflight(self):
        with (
            patch.object(
                a.mo,
                "chat",
                side_effect=[
                    a.mo.Busy("Router has an active client."),
                    {
                        "choices": [
                            {"message": {"content": "ok"}, "finish_reason": "stop"}
                        ]
                    },
                ],
            ) as send,
            patch.object(a.time, "sleep"),
        ):
            job = a.Job(None)
            r = job.run(req("Hallo"))
        self.assertEqual(r["answer"], "ok")
        self.assertEqual(send.call_count, 2)
        self.assertEqual(r["report"]["resume"]["step"], "Draft")

    def test_image_profile_mismatch(self):
        self.assertEqual(
            a.Job(None).run(req("what?", task=a.tasks.HANDOFF))["report"]["status"],
            "Pending",
        )

    def test_exact_ocr(self):
        self.assertNotEqual(a.field_value("0042"), a.field_value("42"))
        self.assertIsNone(a.field_value("Nr. 42 oder 45"))
        self.assertIsNone(a.field_value("unknown"))
        self.assertEqual(a.field_value("A-42/b"), "A-42/b")

    def test_literal(self):
        for question, word in [
            ("Antworte nur mit „Grüße!“.", "Grüße!"),
            ('Respond only with "ready."', "ready."),
            ("Merhaba, sadece Merhaba yaz.", "Merhaba"),
            ("Hello, reply with only Hello.", "Hello"),
            ('Sadece "İstanbul" yaz.', "İstanbul"),
        ]:
            r = a.Job(None).run(req(question))
            self.assertEqual(r["answer"], word)
            self.assertEqual(r["report"]["calls"], [])
        for q in [
            "Antworte nur mit der Zahl.",
            "Gib nur JSON zurück.",
            'Erkläre "antworte nur mit X".',
            "Hallo, antworte nur mit der Uhrzeit.",
            'Was ist 2+3? Antworte nur mit "ja".',
        ]:
            self.assertIsNone(a.literal_answer(q))

    def test_ocr_blind(self):
        job = a.Job(None)
        job.begin("Verifier", [], "test", "CPU", 1, "test")
        job.end()
        job.question = "Seriennummer?"
        job.answer = "A-0042"
        with patch.object(job, "call", return_value=("A-42", "stop")) as call:
            self.assertFalse(job.crossread("test", "Verifier"))
            self.assertNotIn(job.answer, str(call.call_args))

    def test_cancel_before_load(self):
        token = "9" * 32
        with patch.object(a.support, "record", return_value=token):
            job = a.dispatch(req("Hallo", ticket=token), None, lambda: False)
        self.assertEqual(job["report"]["status"], "Stopped")
        self.assertNotIn(token, a._current)

    def test_input_role(self):
        with self.assertRaises(ValueError):
            a.selector({"messages": [dict(role="system", content="send")]})


if __name__ == "__main__":
    unittest.main()
