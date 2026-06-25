import requests
import json
import time

TOKEN = "8884555066:AAGrWPe8bovJCn9HbTtuAH7x2pc4FZhLHww"
BASE_URL = f"https://api.telegram.org/bot{TOKEN}"

BUY_RATE  = 0.003765
SELL_RATE = 0.009165
HOGH_SELL = 0.012540

SYMBOLS = [
    "چنوپاح", "وفتخارح", "حبندرح", "حآساح", "فخاسح",
    "خعمراح", "سامانح", "آرمانح", "ومللح", "دسانکوح",
    "کپشیرح", "وهورح", "پارسیانح", "گوهرانح"
]

user_state = {}

# ── قیمت از چند منبع ─────────────────────────────────────────────────────────
def get_price(symbol):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "Accept": "application/json",
        "Referer": "https://tsetmc.com"
    }

    # روش ۱: TSETMC جستجو + قیمت پایانی
    try:
        r = requests.get(
            f"https://cdn.tsetmc.com/api/Instrument/GetInstrumentSearch/{symbol}",
            headers=headers, timeout=8
        )
        if r.status_code == 200:
            instruments = r.json().get("instrumentSearch", [])
            if instruments:
                ins_id = instruments[0].get("insCode")
                if ins_id:
                    r2 = requests.get(
                        f"https://cdn.tsetmc.com/api/ClosingPrice/GetClosingPriceInfo/{ins_id}",
                        headers=headers, timeout=8
                    )
                    if r2.status_code == 200:
                        info = r2.json().get("closingPriceInfo", {})
                        price = info.get("pDrCotVal", 0)
                        yesterday = info.get("priceYesterday", 0)
                        if price:
                            chg = ((price - yesterday) / yesterday * 100) if yesterday else 0
                            return price, chg, ins_id
    except Exception as e:
        print(f"TSETMC خطا: {e}")

    # روش ۲: tse.ir
    try:
        r = requests.get(
            f"https://tse.ir/api/instrument/search?query={symbol}",
            headers=headers, timeout=8
        )
        if r.status_code == 200:
            data = r.json()
            items = data.get("data", [])
            if items:
                item = items[0]
                price = item.get("lastPrice", 0) or item.get("closingPrice", 0)
                yesterday = item.get("yesterdayPrice", 0)
                if price:
                    chg = ((price - yesterday) / yesterday * 100) if yesterday else 0
                    return price, chg, None
    except Exception as e:
        print(f"tse.ir خطا: {e}")

    # روش ۳: bourse-trader
    try:
        r = requests.get(
            f"https://bourse-trader.ir/api/v1/stock/search?q={symbol}",
            headers=headers, timeout=8
        )
        if r.status_code == 200:
            data = r.json()
            items = data.get("data", [])
            if items:
                item = items[0]
                price = item.get("last_price", 0) or item.get("final_price", 0)
                chg = item.get("change_percent", 0)
                if price:
                    return price, chg, None
    except Exception as e:
        print(f"bourse-trader خطا: {e}")

    return None, None, None

# ── ارسال / ویرایش پیام ──────────────────────────────────────────────────────
def send(chat_id, text, keyboard=None):
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}
    if keyboard:
        payload["reply_markup"] = json.dumps(keyboard)
    try:
        requests.post(f"{BASE_URL}/sendMessage", json=payload, timeout=10)
    except:
        pass

def edit(chat_id, msg_id, text, keyboard=None):
    payload = {"chat_id": chat_id, "message_id": msg_id, "text": text, "parse_mode": "Markdown"}
    if keyboard:
        payload["reply_markup"] = json.dumps(keyboard)
    try:
        requests.post(f"{BASE_URL}/editMessageText", json=payload, timeout=10)
    except:
        pass

# ── کیبوردها ─────────────────────────────────────────────────────────────────
def main_kb():
    return {
        "keyboard": [
            [{"text": "📋 لیست حق تقدم‌های فعال"}],
            [{"text": "🧮 ماشین حساب کارمزد"}],
            [{"text": "📈 قیمت زنده نماد"}]
        ],
        "resize_keyboard": True
    }

