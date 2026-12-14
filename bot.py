import asyncio
import json
import os
import random
import sqlite3
from datetime import datetime
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
    WebAppInfo,
)


def parse_admin_ids(raw_ids: str | None) -> set[int]:
    if not raw_ids:
        return set()
    result = set()
    for part in raw_ids.split(","):
        part = part.strip()
        if part.isdigit():
            result.add(int(part))
    return result


BOT_TOKEN = os.getenv("BOT_TOKEN") or "9150934457:AAFXl4XgeJ011MNlj_aHL5mDQ1l_Xml3IGs"
ADMIN_IDS = parse_admin_ids(os.getenv("ADMIN_IDS")) or {1035361873}
MINI_APP_URL = os.getenv("MINI_APP_URL") or "https://gagikgevorgyan1991-collab.github.io/IQ-test-app/"

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = Path(os.getenv("QUESTIONS_FILE") or (BASE_DIR / "questions.json"))
DB_PATH = Path(os.getenv("DB_PATH") or (BASE_DIR / "iq_test_full.db"))
BACKUP_DIR = BASE_DIR / "backups"

STAR_PRICE = 15
BONUS_COST = 3
DEFAULT_DAILY_POOL_SIZE = 18
TZ_YEREVAN = ZoneInfo("Asia/Yerevan")
WEIGHTS = {"easy": 1, "medium": 2, "hard": 3}
SUPPORTED_LANGS = ("hy", "ru", "en")


def today_yerevan() -> str:
    return datetime.now(TZ_YEREVAN).strftime("%Y-%m-%d")


FALLBACK_DATA = {
    "daily_pool_size": 18,
    "tracks": {
        "general": {
            "label": {"hy": "🧠 Ընդհանուր IQ", "ru": "🧠 Общий IQ", "en": "🧠 General IQ"},
            "questions": [
                {
                    "level": "easy",
                    "cat": {"hy": "Թվային շարք", "ru": "Числовой ряд", "en": "Number Sequence"},
                    "q": {
                        "hy": "Ի՞նչ թիվ է հաջորդում՝ 3, 6, 9, 12, ?",
                        "ru": "Какое число следующее: 3, 6, 9, 12, ?",
                        "en": "What number comes next: 3, 6, 9, 12, ?",
                    },
                    "options": {
                        "hy": ["14", "15", "16", "18"],
                        "ru": ["14", "15", "16", "18"],
                        "en": ["14", "15", "16", "18"],
                    },
                    "correct": 1,
                    "exp": {"hy": "12 + 3 = 15։", "ru": "12 + 3 = 15.", "en": "12 + 3 = 15."},
                }
            ],
        }
    },
    "mini_games": {
        "logic_sprint": {
            "title": {"hy": "🧠 Տրամաբանական սպրինտ", "ru": "🧠 Логический спринт", "en": "🧠 Logic Sprint"},
            "questions": [
                {
                    "q": {
                        "hy": "Ի՞նչ թիվ է հաջորդում՝ 4, 8, 16, ?",
                        "ru": "Какое число следующее: 4, 8, 16, ?",
                        "en": "What number comes next: 4, 8, 16, ?",
                    },
                    "options": {
                        "hy": ["24", "30", "32", "36"],
                        "ru": ["24", "30", "32", "36"],
                        "en": ["24", "30", "32", "36"],
                    },
                    "correct": 2,
                }
            ],
        }
    },
}


def load_content_data() -> dict:
    if DATA_FILE.exists():
        with DATA_FILE.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if "tracks" in data and "mini_games" in data:
            return data
        if "questions" in data:
            return {
                "daily_pool_size": data.get("daily_pool_size", DEFAULT_DAILY_POOL_SIZE),
                "tracks": {
                    "general": {
                        "label": {"hy": "🧠 Ընդհանուր IQ", "ru": "🧠 Общий IQ", "en": "🧠 General IQ"},
                        "questions": data["questions"],
                    }
                },
                "mini_games": FALLBACK_DATA["mini_games"],
            }
    return FALLBACK_DATA


APP_DATA = load_content_data()
TRACKS = APP_DATA["tracks"]
MINI_GAMES = APP_DATA["mini_games"]
DAILY_POOL_SIZE = int(APP_DATA.get("daily_pool_size", DEFAULT_DAILY_POOL_SIZE))


