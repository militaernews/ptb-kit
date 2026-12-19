<p align="center"><img src="brand/logo.png" alt="ptb-kit: a toolkit case on a radar screen" width="200"></p>

# ptb-kit

Small pieces shared by the [militaernews](https://github.com/militaernews) Telegram bots, built on
[python-telegram-bot](https://python-telegram-bot.org). No dependencies of its own: python-telegram-bot is
imported lazily, only by the helpers that need it.

```
pip install "ptbkit @ https://github.com/militaernews/ptb-kit/archive/refs/tags/v0.3.0.tar.gz"
```

## Translations: `Strings`

One JSON file per language in `res/strings/`. `en.json` has every key; other languages
(`de.json`, …) may leave keys out and fall back to English.

```
res/strings/en.json   {"welcome": "Hello {name}!", "command.help": "Show the help"}
res/strings/de.json   {"welcome": "Hallo {name}!", "command.help": "Hilfe anzeigen"}
```

```python
from ptbkit import Strings

strings = Strings("res/strings")

async def start(update, context):
    lang = strings.lang_of(update.effective_user)  # "de" for German clients, else "en"
    await update.message.reply_text(strings(lang, "welcome", name=update.effective_user.first_name))

# The command menu in every language, from the command.<name> keys
await strings.apply_commands(application.bot, ["help"])
```

`apply_commands` takes a `scope` (e.g. `BotCommandScopeChat(admin_id)`) for menus only some chats see.

## Testing translations: `ptbkit.check`

One test catches every forgotten or broken translation:

```python
from ptbkit.check import assert_complete
from bot.strings import strings

def test_translations():
    assert_complete(strings, code="bot")   # the folder with the bot's Python code
```

or in CI without a test file: `python -m ptbkit.check bot/res/strings bot`. It reports:

- keys a language lacks, or has that `en.json` doesn't
- texts whose `{placeholders}` differ from English, and texts that aren't valid format strings
- keys the code uses (`t(lang, "key")`, `strings(lang, "key")`, `strings.get(lang, "key")` …) that
  `en.json` doesn't have
- keys nothing uses (switch off with `unused=False`; prefixes the code builds at runtime, such as
  `command.` and `label.`, are skipped; set others with `dynamic=(...)`)

For other call styles pass your own regex with a `key` group as `call=`.

## Logging: `setup_logging`

```python
from ptbkit import setup_logging

log = setup_logging(file="logs/bot.log")  # file is optional
```

httpx logs every request URL at INFO, and Telegram's URLs contain the bot token; `setup_logging`
holds httpx at WARNING so the token stays out of logs and journals.

## Error reports: `ErrorReporter`

```python
from ptbkit import ErrorReporter

reporter = ErrorReporter("ptb-footer", chat_id=LOG_GROUP_ID, thread_id=THREAD_ID)
application.add_error_handler(reporter.handler())
```

The group id may be given as `-100…` or as the bare number some clients show; `chat_id()` does the
same conversion for your own messages. Posts the error type, message and the last lines of the traceback to a log group topic (HTML-escaped,
within Telegram's length limit). The context names only the update type and chat id, so no message
contents end up in the log group. Without a `chat_id` it only logs. Reporting never raises.

## Admins: `admin_ids`

```python
from ptbkit import admin_ids

ADMINS = admin_ids(os.getenv("ADMIN_IDS"))  # "1, 2" → frozenset({1, 2})
```

## Settings and startup: `BotSettings`, `setup_bot`

Stop repeating the same environment parsing in every bot:

```python
from ptbkit import BotSettings, setup_bot, is_admin

settings = BotSettings.from_env()   # TELEGRAM, ADMINS, LOG_GROUP_ID, THREAD_ID, RES_PATH, CONTAINER
app = setup_bot(settings, name="my-bot", log_file="logs/bot.log")
# admins and the ErrorReporter are in app.bot_data; is_admin(app, user.id) reads the admins
```

`ADMINS` accepts `1,2`, `1;2`, `[1, 2]` or `["1", "2"]`. Lower-level helpers are exported too:
`env_bool`, `env_int`, `env_list`, `env_str`, `required_env`, `admin_ids`, `chat_id`.

## Telegram Stars: `Stars`

Stars use currency `XTR` and an empty provider token. `Stars` builds payloads and checks them on
pre-checkout, so the three common mistakes (foreign payload, wrong amount, wrong buyer) are caught
in one place:

```python
from ptbkit import Stars, payment

stars = Stars("donation", secret=os.getenv("PAYMENT_SECRET"), ttl=3600)
await stars.send_invoice(bot, chat.id, title="Support", description="Voluntary gift",
                         amount=250, kind="tier", user_id=chat.id)
# in pre_checkout_query:
reason = stars.check_precheckout(query)   # None, or "bad_payload"/"wrong_currency"/"wrong_amount"/"wrong_user"
# in successful_payment:
paid = payment(update)                    # payload, currency, total_amount, charge ids
data = stars.parse(paid.payload)          # kind, amount, user_id, reference
```

Without a `secret` the payload is plain `prefix:kind:amount:user_id[:reference]`, matching the
format existing bots use. With one, it also carries a timestamp and HMAC signature, and `ttl` limits
how old an invoice may be. `user_id=0` marks a public invoice link that anyone may pay.

## Telemetry: `Telemetry`

One JSON line per event in the container log, with an optional HTTP copy for a collector:

```python
from ptbkit import Telemetry

telemetry = Telemetry("my-bot", endpoint=os.getenv("TELEMETRY_ENDPOINT"))
telemetry.emit("premium.granted", account_id=account.id, telegram_id=user.id)
```

`None` attributes are dropped; delivery failures are logged as warnings and never affect the bot.
Only identifiers belong in events — never message contents or payment secrets.

## Telegram UI: `ptbkit.ui`

```python
from ptbkit.ui import batched, callback, chunk, display_name, escape_html, inline_keyboard, mention, parse_callback

await update.message.reply_text(f"Thanks {mention(user)}!")
for part in chunk(long_text):          # Telegram's 4096-character limit, split on lines
    await update.message.reply_text(part)
data = callback("buy", "pro", user.id) # colon-separated, checked against the 64-byte limit
assert parse_callback(data, "buy") == ("pro", str(user.id))
markup = inline_keyboard([[("Buy", data)]])   # lazily imports telegram
```

Also `display_name`, `escape_html` and `batched` for keyboard rows or leaderboards.

## Persistence: `ptbkit.persistence`

Keep a bot's state (bot, chat and user data, callback data, conversation states) in Postgres
instead of a pickle file. `PostgresPersistence` implements PTB's `BasePersistence` on top of
asyncpg:

```python
from ptbkit.persistence import PostgresPersistence

application = ApplicationBuilder().token(token).persistence(
    PostgresPersistence(pool_getter)).build()
```

`pool_getter` is any async callable returning an `asyncpg.Pool` (e.g. your bot's pool factory);
the table is created on first use and can be renamed with `table=`. Every update is written
through immediately: PTB only flushes at shutdown, and containers are often killed on restart.

## Brand logos: `ptbkit.brand`

Generate radar-style app logos from a small JSON description, in the same family as the ptb-kit
logo. Built-in glyphs: `kit`, `geo`, `charts`, `viz`, `docs`, `bot`, `game`, `brand`.

```
python -m ptbkit.brand brand/geo.json brand/apps/geo
```

```json
{"name": "GEO", "icon": "geo", "tagline": ["Maps and", "coordinates."], "tags": "MAPS · OSINT"}
```

Writes `brand.json`, `logo.svg` (512×512) and `social.svg` (1280×640), with no dependencies.
Python API: `Brand`, `render_icon`, `render_social`, `write_brand`. Ready-made examples are in
[`brand/apps/`](brand/apps/).

## Logo

`brand/brand.json`, drawn with the brand generator from [militaernews/tools](https://github.com/militaernews/tools).

## Development

```
pip install -e ".[telegram,test]"
pytest
```

MIT licensed.
