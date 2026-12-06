from datetime import datetime, timezone

from grandline.presets import PRESETS, PresetLLM, preset_for

NOW = datetime(2026, 12, 6, tzinfo=timezone.utc)


def nav(key, mom):
    llm = PresetLLM(PRESETS[key], lambda: NOW)
    return llm.complete_json("navigator", "", {"market": {"momentum": {"WETH": mom}}})


def size(key, balance=1000, cap=300, calls=1):
    llm = PresetLLM(PRESETS[key], lambda: NOW)
    for _ in range(calls):
        out = llm.complete_json("trader", "", {"balance_in": balance, "max_trade_amount": cap})
    return int(out["amount_in"])


def test_each_preset_enters_on_its_own_condition():
    assert nav("momentum", 0.01)["signal"] == "BUY" and nav("momentum", -0.01)["signal"] == "HOLD"
    assert nav("contrarian", -0.01)["signal"] == "BUY" and nav("contrarian", 0.01)["signal"] == "HOLD"
    assert nav("contrarian", 0.0)["signal"] == "BUY"  # a flat pool is a quiet stretch, not a reason to sit out a whole battle
    assert nav("cautious", 0.01)["signal"] == "BUY"
    assert nav("cautious", 0.08)["signal"] == "HOLD" and nav("cautious", -0.01)["signal"] == "HOLD"


def test_sizing_is_a_fraction_of_balance_capped_at_the_battle_limit():
    assert size("momentum") == 200 and size("cautious") == 100
    assert size("momentum", balance=10_000) == 300  # cap wins


def test_contrarian_oversizes_only_its_first_trade_so_a_demo_shows_a_rejection():
    assert size("contrarian") == 900 and size("contrarian", calls=2) == 200


def test_unknown_or_unset_preset_falls_back_by_seat_and_survives_save_restore():
    assert preset_for(None, 0).key == "momentum" and preset_for("nope", 1).key == "contrarian"
    assert preset_for("cautious", 0).key == "cautious"
    llm = PresetLLM(PRESETS["contrarian"], lambda: NOW)
    llm.complete_json("trader", "", {"balance_in": 1000, "max_trade_amount": 300})
    again = PresetLLM(PRESETS["contrarian"], lambda: NOW)
    again.load_state(llm.dump_state())
    assert again.n == 1