TEXTS = {
    "hy": {
        "choose_lang": "🌐 Ընտրիր լեզուն / Выберите язык / Choose your language:",
        "lang_saved": "✅ Լեզուն պահպանվեց՝ **Հայերեն**։",
        "start_msg": (
            "Բարև 👋 Սա **IQ թեստի բոտ** է։\n"
            "Ընտրիր ուղղությունը, պատասխանիր հարցերին և բացիր արդյունքը՝ "
            f"**{STAR_PRICE} ⭐**-ով, **այլընտրանքային վճարման հայտով** կամ **{BONUS_COST} բոնուսով**։"
        ),
        "pick_track": "🎯 **Ընտրիր թեստի ուղղությունը**՝",
        "btn_start_test": "🧠 Սկսել IQ թեստը",
        "btn_mini_app": "📱 Բացել Mini App-ը",
        "btn_bonus_game": "🎮 Բոնուսային մինի-խաղ (Բոնուս՝ {bonus})",
        "btn_my_result": "📊 Իմ վերջին արդյունքը",
        "btn_share": "📣 Կիսվել ընկերոջ հետ",
        "share_invite_text": "Փորձիր այս IQ թեստը և տես՝ որքան է քո արդյունքը։",
        "btn_answers": "📖 Ճիշտ պատասխաններ և բացատրություն",
        "btn_change_lang": "🌐 Լեզուն փոխել",
        "btn_pay": "💳 Վճարել {stars} ⭐",
        "btn_manual_pay": "🧾 Այլընտրանքային վճարման հայտ (#{attempt_id})",
        "btn_unlock_bonus": "🎁 Բացել բոնուսով ({cost} բոնուս • ունես {bonus})",
        "btn_get_bonus": "🎮 Հավաքել բոնուս խաղով ({bonus}/{cost})",
        "btn_random_game": "🎲 Պատահական մինի-խաղ",
        "btn_back_menu": "🏠 Գլխավոր մենյու",
        "manual_requested": (
            "🧾 Փորձ **#{attempt_id}**-ի այլընտրանքային վճարման հայտը գրանցվեց։\n"
            "Ադմինիստրատորը կստուգի և կհաստատի հրամանով՝ `/approve_pay {attempt_id}`։"
        ),
        "admin_manual_notify": (
            "🔔 **Նոր այլընտրանքային վճարման հայտ**\n"
            "• Օգտատեր ID՝ `{uid}`\n"
            "• Փորձի ID՝ `#{attempt_id}`\n"
            "Հաստատելու համար ուղարկիր՝ `/approve_pay {attempt_id}`"
        ),
        "approved_ok": "✅ Փորձ **#{attempt_id}**-ի վճարումը հաստատվեց և բազայում նշվեց որպես վճարված։",
        "approved_err": "⚠️ Չհաջողվեց հաստատել (փորձը գոյություն չունի կամ արդեն բացված է)։",
        "attempt_not_avail": "Այս փորձը հասանելի չէ։",
        "step_closed": "Այս հարցն արդեն անցել է կամ փորձը փակ է։",
        "test_done": "✅ Թեստն ավարտվեց, և արդյունքը պահվեց բազայում։ Ընտրիր բացելու եղանակը՝",
        "attempt_not_found": "Փորձը չի գտնվել։",
        "finish_first": "Նախ ավարտիր բոլոր հարցերը։",
        "unlock_first": "Նախ բացիր այս փորձի արդյունքը։",
        "inv_title": "IQ Թեստի Արդյունք #{attempt_id}",
        "inv_desc": "Մոտավոր IQ ցուցանիշ և մակարդակի գնահատական",
        "inv_label": "IQ Արդյունք",
        "pay_err_data": "Սխալ վճարման տվյալներ։",
        "pay_err_attempt": "Թեստի փորձը վավեր չէ։",
        "pay_err_already": "Այս արդյունքն արդեն բացված է։",
        "pay_link_err": "Վճարումը ստացվեց, բայց փորձը չհաջողվեց կապել։",
        "no_attempt_yet": "Դու դեռ թեստ չես անցել։",
        "unfinished_attempt": "Փորձ #{attempt_id}-ը դեռ կիսատ է։ Սկսիր նոր թեստ 👇",
        "unpaid_attempt": "Փորձ #{attempt_id}-ի արդյունքը պատրաստ է, բայց դեռ չի բացվել։",
        "res_title": "🎉 **Քո IQ թեստի արդյունքը (Փորձ #{attempt_id})**\n\n",
        "res_track": "• Ուղղություն՝ **{track}**\n",
        "res_correct": "• Ճիշտ հարցեր՝ **{correct}/{total}**\n",
        "res_points": "• Կշռված միավորներ՝ **{score}/{max_points}**\n",
        "res_iq": "• Մոտավոր IQ՝ **~{iq}**\n",
        "res_level": "• Մակարդակ՝ **{level}**",
        "unlocked_by_bonus": "\n\n🎁 *Բացված է բոնուսային միավորներով*",
        "unlocked_by_manual": "\n\n🧾 *Բացված է այլընտրանքային վճարման հաստատմամբ*",
        "answers_header": "📖 **Փորձ #{attempt_id} — Ճիշտ պատասխաններ և բացատրություններ**\n\n",
        "ans_line": "{num}. Ճիշտ է՝ **{ans}**\n   _{exp}_\n\n",
        "share_msg": "📣 Սեղմիր ներքևի կոճակը՝ ընկերոջ հետ կիսվելու համար՝",
        "bonus_not_enough": "Բոնուսները չեն բավականացնում կամ փորձն արդեն բացված է։",
        "bonus_already_played": "Այսօրվա բոնուսային մինի-խաղն արդեն ավարտել ես։ Վերադարձիր վաղը։",
        "bonus_pick_game": "🎮 **Ընտրիր այսօրվա բոնուսային մինի-խաղը (օրական 1 փորձ)**՝",
        "game_not_found": "Խաղը չի գտնվել։",
        "bgame_expired": "Այս խաղի սեսիան ավարտվել է։",
        "bgame_q_header": "{title} • Հարց {step}/{total}\n\n{q}",
        "bgame_done": (
            "🏆 **{title}** ավարտվեց։\n\n"
            "• Հավաքեցիր՝ **+{earned} բոնուս**\n"
            "• Ընդհանուր բոնուսդ՝ **{total_bonus}**\n"
            "• 1 արդյունք բացելու համար՝ **{cost} բոնուս**"
        ),
        "lvl_very_high": "Շատ բարձր վերլուծական արդյունք",
        "lvl_high": "Միջինից բարձր / վստահ տրամաբանություն",
        "lvl_mid": "Միջին մակարդակ",
        "lvl_base": "Նախնական մակարդակ",
        "q_prefix": "Հարց {idx}/{total} [{diff} • {cat}]: {q}",
        "diff_easy": "Հեշտ",
        "diff_medium": "Միջին",
        "diff_hard": "Բարդ",
        "admin_only": "Այս հրամանը հասանելի է միայն ադմինիստրատորին։",
        "stats_text": (
            "📊 **Վիճակագրություն (`{db}`)**\n\n"
            "• Օգտատերեր՝ **{users}**\n"
            "• Փորձեր՝ **{attempts}** (ավարտված՝ **{completed}**)\n"
            "• Բացված արդյունքներ՝ **{unlocked}** (Stars՝ **{paid_stars}**, Բոնուս՝ **{paid_bonus}**, Այլ՝ **{paid_manual}**)\n"
            "• Ընդհանուր Stars՝ **{total_stars} ⭐**\n"
            "• Ակտիվ բոնուսներ՝ **{total_bonus_pool}**"
        ),
        "backup_ok": "✅ Պահուստային կրկնօրինակը ստեղծվեց՝ `{path}`։",
    },
    "ru": {
        "choose_lang": "🌐 Ընտրիր լեզուն / Выберите язык / Choose your language:",
        "lang_saved": "✅ Язык сохранён: **Русский**.",
        "start_msg": (
            "Привет 👋 Это бот **IQ-теста**.\n"
            "Выберите направление, ответьте на вопросы и откройте результат за "
            f"**{STAR_PRICE} ⭐**, **альтернативной оплатой** или за **{BONUS_COST} бонуса**."
        ),
        "pick_track": "🎯 **Выберите направление теста**:",
        "btn_start_test": "🧠 Начать IQ-тест",
        "btn_mini_app": "📱 Открыть Mini App",
        "btn_bonus_game": "🎮 Бонусная мини-игра (Бонусы: {bonus})",
        "btn_my_result": "📊 Мой последний результат",
        "btn_share": "📣 Поделиться с другом",
        "share_invite_text": "Пройди этот IQ-тест и проверь свой результат!",
        "btn_answers": "📖 Правильные ответы и разбор",
        "btn_change_lang": "🌐 Сменить язык",
        "btn_pay": "💳 Оплатить {stars} ⭐",
        "btn_manual_pay": "🧾 Заявка на альтернативную оплату (#{attempt_id})",
        "btn_unlock_bonus": "🎁 Открыть за бонусы ({cost} бонуса • у тебя {bonus})",
        "btn_get_bonus": "🎮 Набрать бонусы в игре ({bonus}/{cost})",
        "btn_random_game": "🎲 Случайная мини-игра",
        "btn_back_menu": "🏠 Главное меню",
        "manual_requested": (
            "🧾 Заявка на альтернативную оплату по попытке **#{attempt_id}** отправлена.\n"
            "Администратор подтвердит её командой `/approve_pay {attempt_id}`."
        ),
        "admin_manual_notify": (
            "🔔 **Новая заявка на альтернативную оплату**\n"
            "• User ID: `{uid}`\n"
            "• Попытка: `#{attempt_id}`\n"
            "Подтвердить: `/approve_pay {attempt_id}`"
        ),
        "approved_ok": "✅ Оплата по попытке **#{attempt_id}** подтверждена в базе.",
        "approved_err": "⚠️ Не удалось подтвердить (попытка не найдена или уже открыта).",
        "attempt_not_avail": "Эта попытка недоступна.",
        "step_closed": "Этот вопрос уже пройден или попытка закрыта.",
        "test_done": "✅ Тест завершён, результат сохранён. Выберите способ открытия:",
        "attempt_not_found": "Попытка не найдена.",
        "finish_first": "Сначала ответьте на все вопросы.",
        "unlock_first": "Сначала откройте результат этой попытки.",
        "inv_title": "Результат IQ-теста #{attempt_id}",
        "inv_desc": "Примерный IQ и оценка уровня",
        "inv_label": "Результат IQ",
        "pay_err_data": "Некорректные данные платежа.",
        "pay_err_attempt": "Попытка теста недействительна.",
        "pay_err_already": "Этот результат уже открыт.",
        "pay_link_err": "Оплата прошла, но не удалось привязать попытку.",
        "no_attempt_yet": "Вы ещё не проходили тест.",
        "unfinished_attempt": "Попытка #{attempt_id} ещё не завершена. Начните новый тест 👇",
        "unpaid_attempt": "Результат попытки #{attempt_id} готов, но ещё не открыт.",
        "res_title": "🎉 **Ваш результат IQ-теста (Попытка #{attempt_id})**\n\n",
        "res_track": "• Направление: **{track}**\n",
        "res_correct": "• Верных ответов: **{correct}/{total}**\n",
        "res_points": "• Взвешенные баллы: **{score}/{max_points}**\n",
        "res_iq": "• Примерный IQ: **~{iq}**\n",
        "res_level": "• Уровень: **{level}**",
        "unlocked_by_bonus": "\n\n🎁 *Открыто за бонусные баллы*",
        "unlocked_by_manual": "\n\n🧾 *Открыто после подтверждения альтернативной оплаты*",
        "answers_header": "📖 **Попытка #{attempt_id} — Правильные ответы и пояснения**\n\n",
        "ans_line": "{num}. Верно: **{ans}**\n   _{exp}_\n\n",
        "share_msg": "📣 Нажмите кнопку ниже, чтобы отправить тест другу:",
        "bonus_not_enough": "Недостаточно бонусов или попытка уже открыта.",
        "bonus_already_played": "Сегодняшняя бонусная игра уже пройдена. Возвращайтесь завтра.",
        "bonus_pick_game": "🎮 **Выберите бонусную мини-игру на сегодня (1 попытка в день)**:",
        "game_not_found": "Игра не найдена.",
        "bgame_expired": "Сессия этой игры завершена.",
        "bgame_q_header": "{title} • Вопрос {step}/{total}\n\n{q}",
        "bgame_done": (
            "🏆 **{title}** завершена.\n\n"
            "• Получено: **+{earned} бонуса**\n"
            "• Всего бонусов: **{total_bonus}**\n"
            "• Для открытия 1 результата нужно: **{cost} бонуса**"
        ),
        "lvl_very_high": "Очень высокий аналитический результат",
        "lvl_high": "Выше среднего / уверенная логика",
        "lvl_mid": "Средний уровень",
        "lvl_base": "Базовый уровень",
        "q_prefix": "Вопрос {idx}/{total} [{diff} • {cat}]: {q}",
        "diff_easy": "Лёгкий",
        "diff_medium": "Средний",
        "diff_hard": "Сложный",
        "admin_only": "Доступно только администратору.",
        "stats_text": (
            "📊 **Статистика (`{db}`)**\n\n"
            "• Пользователей: **{users}**\n"
            "• Попыток: **{attempts}** (завершено: **{completed}**)\n"
            "• Открыто: **{unlocked}** (Stars: **{paid_stars}**, Бонус: **{paid_bonus}**, Альтерн.: **{paid_manual}**)\n"
            "• Всего Stars: **{total_stars} ⭐**\n"
            "• Активных бонусов: **{total_bonus_pool}**"
        ),
        "backup_ok": "✅ Резервная копия создана: `{path}`.",
    },
    "en": {
        "choose_lang": "🌐 Ընտրիր լեզուն / Выберите язык / Choose your language:",
        "lang_saved": "✅ Language saved: **English**.",
        "start_msg": (
            "Hi 👋 This is the **IQ Test Bot**.\n"
            "Pick a track, answer the questions, and unlock your result with "
            f"**{STAR_PRICE} ⭐**, **alternative payment request**, or **{BONUS_COST} bonus points**."
        ),
        "pick_track": "🎯 **Choose a test track**:",
        "btn_start_test": "🧠 Start IQ Test",
        "btn_mini_app": "📱 Open Mini App",
        "btn_bonus_game": "🎮 Bonus Mini-Game (Bonus: {bonus})",
        "btn_my_result": "📊 My Latest Result",
        "btn_share": "📣 Share with a Friend",
        "share_invite_text": "Try this IQ test and see your score!",
        "btn_answers": "📖 Correct Answers & Explanations",
        "btn_change_lang": "🌐 Change Language",
        "btn_pay": "💳 Pay {stars} ⭐",
        "btn_manual_pay": "🧾 Alternative Payment Request (#{attempt_id})",
        "btn_unlock_bonus": "🎁 Unlock with Bonus ({cost} bonus • you have {bonus})",
        "btn_get_bonus": "🎮 Earn Bonus in Game ({bonus}/{cost})",
        "btn_random_game": "🎲 Random Mini-Game",
        "btn_back_menu": "🏠 Main Menu",
        "manual_requested": (
            "🧾 Alternative payment request for attempt **#{attempt_id}** logged.\n"
            "Admin can approve with `/approve_pay {attempt_id}`."
        ),
        "admin_manual_notify": (
            "🔔 **New Alternative Payment Request**\n"
            "• User ID: `{uid}`\n"
            "• Attempt ID: `#{attempt_id}`\n"
            "Approve with: `/approve_pay {attempt_id}`"
        ),
        "approved_ok": "✅ Attempt **#{attempt_id}** marked as paid in the database.",
        "approved_err": "⚠️ Could not approve (attempt not found or already unlocked).",
        "attempt_not_avail": "This attempt is not available.",
        "step_closed": "This question is already answered or the attempt is closed.",
        "test_done": "✅ Test completed and saved. Choose how to unlock:",
        "attempt_not_found": "Attempt not found.",
        "finish_first": "Please answer all questions first.",
        "unlock_first": "Unlock this attempt's result first.",
        "inv_title": "IQ Test Result #{attempt_id}",
        "inv_desc": "Estimated IQ score and level assessment",
        "inv_label": "IQ Result",
        "pay_err_data": "Invalid payment payload.",
        "pay_err_attempt": "Test attempt is invalid.",
        "pay_err_already": "This result is already unlocked.",
        "pay_link_err": "Payment received, but linking the attempt failed.",
        "no_attempt_yet": "You haven't taken the test yet.",
        "unfinished_attempt": "Attempt #{attempt_id} is still unfinished. Start a new test 👇",
        "unpaid_attempt": "Result for attempt #{attempt_id} is ready, but not unlocked yet.",
        "res_title": "🎉 **Your IQ Test Result (Attempt #{attempt_id})**\n\n",
        "res_track": "• Track: **{track}**\n",
        "res_correct": "• Correct answers: **{correct}/{total}**\n",
        "res_points": "• Weighted points: **{score}/{max_points}**\n",
        "res_iq": "• Estimated IQ: **~{iq}**\n",
        "res_level": "• Level: **{level}**",
        "unlocked_by_bonus": "\n\n🎁 *Unlocked using bonus points*",
        "unlocked_by_manual": "\n\n🧾 *Unlocked via confirmed alternative payment*",
        "answers_header": "📖 **Attempt #{attempt_id} — Correct Answers & Explanations**\n\n",
        "ans_line": "{num}. Answer: **{ans}**\n   _{exp}_\n\n",
        "share_msg": "📣 Tap the button below to share with a friend:",
        "bonus_not_enough": "Not enough bonus points or attempt already unlocked.",
        "bonus_already_played": "Today's bonus mini-game is already done. Come back tomorrow.",
        "bonus_pick_game": "🎮 **Choose today's bonus mini-game (1 attempt per day)**:",
        "game_not_found": "Game not found.",
        "bgame_expired": "This game session has expired.",
        "bgame_q_header": "{title} • Question {step}/{total}\n\n{q}",
        "bgame_done": (
            "🏆 **{title}** finished.\n\n"
            "• Earned: **+{earned} bonus**\n"
            "• Total bonus: **{total_bonus}**\n"
            "• Cost to unlock 1 result: **{cost} bonus**"
        ),
        "lvl_very_high": "Very high analytical score",
        "lvl_high": "Above average / strong logic",
        "lvl_mid": "Average level",
        "lvl_base": "Foundational level",
        "q_prefix": "Question {idx}/{total} [{diff} • {cat}]: {q}",
        "diff_easy": "Easy",
        "diff_medium": "Medium",
        "diff_hard": "Hard",
        "admin_only": "Admin only.",
        "stats_text": (
            "📊 **Stats (`{db}`)**\n\n"
            "• Users: **{users}**\n"
            "• Attempts: **{attempts}** (completed: **{completed}**)\n"
            "• Unlocked: **{unlocked}** (Stars: **{paid_stars}**, Bonus: **{paid_bonus}**, Alt: **{paid_manual}**)\n"
            "• Total Stars: **{total_stars} ⭐**\n"
            "• Active bonus pool: **{total_bonus_pool}**"
        ),
        "backup_ok": "✅ Backup created: `{path}`.",
    },
}


