import json
import logging
from pathlib import Path
from types import SimpleNamespace

import pytest

from ptbkit import (
    BotSettings,
    Stars,
    Telemetry,
    admin_ids,
    batched,
    callback,
    chunk,
    display_name,
    escape_html,
    env_bool,
    env_int,
    env_list,
    is_admin,
    mention,
    parse_callback,
    payment,
    required_env,
)
from ptbkit.brand import Brand, render_icon, write_brand
from ptbkit.stars import CURRENCY, StarsData


def test_env_helpers(monkeypatch):
    monkeypatch.setenv("KIT_FLAG", " YES ")
    monkeypatch.setenv("KIT_NUM", "42")
    monkeypatch.setenv("KIT_LIST", "a, b;c")
    monkeypatch.setenv("KIT_REQUIRED", "ok")
    assert env_bool("KIT_FLAG") is True
    monkeypatch.setenv("KIT_FLAG", "off")
    assert env_bool("KIT_FLAG", True) is False
    monkeypatch.setenv("KIT_FLAG", "maybe")
    with pytest.raises(ValueError):
        env_bool("KIT_FLAG")
    assert env_int("KIT_NUM") == 42 and env_int("ABSENT", 7) == 7
    assert env_list("KIT_LIST") == ("a", "b", "c")
    assert env_list("ABSENT", ("x",)) == ("x",)
    assert required_env("KIT_REQUIRED") == "ok"
    with pytest.raises(RuntimeError):
        required_env("ABSENT")


def test_admin_ids_accepts_json_and_lists():
    assert admin_ids("[1, 2]") == {1, 2}
    assert admin_ids('["3", "4"]') == {3, 4}
    assert admin_ids((5, "6")) == {5, 6}
    assert admin_ids(7) == {7}
    assert admin_ids(None) == frozenset()
    with pytest.raises(ValueError):
        admin_ids("nope")


def test_bot_settings_from_env(monkeypatch):
    monkeypatch.setenv("TELEGRAM", "token")
    monkeypatch.setenv("ADMINS", "1,2")
    monkeypatch.setenv("LOG_GROUP_ID", "1234567890")
    monkeypatch.setenv("THREAD_ID", "9")
    monkeypatch.setenv("CONTAINER", "true")
    settings = BotSettings.from_env()
    assert settings.token == "token" and settings.admins == {1, 2}
    assert settings.log_chat_id == -1001234567890 and settings.log_thread_id == 9
    assert settings.container is True
    monkeypatch.delenv("TELEGRAM")
    with pytest.raises(RuntimeError):
        BotSettings.from_env()


async def test_setup_bot_wires_logging_and_admins(monkeypatch):
    pytest.importorskip("telegram")
    settings = BotSettings("123:abc", admins=frozenset({5}))
    app = __import__("ptbkit").setup_bot(settings, name="test")
    assert is_admin(app, 5) and not is_admin(app, 6)
    assert app.bot_data["error_reporter"].name == "test" and app.bot_data["admins"] == {5}
    assert logging.getLogger("httpx").level == logging.WARNING
    await app.shutdown()


def test_stars_payload_roundtrip_and_checks():
    stars = Stars("donation")
    payload = stars.payload("tier", 100, user_id=7)
    assert payload == "donation:tier:100:7"
    assert stars.parse(payload) == StarsData("tier", 100, 7)
    assert stars.check(payload, currency=CURRENCY, total_amount=100, user_id=7) is None
    assert stars.check(payload, currency="USD", total_amount=100) == "wrong_currency"
    assert stars.check(payload, currency=CURRENCY, total_amount=50) == "wrong_amount"
    assert stars.check(payload, currency=CURRENCY, total_amount=100, user_id=8) == "wrong_user"
    assert stars.check("other:tier:100:7", currency=CURRENCY, total_amount=100) == "bad_payload"
    assert stars.parse("donation:tier:x:7") is None
    with pytest.raises(ValueError):
        stars.payload("tier", 0)


