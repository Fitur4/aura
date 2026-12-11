from __future__ import annotations

import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Config
from db import Database
from handlers.aura import GifItem, PendingBatch, _handle_batch


class FakeBot:
    def __init__(self) -> None:
        self.calls = []

    async def send_photo(self, **kwargs):
        self.calls.append(("photo", kwargs))
        return None

    async def send_message(self, **kwargs):
        self.calls.append(("message", kwargs))
        return None

    async def set_message_reaction(self, **kwargs):
        self.calls.append(("reaction", kwargs))
        return True


class AuraFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Database(os.path.join(self.tmp.name, "test.db"))
        self.config = Config(
            bot_token="1:test",
            db_path=self.db.path,
            delay_seconds=0,
            aura_min=1,
            aura_max=10,
            owner_id=None,
        )
        self.bot = FakeBot()
        self.db.set_setting("photo_plus", "FILE_PLUS")
        self.db.set_setting("photo_minus", "FILE_MINUS")

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def _batch(self, *message_ids: int) -> PendingBatch:
        return PendingBatch(
            chat_id=1,
            user_id=2,
            full_name="Вася",
            username=None,
            thread_id=None,
            items=[GifItem(message_id) for message_id in message_ids],
        )

    async def test_one_gif_sends_minus_photo(self) -> None:
        with patch("handlers.aura._random_delta", return_value=-4):
            await _handle_batch(self._batch(101), self.bot, self.config, self.db)

        self.assertEqual(len(self.bot.calls), 1)
        kind, kwargs = self.bot.calls[0]
        self.assertEqual(kind, "photo")
        self.assertEqual(kwargs["photo"], "FILE_MINUS")
        self.assertIn("теряет", kwargs["caption"])
        self.assertIn("<b>4</b>", kwargs["caption"])
        self.assertIn("tg://user?id=2", kwargs["caption"])
        self.assertEqual(self.db.get_user_stats(1, 2)[0], -4)

    async def test_two_gifs_send_one_photo_with_two_events(self) -> None:
        with patch("handlers.aura._random_delta", side_effect=[5, -2]):
            await _handle_batch(
                self._batch(101, 102), self.bot, self.config, self.db
            )

        self.assertEqual(len(self.bot.calls), 1)
        kind, kwargs = self.bot.calls[0]
        self.assertEqual(kind, "photo")
        self.assertEqual(kwargs["photo"], "FILE_PLUS")
        self.assertIn("+5", kwargs["caption"])
        self.assertIn("-2", kwargs["caption"])
        self.assertIn("+3", kwargs["caption"])
        self.assertEqual(self.db.get_user_stats(1, 2)[0], 3)

    async def test_three_gifs_use_reactions(self) -> None:
        with patch("handlers.aura._random_delta", side_effect=[1, -2, 3]):
            await _handle_batch(
                self._batch(101, 102, 103), self.bot, self.config, self.db
            )

        self.assertEqual(len(self.bot.calls), 3)
        self.assertTrue(all(call[0] == "reaction" for call in self.bot.calls))
        emojis = [call[1]["reaction"][0].emoji for call in self.bot.calls]
        self.assertEqual(emojis, ["👍", "👎", "👍"])
        self.assertEqual(self.db.get_user_stats(1, 2)[0], 2)

    async def test_duplicate_event_is_not_counted_twice(self) -> None:
        self.db.apply_event(1, 101, 2, "Вася", None, 7)
        with patch("handlers.aura._random_delta", return_value=7):
            await _handle_batch(self._batch(101), self.bot, self.config, self.db)

        self.assertEqual(self.bot.calls, [])
        self.assertEqual(self.db.get_user_stats(1, 2)[0], 7)

    async def test_missing_photo_falls_back_to_text(self) -> None:
        self.db.set_setting("photo_minus", "")
        with patch("handlers.aura._random_delta", return_value=-4), patch(
            "handlers.aura.pick_image", return_value=None
        ):
            await _handle_batch(self._batch(101), self.bot, self.config, self.db)

        self.assertEqual(len(self.bot.calls), 1)
        kind, kwargs = self.bot.calls[0]
        self.assertEqual(kind, "message")
        self.assertIn("теряет", kwargs["text"])
        self.assertIn("<b>4</b>", kwargs["text"])

    async def test_assets_are_used_without_override(self) -> None:
        self.db.set_setting("photo_minus", "")
        with patch("handlers.aura._random_delta", return_value=-4), patch(
            "handlers.aura.pick_image", return_value="ASSET_FILE"
        ):
            await _handle_batch(self._batch(101), self.bot, self.config, self.db)

        self.assertEqual(len(self.bot.calls), 1)
        kind, kwargs = self.bot.calls[0]
        self.assertEqual(kind, "photo")
        self.assertEqual(kwargs["photo"], "ASSET_FILE")


if __name__ == "__main__":
    unittest.main()