def select_daily_questions(all_questions: list[dict], count: int = DEFAULT_DAILY_POOL_SIZE) -> list[dict]:
    if not all_questions:
        return []
    day_seed = int(datetime.now(TZ_YEREVAN).strftime("%Y%m%d"))
    rng = random.Random(day_seed)
    ordered = list(all_questions)
    rng.shuffle(ordered)
    selected = list(ordered[: min(count, len(ordered))])
    random.shuffle(selected)
    return selected


def get_track_questions(track_key: str) -> list[dict]:
    track = TRACKS.get(track_key) or TRACKS["general"]
    return track.get("questions", [])


def get_attempt_questions(attempt: dict) -> list[dict]:
    raw_q = attempt.get("questions_json")
    if raw_q:
        try:
            parsed = json.loads(raw_q)
            if isinstance(parsed, list) and parsed:
                return parsed
        except Exception:
            pass
    return get_track_questions(attempt.get("track_key") or "general")


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "CREATE TABLE IF NOT EXISTS users ("
        "user_id INTEGER PRIMARY KEY, "
        "username TEXT, "
        "full_name TEXT, "
        "lang TEXT DEFAULT 'hy', "
        "bonus_points INTEGER DEFAULT 0, "
        "last_bonus_date TEXT, "
        "created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
    )
    cur.execute(
        "CREATE TABLE IF NOT EXISTS attempts ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "user_id INTEGER NOT NULL, "
        "track_key TEXT DEFAULT 'general', "
        "questions_json TEXT, "
        "current_q INTEGER DEFAULT 0, "
        "correct_indices_json TEXT DEFAULT '[]', "
        "is_completed INTEGER DEFAULT 0, "
        "score INTEGER DEFAULT 0, "
        "max_points INTEGER DEFAULT 0, "
        "iq_score INTEGER, "
        "level_key TEXT, "
        "is_paid INTEGER DEFAULT 0, "
        "unlock_method TEXT, "
        "paid_amount INTEGER DEFAULT 0, "
        "currency TEXT, "
        "telegram_charge_id TEXT, "
        "created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, "
        "paid_at TIMESTAMP, "
        "FOREIGN KEY (user_id) REFERENCES users (user_id))"
    )
    cols = [r[1] for r in cur.execute("PRAGMA table_info(attempts)").fetchall()]
    if "questions_json" not in cols:
        cur.execute("ALTER TABLE attempts ADD COLUMN questions_json TEXT")
    conn.commit()
    conn.close()


