from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db import Database
from assets import list_images, pick_image
from formatting import (
    double_caption,
    format_amount,
    single_caption,
    stats_text,
    user_link,
)


class FormattingTests(unittest.TestCase):
    def test_user_link_escapes_name(self) -> None:
        link = user_link(123, "<b>Вася</b>")
        self.assertIn('href="tg://user?id=123"', link)
        self.assertIn("&lt;b&gt;Вася&lt;/b&gt;", link)
        self.assertNotIn("<b>Вася</b>", link)

    def test_format_amount(self) -> None:
        self.assertEqual(format_amount(5), "+5")
        self.assertEqual(format_amount(-5), "-5")
        self.assertEqual(format_amount(0), "0")

    def test_single_caption_has_link(self) -> None:
        plus = single_caption(1, "Вася", 5)
        minus = single_caption(1, "Вася", -5)
        self.assertIn("+5", plus)
        self.assertIn("получает", plus)
        self.assertIn("теряет", minus)
        self.assertIn("<b>5</b>", minus)
        self.assertIn("tg://user?id=1", minus)

    def test_double_caption_has_two_events_and_total(self) -> None:
        text = double_caption(1, "Вася", [7, -3])
        self.assertIn("+7", text)
        self.assertIn("-3", text)
        self.assertIn("+4", text)
        self.assertEqual(text.count("ауры"), 3)

    def test_stats_has_no_at_mentions(self) -> None:
        text = stats_text(
            "Тест",
            [(1, 10, "Вася"), (2, -4, "Петя")],
            2,
            6,
            requester=(1, 10, "Вася", 1),
        )
        self.assertNotIn("@", text)
        self.assertIn("tg://user?id=1", text)
        self.assertIn("tg://user?id=2", text)
        self.assertIn("+10", text)
        self.assertIn("-4", text)


class AssetTests(unittest.TestCase):
    def test_plus_and_minus_have_images(self) -> None:
        self.assertTrue(list_images("plus"))
        self.assertTrue(list_images("minus"))
        self.assertIsNone(pick_image("unknown"))

    def test_invalid_kind_returns_empty(self) -> None:
        self.assertEqual(list_images("../etc"), [])


class DatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Database(os.path.join(self.tmp.name, "test.db"))

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def test_event_is_idempotent(self) -> None:
        first = self.db.apply_event(1, 100, 7, "Вася", "vasya", 5)
        second = self.db.apply_event(1, 100, 7, "Вася", "vasya", 5)
        self.assertEqual(first, 5)
        self.assertIsNone(second)
        state = self.db.get_user_stats(1, 7)
        self.assertIsNotNone(state)
        self.assertEqual(state[0], 5)

    def test_top_and_summary(self) -> None:
        self.db.apply_event(1, 1, 7, "Вася", None, 10)
        self.db.apply_event(1, 2, 8, "Петя", None, -3)
        self.db.apply_event(2, 3, 7, "Вася", None, 100)

        top = self.db.get_top(1)
        self.assertEqual([row[0] for row in top], [7, 8])
        self.assertEqual(top[0][1], 10)
        self.assertEqual(self.db.get_chat_summary(1), (2, 7))
        self.assertEqual(self.db.get_chat_summary(2), (1, 100))

    def test_settings(self) -> None:
        self.assertIsNone(self.db.get_setting("photo_plus"))
        self.db.set_setting("photo_plus", "file-id")
        self.assertEqual(self.db.get_setting("photo_plus"), "file-id")


if __name__ == "__main__":
    unittest.main()
