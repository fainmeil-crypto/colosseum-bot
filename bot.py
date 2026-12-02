import asyncio
import random
import logging
import os
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.storage.memory import MemoryStorage
from typing import Optional

logging.basicConfig(level=logging.INFO)

# ==================== НАСТРОЙКИ ИЗ ПЕРЕМЕННЫХ ОКРУЖЕНИЯ ====================
BOT_TOKEN = os.getenv("BOT_TOKEN")
EVENT_CHANCE = float(os.getenv("EVENT_CHANCE", "0.60"))  # шанс события (по умолчанию 60%)
MAX_ROUNDS = int(os.getenv("MAX_ROUNDS", "3"))           # раундов до суда короля

if not BOT_TOKEN:
    raise SystemExit("❌ BOT_TOKEN не задан! Добавьте переменную окружения в Railway.")

# ==================== СОБЫТИЯ КОЛИЗЕЯ ====================
EVENTS = [
    {"name": "💥 Промахнулся", "desc": "Боец наносит урон самому себе!", "type": "self_damage", "value": 15},
    {"name": "🩸 Сонная артерия", "desc": "Критический удар! +40 урона противнику!", "type": "enemy_damage", "value": 40},
    {"name": "🌹 Саша бросила цветок", "desc": "Саша благосклонна! Бонус к красоте +20!", "type": "beauty_bonus", "value": 20},
    {"name": "🍌 Поскользнулся", "desc": "Нелепая оплошность! Урон снижен на 15.", "type": "damage_reduce", "value": 15},
    {"name": "⚔️ Меч сломался", "desc": "Оружие не выдержало! Урон от осколков 20.", "type": "self_damage", "value": 20},
    {"name": "👑 Гнев Михаила 5", "desc": "Король недоволен! Оба бойца получают 25 урона!", "type": "both_damage", "value": 25},
    {"name": "✨ Вспышка вдохновения", "desc": "Трибуны замерли! Бонус к красоте +35!", "type": "beauty_bonus", "value": 35},
    {"name": "🍅 Помидоры от зрителей", "desc": "Толпа недовольна! Штраф к красоте -20.", "type": "beauty_penalty", "value": 20},
    {"name": "💨 Порыв ветра", "desc": "Ветер сдул атаку! Основной урон 0.", "type": "miss", "value": 0},
    {"name": "🐀 Укус крысы", "desc": "Крыса впилась в ногу! Урон 10.", "type": "self_damage", "value": 10},
    {"name": "🎭 Театральный жест", "desc": "Поклон толпе! Бонус к красоте +15.", "type": "beauty_bonus", "value": 15},
    {"name": "💫 Двойной удар", "desc": "Молниеносная серия! +30 урона противнику!", "type": "enemy_damage", "value": 30}
]


class Player:
    def __init__(self, user_id: int, tg_name: str, name: str):
        self.user_id = user_id
        self.tg_name = tg_name
        self.name = name
        self.hp = 100
        self.beauty = 0