def upsert_user(user_id: int, username: str | None, full_name: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO users (user_id, username, full_name, lang) VALUES (?, ?, ?, 'hy') "
        "ON CONFLICT(user_id) DO UPDATE SET username = excluded.username, full_name = excluded.full_name",
        (user_id, username, full_name),
    )
    conn.commit()
    conn.close()


def get_user_lang(user_id: int) -> str:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT lang FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    conn.close()
    return row[0] if row and row[0] in SUPPORTED_LANGS else "hy"


def set_user_lang(user_id: int, lang: str):
    if lang not in SUPPORTED_LANGS:
        lang = "hy"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE users SET lang = ? WHERE user_id = ?", (lang, user_id))
    conn.commit()
    conn.close()


def get_user_bonus(user_id: int) -> int:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT COALESCE(bonus_points, 0) FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    conn.close()
    return int(row[0]) if row else 0


def can_play_bonus_today(user_id: int) -> bool:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT last_bonus_date FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    conn.close()
    return (row[0] if row else None) != today_yerevan()


def finish_bonus_round_and_reward(user_id: int, earned_bonus: int) -> int:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("BEGIN IMMEDIATE")
    cur.execute(
        "UPDATE users SET bonus_points = COALESCE(bonus_points, 0) + ?, last_bonus_date = ? WHERE user_id = ?",
        (earned_bonus, today_yerevan(), user_id),
    )
    cur.execute("SELECT COALESCE(bonus_points, 0) FROM users WHERE user_id = ?", (user_id,))
    total = int(cur.fetchone()[0])
    conn.commit()
    conn.close()
    return total


def spend_bonus_to_unlock(attempt_id: int, user_id: int, cost: int) -> bool:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("BEGIN IMMEDIATE")
    cur.execute("SELECT COALESCE(bonus_points, 0) FROM users WHERE user_id = ?", (user_id,))
    u_row = cur.fetchone()
    if not u_row or int(u_row[0]) < cost:
        conn.rollback()
        conn.close()
        return False

    cur.execute(
        "UPDATE attempts SET is_paid = 1, unlock_method = 'bonus', paid_at = CURRENT_TIMESTAMP "
        "WHERE id = ? AND user_id = ? AND is_completed = 1 AND is_paid = 0",
        (attempt_id, user_id),
    )
    if cur.rowcount == 0:
        conn.rollback()
        conn.close()
        return False

    cur.execute("UPDATE users SET bonus_points = bonus_points - ? WHERE user_id = ?", (cost, user_id))
    conn.commit()
    conn.close()
    return True


