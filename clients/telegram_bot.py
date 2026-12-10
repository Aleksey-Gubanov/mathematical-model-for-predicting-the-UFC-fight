#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TELEGRAM BOT | Клиент MMA Predictor AI (все 3 режима + оплата)
===============================================================
Копия логики desktop-клиента:
- 🎯 Прогноз: календарь (будущее) → кард → бой → SSE 4 этапа → вердикт
- 📚 Обучение 2a: период + год → SSE → сводка
- 🔍 Обучение 2b: календарь (прошлое) → выбор боёв ✅ → проверка → сводка с деталями
- 💳 Баланс / 💰 Пополнить (СБП с автопроверкой) / ❓ Справка
device_id = tg_<Telegram ID>. Сервер: боевой HTTPS API.
"""
import os
import re
import asyncio
import calendar
import json
from datetime import datetime, date
from pathlib import Path

import aiohttp
import socket
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import (Message, CallbackQuery, InlineKeyboardButton,
                           InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton)
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
API_URL = "https://201-51-30-5.nip.io"

# ============================================================================
# ЛОКАЛИЗАЦИЯ
# ============================================================================
TEXT = {
    "ru": {
        "hello_new": "🥊 Добро пожаловать в MMA Predictor AI!\nАккаунт создан, начислено {} бесплатных прогнозов.",
        "hello_old": "🥊 С возвращением! Твой баланс: {} прогнозов.",
        "status": "💳 Баланс: {} прогнозов\nТариф: {}\nДействует до: {}",
        "status_none": "❌ Ты не зарегистрирован. Отправь /start.",
        "help": ("📖 Кнопки меню:\n"
                 "🎯 Прогноз — прогноз боя (будущие даты)\n"
                 "📚 Обучение 2a — обучение на периоде (месяц/диапазон + год)\n"
                 "🔍 Обучение 2b — проверка модели на прошедшем карде\n"
                 "💳 Баланс — остаток и тариф\n"
                 "💰 Пополнить — пополнение через СБП\n"
                 "❓ Справка — этот текст"),
        "err": "⚠ Сервер недоступен. Попробуй позже.",
        "predict_choose_date": "📅 Выбери дату турнира (будущую):",
        "predict_no_fights": "❌ На {} боёв нет.",
        "predict_choose_fight": "🥊 Бои на {}:\nВыбери бой (−1 прогноз с баланса):",
        "predict_start": "⏳ Запускаю эталонный конвейер...",
        "t2a_ask_period": "📚 Обучение 2a\nВведи период (ММ или ММ-ММ):\nНапример: 03 или 01-06",
        "t2a_ask_year": "Введи год (2022–{}):",
        "t2a_bad_period": "❌ Неверный период. Формат: ММ или ММ-ММ (например 03 или 01-06).",
        "t2a_bad_year": "❌ Неверный год. Введи числом, например 2024.",
        "t2a_future": "❌ В обучении недопустим период из будущего.",
        "t2a_start": "▶ Запуск обучения {}.{}...",
        "t2b_ask_date": "🔍 Обучение 2b (бэктест)\nВыбери ПРОШЛУЮ дату карда:",
        "t2b_choose": "🔍 Бои на {}:\nТапай бои для отметки (✅), затем «▶ Запустить проверку»:",
        "t2b_run": "▶ Запустить проверку",
        "t2b_none": "Выбери хотя бы один бой",
        "t2b_start": "▶ Проверка модели на {} боях...",
        "back": "↩ Назад к календарю",
        "topup_title": "💰 Выбери тариф:",
        "topup_msg": ("Переведи ТОЧНО {amount} ₽ по СБП на номер:\n{phone}\n\n"
                      "Сумма уникальна (с копейками) — не округляй!\n"
                      "Проверю оплату сам, сообщение придёт автоматически."),
        "topup_err": "⚠ Не удалось создать платёж: {error}",
        "paid": "✅ Оплата получена! Начислено {} прогнозов. Новый баланс: {}.",
        "expired": "⚠ Резерв истёк. Нажми «💰 Пополнить» ещё раз.",
        "months": ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
                   "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"],
        "weekdays": ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"],
        "accept_btn": "✅ Принимаю",
        "about_btn": "📖 О программе",
        "about_full": ("🥊 <b>MMA Predictor AI</b> — математическая модель прогнозирования боёв MMA/UFC.\n\n"
                       "<b>📊 Как работает:</b>\n"
                       "• Математическое ядро анализирует статистику бойцов (70+ признаков)\n"
                       "• Вероятностный расчёт исхода боя\n"
                       "• ИИ-арбитр независимо проверяет результат модели\n"
                       "• Букмекерские коэффициенты для оценки валуйности\n"
                       "• Модель непрерывно обучается на новых боях (глобальное обучение)\n\n"
                       "<b>🎯 Режимы:</b>\n"
                       "• <b>Прогноз</b> — анализ будущего боя (математика → ИИ → букмекеры → вердикт)\n"
                       "• <b>Обучение 2a</b> — дообучение модели на историческом периоде\n"
                       "• <b>Обучение 2b</b> — проверка точности модели на прошедших боях\n\n"
                       "<b>💰 Тарифы:</b>\n"
                       "• Актуальные тарифы и цены — по кнопке «💰 Пополнить»\n"
                       "• Оплата переводом по СБП (любой банк)\n"
                       "• Прогнозы начисляются автоматически после оплаты\n\n"
                       "<b>⚠️ Дисклеймер:</b>\n"
                       "Прогнозы носят информационный характер и не являются гарантией результата. Модель даёт рекомендации на основе математики и статистики, но исход боя зависит от множества факторов.\n\n"
                       "Нажимая «Принимаю», вы подтверждаете, что понимаете принцип работы сервиса и принимаете ответственность за свои решения."),
    },
    "en": {
        "hello_new": "🥊 Welcome to MMA Predictor AI!\nAccount created, {} free predictions credited.",
        "hello_old": "🥊 Welcome back! Your balance: {} predictions.",
        "status": "💳 Balance: {} predictions\nPlan: {}\nExpires: {}",
        "status_none": "❌ Not registered. Send /start.",
        "help": ("📖 Menu buttons:\n"
                 "🎯 Predict — fight prediction (future dates)\n"
                 "📚 Train 2a — training on period (month/range + year)\n"
                 "🔍 Train 2b — model check on past card\n"
                 "💳 Balance — balance and plan\n"
                 "💰 Top up — top up via SBP\n"
                 "❓ Help — this text"),
        "err": "⚠ Server unavailable. Try again later.",
        "predict_choose_date": "📅 Choose tournament date (future):",
        "predict_no_fights": "❌ No fights on {}.",
        "predict_choose_fight": "🥊 Fights on {}:\nChoose a fight (−1 prediction):",
        "predict_start": "⏳ Starting prediction pipeline...",
        "t2a_ask_period": "📚 Training 2a\nEnter period (MM or MM-MM):\nExample: 03 or 01-06",
        "t2a_ask_year": "Enter year (2022–{}):",
        "t2a_bad_period": "❌ Bad period. Format: MM or MM-MM (e.g. 03 or 01-06).",
        "t2a_bad_year": "❌ Bad year. Enter a number, e.g. 2024.",
        "t2a_future": "❌ Training period cannot be in the future.",
        "t2a_start": "▶ Starting training {}.{}...",
        "t2b_ask_date": "🔍 Training 2b (backtest)\nChoose a PAST card date:",
        "t2b_choose": "🔍 Fights on {}:\nTap fights to mark (✅), then «▶ Run check»:",
        "t2b_run": "▶ Run check",
        "t2b_none": "Select at least one fight",
        "t2b_start": "▶ Checking model on {} fights...",
        "back": "↩ Back to calendar",
        "topup_title": "💰 Choose a plan:",
        "topup_msg": ("Transfer EXACTLY {amount} RUB via SBP to:\n{phone}\n\n"
                      "The amount is unique (with kopecks) — do not round!\n"
                      "I will verify the payment automatically."),
        "topup_err": "⚠ Could not create payment: {error}",
        "paid": "✅ Payment received! Added {} predictions. New balance: {}.",
        "expired": "⚠ Reservation expired. Tap «💰 Top up» again.",
        "months": ["January", "February", "March", "April", "May", "June",
                   "July", "August", "September", "October", "November", "December"],
        "weekdays": ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"],
        "accept_btn": "✅ I Accept",
        "about_btn": "📖 About",
        "about_full": ("🥊 <b>MMA Predictor AI</b> — mathematical model for MMA/UFC fight prediction.\n\n"
                       "<b>📊 How it works:</b>\n"
                       "• Mathematical core analyzes fighter statistics (70+ features)\n"
                       "• Probabilistic outcome calculation\n"
                       "• AI arbiter independently verifies model results\n"
                       "• Bookmaker odds for value assessment\n"
                       "• Model continuously learns from new fights (global training)\n\n"
                       "<b>🎯 Modes:</b>\n"
                       "• <b>Predict</b> — analyze future fight (math → AI → bookmakers → verdict)\n"
                       "• <b>Training 2a</b> — retrain model on historical period\n"
                       "• <b>Training 2b</b> — check model accuracy on past fights\n\n"
                       "<b>💰 Plans:</b>\n"
                       "• Current plans and prices — tap «💰 Top up» button\n"
                       "• Payment via SBP transfer (any bank)\n"
                       "• Predictions are credited automatically after payment\n\n"
                       "<b>⚠️ Disclaimer:</b>\n"
                       "Predictions are for informational purposes only and do not guarantee results. The model provides recommendations based on mathematics and statistics, but fight outcomes depend on many factors.\n\n"
                       "By clicking \"I Accept\", you confirm that you understand how the service works and accept responsibility for your decisions."),
    },
}

# ============================================================================
# МЕНЮ (дашборд как в desktop: 3 режима + сервис)
# ============================================================================
MENU = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🎯 Прогноз"), KeyboardButton(text="💳 Баланс")],
        [KeyboardButton(text="📚 Обучение 2a"), KeyboardButton(text="🔍 Обучение 2b")],
        [KeyboardButton(text="💰 Пополнить"), KeyboardButton(text="📖 О программе")],
    ],
    resize_keyboard=True,
)
BTN_PREDICT = "🎯 Прогноз"
BTN_BALANCE = "💳 Баланс"
BTN_TRAIN2A = "📚 Обучение 2a"
BTN_TRAIN2B = "🔍 Обучение 2b"
BTN_TOPUP = "💰 Пополнить"
BTN_ABOUT = "📖 О программе"
MENU_TEXTS = {BTN_PREDICT, BTN_BALANCE, BTN_TRAIN2A, BTN_TRAIN2B, BTN_TOPUP, BTN_ABOUT}

# Состояния диалогов (2a: ввод периода/года; 2b: выбор боёв)
STATE: dict = {}

dp = Dispatcher()


# ============================================================================
# ХЕЛПЕРЫ
# ============================================================================
def lang_of(obj) -> str:
    code = (obj.from_user.language_code or "ru").lower()
    return "ru" if code.startswith("ru") else "en"


def device_id_of(obj) -> str:
    return f"tg_{obj.from_user.id}"


async def fetch_status(session: aiohttp.ClientSession, device_id: str) -> dict:
    async with session.get(f"{API_URL}/api/status", params={"device_id": device_id}) as r:
        return await r.json()


# ============================================================================
# КАЛЕНДАРЬ (min_date — для прогноза, max_date — для 2b)
# ============================================================================
def build_calendar_keyboard(year: int, month: int, lang: str,
                            min_date: date | None = None,
                            max_date: date | None = None,
                            prefix: str = "cal") -> InlineKeyboardMarkup:
    t = TEXT[lang]
    rows = []
    pm, py = month - 1, year
    if pm < 1:
        pm, py = 12, year - 1
    nm, ny = month + 1, year
    if nm > 12:
        nm, ny = 1, year + 1
    rows.append([
        InlineKeyboardButton(text="◀", callback_data=f"{prefix}:{py}:{pm}"),
        InlineKeyboardButton(text=f"{t['months'][month - 1]} {year}", callback_data=f"{prefix}:noop"),
        InlineKeyboardButton(text="▶", callback_data=f"{prefix}:{ny}:{nm}"),
    ])
    rows.append([InlineKeyboardButton(text=wd, callback_data=f"{prefix}:noop") for wd in t["weekdays"]])

    first_weekday, days_in_month = calendar.monthrange(year, month)
    week = [InlineKeyboardButton(text=" ", callback_data=f"{prefix}:noop")] * first_weekday
    for day in range(1, days_in_month + 1):
        d = date(year, month, day)
        blocked = (min_date and d < min_date) or (max_date and d > max_date)
        if blocked:
            week.append(InlineKeyboardButton(text=f"·{day}·", callback_data=f"{prefix}:noop"))
        else:
            week.append(InlineKeyboardButton(text=str(day), callback_data=f"{prefix}:{year}:{month}:{day}"))
        if len(week) == 7:
            rows.append(week)
            week = []
    if week:
        week += [InlineKeyboardButton(text=" ", callback_data=f"{prefix}:noop")] * (7 - len(week))
        rows.append(week)
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ============================================================================
# КОМАНДЫ /start /status /help
# ============================================================================
@dp.message(CommandStart())
async def cmd_start(message: Message):
    t = TEXT[lang_of(message)]
    device_id = device_id_of(message)
    async with aiohttp.ClientSession() as session:
        try:
            data = await fetch_status(session, device_id)
            is_new = not data.get("exists", False)
        except Exception:
            await message.answer(t["err"])
            return

    if is_new:
        # Новый пользователь: показываем описание + кнопку «Принимаю»
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=t["accept_btn"], callback_data="accept_disclaimer")]
        ])
        await message.answer(t["about_full"], parse_mode="HTML", reply_markup=kb)
    else:
        # Существующий пользователь: сразу приветствие + меню
        balance = data.get("balance", 0)
        await message.answer(t["hello_old"].format(balance), reply_markup=MENU)


@dp.callback_query(F.data == "accept_disclaimer")
async def cb_accept_disclaimer(callback: CallbackQuery):
    t = TEXT[lang_of(callback)]
    device_id = device_id_of(callback)
    await callback.answer()

    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(f"{API_URL}/api/register", json={
                "device_id": device_id,
                "language": lang_of(callback),
                "disclaimer_accepted": True,
            }) as r:
                await r.json()
            data = await fetch_status(session, device_id)
        except Exception:
            await callback.message.answer(t["err"])
            return

    # Убираем инлайн-кнопку «Принимаю», показываем приветствие + постоянное меню
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    balance = data.get("balance", 0)
    await callback.message.answer(t["hello_new"].format(balance), reply_markup=MENU)

@dp.message(Command("status"))
async def cmd_status(message: Message):
    await show_status(message)

@dp.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(TEXT[lang_of(message)]["help"], reply_markup=MENU)


# ============================================================================
# КНОПКИ: баланс, справка
# ============================================================================
async def show_status(message: Message):
    t = TEXT[lang_of(message)]
    async with aiohttp.ClientSession() as session:
        try:
            data = await fetch_status(session, device_id_of(message))
        except Exception:
            await message.answer(t["err"])
            return
    if not data.get("exists"):
        await message.answer(t["status_none"])
        return
    await message.answer(t["status"].format(
        data.get("balance", 0), data.get("plan", "-"), data.get("expires_at") or "-"))


@dp.message(F.text == BTN_BALANCE)
async def btn_balance(message: Message):
    await show_status(message)


@dp.message(F.text == BTN_ABOUT)
async def btn_about(message: Message):
    await message.answer(TEXT[lang_of(message)]["about_full"],
                         parse_mode="HTML", reply_markup=MENU)


# ============================================================================
# РЕЖИМ 1: ПРОГНОЗ (календарь будущего)
# ============================================================================
@dp.message(F.text == BTN_PREDICT)
async def btn_predict(message: Message):
    lang = lang_of(message)
    today = date.today()
    await message.answer(TEXT[lang]["predict_choose_date"],
                         reply_markup=build_calendar_keyboard(today.year, today.month, lang,
                                                              min_date=today, prefix="cal"))


@dp.callback_query(F.data.startswith(("cal:", "cal2:")))
async def cb_calendar(callback: CallbackQuery):
    parts = callback.data.split(":")
    prefix = parts[0]
    lang = lang_of(callback)
    today = date.today()
    if parts[1] == "noop":
        await callback.answer()
        return
    if len(parts) == 3:  # навигация ◀ ▶
        year, month = int(parts[1]), int(parts[2])
        if prefix == "cal":
            kb = build_calendar_keyboard(year, month, lang, min_date=today, prefix="cal")
        else:
            kb = build_calendar_keyboard(year, month, lang, max_date=today, prefix="cal2")
        await callback.message.edit_reply_markup(reply_markup=kb)
        await callback.answer()
        return
    if len(parts) == 4:  # выбрана дата
        y, m, d = int(parts[1]), int(parts[2]), int(parts[3])
        chosen = f"{y:04d}-{m:02d}-{d:02d}"
        uid = callback.from_user.id
        await callback.answer()
        if prefix == "cal":
            await load_card_and_show_fights(callback.message, chosen, f"tg_{uid}", lang)
        else:
            await load_train2b_card(callback.message, chosen, f"tg_{uid}", lang, uid)


async def load_card_and_show_fights(message: Message, fight_date: str, device_id: str, lang: str):
    t = TEXT[lang]
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(f"{API_URL}/api/card",
                                   params={"date": fight_date, "device_id": device_id,
                                           "mode": "predict"}) as r:
                data = await r.json()
        except Exception:
            await message.answer(t["err"])
            return
    if data.get("status") != "ok" or not data.get("fights"):
        await message.answer(t["predict_no_fights"].format(fight_date))
        return
    buttons = [
        [InlineKeyboardButton(
            text=f"#{i + 1}  {f['fighter_a']} vs {f['fighter_b']}" + ("  ★" if f.get("is_main_event") else ""),
            callback_data=f"pred:{fight_date}:{i}")]
        for i, f in enumerate(data["fights"])
    ]
    y, m = int(fight_date[:4]), int(fight_date[5:7])
    buttons.append([InlineKeyboardButton(text=t["back"], callback_data=f"cal:{y}:{m}")])
    await message.answer(t["predict_choose_fight"].format(fight_date),
                         reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))


@dp.callback_query(F.data.startswith("pred:"))
async def cb_predict(callback: CallbackQuery):
    """ИСПРАВЛЕНО: pred:YYYY-MM-DD:idx → parts[1]=дата, parts[2]=индекс."""
    parts = callback.data.split(":")
    fight_date = parts[1]
    fight_idx = int(parts[2])
    lang = lang_of(callback)
    device_id = f"tg_{callback.from_user.id}"
    await callback.answer()

    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(f"{API_URL}/api/card",
                                   params={"date": fight_date, "device_id": device_id,
                                           "mode": "predict"}) as r:
                card = await r.json()
        except Exception:
            await callback.message.answer(TEXT[lang]["err"])
            return
    fights = card.get("fights", [])
    if fight_idx >= len(fights):
        await callback.message.answer(TEXT[lang]["err"])
        return
    fight = fights[fight_idx]
    fighter_a, fighter_b = fight["fighter_a"], fight["fighter_b"]

    msg = await callback.message.answer(
        f"🥊 <b>{fighter_a} vs {fighter_b}</b>\n{TEXT[lang]['predict_start']}", parse_mode="HTML")
    await stream_predict_to_message(msg, device_id, fighter_a, fighter_b, fight_date, lang)


async def stream_predict_to_message(msg: Message, device_id: str, fighter_a: str,
                                    fighter_b: str, fight_date: str, lang: str):
    t = TEXT[lang]
    log_lines = []
    payload = {"device_id": device_id, "fighter_a": fighter_a,
               "fighter_b": fighter_b, "date": fight_date, "lang": lang}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(f"{API_URL}/api/predict", json=payload,
                                    timeout=aiohttp.ClientTimeout(total=180)) as r:
                if r.status != 200:
                    await msg.edit_text(f"❌ HTTP {r.status}", parse_mode="HTML")
                    return
                async for raw_line in r.content:
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line.startswith("data:"):
                        continue
                    try:
                        data = json.loads(line[5:].strip())
                    except json.JSONDecodeError:
                        continue
                    ev = data.get("type")
                    if ev == "error":
                        await msg.edit_text(
                            f"🥊 <b>{fighter_a} vs {fighter_b}</b>\n\n❌ {data.get('message', '?')}",
                            parse_mode="HTML")
                        return
                    if ev == "stage":
                        cur = (f"🥊 <b>{fighter_a} vs {fighter_b}</b>\n\n🔍 <b>{data.get('title', '')}</b>\n"
                               + "\n".join(log_lines[-4:]))
                        try:
                            await msg.edit_text(cur, parse_mode="HTML")
                        except Exception:
                            pass
                    elif ev == "stage_complete":
                        block = (f"✅ <b>{data.get('title', '')}</b>\n"
                                 + "\n".join(f"  {l}" for l in data.get("lines", [])))
                        log_lines.append(block)
                        try:
                            await msg.edit_text(
                                f"🥊 <b>{fighter_a} vs {fighter_b}</b>\n\n" + "\n\n".join(log_lines[-4:]),
                                parse_mode="HTML")
                        except Exception:
                            pass
                    elif ev == "final_result":
                        try:
                            await msg.edit_text(format_final_result(data, fighter_a, fighter_b),
                                                parse_mode="HTML")
                        except Exception as e:
                            await msg.edit_text(f"⚠ Ошибка отображения: {e}", parse_mode="HTML")
                        return
    except asyncio.TimeoutError:
        await msg.edit_text(f"🥊 <b>{fighter_a} vs {fighter_b}</b>\n\n❌ Таймаут (180 сек)", parse_mode="HTML")
    except Exception as e:
        await msg.edit_text(f"🥊 <b>{fighter_a} vs {fighter_b}</b>\n\n❌ {e}", parse_mode="HTML")


def format_final_result(data: dict, fighter_a: str, fighter_b: str) -> str:
    winner = data.get("winner", "—")
    prob = data.get("probability", 0) or 0
    verdict = data.get("verdict", "—")
    vu = verdict.upper()
    v_icon = "🟢" if ("РЕКОМЕНДУЮ" in vu or "RECOMMEND" in vu) else \
        "🟡" if ("ВАЛУЙ" in vu or "VALUE" in vu) else "🔴"
    fd = data.get("fighters_data", {}) or {}
    return (
        f"🥊 <b>{fighter_a} vs {fighter_b}</b>\n━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🎯 <b>ИТОГОВЫЙ ПРОГНОЗ</b>\n\n"
        f"🤖 <b>РЕЗУЛЬТАТ МОДЕЛИ</b>\n  Победитель: <b>{winner}</b> — {prob:.1f}%\n"
        f"  Метод: {data.get('method', '—')} | Раунд: {data.get('round', 3)}\n"
        f"  ДИ: {data.get('confidence_interval', '—')}\n\n"
        f"🧠 <b>ИИ-АРБИТР</b>\n  📊 {fighter_a}: {fd.get('stats_a', '')}\n"
        f"  📊 {fighter_b}: {fd.get('stats_b', '')}\n"
        f"  Выбирает: <b>{data.get('ai_winner', '—')}</b> ({data.get('ai_confidence', 0)}%)\n"
        f"  Причина: {data.get('ai_reason', '—')}\n\n"
        f"💰 <b>КОЭФФИЦИЕНТЫ</b> ({data.get('bookmaker', '—')})\n"
        f"  {fighter_a}: {data.get('odds_a', '—')}\n  {fighter_b}: {data.get('odds_b', '—')}\n\n"
        f"{v_icon} <b>{verdict}</b>\n<i>{data.get('verdict_reason', '')}</i>"
    )


# ============================================================================
# РЕЖИМ 2: ОБУЧЕНИЕ 2a (период + год → SSE)
# ============================================================================
@dp.message(F.text == BTN_TRAIN2A)
async def btn_train2a(message: Message):
    lang = lang_of(message)
    STATE[message.from_user.id] = {"mode": "2a_period"}
    await message.answer(TEXT[lang]["t2a_ask_period"])


@dp.message(lambda m: STATE.get(m.from_user.id, {}).get("mode") == "2a_period"
                      and m.text not in MENU_TEXTS)
async def state_2a_period(message: Message):
    lang = lang_of(message)
    period = message.text.strip()
    if not re.match(r"^\d{1,2}(-\d{1,2})?$", period):
        await message.answer(TEXT[lang]["t2a_bad_period"])
        return
    end_month = int(period.split("-")[-1])
    if not 1 <= end_month <= 12:
        await message.answer(TEXT[lang]["t2a_bad_period"])
        return
    STATE[message.from_user.id] = {"mode": "2a_year", "period": period, "end_month": end_month}
    await message.answer(TEXT[lang]["t2a_ask_year"].format(date.today().year))


@dp.message(lambda m: STATE.get(m.from_user.id, {}).get("mode") == "2a_year"
                      and m.text not in MENU_TEXTS)
async def state_2a_year(message: Message):
    lang = lang_of(message)
    st = STATE[message.from_user.id]
    try:
        year = int(message.text.strip())
    except ValueError:
        await message.answer(TEXT[lang]["t2a_bad_year"])
        return
    today = date.today()
    if year < 2022 or year > today.year or (year == today.year and st["end_month"] > today.month):
        await message.answer(TEXT[lang]["t2a_future"])
        return
    STATE.pop(message.from_user.id, None)
    period = st["period"]
    msg = await message.answer(TEXT[lang]["t2a_start"].format(period, year))
    payload = {"device_id": device_id_of(message), "period": period, "year": year, "lang": lang}
    await stream_sse_to_message(msg, "/api/train/2a", payload, lang, format_train2a_result)


def format_train2a_result(d: dict, lang: str) -> str:
    if lang == "ru":
        return (f"✅ ОБУЧЕНИЕ ЗАВЕРШЕНО\nПериод: {d.get('period')}.{d.get('year')}\n"
                f"Всего боёв: {d.get('total_fights')}\nОбработано: {d.get('trained_fights')}\n"
                f"Точность на тесте: {d.get('accuracy', 0):.1f}%\n"
                f"Лучшая точность: {d.get('new_best_accuracy', 0):.1f}%\n{d.get('message', '')}")
    return (f"✅ TRAINING COMPLETED\nPeriod: {d.get('period')}.{d.get('year')}\n"
            f"Total fights: {d.get('total_fights')}\nProcessed: {d.get('trained_fights')}\n"
            f"Test accuracy: {d.get('accuracy', 0):.1f}%\n"
            f"Best accuracy: {d.get('new_best_accuracy', 0):.1f}%\n{d.get('message', '')}")


# ============================================================================
# РЕЖИМ 3: ОБУЧЕНИЕ 2b (календарь прошлого → выбор боёв → проверка)
# ============================================================================
@dp.message(F.text == BTN_TRAIN2B)
async def btn_train2b(message: Message):
    lang = lang_of(message)
    today = date.today()
    await message.answer(TEXT[lang]["t2b_ask_date"],
                         reply_markup=build_calendar_keyboard(today.year, today.month, lang,
                                                              max_date=today, prefix="cal2"))


async def load_train2b_card(message: Message, train_date: str, device_id: str, lang: str, uid: int):
    t = TEXT[lang]
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(f"{API_URL}/api/card",
                                   params={"date": train_date, "device_id": device_id,
                                           "mode": "train"}) as r:
                data = await r.json()
        except Exception:
            await message.answer(t["err"])
            return
    if data.get("status") != "ok" or not data.get("fights"):
        await message.answer(t["predict_no_fights"].format(train_date))
        return
    STATE[uid] = {"mode": "2b", "date": train_date, "selected": set(), "fights": data["fights"]}
    await message.answer(t["t2b_choose"].format(train_date),
                         reply_markup=train2b_keyboard(STATE[uid], lang))


def train2b_keyboard(st: dict, lang: str) -> InlineKeyboardMarkup:
    rows = []
    for i, f in enumerate(st["fights"]):
        mark = "✅" if i in st["selected"] else "⬜"
        rows.append([InlineKeyboardButton(
            text=f"{mark} #{i + 1} {f['fighter_a']} vs {f['fighter_b']}",
            callback_data=f"t2b:{i}")])
    y, m = int(st["date"][:4]), int(st["date"][5:7])
    rows.append([
        InlineKeyboardButton(text=TEXT[lang]["t2b_run"], callback_data="t2brun"),
        InlineKeyboardButton(text=TEXT[lang]["back"], callback_data=f"cal2:{y}:{m}"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@dp.callback_query(F.data.startswith("t2b:"))
async def cb_t2b_toggle(callback: CallbackQuery):
    idx = int(callback.data.split(":")[1])
    st = STATE.get(callback.from_user.id)
    if not st or st.get("mode") != "2b":
        await callback.answer()
        return
    if idx in st["selected"]:
        st["selected"].discard(idx)
    else:
        st["selected"].add(idx)
    await callback.message.edit_reply_markup(reply_markup=train2b_keyboard(st, lang_of(callback)))
    await callback.answer()


@dp.callback_query(F.data == "t2brun")
async def cb_t2b_run(callback: CallbackQuery):
    uid = callback.from_user.id
    st = STATE.get(uid)
    lang = lang_of(callback)
    if not st or st.get("mode") != "2b" or not st["selected"]:
        await callback.answer(TEXT[lang]["t2b_none"], show_alert=True)
        return
    await callback.answer()
    indices = sorted(st["selected"])
    STATE.pop(uid, None)
    msg = await callback.message.answer(TEXT[lang]["t2b_start"].format(len(indices)))
    payload = {"device_id": f"tg_{uid}", "date": st["date"],
               "fight_indices": indices, "lang": lang}
    await stream_sse_to_message(msg, "/api/train/2b", payload, lang, format_train2b_result)


def format_train2b_result(d: dict, lang: str) -> str:
    if d.get("status") != "success":
        return f"❌ {d.get('message', '?')}"
    ru = lang == "ru"
    lines = [
        ("✅ Всего проверено: {}" if ru else "✅ Total checked: {}").format(d.get("total_fights")),
        ("✅ Верных: {} | ❌ Неверных: {}" if ru else "✅ Correct: {} | ❌ Incorrect: {}").format(
            d.get("correct"), d.get("incorrect")),
        ("🎯 Точность: {:.1f}%" if ru else "🎯 Accuracy: {:.1f}%").format(d.get("accuracy", 0)),
        "",
    ]
    for det in d.get("details", []):
        mark = ("✅ ВЕРНО" if det.get("is_correct") else "❌ НЕВЕРНО") if ru else \
            ("✅ CORRECT" if det.get("is_correct") else "❌ INCORRECT")
        lines.append(f"{det.get('f1')} vs {det.get('f2')}")
        lines.append(("  Прогноз: {} ({}%)" if ru else "  Prediction: {} ({}%)").format(
            det.get("pred"), det.get("pred_prob")))
        lines.append(("  Факт: {}  {}" if ru else "  Fact: {}  {}").format(det.get("fact"), mark))
        if det.get("error"):
            lines.append(f"  ⚠ {det.get('error')}")
        lines.append("")
    return "\n".join(lines)


# ============================================================================
# ОБЩИЙ SSE-ЧИТАТЕЛЬ ДЛЯ ОБУЧЕНИЙ (2a / 2b)
# ============================================================================
async def stream_sse_to_message(msg: Message, endpoint: str, payload: dict, lang: str, formatter):
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(f"{API_URL}{endpoint}", json=payload,
                                    timeout=aiohttp.ClientTimeout(total=600)) as r:
                if r.status != 200:
                    txt = await r.text()
                    await msg.edit_text(f"❌ HTTP {r.status}: {txt[:200]}")
                    return
                lines = []
                async for raw in r.content:
                    line = raw.decode("utf-8", errors="replace").strip()
                    if not line.startswith("data:"):
                        continue
                    try:
                        data = json.loads(line[5:].strip())
                    except json.JSONDecodeError:
                        continue
                    ev = data.get("type")
                    if ev in ("stage", "stage_complete"):
                        block = f"🔍 {data.get('title', '')}"
                        ls = data.get("lines", [])
                        if ls:
                            block += "\n" + "\n".join(f"  {x}" for x in ls)
                        lines.append(block)
                        try:
                            await msg.edit_text("\n\n".join(lines[-5:]))
                        except Exception:
                            pass
                    elif ev == "error":
                        await msg.edit_text(f"❌ {data.get('message', '?')}")
                        return
                    elif ev == "final_result":
                        await msg.edit_text(formatter(data.get("data", data), lang))
                        return
    except asyncio.TimeoutError:
        await msg.edit_text("❌ Таймаут (600 сек)")
    except Exception as e:
        await msg.edit_text(f"❌ {e}")


# ============================================================================
# ОПЛАТА СБП (работает, без изменений логики)
# ============================================================================
@dp.message(F.text == BTN_TOPUP)
async def btn_topup(message: Message):
    lang = lang_of(message)
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(f"{API_URL}/api/pay/tariffs") as r:
                data = await r.json()
        except Exception:
            await message.answer(TEXT[lang]["err"])
            return
    tariffs = data.get("tariffs", {})
    if not tariffs:
        await message.answer(TEXT[lang]["err"])
        return
    buttons = [
        [InlineKeyboardButton(
            text=f"{price} ₽ — {info.get('predictions', 0)} прог. / {info.get('days', 0)} дн.",
            callback_data=f"pay:{price}")]
        for price, info in tariffs.items()
    ]
    await message.answer(TEXT[lang]["topup_title"],
                         reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))


@dp.callback_query(F.data.startswith("pay:"))
async def cb_pay(callback: CallbackQuery):
    lang = lang_of(callback)
    t = TEXT[lang]
    device_id = f"tg_{callback.from_user.id}"
    price = int(callback.data.split(":")[1])
    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(f"{API_URL}/api/pay/create", json={
                "device_id": device_id, "tariff": price}) as r:
                res = await r.json()
        except Exception:
            await callback.answer(t["err"], show_alert=True)
            return
    if not res.get("success"):
        await callback.answer(t["topup_err"].format(error=res.get("error", "?")), show_alert=True)
        return
    await callback.answer()
    msg = await callback.message.answer(t["topup_msg"].format(
        amount=f"{res['amount']:.2f}", phone=res.get("sbp_phone", "")))
    asyncio.create_task(wait_payment(msg, res["transaction_id"], res["amount"],
                                     res.get("predictions", 0), lang, device_id))


async def wait_payment(msg: Message, transaction_id: str, amount: float,
                       added: int, lang: str, device_id: str):
    t = TEXT[lang]
    try:
        for _ in range(180):
            await asyncio.sleep(5)
            async with aiohttp.ClientSession() as session:
                try:
                    async with session.get(f"{API_URL}/api/pay/status",
                                           params={"transaction_id": transaction_id}) as r:
                        st = await r.json()
                except Exception:
                    continue
            status = st.get("status")
            if status == "success":
                async with aiohttp.ClientSession() as session:
                    data = await fetch_status(session, device_id)
                await msg.edit_text(t["paid"].format(added, data.get("balance", "?")))
                return
            if status != "pending":
                await msg.edit_text(t["expired"])
                return
        await msg.edit_text(t["expired"])
    except Exception:
        pass


# ============================================================================
# ТОЧКА ВХОДА
# ============================================================================
class IPv4Session(AiohttpSession):
    def _create_connector(self):
        return aiohttp.TCPConnector(family=socket.AF_INET)


async def main():
    if not BOT_TOKEN:
        raise SystemExit("❌ Нет TELEGRAM_BOT_TOKEN в .env")
    session = IPv4Session()
    bot = Bot(token=BOT_TOKEN, session=session)
    await bot.delete_webhook(drop_pending_updates=True)
    print("🤖 Бот запускается (polling)...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())