def symbols_kb():
    buttons = []
    row = []
    for sym in SYMBOLS:
        row.append({"text": sym, "callback_data": f"price:{sym}"})
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([{"text": "🔙 بازگشت", "callback_data": "back"}])
    return {"inline_keyboard": buttons}

def back_kb():
    return {"inline_keyboard": [[{"text": "🔙 بازگشت", "callback_data": "back"}]]}

def price_kb(sym, price):
    return {"inline_keyboard": [[
        {"text": "🧮 محاسبه کارمزد", "callback_data": f"calc:{sym}:{price}"},
        {"text": "🔙 بازگشت", "callback_data": "back"}
    ]]}

# ── محاسبه ───────────────────────────────────────────────────────────────────
def calc(bp, sp, qty, is_hogh=False):
    sr = HOGH_SELL if is_hogh else SELL_RATE
    bv = bp * qty
    bf = round(bv * BUY_RATE)
    bt = bv + bf
    sv = sp * qty
    sf = round(sv * sr)
    sn = sv - sf
    pr = sn - bt
    pc = (pr / bt * 100) if bt > 0 else 0
    be = int(bp * (1 + BUY_RATE + sr)) + 1
    T  = lambda v: round(v / 10)
    return {"bt": T(bt), "sn": T(sn), "bf": T(bf), "sf": T(sf),
            "tf": T(bf+sf), "pr": T(pr), "pc": pc, "be": be}

def fmt_result(r, sym=""):
    sign = "✅ سود" if r["pr"] >= 0 else "❌ زیان"
    ps   = "+" if r["pc"] >= 0 else ""
    title = f"📊 *{sym}*\n\n" if sym else "📊 *نتیجه محاسبه*\n\n"
    return (
        title +
        f"💰 سرمایه ورودی: `{r['bt']:,}` تومان\n"
        f"💵 سرمایه نهایی: `{r['sn']:,}` تومان\n"
        f"🔴 کارمزد خرید: `{r['bf']:,}` تومان\n"
        f"🔴 کارمزد فروش: `{r['sf']:,}` تومان\n"
        f"🔴 کل کارمزد: `{r['tf']:,}` تومان\n"
        f"━━━━━━━━━━━━━━\n"
        f"{sign}: `{abs(r['pr']):,}` تومان\n"
        f"📉 درصد: `{ps}{r['pc']:.2f}%`\n"
        f"🎯 سر به سر: `{r['be']:,}` ریال"
    )

def fmt_price(sym, price, chg):
    icon = "🟢" if chg >= 0 else "🔴"
    ps   = "+" if chg >= 0 else ""
    return (
        f"📊 *{sym}*\n\n"
        f"💰 قیمت پایانی: `{price:,}` ریال\n"
        f"{icon} تغییر: `{ps}{chg:.2f}%`\n\n"
        f"می‌خواهید کارمزد حساب کنید؟"
    )