def create_new_attempt(user_id: int, track_key: str) -> int:
    valid_track = track_key if track_key in TRACKS else "general"
    pool = get_track_questions(valid_track)
    selected_qs = select_daily_questions(pool, DAILY_POOL_SIZE)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO attempts (user_id, track_key, questions_json, current_q, correct_indices_json, is_completed, is_paid) "
        "VALUES (?, ?, ?, 0, '[]', 0, 0)",
        (user_id, valid_track, json.dumps(selected_qs, ensure_ascii=False)),
    )
    attempt_id = cur.lastrowid
    conn.commit()
    conn.close()
    return attempt_id


def get_attempt(attempt_id: int) -> dict | None:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def get_latest_attempt_for_user(user_id: int) -> dict | None:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM attempts WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def calculate_result(correct_indices: list[int], questions: list[dict]) -> tuple[int, int, int, str]:
    earned = 0
    max_points = 0
    for idx, q in enumerate(questions):
        w = WEIGHTS.get(q.get("level", "medium"), 2)
        max_points += w
        if idx in correct_indices:
            earned += w

    ratio = earned / max_points if max_points else 0
    iq = int(80 + ratio * 55)
    if iq >= 125:
        level_key = "lvl_very_high"
    elif iq >= 110:
        level_key = "lvl_high"
    elif iq >= 95:
        level_key = "lvl_mid"
    else:
        level_key = "lvl_base"
    return iq, earned, max_points, level_key


def record_answer_and_maybe_finish(attempt_id: int, q_idx: int, ans_idx: int) -> dict:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return {"error": "not_found"}

    attempt = dict(row)
    if attempt["is_completed"]:
        conn.close()
        return {"error": "already_completed", "attempt": attempt}

    if q_idx != attempt["current_q"]:
        conn.close()
        return {"error": "wrong_step", "attempt": attempt}

    questions = get_attempt_questions(attempt)
    correct_indices = json.loads(attempt["correct_indices_json"])
    if ans_idx == questions[q_idx]["correct"] and q_idx not in correct_indices:
        correct_indices.append(q_idx)

    next_q = q_idx + 1
    if next_q < len(questions):
        cur.execute(
            "UPDATE attempts SET current_q = ?, correct_indices_json = ? WHERE id = ?",
            (next_q, json.dumps(correct_indices), attempt_id),
        )
        conn.commit()
        cur.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,))
        updated = dict(cur.fetchone())
        conn.close()
        return {"status": "next", "attempt": updated}
    else:
        iq, earned, max_points, level_key = calculate_result(correct_indices, questions)
        cur.execute(
            "UPDATE attempts SET current_q = ?, correct_indices_json = ?, is_completed = 1, "
            "score = ?, max_points = ?, iq_score = ?, level_key = ? WHERE id = ?",
            (next_q, json.dumps(correct_indices), earned, max_points, iq, level_key, attempt_id),
        )
        conn.commit()
        cur.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,))
        updated = dict(cur.fetchone())
        conn.close()
        return {"status": "completed", "attempt": updated}


def mark_attempt_paid(
    attempt_id: int, user_id: int, amount: int, currency: str, charge_id: str, method: str = "stars"
) -> bool:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "UPDATE attempts SET is_paid = 1, unlock_method = ?, paid_amount = ?, currency = ?, "
        "telegram_charge_id = ?, paid_at = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ? AND is_completed = 1",
        (method, amount, currency, charge_id, attempt_id, user_id),
    )
    updated_rows = cur.rowcount
    conn.commit()
    conn.close()
    return updated_rows > 0


def approve_attempt_manual(attempt_id: int) -> dict | None:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "UPDATE attempts SET is_paid = 1, unlock_method = 'manual', paid_at = CURRENT_TIMESTAMP "
        "WHERE id = ? AND is_completed = 1 AND is_paid = 0",
        (attempt_id,),
    )
    if cur.rowcount == 0:
        conn.close()
        return None
    conn.commit()
    cur.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def create_sqlite_backup_file() -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(TZ_YEREVAN).strftime("%Y%m%d_%H%M%S")
    dst_path = BACKUP_DIR / f"iq_backup_{stamp}.db"
    src = sqlite3.connect(DB_PATH)
    dst = sqlite3.connect(dst_path)
    src.backup(dst)
    dst.close()
    src.close()
    return dst_path


def get_db_stats() -> dict:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    users_count = cur.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    total_bonus_pool = cur.execute("SELECT COALESCE(SUM(bonus_points), 0) FROM users").fetchone()[0]
    attempts_count = cur.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
    completed_count = cur.execute("SELECT COUNT(*) FROM attempts WHERE is_completed = 1").fetchone()[0]
    unlocked_count = cur.execute("SELECT COUNT(*) FROM attempts WHERE is_paid = 1").fetchone()[0]
    paid_stars = cur.execute("SELECT COUNT(*) FROM attempts WHERE is_paid = 1 AND unlock_method = 'stars'").fetchone()[0]
    paid_bonus = cur.execute("SELECT COUNT(*) FROM attempts WHERE is_paid = 1 AND unlock_method = 'bonus'").fetchone()[0]
    paid_manual = cur.execute("SELECT COUNT(*) FROM attempts WHERE is_paid = 1 AND unlock_method = 'manual'").fetchone()[0]
    total_stars = cur.execute(
        "SELECT COALESCE(SUM(paid_amount), 0) FROM attempts WHERE is_paid = 1 AND unlock_method = 'stars'"
    ).fetchone()[0]
    conn.close()
    return {
        "users": users_count,
        "attempts": attempts_count,
        "completed": completed_count,
        "unlocked": unlocked_count,
        "paid_stars": paid_stars,
        "paid_bonus": paid_bonus,
        "paid_manual": paid_manual,
        "total_stars": total_stars,
        "total_bonus_pool": total_bonus_pool,
    }


bonus_sessions = {}
bot_username_cache: str | None = None


async def get_bot_link(bot: Bot) -> str:
    global bot_username_cache
    if not bot_username_cache:
        me = await bot.get_me()
        bot_username_cache = (me.username or "").lstrip("@")
    return f"https://t.me/{bot_username_cache}" if bot_username_cache else "https://t.me"


def build_share_url(bot_link: str, lang: str) -> str:
    t = TEXTS.get(lang, TEXTS["hy"])
    share_text = t["share_invite_text"]
    return f"https://t.me/share/url?url={quote(bot_link, safe='')}&text={quote(share_text)}"


def lang_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🇦🇲 Հայերեն", callback_data="set_lang:hy")],
            [InlineKeyboardButton(text="🇷🇺 Русский", callback_data="set_lang:ru")],
            [InlineKeyboardButton(text="🇬🇧 English", callback_data="set_lang:en")],
        ]
    )