def test_signed_stars_payload_rejects_tampering():
    stars = Stars("premium", secret="s3cret", ttl=60)
    payload = stars.payload("max", 500, user_id=4, reference="abc")
    assert stars.parse(payload).reference == "abc"
    tampered = payload[:-1] + ("0" if payload[-1] != "0" else "1")
    assert stars.parse(tampered) is None
    assert Stars("premium", secret="other").parse(payload) is None
    assert Stars("premium").parse(payload) is None  # signed data, unsigned verifier


async def test_stars_send_invoice_and_payment():
    pytest.importorskip("telegram")
    sent = []

    class Bot:
        async def send_invoice(self, **kwargs):
            sent.append(kwargs)

    stars = Stars("pay")
    await stars.send_invoice(Bot(), 5, title="Pro", description="30 days", amount=200, kind="pro")
    assert sent[0]["provider_token"] == "" and sent[0]["currency"] == "XTR"
    assert sent[0]["prices"][0].amount == 200

    update = SimpleNamespace(message=SimpleNamespace(successful_payment=SimpleNamespace(
        invoice_payload="pay:pro:200:5:", currency="XTR", total_amount=200,
        telegram_payment_charge_id="c1", provider_payment_charge_id="p1",
    )))
    assert payment(update).charge_id == "c1"
    assert payment(SimpleNamespace(message=None)) is None


def test_telemetry_emits_json_without_secrets(caplog):
    events = Telemetry("test-bot", endpoint=None)
    with caplog.at_level(logging.INFO):
        events.emit("premium.granted", account_id=5, telegram_id=9, secret=None)
    record = json.loads(caplog.records[-1].message)
    assert record["event"] == "premium.granted" and record["service.name"] == "test-bot"
    assert "secret" not in record and record["account_id"] == 5


def test_telemetry_never_raises_on_bad_endpoint(caplog):
    events = Telemetry("test-bot", endpoint="http://127.0.0.1:1/collect")
    with caplog.at_level(logging.WARNING):
        events.emit("ping")  # background thread may fail after the assertion; must not raise


def test_ui_helpers():
    user = SimpleNamespace(id=5, username="nick", first_name="Ana <b>", last_name="M")
    assert display_name(user) == "@nick"
    assert mention(user) == '<a href="tg://user?id=5">@nick</a>'
    assert escape_html("<x>") == "&lt;x&gt;"
    assert mention(SimpleNamespace(id=5, first_name="A.B"), "MARKDOWNV2") == "[A\\.B](tg://user?id=5)"
    assert chunk("a\n" + "x" * 10, limit=6) == ["a", "xxxxxx", "xxxx"]
    assert callback("buy", "pro", 5) == "buy:pro:5"
    assert parse_callback("buy:pro:5", "buy") == ("pro", "5")
    assert parse_callback("sell:pro", "buy") is None
    with pytest.raises(ValueError):
        callback("x" * 64, 1)
    assert batched(range(5), 2) == [[0, 1], [2, 3], [4]]


def test_inline_keyboard():
    pytest.importorskip("telegram")
    from ptbkit.ui import inline_keyboard

    markup = inline_keyboard([[("Buy", "buy:pro:5"), ("Site", {"text": "Web", "url": "https://example.org"})]])
    assert markup.inline_keyboard[0][0].callback_data == "buy:pro:5"
    assert markup.inline_keyboard[0][1].url == "https://example.org"


def test_brand_generator(tmp_path):
    brand = Brand("GEO", icon="geo", tagline=("Maps and", "coordinates."), tags="MAPS · OSINT")
    files = write_brand(brand, tmp_path / "geo")
    assert [path.name for path in files] == ["brand.json", "logo.svg", "social.svg"]
    icon = (tmp_path / "geo" / "logo.svg").read_text()
    assert "GEO" in icon and "radialGradient" in icon and "<circle" in icon
    assert Brand.from_json(files[0]) == brand
    for name in ("geo", "charts", "viz", "kit", "docs", "bot", "game", "brand"):
        assert "<svg" in render_icon(Brand("X", icon=name))
    assert (tmp_path / "geo" / "social.svg").read_text().count("<text") == 4
