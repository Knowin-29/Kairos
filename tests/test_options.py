"""Regression tests on synthetic prompts. No processor, GPU or downloads."""

import itertools
import unittest

from kairos.allocation import threshold_value
from kairos.vlm.protocol import ENDING, EENDING, panel, free_letter, select, letter_ids
from kairos.vlm.score import multiple_choice


class Evaluation(unittest.TestCase):
    def test_legal_single_letter(self):
        self.assertEqual(free_letter(" a ", False, "AB"), "A")
        for answer in ["", "AB", "C", "(B)", "Answer: A", "A. red"]:
            self.assertIsNone(free_letter(answer, False, "AB"))
        self.assertIsNone(free_letter("A", True, "AB"))

    def test_prompts(self):
        for name in ("CV-Bench", "BLINK"):
            for n in range(2, 7):
                code = "ABCDEF"[:n]
                text = (
                    "<image>\nSelect a shape."
                    + "".join(f"\n({i}) item" for i in code)
                    + "\n"
                    + ENDING
                )
                out, labels, flags = panel(name, text)
                self.assertEqual(labels, code)
                self.assertEqual(flags, [])
                self.assertEqual(out.count("<image>"), 1)
                self.assertTrue(out.endswith("punctuation or explanation."))
        with self.assertRaises(ValueError):
            panel("BLINK", "<image>\n(A) first\n(C) last\n" + ENDING)

    def test_shape_and_hint(self):
        q = (
            "<image>\nHint: Please answer the question requiring an integer answer.\nQuestion: Count the dots.\nChoices:\n(A) 8\n(B) 4\n(C) nan\n(D)1\n"
            + ENDING
        )
        out, codes, flags = panel("MMStar", q)
        self.assertNotIn("integer", out)
        self.assertIn("D. 1", out)
        self.assertEqual(codes, "ABCD")
        self.assertCountEqual(flags, ["numeric_instruction", "incomplete_options"])
        q = "<image>\nMatch <image 1>.\nOptions: A: <image 2>, B: x\ny, C: z\n" + ENDING
        out, codes, flags = panel("MMStar", q)
        self.assertIn("B. x\ny", out)
        self.assertEqual(flags, ["numbered_references"])

    def test_duplicate_format_instruction(self):
        q = f"<image><image>Open A. Yes B. No {EENDING} Choices: A. Yes. B. No. {EENDING}"
        out, codes, flags = panel("ERQA", q)
        self.assertEqual((codes, flags), ("AB", ["repeat"]))
        self.assertEqual(out.count("Yes"), 1)
        self.assertEqual(out.count("<image>"), 2)
        self.assertNotIn(EENDING, out)
        for x in (" A: x B: y", " A) x B) y", " Choices: A. A. B. B."):
            _, codes, _ = panel("ERQA", "<image>Match." + x + " " + EENDING)
            self.assertEqual(codes, "AB")

    def test_logit_checks(self):
        self.assertEqual(select("AB", [-1, -2]), "A")
        self.assertEqual(select("ABC", [-1, 0, 0]), "B")
        for x in ([0, 1, 2], [False, True], [float("nan"), 0], [float("inf"), 0]):
            with self.assertRaises(ValueError):
                select("AB", x)

    def test_token_boundary(self):
        class Tokenizer:
            def encode(self, s, add_special_tokens):
                return [10] if s.endswith(":") else [10, ord(s[-1])]

            def decode(self, ids):
                return " " + chr(ids[0])

        self.assertEqual(letter_ids(Tokenizer()), [ord(k) for k in "ABCDEFGH"])
        tok = Tokenizer()
        tok.encode = lambda s, add_special_tokens: [10, 12]
        with self.assertRaises(ValueError):
            letter_ids(tok)

    def test_two_decisions_and_corruption(self):
        prompt = "<image>\nPick one.\n(A) shape\n(B) color\n" + ENDING
        roster = [dict(id="x", task="BLINK", messages=[dict(content=prompt)])]
        gold = {"x": dict(answer="B", task="BLINK")}
        answers = {
            "x": dict(
                text="Answer: B",
                truncated=False,
                codes="AB",
                choice="B",
                logits=[-2, -1],
            )
        }
        m = multiple_choice(answers, gold, roster)
        self.assertEqual((m["macro_pct"], m["choice_macro_pct"]), (0, 100))
        self.assertEqual(m["tasks"]["BLINK"]["invalid"], 1)
        self.assertEqual(m["wrapped_macro_pct"], 100)
        answers["x"]["choice"] = "A"
        with self.assertRaises(ValueError):
            multiple_choice(answers, gold, roster)
        answers["x"]["choice"] = "B"
        gold["x"]["answer"] = "D"
        with self.assertRaises(ValueError):
            multiple_choice(answers, gold, roster)


class Threshold(unittest.TestCase):
    def test_duality(self):
        for n in range(6):
            for z in itertools.combinations_with_replacement((-2, 0, 3), n):
                for k in range(n + 1):
                    for cap in (True, False):
                        leader = max(
                            sum(sub)
                            for j in (range(k + 1) if cap else [k])
                            for sub in itertools.combinations(z, j)
                        )
                        result = threshold_value(z, k, cap=cap)
                        self.assertAlmostEqual(result["value"], leader)
                        self.assertAlmostEqual(result["dual"], leader)
                        if cap:
                            self.assertGreaterEqual(result["threshold"], 0)
                        else:
                            self.assertAlmostEqual(float(sum(result["weights"])), k)