async def main_menu_keyboard(bot: Bot, user_id: int, lang: str) -> InlineKeyboardMarkup:
    t = TEXTS[lang]
    bonus = get_user_bonus(user_id)
    bot_link = await get_bot_link(bot)
    share_url = build_share_url(bot_link, lang)
    rows = [
        [InlineKeyboardButton(text=t["btn_start_test"], callback_data="choose_track")],
        [InlineKeyboardButton(text=t["btn_bonus_game"].format(bonus=bonus), callback_data="start_bonus_game")],
        [InlineKeyboardButton(text=t["btn_my_result"], callback_data="my_result")],
    ]
    if MINI_APP_URL.startswith("https://"):
        rows.append([InlineKeyboardButton(text=t["btn_mini_app"], web_app=WebAppInfo(url=MINI_APP_URL))])
    rows.append([InlineKeyboardButton(text=t["btn_share"], url=share_url)])
    rows.append([InlineKeyboardButton(text=t["btn_change_lang"], callback_data="change_lang")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def track_picker_keyboard(lang: str) -> InlineKeyboardMarkup:
    t = TEXTS[lang]
    rows = [
        [InlineKeyboardButton(text=tr["label"][lang], callback_data=f"start_track:{t_key}")]
        for t_key, tr in TRACKS.items()
    ]
    rows.append([InlineKeyboardButton(text=t["btn_back_menu"], callback_data="back_menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def unlocked_result_keyboard(bot: Bot, attempt_id: int, lang: str) -> InlineKeyboardMarkup:
    t = TEXTS[lang]
    bot_link = await get_bot_link(bot)
    share_url = build_share_url(bot_link, lang)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t["btn_answers"], callback_data=f"view_answers:{attempt_id}")],
            [InlineKeyboardButton(text=t["btn_share"], url=share_url)],
            [InlineKeyboardButton(text=t["btn_start_test"], callback_data="choose_track")],
            [InlineKeyboardButton(text=t["btn_back_menu"], callback_data="back_menu")],
        ]
    )


def after_bonus_game_keyboard(lang: str) -> InlineKeyboardMarkup:
    t = TEXTS[lang]
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t["btn_start_test"], callback_data="choose_track")],
            [InlineKeyboardButton(text=t["btn_back_menu"], callback_data="back_menu")],
        ]
    )


def format_question_text(attempt: dict, q_index: int, lang: str) -> str:
    t = TEXTS[lang]
    questions = get_attempt_questions(attempt)
    q_item = questions[q_index]
    diff_map = {"easy": t["diff_easy"], "medium": t["diff_medium"], "hard": t["diff_hard"]}
    return t["q_prefix"].format(
        idx=q_index + 1,
        total=len(questions),
        diff=diff_map.get(q_item.get("level", "medium"), q_item.get("level", "")),
        cat=q_item["cat"][lang],
        q=q_item["q"][lang],
    )


def question_keyboard(attempt: dict, q_index: int, lang: str) -> InlineKeyboardMarkup:
    questions = get_attempt_questions(attempt)
    opts = questions[q_index]["options"][lang]
    attempt_id = attempt["id"]
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=opt, callback_data=f"ans:{attempt_id}:{q_index}:{i}")]
            for i, opt in enumerate(opts)
        ]
    )


def unlock_options_keyboard(attempt_id: int, user_id: int, lang: str) -> InlineKeyboardMarkup:
    t = TEXTS[lang]
    bonus = get_user_bonus(user_id)
    rows = [
        [InlineKeyboardButton(text=t["btn_pay"].format(stars=STAR_PRICE), callback_data=f"buy:{attempt_id}")],
        [
            InlineKeyboardButton(
                text=t["btn_manual_pay"].format(attempt_id=attempt_id), callback_data=f"manual_pay:{attempt_id}"
            )
        ],
    ]
    if bonus >= BONUS_COST:
        rows.append(
            [
                InlineKeyboardButton(
                    text=t["btn_unlock_bonus"].format(cost=BONUS_COST, bonus=bonus),
                    callback_data=f"unlock_bonus:{attempt_id}",
                )
            ]
        )
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    text=t["btn_get_bonus"].format(bonus=bonus, cost=BONUS_COST), callback_data="start_bonus_game"
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def bonus_game_picker_keyboard(lang: str) -> InlineKeyboardMarkup:
    t = TEXTS[lang]
    rows = [
        [InlineKeyboardButton(text=game["title"][lang], callback_data=f"pick_game:{game_id}")]
        for game_id, game in MINI_GAMES.items()
    ]
    rows.append([InlineKeyboardButton(text=t["btn_random_game"], callback_data="pick_game:random")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def format_result_text(attempt: dict, lang: str) -> str:
    t = TEXTS[lang]
    track_key = attempt.get("track_key") or "general"
    questions = get_attempt_questions(attempt)
    track_label = (TRACKS.get(track_key) or TRACKS["general"])["label"][lang]
    correct_count = len(json.loads(attempt["correct_indices_json"]))
    level_str = t.get(attempt["level_key"] or "lvl_mid", t["lvl_mid"])

    text = (
        t["res_title"].format(attempt_id=attempt["id"])
        + t["res_track"].format(track=track_label)
        + t["res_correct"].format(correct=correct_count, total=len(questions))
        + t["res_points"].format(score=attempt["score"], max_points=attempt["max_points"])
        + t["res_iq"].format(iq=attempt["iq_score"])
        + t["res_level"].format(level=level_str)
    )
    method = attempt.get("unlock_method")
    if method == "bonus":
        text += t["unlocked_by_bonus"]
    elif method == "manual":
        text += t["unlocked_by_manual"]
    return text


def format_answers_review(attempt: dict, lang: str) -> str:
    t = TEXTS[lang]
    questions = get_attempt_questions(attempt)
    chunks = [t["answers_header"].format(attempt_id=attempt["id"])]
    for i, item in enumerate(questions, start=1):
        correct_opt = item["options"][lang][item["correct"]]
        exp_text = item.get("exp", {}).get(lang, "")
        chunks.append(t["ans_line"].format(num=i, ans=correct_opt, exp=exp_text))
    return "".join(chunks)


bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


@dp.message(CommandStart())
async def cmd_start(message: Message):
    u = message.from_user
    upsert_user(u.id, u.username, u.full_name)
    lang = get_user_lang(u.id)
    kb = await main_menu_keyboard(message.bot, u.id, lang)
    await message.answer(TEXTS[lang]["start_msg"], reply_markup=kb, parse_mode="Markdown")


@dp.message(Command("stats"))
async def cmd_stats(message: Message):
    uid = message.from_user.id
    upsert_user(uid, message.from_user.username, message.from_user.full_name)
    lang = get_user_lang(uid)
    t = TEXTS[lang]
    if uid not in ADMIN_IDS:
        await message.answer(t["admin_only"])
        return
    s = get_db_stats()
    await message.answer(t["stats_text"].format(db=DB_PATH.name, **s), parse_mode="Markdown")


@dp.message(Command("backup"))
async def cmd_backup(message: Message):
    uid = message.from_user.id
    lang = get_user_lang(uid)
    t = TEXTS[lang]
    if uid not in ADMIN_IDS:
        await message.answer(t["admin_only"])
        return
    dst = create_sqlite_backup_file()
    await message.answer(t["backup_ok"].format(path=dst.name), parse_mode="Markdown")
    await message.answer_document(FSInputFile(dst))


@dp.message(Command("approve_pay"))
async def cmd_approve_pay(message: Message):
    uid = message.from_user.id
    lang = get_user_lang(uid)
    t = TEXTS[lang]
    if uid not in ADMIN_IDS:
        await message.answer(t["admin_only"])
        return
    parts = (message.text or "").strip().split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Օգտագործումը՝ `/approve_pay <attempt_id>`", parse_mode="Markdown")
        return
    attempt_id = int(parts[1])
    updated = approve_attempt_manual(attempt_id)
    if not updated:
        await message.answer(t["approved_err"])
        return
    await message.answer(t["approved_ok"].format(attempt_id=attempt_id), parse_mode="Markdown")
    try:
        target_lang = get_user_lang(updated["user_id"])
        kb = await unlocked_result_keyboard(bot, attempt_id, target_lang)
        await bot.send_message(
            updated["user_id"],
            format_result_text(updated, target_lang),
            reply_markup=kb,
            parse_mode="Markdown",
        )
    except Exception:
        pass


@dp.message(F.web_app_data)
async def on_web_app_data(message: Message):
    uid = message.from_user.id
    upsert_user(uid, message.from_user.username, message.from_user.full_name)
    lang = get_user_lang(uid)
    kb = await main_menu_keyboard(message.bot, uid, lang)
    await message.answer(
        f"📱 Mini App: `{message.web_app_data.data}`",
        reply_markup=kb,
        parse_mode="Markdown",
    )


@dp.callback_query(F.data == "choose_track")
async def on_choose_track(callback: CallbackQuery):
    uid = callback.from_user.id
    lang = get_user_lang(uid)
    await callback.message.edit_text(TEXTS[lang]["pick_track"], reply_markup=track_picker_keyboard(lang), parse_mode="Markdown")
    await callback.answer()


@dp.callback_query(F.data.startswith("start_track:"))
async def on_start_track(callback: CallbackQuery):
    uid = callback.from_user.id
    upsert_user(uid, callback.from_user.username, callback.from_user.full_name)
    lang = get_user_lang(uid)
    track_key = callback.data.split(":", 1)[1]
    attempt_id = create_new_attempt(uid, track_key)
    attempt = get_attempt(attempt_id)
    await callback.message.edit_text(
        format_question_text(attempt, 0, lang),
        reply_markup=question_keyboard(attempt, 0, lang),
    )
    await callback.answer()


@dp.callback_query(F.data == "share_bot")
async def on_share_bot(callback: CallbackQuery):
    uid = callback.from_user.id
    lang = get_user_lang(uid)
    bot_link = await get_bot_link(callback.bot)
    share_url = build_share_url(bot_link, lang)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=TEXTS[lang]["btn_share"], url=share_url)],
            [InlineKeyboardButton(text=TEXTS[lang]["btn_back_menu"], callback_data="back_menu")],
        ]
    )
    await callback.message.answer(
        TEXTS[lang]["share_msg"],
        reply_markup=kb,
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("view_answers:"))
async def on_view_answers(callback: CallbackQuery):
    uid = callback.from_user.id
    lang = get_user_lang(uid)
    t = TEXTS[lang]
    attempt_id = int(callback.data.split(":")[1])
    attempt = get_attempt(attempt_id)
    if not attempt or attempt["user_id"] != uid:
        await callback.answer(t["attempt_not_found"], show_alert=True)
        return
    if not attempt["is_completed"] or attempt["is_paid"] != 1:
        await callback.answer(t["unlock_first"], show_alert=True)
        return
    full_review = format_answers_review(attempt, lang)
    menu_kb = await main_menu_keyboard(callback.bot, uid, lang)
    for start in range(0, len(full_review), 3800):
        part = full_review[start : start + 3800]
        is_last = (start + 3800) >= len(full_review)
        await callback.message.answer(part, reply_markup=menu_kb if is_last else None, parse_mode="Markdown")
    await callback.answer()


