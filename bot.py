import os
import asyncio
import sqlite3
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo, MenuButtonWebApp, ReplyKeyboardRemove

GROUP = "9/1-РПО-26/2"
TZ = ZoneInfo("Europe/Moscow")
ADMIN = {int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()}
db = sqlite3.connect(os.getenv("DB_PATH", "schedule.db"))
db.execute("CREATE TABLE IF NOT EXISTS lessons (day TEXT, start TEXT, end TEXT, subject TEXT, teacher TEXT, room TEXT, PRIMARY KEY(day,start))")
db.execute("CREATE TABLE IF NOT EXISTS subscribers (id INTEGER PRIMARY KEY)")
db.commit()
dp = Dispatcher()
menu = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="Сегодня"), KeyboardButton(text="Завтра")],[KeyboardButton(text="На неделю"), KeyboardButton(text="Следующая пара")],[KeyboardButton(text="Уведомления")]], resize_keyboard=True)

def today():
    return datetime.now(TZ).date()

def render(day):
    rows = db.execute("SELECT start,end,subject,teacher,room FROM lessons WHERE day=? ORDER BY start",(str(day),)).fetchall()
    return day.strftime("%d.%m.%Y") + "\n" + ("\n\n".join(f"{s}–{e} | {sub}\n{t} · каб. {r}" for s,e,sub,t,r in rows) if rows else "Расписание не опубликовано.")

@dp.message(CommandStart())
async def start(m: Message):
    url=os.getenv("MINI_APP_URL") or "https://syreksai.github.io/IT-TOP-Helper-Bot/"
    welcome="👋 Добро пожаловать в IT TOP Helper!\n\nТвой цифровой помощник в IT-колледже ТОП.\n\nАктуальное расписание занятий, информация о ближайших парах и уведомления об изменениях.\n\nВсё необходимое для учёбы — в одном месте!"
    if m.chat.type=="private":
        await m.answer(welcome, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Мои пары",web_app=WebAppInfo(url=url))]]))
    else:
        await m.answer(welcome)


@dp.message(F.text.in_({"Сегодня","Завтра","На неделю"}))
async def schedule(m: Message):
    d=today()
    if m.text=="Завтра": d+=timedelta(days=1)
    if m.text=="На неделю":
        d-=timedelta(days=d.weekday())
        for i in range(7): await m.answer(render(d+timedelta(days=i)))
    else: await m.answer(render(d))

@dp.message(F.text=="Следующая пара")
async def next_lesson(m: Message):
    now=datetime.now(TZ)
    row=db.execute("SELECT day,start,end,subject,teacher,room FROM lessons WHERE day>? OR (day=? AND start>=?) ORDER BY day,start LIMIT 1",(str(now.date()),str(now.date()),now.strftime("%H:%M"))).fetchone()
    await m.answer(f"{row[0]} {row[1]}–{row[2]}\n{row[3]}\n{row[4]} · каб. {row[5]}" if row else "Нет опубликованных предстоящих занятий.")

@dp.message(F.text=="Уведомления")
async def subscribe(m: Message):
    if m.chat.type!="private": return
    uid=m.from_user.id
    if db.execute("SELECT 1 FROM subscribers WHERE id=?",(uid,)).fetchone():
        db.execute("DELETE FROM subscribers WHERE id=?",(uid,)); msg="Уведомления выключены."
    else:
        db.execute("INSERT INTO subscribers VALUES (?)",(uid,)); msg="Уведомления включены."
    db.commit()
    await m.answer(msg)

async def notify(bot, day):
    for (uid,) in db.execute("SELECT id FROM subscribers").fetchall():
        try: await bot.send_message(uid,"Расписание обновлено:\n"+render(day))
        except Exception: pass

@dp.message(Command("admin"))
async def admin(m: Message):
    if m.from_user.id not in ADMIN: return
    await m.answer("/add 2026-12-01|09:00|10:30|Математика|Иванов|204\n/delete 2026-12-01|09:00")

@dp.message(Command("add","delete"))
async def edit(m: Message, bot: Bot):
    if m.from_user.id not in ADMIN: return
    try:
        cmd, args=m.text.split(maxsplit=1)
        fields=[x.strip() for x in args.split("|")]
        day=datetime.strptime(fields[0],"%Y-%m-%d").date()
        start=datetime.strptime(fields[1],"%H:%M").strftime("%H:%M")
        if cmd.split("@")[0]=="/add":
            if len(fields)!=6 or not all(fields): raise ValueError()
            end=datetime.strptime(fields[2],"%H:%M").strftime("%H:%M")
            if end<=start: raise ValueError()
            db.execute("INSERT OR REPLACE INTO lessons VALUES (?,?,?,?,?,?)",(str(day),start,end,*fields[3:]))
        else:
            if len(fields)!=2: raise ValueError()
            db.execute("DELETE FROM lessons WHERE day=? AND start=?",(str(day),start))
        db.commit()
    except (ValueError,IndexError):
        await m.answer("Неверный формат. Используйте /admin."); return
    await m.answer("Расписание сохранено.")
    await notify(bot,day)

async def main():
    async with Bot(os.environ["BOT_TOKEN"]) as bot:
        url=os.getenv('MINI_APP_URL')
        if url:
            await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text='Мои пары',web_app=WebAppInfo(url=url)))
        await dp.start_polling(bot)

if __name__=="__main__":
    asyncio.run(main())