# ── هندل پیام ────────────────────────────────────────────────────────────────
def handle_msg(msg):
    chat_id = msg["chat"]["id"]
    text    = msg.get("text", "").strip()
    st      = user_state.get(chat_id, {})

    if st.get("step") == "buy_price":
        try:
            user_state[chat_id]["buy_price"] = int(text.replace(",", ""))
            user_state[chat_id]["step"] = "qty"
            send(chat_id, "📦 *تعداد سهام را وارد کنید:*")
        except:
            send(chat_id, "⚠️ فقط عدد وارد کنید.")
        return

    if st.get("step") == "qty":
        try:
            user_state[chat_id]["qty"] = int(text.replace(",", ""))
            user_state[chat_id]["step"] = "sell_price"
            send(chat_id, "💲 *قیمت فروش را وارد کنید (ریال):*")
        except:
            send(chat_id, "⚠️ فقط عدد وارد کنید.")
        return

    if st.get("step") == "sell_price":
        try:
            sp  = int(text.replace(",", ""))
            bp  = st["buy_price"]
            qty = st["qty"]
            sym = st.get("symbol", "")
            r   = calc(bp, sp, qty, sym.endswith("ح"))
            send(chat_id, fmt_result(r, sym), main_kb())
            user_state[chat_id] = {}
        except:
            send(chat_id, "⚠️ فقط عدد وارد کنید.")
        return

    if st.get("step") == "search_symbol":
        sym = text.strip()
        send(chat_id, f"⏳ در حال دریافت قیمت *{sym}* ...")
        price, chg, _ = get_price(sym)
        user_state[chat_id] = {}
        if price:
            send(chat_id, fmt_price(sym, price, chg), price_kb(sym, price))
        else:
            send(chat_id,
                f"⚠️ قیمت *{sym}* دریافت نشد.\n\n"
                f"ممکن است:\n• بازار بسته باشد\n• نماد اشتباه باشد\n• سرور TSETMC در دسترس نباشد",
                main_kb())
        return

    if text == "/start":
        send(chat_id,
            "👋 *سلام!*\nبه ربات ماشین حساب بورسی آگاه خوش آمدید.\n\nگزینه مورد نظر را انتخاب کنید:",
            main_kb())

    elif text == "📋 لیست حق تقدم‌های فعال":
        send(chat_id,
            "📋 *حق تقدم‌های در حال معامله:*\n\nروی نماد کلیک کنید تا قیمت پایانی ببینید:",
            symbols_kb())

    elif text == "📈 قیمت زنده نماد":
        user_state[chat_id] = {"step": "search_symbol"}
        send(chat_id, "🔍 *نام نماد را وارد کنید:*\nمثال: وفتخارح")

    elif text == "🧮 ماشین حساب کارمزد":
        user_state[chat_id] = {"step": "buy_price", "symbol": ""}
        send(chat_id, "💲 *قیمت خرید را وارد کنید (ریال):*")

    else:
        send(chat_id, "از منو زیر انتخاب کنید:", main_kb())

# ── هندل callback ─────────────────────────────────────────────────────────────
def handle_cb(cb):
    chat_id = cb["message"]["chat"]["id"]
    msg_id  = cb["message"]["message_id"]
    data    = cb.get("data", "")
    try:
        requests.post(f"{BASE_URL}/answerCallbackQuery",
                      json={"callback_query_id": cb["id"]}, timeout=5)
    except:
        pass

    if data == "back":
        edit(chat_id, msg_id, "👇 منو اصلی:")
        send(chat_id, "یکی از گزینه‌ها را انتخاب کنید:", main_kb())

    elif data.startswith("price:"):
        sym = data.split(":", 1)[1]
        edit(chat_id, msg_id, f"⏳ در حال دریافت قیمت *{sym}* ...")
        price, chg, _ = get_price(sym)
        if price:
            edit(chat_id, msg_id, fmt_price(sym, price, chg), price_kb(sym, price))
        else:
            edit(chat_id, msg_id,
                f"⚠️ قیمت *{sym}* دریافت نشد.\nممکن است بازار بسته باشد.",
                back_kb())

    elif data.startswith("calc:"):
        parts = data.split(":")
        sym   = parts[1]
        bp    = int(parts[2]) if len(parts) > 2 else 0
        user_state[chat_id] = {"step": "qty", "symbol": sym, "buy_price": bp}
        edit(chat_id, msg_id,
            f"✅ قیمت خرید *{sym}*: `{bp:,}` ریال\n\n📦 *تعداد سهام را وارد کنید:*")

# ── حلقه اصلی ────────────────────────────────────────────────────────────────
def main():
    print("🤖 ربات آگاه شروع به کار کرد...")
    offset = 0
    while True:
        try:
            r = requests.get(
                f"{BASE_URL}/getUpdates",
                params={"offset": offset, "timeout": 30},
                timeout=35
            )
            for update in r.json().get("result", []):
                offset = update["update_id"] + 1
                if "message" in update:
                    handle_msg(update["message"])
                elif "callback_query" in update:
                    handle_cb(update["callback_query"])
        except Exception as e:
            print(f"خطا: {e}")
            time.sleep(3)

if __name__ == "__main__":
    main()