@dp.callback_query(F.data == "back_menu")
async def on_back_menu(callback: CallbackQuery):
    uid = callback.from_user.id
    lang = get_user_lang(uid)
    kb = await main_menu_keyboard(callback.bot, uid, lang)
    await callback.message.edit_text(TEXTS[lang]["start_msg"], reply_markup=kb, parse_mode="Markdown")
    await callback.answer()


@dp.callback_query(F.data == "change_lang")
async def on_change_lang(callback: CallbackQuery):
    await callback.message.edit_text(TEXTS["hy"]["choose_lang"], reply_markup=lang_keyboard())
    await callback.answer()


@dp.callback_query(F.data.startswith("set_lang:"))
async def on_set_lang(callback: CallbackQuery):
    uid = callback.from_user.id
    upsert_user(uid, callback.from_user.username, callback.from_user.full_name)
    lang = callback.data.split(":", 1)[1]
    set_user_lang(uid, lang)
    kb = await main_menu_keyboard(callback.bot, uid, lang)
    await callback.message.edit_text(
        f"{TEXTS[lang]['lang_saved']}\n\n{TEXTS[lang]['start_msg']}",
        reply_markup=kb,
        parse_mode="Markdown",
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("ans:"))
async def on_answer(callback: CallbackQuery):
    uid = callback.from_user.id
    lang = get_user_lang(uid)
    t = TEXTS[lang]
    _, attempt_id_str, q_idx_str, ans_idx_str = callback.data.split(":")
    attempt_id = int(attempt_id_str)
    q_idx = int(q_idx_str)
    ans_idx = int(ans_idx_str)

    attempt = get_attempt(attempt_id)
    if not attempt or attempt["user_id"] != uid:
        await callback.answer(t["attempt_not_avail"], show_alert=True)
        return

    res = record_answer_and_maybe_finish(attempt_id, q_idx, ans_idx)
    if "error" in res:
        await callback.answer(t["step_closed"], show_alert=False)
        return

    updated_attempt = res["attempt"]
    if res["status"] == "next":
        nxt = updated_attempt["current_q"]
        await callback.message.edit_text(
            format_question_text(updated_attempt, nxt, lang),
            reply_markup=question_keyboard(updated_attempt, nxt, lang),
        )
    else:
        await callback.message.edit_text(
            t["test_done"], reply_markup=unlock_options_keyboard(attempt_id, uid, lang), parse_mode="Markdown"
        )
    await callback.answer()


@dp.callback_query(F.data.startswith("manual_pay:"))
async def on_manual_pay(callback: CallbackQuery):
    uid = callback.from_user.id
    lang = get_user_lang(uid)
    t = TEXTS[lang]
    attempt_id = int(callback.data.split(":")[1])
    attempt = get_attempt(attempt_id)
    if not attempt or attempt["user_id"] != uid or not attempt["is_completed"]:
        await callback.answer(t["attempt_not_found"], show_alert=True)
        return

    await callback.message.answer(t["manual_requested"].format(attempt_id=attempt_id), parse_mode="Markdown")
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(
                admin_id, t["admin_manual_notify"].format(uid=uid, attempt_id=attempt_id), parse_mode="Markdown"
            )
        except Exception:
            pass
    await callback.answer()


@dp.callback_query(F.data.startswith("buy:"))
async def on_buy(callback: CallbackQuery):
    uid = callback.from_user.id
    lang = get_user_lang(uid)
    t = TEXTS[lang]
    attempt_id = int(callback.data.split(":")[1])
    attempt = get_attempt(attempt_id)
    if not attempt or attempt["user_id"] != uid:
        await callback.answer(t["attempt_not_found"], show_alert=True)
        return
    if not attempt["is_completed"]:
        await callback.answer(t["finish_first"], show_alert=True)
        return
    if attempt["is_paid"] == 1:
        kb = await unlocked_result_keyboard(callback.bot, attempt_id, lang)
        await callback.message.edit_text(format_result_text(attempt, lang), reply_markup=kb, parse_mode="Markdown")
        await callback.answer()
        return

    await callback.message.answer_invoice(
        title=t["inv_title"].format(attempt_id=attempt_id),
        description=t["inv_desc"],
        payload=f"iq_attempt:{attempt_id}:{uid}",
        currency="XTR",
        prices=[LabeledPrice(label=t["inv_label"], amount=STAR_PRICE)],
    )
    await callback.answer()