class ColosseumBot:
    def __init__(self):
        self.dp = Dispatcher(storage=MemoryStorage())
        self.bot = Bot(token=BOT_TOKEN)
        self.current_duel: Optional[dict] = None
        self.pending: Optional[dict] = None
        self.setup_handlers()

    def setup_handlers(self):
        self.dp.message.register(self.cmd_start, Command("start"))
        self.dp.message.register(self.cmd_duel, Command("duel"))
        self.dp.message.register(self.cmd_status, Command("status"))
        self.dp.callback_query.register(self.cb_duel_response, F.data.startswith("duel_"))
        self.dp.callback_query.register(self.cb_action, F.data.startswith("action_"))

    def action_keyboard(self):
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Напасть ⚔️", callback_data="action_attack")],
            [InlineKeyboardButton(text="Сделать красиво ✨", callback_data="action_beautiful")]
        ])

    # ==================== КОМАНДЫ ====================
    async def cmd_start(self, message: Message):
        await message.answer(
            "⚔️ <b>КОЛИЗЕЙ ЖДЕТ ГЕРОЕВ!</b> ⚔️\n\n"
            "Дима Федотов и Артем Бычковский сражаются за сердце прекрасной Саши!\n\n"
            "<b>Команды:</b>\n"
            "/duel — бросить вызов (вы станете Димой Федотовым, принявший вызов — Артемом Бычковским)\n"
            "/duel @username — вызвать конкретного бойца\n"
            "/status — состояние арены\n\n"
            f"🎲 Шанс случайного события: {int(EVENT_CHANCE * 100)}%\n"
            f"⏳ Раундов до суда короля: {MAX_ROUNDS}\n"
            f"👑 Суд вершит сам Король Михаил 5...",
            parse_mode="HTML"
        )

    async def cmd_duel(self, message: Message):
        if self.current_duel:
            await message.answer("⚔️ Дуэль уже идет! Дождитесь финала.")
            return
        if self.pending:
            await message.answer("⏳ Вызов уже брошен и ждет принятия!")
            return

        target = None
        args = message.text.split()
        if len(args) > 1:
            target = args[1].lstrip("@").lower()

        self.pending = {
            "challenger_id": message.from_user.id,
            "challenger_name": message.from_user.full_name,
            "target": target
        }

        text = (
            f"🏟️ <b>{message.from_user.full_name}</b> выходит на арену и становится "
            f"<b>Димой Федотовым</b>!\n\n"
            f"⚔️ Он бросает перчатку в центр Колизея!"
        )
        if target:
            text += f"\n\n🎯 Вызов брошен <b>@{target}</b>! Только он может стать Артемом Бычковским!"
        else:
            text += "\n\nКто посмеет ответить и стать <b>Артемием Бычковским</b>?"

        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Принять вызов ⚔️", callback_data="duel_accept")],
            [InlineKeyboardButton(text="Отменить ❌", callback_data="duel_cancel")]
        ])
        await message.answer(text, reply_markup=kb, parse_mode="HTML")

    async def cmd_status(self, message: Message):
        if self.current_duel:
            p1, p2 = self.current_duel["p1"], self.current_duel["p2"]
            text = (
                f"⚔️ <b>Идет дуэль!</b>\n"
                f"❤️ Дима Федотов: {p1.hp} HP | 🌟 {p1.beauty}\n"
                f"❤️ Артем Бычковский: {p2.hp} HP | 🌟 {p2.beauty}"
            )
        elif self.pending:
            text = f"⏳ <b>{self.pending['challenger_name']}</b> ждет смельчака на дуэль..."
        else:
            text = "🏟️ Арена пуста. Введите /duel, чтобы бросить вызов!"
        await message.answer(text, parse_mode="HTML")

    # ==================== ПРИНЯТИЕ ВЫЗОВА ====================
    async def cb_duel_response(self, callback: CallbackQuery):
        if not self.pending:
            await callback.answer("Вызов уже недействителен!")
            return

        uid = callback.from_user.id
        action = callback.data.split("_")[1]

        if action == "cancel":
            if uid != self.pending["challenger_id"]:
                await callback.answer("Отменить может только инициатор!")
                return
            self.pending = None
            await callback.message.answer("❌ Вызов отозван. Саша разочарованно вздыхает...")
            await callback.answer()
            return

        # accept
        if uid == self.pending["challenger_id"]:
            await callback.answer("Нельзя принять собственный вызов!", show_alert=True)
            return

        target = self.pending["target"]
        if target and (callback.from_user.username or "").lower() != target:
            await callback.answer(f"Этот вызов брошен @{target}, не вам!", show_alert=True)
            return

        if self.current_duel:
            await callback.answer("Дуэль уже идет!")
            return

        p1 = Player(self.pending["challenger_id"], self.pending["challenger_name"], "Дима Федотов")
        p2 = Player(uid, callback.from_user.full_name, "Артем Бычковский")
        self.current_duel = {"p1": p1, "p2": p2, "turn": 1, "acted": []}
        self.pending = None

        await callback.message.answer(
            f"🏟️ <b>ВЫЗОВ ПРИНЯТ!</b>\n\n"
            f"⚔️ <b>Дима Федотов</b> ({p1.tg_name})\n"
            f"против\n"
            f"⚔️ <b>Артемий Бычковский</b> ({p2.tg_name})\n\n"
            f"🌹 Саша смотрит с трибун... Раунд 1. Выбирайте действия!",
            reply_markup=self.action_keyboard(), parse_mode="HTML"
        )
        await callback.answer()

    # ==================== ХОД БОЙЦА ====================
    async def cb_action(self, callback: CallbackQuery):
        if not self.current_duel:
            await callback.answer("Дуэль не идет!")
            return

        duel = self.current_duel
        p1, p2 = duel["p1"], duel["p2"]
        uid = callback.from_user.id

        if uid not in (p1.user_id, p2.user_id):
            await callback.answer("Вы не участвуете в этой дуэли!")
            return
        if uid in duel["acted"]:
            await callback.answer("Вы уже сходили в этом раунде!")
            return

        player = p1 if uid == p1.user_id else p2
        opponent = p2 if uid == p1.user_id else p1
        action_type = callback.data.split("_")[1]
        duel["acted"].append(uid)

        if action_type == "attack":
            final_dmg = random.randint(15, 30)
            final_beauty = 0
            action_text = f"⚔️ <b>{player.name}</b> нападает на <b>{opponent.name}</b>!"
        else:
            final_dmg = 0
            final_beauty = random.randint(15, 30)
            action_text = f"✨ <b>{player.name}</b> красиво выступает перед Сашей!"

        # Бросок события (60%)
        if random.random() < EVENT_CHANCE:
            event = random.choice(EVENTS)
            t, v = event["type"], event["value"]
            event_text = f"\n\n🎲 <b>СОБЫТИЕ: {event['name']}</b>\n<i>{event['desc']}</i>"
            if t == "self_damage":
                player.hp -= v
            elif t == "enemy_damage":
                final_dmg += v
            elif t == "beauty_bonus":
                final_beauty += v
            elif t == "beauty_penalty":
                final_beauty = max(0, final_beauty - v)
            elif t == "damage_reduce":
                final_dmg = max(0, final_dmg - v)
            elif t == "miss":
                final_dmg = 0
            elif t == "both_damage":
                p1.hp -= v
                p2.hp -= v
        else:
            event_text = "\n\n🎲 <i>Событий не произошло. Трибуны ждут зрелищ...</i>"

        if action_type == "attack":
            opponent.hp -= final_dmg
        else:
            player.beauty += final_beauty

        p1.hp = max(0, p1.hp)
        p2.hp = max(0, p2.hp)
        await callback.answer()

        chat_id = callback.message.chat.id
        await callback.message.answer(
            f"{action_text}{event_text}\n\n"
            f"📊 <b>Итог хода:</b> урон {final_dmg} | красота +{final_beauty}\n\n"
            f"❤️ <b>Дима Федотов:</b> {p1.hp} HP | 🌟 {p1.beauty}\n"
            f"❤️ <b>Артемий Бычковский:</b> {p2.hp} HP | 🌟 {p2.beauty}",
            parse_mode="HTML"
        )

        if p1.hp <= 0 or p2.hp <= 0:
            await self.end_duel_death(chat_id)
            return

        if len(duel["acted"]) == 2:
            if duel["turn"] >= MAX_ROUNDS:
                await self.king_judgment(chat_id)
            else:
                duel["turn"] += 1
                duel["acted"] = []
                await callback.message.answer(
                    f"🏟️ <b>Раунд {duel['turn']}!</b> Выбирайте действия:",
                    reply_markup=self.action_keyboard(), parse_mode="HTML"
                )

    # ==================== СМЕРТЬ В БОЮ ====================
    async def end_duel_death(self, chat_id: int):
        p1, p2 = self.current_duel["p1"], self.current_duel["p2"]
        if p1.hp <= 0 and p2.hp <= 0:
            text = "💀 <b>Оба бойца пали!</b> Михаил 5 в шоке. Саша плачет..."
        elif p1.hp <= 0:
            text = f"💀 <b>Дима Федотов</b> повержен!\n🏆 <b>Артемий Бычковский</b> забирает сердце Саши!"
        else:
            text = f"💀 <b>Артемий Бычковский</b> повержен!\n🏆 <b>Дима Федотов</b> забирает сердце Саши!"
        await self.bot.send_message(chat_id, text, parse_mode="HTML")
        self.current_duel = None

    # ==================== СУД КОРОЛЯ МИХАИЛА 5 (С ИНТРИГОЙ) ====================
    async def king_judgment(self, chat_id: int):
        p1, p2 = self.current_duel["p1"], self.current_duel["p2"]

        dramatic_lines = [
            "👑 <b>Король Михаил 5</b> медленно поднимается со своего трона...",
            "🥁 Колизей затих... Сотни глаз устремлены на короля...",
            "🧐 Михаил 5 пристально осматривает раны обоих бойцов...",
            "🌹 Король бросает долгий взгляд на прекрасную Сашу...",
            "⚖️ Пришло время взвесить урон и красоту..."
        ]
        for line in dramatic_lines:
            await self.bot.send_message(chat_id, line, parse_mode="HTML")
            await asyncio.sleep(random.uniform(1.6, 2.6))

        dmg1 = 100 - p2.hp   # урон, нанесенный Димой
        dmg2 = 100 - p1.hp   # урон, нанесенный Артемом

        await self.bot.send_message(
            chat_id,
            "📜 <b>Свиток статистики:</b>\n"
            f"⚔️ <b>Дима Федотов:</b> нанес урона {dmg1} | красоты {p1.beauty} | осталось ❤️{p1.hp}\n"
            f"⚔️ <b>Артемий Бычковский:</b> нанес урона {dmg2} | красоты {p2.beauty} | осталось ❤️{p2.hp}",
            parse_mode="HTML"
        )
        await asyncio.sleep(2.5)

        # Оценка: урон + красота + королевская благосклонность (элемент интриги)
        score1 = dmg1 + p1.beauty * 1.15 + random.uniform(0, 12)
        score2 = dmg2 + p2.beauty * 1.15 + random.uniform(0, 12)

        if abs(score1 - score2) < 8:
            await self.bot.send_message(
                chat_id,
                "😱 <b>Разница ничтожна!</b> Михаил 5 не может решить... "
                "Он достает золотую монету!"
            )
            await asyncio.sleep(1.5)
            await self.bot.send_dice(chat_id)  # анимация броска
            await asyncio.sleep(4)
            winner = p1 if random.random() < 0.5 else p2
            reason = "🪙 Монета упала! Судьба сделала свой выбор!"
        else:
            winner = p1 if score1 > score2 else p2
            w_dmg = dmg1 if winner is p1 else dmg2
            l_dmg = dmg2 if winner is p1 else dmg1
            loser = p2 if winner is p1 else p1

            if w_dmg > l_dmg and winner.beauty > loser.beauty:
                reason = "Он сокрушил соперника и покорил трибуны грацией!"
            elif w_dmg > l_dmg:
                reason = "Его удары были неотразимы!"
            elif winner.beauty > loser.beauty:
                reason = "Его выступление украло сердце Саши!"
            else:
                reason = "Так решил король — и этого достаточно!"

        loser = p2 if winner is p1 else p1
        await asyncio.sleep(1)
        await self.bot.send_message(
            chat_id,
            "🏆 <b>ВЕРДИКТ КОРОЛЯ МИХАИЛА 5!</b>\n\n"
            f"👑 Победителем объявляется <b>{winner.name}</b>!\n"
            f"<i>{reason}</i>\n\n"
            f"🌹 Прекрасная Саша бросается в объятия победителя!\n"
            f"⚔️ <b>{loser.name}</b> покидает Колизей с позором... но живым.",
            parse_mode="HTML"
        )
        self.current_duel = None

    async def run(self):
        print(f"🏟️ Бот Колизея запущен. Шанс события: {int(EVENT_CHANCE * 100)}%")
        await self.dp.start_polling(self.bot)


if __name__ == "__main__":
    asyncio.run(ColosseumBot().run())
