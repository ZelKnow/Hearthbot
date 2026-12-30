import importlib
import sys
import types
import unittest
from unittest.mock import AsyncMock


class _Rejected(Exception):
    pass


class _Finished(Exception):
    pass


def _load_hearthstone_card_module():
    saved = {}
    stub_names = [
        "nonebot",
        "nonebot.typing",
        "nonebot.adapters",
        "nonebot.adapters.onebot",
        "nonebot.adapters.onebot.v11",
        "src.plugins.hearthstone_card.card_handler",
        "src.plugins.hearthstone_card",
    ]
    for name in stub_names:
        if name in sys.modules:
            saved[name] = sys.modules[name]

    class FakeMatcher:
        def __init__(self):
            self.reject_calls = []
            self.finish_calls = []

        def handle(self):
            def decorator(fn):
                return fn
            return decorator

        async def reject(self, msg=None):
            self.reject_calls.append(msg)
            raise _Rejected(msg)

        async def finish(self, msg=None):
            self.finish_calls.append(msg)
            raise _Finished(msg)

        async def pause(self, msg=None):
            pass

    nonebot_mod = types.ModuleType("nonebot")
    driver = types.SimpleNamespace(
        config=types.SimpleNamespace(max_response=10, blizz_id="", blizz_sec="")
    )
    nonebot_mod.get_driver = lambda: driver
    nonebot_mod.on_command = lambda *a, **kw: FakeMatcher()

    nb_typing = types.ModuleType("nonebot.typing")
    nb_typing.T_State = dict

    nb_adapters = types.ModuleType("nonebot.adapters")
    nb_adapters.Bot = object
    nb_adapters.Event = object

    nb_ob = types.ModuleType("nonebot.adapters.onebot")
    nb_ob_v11 = types.ModuleType("nonebot.adapters.onebot.v11")
    nb_ob_v11.MessageSegment = types.SimpleNamespace(image=lambda url: f"[img:{url}]")

    card_handler_mod = types.ModuleType("src.plugins.hearthstone_card.card_handler")
    card_handler_mod.supported_langs = ["zhCN", "enUS"]

    class FakeCardHandler:
        def __init__(self, *a, **kw):
            pass

        async def get_pic(self, card, args):
            return f"https://example.invalid/{card}.png"

        def get_tags(self, card, args):
            return f"tags:{card}"

        def get_ori(self, card):
            return f"https://example.invalid/{card}_ori.png"

    card_handler_mod.CardHandler = FakeCardHandler

    sys.modules["nonebot"] = nonebot_mod
    sys.modules["nonebot.typing"] = nb_typing
    sys.modules["nonebot.adapters"] = nb_adapters
    sys.modules["nonebot.adapters.onebot"] = nb_ob
    sys.modules["nonebot.adapters.onebot.v11"] = nb_ob_v11
    sys.modules["src.plugins.hearthstone_card.card_handler"] = card_handler_mod
    sys.modules.pop("src.plugins.hearthstone_card", None)

    try:
        mod = importlib.import_module("src.plugins.hearthstone_card")
    finally:
        for name in stub_names:
            if name in saved:
                sys.modules[name] = saved[name]
            else:
                sys.modules.pop(name, None)
    return mod


class _FakeEvent:
    def __init__(self, text: str):
        self._text = text

    def get_message(self):
        return self._text


class HandleReceiveBoundsTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.mod = _load_hearthstone_card_module()
        self.state = {
            "cards": ["card_a", "card_b", "card_c"],
            "args": {"lang": "zhCN", "is_bgs": False},
            "type": "card",
        }

    async def test_index_equal_to_length_plus_one_rejects_without_index_error(self):
        with self.assertRaises(_Rejected) as ctx:
            await self.mod.handle_receive(
                AsyncMock(), _FakeEvent("/4"), self.state
            )
        self.assertEqual(
            str(ctx.exception), "输入的编号超过结果总数量，请重新输入。"
        )

    async def test_index_greater_than_length_plus_one_rejects(self):
        with self.assertRaises(_Rejected) as ctx:
            await self.mod.handle_receive(
                AsyncMock(), _FakeEvent("/5"), self.state
            )
        self.assertEqual(
            str(ctx.exception), "输入的编号超过结果总数量，请重新输入。"
        )

    async def test_valid_last_index_returns_last_card(self):
        with self.assertRaises(_Rejected) as ctx:
            await self.mod.handle_receive(
                AsyncMock(), _FakeEvent("/3"), self.state
            )
        self.assertEqual(str(ctx.exception), "[img:https://example.invalid/card_c.png]")


if __name__ == "__main__":
    unittest.main()