@dp.pre_checkout_query()
async def on_pre_checkout(pre_checkout_query: PreCheckoutQuery):
    uid = pre_checkout_query.from_user.id
    t = TEXTS[get_user_lang(uid)]
    parts = pre_checkout_query.invoice_payload.split(":")
    if len(parts) != 3 or parts[0] != "iq_attempt":
        await pre_checkout_query.answer(ok=False, error_message=t["pay_err_data"])
        return
    attempt_id, user_id = int(parts[1]), int(parts[2])
    attempt = get_attempt(attempt_id)
    if not attempt or attempt["user_id"] != user_id or not attempt["is_completed"]:
        await pre_checkout_query.answer(ok=False, error_message=t["pay_err_attempt"])
        return
    if attempt["is_paid"] == 1:
        await pre_checkout_query.answer(ok=False, error_message=t["pay_err_already"])
        return
    await pre_checkout_query.answer(ok=True)


@dp.message(F.successful_payment)
async def on_successful_payment(message: Message):
    uid = message.from_user.id
    lang = get_user_lang(uid)
    t = TEXTS[lang]
    sp = message.successful_payment
    parts = sp.invoice_payload.split(":")
    if len(parts) != 3 or parts[0] != "iq_attempt":
        return
    attempt_id, user_id = int(parts[1]), int(parts[2])
    if user_id != uid:
        return
    ok = mark_attempt_paid(attempt_id, user_id, sp.total_amount, sp.currency, sp.telegram_payment_charge_id, "stars")
    if ok:
        attempt = get_attempt(attempt_id)
        kb = await unlocked_result_keyboard(message.bot, attempt_id, lang)
        await message.answer(format_result_text(attempt, lang), reply_markup=kb, parse_mode="Markdown")
    else:
        await message.answer(t["pay_link_err"])


@dp.callback_query(F.data.startswith("unlock_bonus:"))
async def on_unlock_bonus(callback: CallbackQuery):
    uid = callback.from_user.id
    lang = get_user_lang(uid)
    t = TEXTS[lang]
    attempt_id = int(callback.data.split(":")[1])
    if not spend_bonus_to_unlock(attempt_id, uid, BONUS_COST):
        await callback.answer(t["bonus_not_enough"], show_alert=True)
        return
    attempt = get_attempt(attempt_id)
    kb = await unlocked_result_keyboard(callback.bot, attempt_id, lang)
    await callback.message.edit_text(format_result_text(attempt, lang), reply_markup=kb, parse_mode="Markdown")
    await callback.answer()


@dp.callback_query(F.data == "start_bonus_game")
async def on_start_bonus_game(callback: CallbackQuery):
    uid = callback.from_user.id
    upsert_user(uid, callback.from_user.username, callback.from_user.full_name)
    lang = get_user_lang(uid)
    t = TEXTS[lang]
    if not can_play_bonus_today(uid):
        await callback.answer(t["bonus_already_played"], show_alert=True)
        return
    await callback.message.edit_text(t["bonus_pick_game"], reply_markup=bonus_game_picker_keyboard(lang), parse_mode="Markdown")
    await callback.answer()


@dp.callback_query(F.data.startswith("pick_game:"))
async def on_pick_game(callback: CallbackQuery):
    uid = callback.from_user.id
    lang = get_user_lang(uid)
    t = TEXTS[lang]
    if not can_play_bonus_today(uid):
        await callback.answer(t["bonus_already_played"], show_alert=True)
        return
    game_key = callback.data.split(":", 1)[1]
    if game_key == "random":
        game_key = random.choice(list(MINI_GAMES.keys()))
    game = MINI_GAMES.get(game_key)
    if not game:
        await callback.answer(t["game_not_found"], show_alert=True)
        return

    questions = list(game["questions"])
    random.shuffle(questions)
    bonus_sessions[uid] = {"game_key": game_key, "step": 0, "earned_bonus": 0, "questions": questions}
    q0 = questions[0]
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=opt, callback_data=f"bgame:0:{i}")]
            for i, opt in enumerate(q0["options"][lang])
        ]
    )
    await callback.message.edit_text(
        t["bgame_q_header"].format(title=game["title"][lang], step=1, total=len(questions), q=q0["q"][lang]),
        reply_markup=kb,
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("bgame:"))
async def on_bonus_game_step(callback: CallbackQuery):
    uid = callback.from_user.id
    lang = get_user_lang(uid)
    t = TEXTS[lang]
    session = bonus_sessions.get(uid)
    if not session:
        await callback.answer(t["bgame_expired"], show_alert=False)
        return

    _, step_str, ans_str = callback.data.split(":")
    step, ans = int(step_str), int(ans_str)
    if step != session["step"]:
        await callback.answer(t["step_closed"], show_alert=False)
        return

    q_item = session["questions"][step]
    if ans == q_item["correct"]:
        session["earned_bonus"] += 1

    session["step"] += 1
    nxt = session["step"]
    total_q = len(session["questions"])
    game_title = MINI_GAMES[session["game_key"]]["title"][lang]

    if nxt < total_q:
        q_next = session["questions"][nxt]
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=opt, callback_data=f"bgame:{nxt}:{i}")]
                for i, opt in enumerate(q_next["options"][lang])
            ]
        )
        await callback.message.edit_text(
            t["bgame_q_header"].format(title=game_title, step=nxt + 1, total=total_q, q=q_next["q"][lang]),
            reply_markup=kb,
        )
    else:
        earned = session["earned_bonus"]
        total_bonus = finish_bonus_round_and_reward(uid, earned)
        del bonus_sessions[uid]
        await callback.message.edit_text(
            t["bgame_done"].format(title=game_title, earned=earned, total_bonus=total_bonus, cost=BONUS_COST),
            reply_markup=after_bonus_game_keyboard(lang),
            parse_mode="Markdown",
        )
    await callback.answer()


@dp.callback_query(F.data == "my_result")
async def on_my_result(callback: CallbackQuery):
    uid = callback.from_user.id
    lang = get_user_lang(uid)
    t = TEXTS[lang]
    attempt = get_latest_attempt_for_user(uid)
    menu_kb = await main_menu_keyboard(callback.bot, uid, lang)
    if not attempt:
        await callback.message.answer(t["no_attempt_yet"], reply_markup=menu_kb)
        await callback.answer()
        return
    if not attempt["is_completed"]:
        await callback.message.answer(
            t["unfinished_attempt"].format(attempt_id=attempt["id"]), reply_markup=menu_kb
        )
    elif attempt["is_paid"] == 1:
        res_kb = await unlocked_result_keyboard(callback.bot, attempt["id"], lang)
        await callback.message.answer(format_result_text(attempt, lang), reply_markup=res_kb, parse_mode="Markdown")
    else:
        await callback.message.answer(
            t["unpaid_attempt"].format(attempt_id=attempt["id"]),
            reply_markup=unlock_options_keyboard(attempt["id"], uid, lang),
        )
    await callback.answer()


async def main():
    init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
