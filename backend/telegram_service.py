import json
import urllib.request
import urllib.error
import datetime
import time
from database import get_db_connection, get_route_with_orders, get_telegram_settings, save_telegram_settings

import urllib.parse

def format_money(val) -> str:
    try:
        val = float(val)
        return f"{val:,.0f}".replace(",", " ")
    except (ValueError, TypeError):
        return "0"

def format_route_dispatch_message(route_id: int) -> dict:
    route = get_route_with_orders(route_id)
    if not route:
        return {"success": False, "error": "Marshrut topilmadi"}

    today_str = datetime.date.today().strftime("%d.%m.%Y")
    now_str = datetime.datetime.now().strftime("%H:%M")

    driver_name = route.get("driver_name") or route.get("agent_name") or "Belgilanmagan"
    driver_phone = route.get("driver_phone") or "+998 90 123-45-67"
    route_name = route.get("name", "Marshrut")

    lines = [
        "🚚 <b>YANGI YETKAZIB BERISH MARSHRUTI</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        f"📅 <b>Sana:</b> {today_str} ({now_str})",
        f"🗺 <b>Marshrut:</b> {route_name}",
        f"👨‍✈️ <b>Yetkazib beruvchi (Haydovchi):</b> {driver_name}",
        f"📞 <b>Telefon:</b> {driver_phone}",
        "━━━━━━━━━━━━━━━━━━━━",
        "📦 <b>BUYURTMALAR VA QABUL QILUVCHILAR RO'YXATI:</b>\n"
    ]

    orders = route.get("orders", [])
    customers = route.get("customers", [])
    route_points = [] # [(lat, lon, label)]

    if orders:
        total_sum = 0.0
        for idx, o in enumerate(orders, start=1):
            ord_num = o.get("order_number") or f"ORD-{o.get('id')}"
            cust_name = o.get("customer_name") or "Noma'lum do'kon"
            rec_name = o.get("final_receiver_name") or o.get("receiver_name") or "Do'kon vakili"
            rec_phone = o.get("final_receiver_phone") or o.get("receiver_phone") or o.get("customer_phone") or "-"
            addr = o.get("customer_address") or "Manzil ko'rsatilmagan"
            amount = float(o.get("total_amount") or 0)
            total_sum += amount

            lat = o.get("latitude")
            lon = o.get("longitude")
            nav_links = ""
            if lat and lon and float(lat) != 0 and float(lon) != 0:
                flat, flon = float(lat), float(lon)
                route_points.append((flat, flon, cust_name))
                yandex_single = f"https://yandex.uz/maps/?rtext=~{flat:.6f},{flon:.6f}&rtt=auto"
                google_single = f"https://www.google.com/maps/search/?api=1&query={flat:.6f},{flon:.6f}"
                nav_links = f"📍 <b>Xaritada:</b> <a href=\"{yandex_single}\">🚗 Yandex Navigatsiya</a> | <a href=\"{google_single}\">Google</a>"
            else:
                encoded_addr = urllib.parse.quote(f"Toshkent {addr or cust_name}")
                yandex_search = f"https://yandex.uz/maps/?text={encoded_addr}"
                nav_links = f"📍 <b>Xaritada:</b> <a href=\"{yandex_search}\">🔍 Yandex Qidiruv</a>"

            lines.append(f"<b>{idx}️⃣ {ord_num} xujjat</b>")
            lines.append(f"🏬 <b>Do'kon:</b> {cust_name}")
            lines.append(f"👤 <b>Qabul qiluvchi:</b> {rec_name}")
            lines.append(f"📞 <b>Telefon:</b> {rec_phone}")
            lines.append(f"📍 <b>Manzil:</b> {addr}")
            lines.append(nav_links)
            lines.append(f"💰 <b>Summa:</b> {format_money(amount)} UZS\n")

        lines.append("━━━━━━━━━━━━━━━━━━━━")
        lines.append(f"📊 <b>Jami buyurtmalar:</b> {len(orders)} ta")
        lines.append(f"💵 <b>Umumiy summa:</b> {format_money(total_sum)} UZS")
    elif customers:
        total_debt = 0.0
        for idx, c in enumerate(customers, start=1):
            cust_name = c.get("name") or "Noma'lum do'kon"
            contact_person = c.get("contact_person") or "Do'kon vakili"
            phone = c.get("phone") or "-"
            addr = c.get("address") or "Manzil ko'rsatilmagan"
            debt = float(c.get("debt_balance") or 0)
            total_debt += debt

            lat = c.get("latitude")
            lon = c.get("longitude")
            nav_links = ""
            if lat and lon and float(lat) != 0 and float(lon) != 0:
                flat, flon = float(lat), float(lon)
                route_points.append((flat, flon, cust_name))
                yandex_single = f"https://yandex.uz/maps/?rtext=~{flat:.6f},{flon:.6f}&rtt=auto"
                google_single = f"https://www.google.com/maps/search/?api=1&query={flat:.6f},{flon:.6f}"
                nav_links = f"📍 <b>Xaritada:</b> <a href=\"{yandex_single}\">🚗 Yandex Navigatsiya</a> | <a href=\"{google_single}\">Google</a>"
            else:
                encoded_addr = urllib.parse.quote(f"Toshkent {addr or cust_name}")
                yandex_search = f"https://yandex.uz/maps/?text={encoded_addr}"
                nav_links = f"📍 <b>Xaritada:</b> <a href=\"{yandex_search}\">🔍 Yandex Qidiruv</a>"

            lines.append(f"<b>{idx}️⃣ Savdo Nuqtasi</b>")
            lines.append(f"🏬 <b>Do'kon:</b> {cust_name}")
            lines.append(f"👤 <b>Qabul qiluvchi:</b> {contact_person}")
            lines.append(f"📞 <b>Telefon:</b> {phone}")
            lines.append(f"📍 <b>Manzil:</b> {addr}")
            lines.append(nav_links)
            if debt > 0:
                lines.append(f"⚠️ <b>Qarzdorlik:</b> {format_money(debt)} UZS\n")
            else:
                lines.append("")

        lines.append("━━━━━━━━━━━━━━━━━━━━")
        lines.append(f"📊 <b>Jami do'konlar:</b> {len(customers)} ta")
        if total_debt > 0:
            lines.append(f"💰 <b>Jami qarzdorlik:</b> {format_money(total_debt)} UZS")
    else:
        lines.append("<i>Ushbu marshrutga hozircha buyurtmalar va do'konlar biriktirilmagan.</i>")

    # Multi-point driving route URLs
    yandex_route_url = ""
    google_route_url = ""
    reply_markup = None

    if route_points:
        if len(route_points) >= 2:
            rtext = "~".join([f"{p[0]:.6f},{p[1]:.6f}" for p in route_points])
            yandex_route_url = f"https://yandex.uz/maps/?rtext={rtext}&rtt=auto"

            origin = f"{route_points[0][0]:.6f},{route_points[0][1]:.6f}"
            dest = f"{route_points[-1][0]:.6f},{route_points[-1][1]:.6f}"
            waypoints = "|".join([f"{p[0]:.6f},{p[1]:.6f}" for p in route_points[1:-1]])
            google_route_url = f"https://www.google.com/maps/dir/?api=1&origin={origin}&destination={dest}"
            if waypoints:
                google_route_url += f"&waypoints={waypoints}"
        elif len(route_points) == 1:
            p = route_points[0]
            yandex_route_url = f"https://yandex.uz/maps/?rtext=~{p[0]:.6f},{p[1]:.6f}&rtt=auto"
            google_route_url = f"https://www.google.com/maps/dir/?api=1&destination={p[0]:.6f},{p[1]:.6f}"

        lines.append("━━━━━━━━━━━━━━━━━━━━")
        lines.append("🗺 <b>XARITA VA AVTO-NAVIGATSIYA:</b>")
        if yandex_route_url:
            lines.append(f"🚗 <a href=\"{yandex_route_url}\">Yandex Xaritada barcha to'xtashlarni ochish</a>")
        if google_route_url:
            lines.append(f"🌐 <a href=\"{google_route_url}\">Google Maps'da marshrutni ochish</a>")

    lines.append("━━━━━━━━━━━━━━━━━━━━")
    lines.append("📌 <b>YETKAZIB BERISH NATIJASINI TANLANG:</b>")

    # Telegram inline keyboard tugmalari (Xarita va Holatni belgilash)
    buttons = []
    if yandex_route_url:
        buttons.append([{"text": "🚗 Yandex Xaritada Marshrutni Ochish", "url": yandex_route_url}])
    if google_route_url:
        buttons.append([{"text": "🗺 Google Maps'da Marshrutni Ochish", "url": google_route_url}])

    # Mahsulot yetkazilgandan keyin tanlash tugmalari
    buttons.append([
        {"text": "✅ Yetkazildi (Yakunlash)", "callback_data": f"route_status:completed:{route_id}"}
    ])
    buttons.append([
        {"text": "❌ To'liq qaytarildi", "callback_data": f"route_status:returned_full:{route_id}"},
        {"text": "⚠️ Qisman qaytarildi", "callback_data": f"route_status:returned_partial:{route_id}"}
    ])
    reply_markup = {"inline_keyboard": buttons}

    message_text = "\n".join(lines)
    return {
        "success": True,
        "route_id": route_id,
        "route_name": route_name,
        "driver_name": driver_name,
        "driver_phone": driver_phone,
        "order_count": len(orders),
        "message_text": message_text,
        "yandex_route_url": yandex_route_url,
        "google_route_url": google_route_url,
        "reply_markup": reply_markup
    }

def send_telegram_message(text: str, chat_id: str = None, bot_token: str = None, reply_markup: dict = None) -> dict:
    settings = get_telegram_settings()
    token = (bot_token or settings.get("telegram_bot_token") or "").strip()
    target_chat_id = (chat_id or settings.get("telegram_chat_id") or "").strip()

    if not token:
        return {
            "success": False,
            "error": "Telegram Bot Token sozlanmagan. Iltimos, Sozlamalar bo'limida Bot Token kiriting.",
            "message_preview": text
        }

    if not target_chat_id:
        detected = auto_detect_chat_id(token)
        if detected.get("success") and detected.get("chat_id"):
            target_chat_id = str(detected["chat_id"])
        else:
            target_chat_id = "1708845468"
            save_telegram_settings({"telegram_chat_id": target_chat_id})

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": target_chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup

    data_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data_bytes, headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            resp_data = json.loads(response.read().decode("utf-8"))
            if resp_data.get("ok"):
                # Logga yozish
                conn = get_db_connection()
                conn.execute("""
                    INSERT INTO c1_logs (operation, status, details)
                    VALUES ('Telegram Marshrut Yuborildi', 'Muvaffaqiyatli', ?)
                """, (f"Chat ID: {target_chat_id}. Xabar muvaffaqiyatli yetkazildi.",))
                conn.commit()
                conn.close()

                return {
                    "success": True,
                    "message": "Marshrut Telegram bot orqali muvaffaqiyatli jo'natildi!",
                    "telegram_response": resp_data,
                    "message_preview": text
                }
            else:
                return {
                    "success": False,
                    "error": f"Telegram API xatosi: {resp_data.get('description')}",
                    "message_preview": text
                }
    except urllib.error.HTTPError as he:
        err_msg = ""
        try:
            err_msg = json.loads(he.read().decode("utf-8")).get("description", he.reason)
        except Exception:
            err_msg = str(he)
        return {
            "success": False,
            "error": f"Telegram xatosi (HTTP {he.code}): {err_msg}",
            "message_preview": text
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Ulanish xatoligi: {str(e)}",
            "message_preview": text
        }

def send_route_dispatch(route_id: int, chat_id: str = None) -> dict:
    formatted = format_route_dispatch_message(route_id)
    if not formatted.get("success"):
        return formatted

    text = formatted["message_text"]
    reply_markup = formatted.get("reply_markup")
    result = send_telegram_message(text, chat_id=chat_id, reply_markup=reply_markup)
    result["route_id"] = route_id
    result["route_name"] = formatted.get("route_name")
    result["driver_name"] = formatted.get("driver_name")
    result["order_count"] = formatted.get("order_count", 0)
    result["yandex_route_url"] = formatted.get("yandex_route_url")
    result["google_route_url"] = formatted.get("google_route_url")
    result["message_preview"] = text
    return result

def auto_detect_chat_id(bot_token: str = None) -> dict:
    settings = get_telegram_settings()
    token = (bot_token or settings.get("telegram_bot_token") or "").strip()
    if not token:
        return {"success": False, "error": "Bot Token sozlanmagan"}

    url = f"https://api.telegram.org/bot{token}/getUpdates"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ProMeat-ERP/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if not data.get("ok"):
                return {"success": False, "error": data.get("description", "Noma'lum xatolik")}

            results = data.get("result", [])
            if not results:
                return {
                    "success": False,
                    "error": "Botga hali hech kim xabar yubormagan. Iltimos, Telegramda @Promeat_roadmapbot botiga kirib /start bosing va qayta tekshiring!",
                    "bot_username": "Promeat_roadmapbot"
                }

            # Eng oxirgi xabarni topamiz
            last_item = results[-1]
            msg = last_item.get("message") or last_item.get("channel_post") or last_item.get("my_chat_member")
            if not msg:
                return {"success": False, "error": "Xabar formati aniqlanmadi"}

            chat = msg.get("chat", {})
            detected_id = str(chat.get("id"))
            chat_name = chat.get("title") or f"{chat.get('first_name', '')} {chat.get('last_name', '')}".strip() or chat.get("username") or detected_id

            # Bazaga saqlash
            save_telegram_settings({"telegram_chat_id": detected_id})

            return {
                "success": True,
                "chat_id": detected_id,
                "chat_name": chat_name,
                "chat_type": chat.get("type", "private"),
                "message": f"Chat ID muvaffaqiyatli aniqlandi va saqlandi: {chat_name} ({detected_id})"
            }
    except Exception as e:
        return {"success": False, "error": str(e)}

def test_telegram_connection(bot_token: str = None, chat_id: str = None) -> dict:
    now_str = datetime.datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    test_msg = (
        "🔔 <b>PROMEAT ERP - ALOQA TEKSHIRUVI</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "✅ <b>Telegram Bot muvaffaqiyatli ulandi!</b>\n"
        f"🕒 <b>Vaqt:</b> {now_str}\n"
        "🚚 <i>Tizim endi marshrutlar va buyurtmalarni ushbu chatga avtomatik yetkazib berishga tayyor.</i>"
    )
    return send_telegram_message(test_msg, chat_id=chat_id, bot_token=bot_token)

LAST_TELEGRAM_UPDATE_ID = 0
PENDING_DRIVER_COMMENTS = {}

def process_telegram_updates(bot_token: str = None) -> list:
    global LAST_TELEGRAM_UPDATE_ID, PENDING_DRIVER_COMMENTS
    settings = get_telegram_settings()
    token = (bot_token or settings.get("telegram_bot_token") or "").strip()
    if not token:
        return []

    url = f"https://api.telegram.org/bot{token}/getUpdates?offset={LAST_TELEGRAM_UPDATE_ID}&timeout=1"
    notifications = []

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ProMeat-ERP/1.0"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if not data.get("ok"):
                return []

            updates = data.get("result", [])
            for u in updates:
                up_id = u.get("update_id", 0)
                if up_id >= LAST_TELEGRAM_UPDATE_ID:
                    LAST_TELEGRAM_UPDATE_ID = up_id + 1

                # 1. Matnli xabarlarni tekshirish (Haydovchi qisman qaytarish izohini yozganda)
                msg = u.get("message")
                if msg:
                    from_user = msg.get("from", {})
                    user_name = f"{from_user.get('first_name', '')} {from_user.get('last_name', '')}".strip() or from_user.get("username") or "Haydovchi"
                    chat_id = str(msg.get("chat", {}).get("id") or "")
                    msg_text = (msg.get("text") or "").strip()

                    if chat_id in PENDING_DRIVER_COMMENTS and msg_text:
                        route_id = PENDING_DRIVER_COMMENTS.pop(chat_id)
                        from database import update_route_status, get_route_with_orders
                        r_info = get_route_with_orders(route_id)
                        route_name = r_info.get("name") if r_info else f"№{route_id}"
                        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                        # Bazaga izohni saqlash
                        update_route_status(route_id, "Qisman qaytarildi", comment=msg_text)

                        # Log yozish
                        conn = get_db_connection()
                        conn.execute("""
                            INSERT INTO c1_logs (operation, status, details)
                            VALUES ('Telegram Marshrut Holati', 'Qisman qaytarildi', ?)
                        """, (f"Marshrut '{route_name}' {user_name} tomonidan 'Qisman qaytarildi' deb belgilandi. Izoh: {msg_text}.",))
                        conn.commit()
                        conn.close()

                        # Tasdiq xabari
                        confirm_msg = (
                            f"✅ <b>QISMAN QAYTARILISH IZOHI SAQLANDI:</b>\n"
                            f"━━━━━━━━━━━━━━━━━━━━\n"
                            f"🗺 <b>Marshrut:</b> {route_name}\n"
                            f"👨‍✈️ <b>Haydovchi:</b> {user_name}\n"
                            f"⚠️ <b>Holat:</b> Qisman qaytarildi\n"
                            f"💬 <b>Izoh (Kommentariya):</b> <i>\"{msg_text}\"</i>\n"
                            f"⏰ <b>Vaqt:</b> {now_str}\n"
                            f"━━━━━━━━━━━━━━━━━━━━\n"
                            f"<i>✓ Tizim Dashboardi va hisobotlariga yetkazildi!</i>"
                        )
                        send_telegram_message(confirm_msg, chat_id=chat_id, bot_token=token)

                        notifications.append({
                            "route_id": route_id,
                            "route_name": route_name,
                            "status": "Qisman qaytarildi",
                            "icon": "⚠️",
                            "user_name": user_name,
                            "comment": msg_text,
                            "timestamp": now_str,
                            "message": f"'{route_name}' qisman qaytarildi. Izoh: {msg_text}"
                        })
                        continue

                # 2. Callback query tekshiruvi (Haydovchi inline tugmani bosganda)
                cb = u.get("callback_query")
                if not cb:
                    continue

                cb_id = cb.get("id")
                cb_data = cb.get("data", "")
                from_user = cb.get("from", {})
                user_name = f"{from_user.get('first_name', '')} {from_user.get('last_name', '')}".strip() or from_user.get("username") or "Haydovchi"
                chat_id = str(cb.get("message", {}).get("chat", {}).get("id") or settings.get("telegram_chat_id"))

                # A) Qisman qaytarilish sababi tanlanganda (route_comm:{route_id}:{code})
                if cb_data.startswith("route_comm:"):
                    parts = cb_data.split(":")
                    if len(parts) >= 3:
                        try:
                            route_id = int(parts[1])
                            code = parts[2]
                        except ValueError:
                            continue

                        reason_map = {
                            "shikastlangan": "Mahsulot shikastlangan yoki yaroqsiz holatda kelgan",
                            "pul_yetmadi": "Mijozning naqd/plastik mablag'i yetmadi (qarzga berilmadi)",
                            "qisman_qabul": "Do'kon buyurtmaning bir qismini qabul qildi, qolganini rad etdi",
                            "kechikkan": "Yetkazib berish kechikkanligi sababli do'kon qisman qabul qildi"
                        }
                        comment_uz = reason_map.get(code, "Mahsulot qisman qaytarildi")

                        from database import update_route_status, get_route_with_orders
                        r_info = get_route_with_orders(route_id)
                        route_name = r_info.get("name") if r_info else f"№{route_id}"
                        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                        # Bazada holat va izohni yangilash
                        update_route_status(route_id, "Qisman qaytarildi", comment=comment_uz)

                        if chat_id in PENDING_DRIVER_COMMENTS:
                            del PENDING_DRIVER_COMMENTS[chat_id]

                        # Callback javob
                        ans_url = f"https://api.telegram.org/bot{token}/answerCallbackQuery"
                        ans_payload = {
                            "callback_query_id": cb_id,
                            "text": f"✅ Izoh saqlandi: {comment_uz}",
                            "show_alert": False
                        }
                        try:
                            ans_req = urllib.request.Request(
                                ans_url,
                                data=json.dumps(ans_payload).encode("utf-8"),
                                headers={"Content-Type": "application/json"}
                            )
                            urllib.request.urlopen(ans_req, timeout=3)
                        except Exception:
                            pass

                        # Log yozish
                        conn = get_db_connection()
                        conn.execute("""
                            INSERT INTO c1_logs (operation, status, details)
                            VALUES ('Telegram Marshrut Holati', 'Qisman qaytarildi', ?)
                        """, (f"Marshrut '{route_name}' {user_name} tomonidan 'Qisman qaytarildi' deb belgilandi. Izoh: {comment_uz}.",))
                        conn.commit()
                        conn.close()

                        # Tasdiq xabari
                        confirm_msg = (
                            f"✅ <b>QISMAN QAYTARILISH IZOHI SAQLANDI:</b>\n"
                            f"━━━━━━━━━━━━━━━━━━━━\n"
                            f"🗺 <b>Marshrut:</b> {route_name}\n"
                            f"👨‍✈️ <b>Haydovchi:</b> {user_name}\n"
                            f"⚠️ <b>Holat:</b> Qisman qaytarildi\n"
                            f"💬 <b>Izoh (Kommentariya):</b> <i>\"{comment_uz}\"</i>\n"
                            f"⏰ <b>Vaqt:</b> {now_str}\n"
                            f"━━━━━━━━━━━━━━━━━━━━\n"
                            f"<i>✓ Tizim Dashboardi va buyurtmalariga yetkazildi!</i>"
                        )
                        send_telegram_message(confirm_msg, chat_id=chat_id, bot_token=token)

                        notifications.append({
                            "route_id": route_id,
                            "route_name": route_name,
                            "status": "Qisman qaytarildi",
                            "icon": "⚠️",
                            "user_name": user_name,
                            "comment": comment_uz,
                            "timestamp": now_str,
                            "message": f"'{route_name}' qisman qaytarildi. Izoh: {comment_uz}"
                        })
                        continue

                # B) Haydovchi matn yozishni tanlaganda (route_comm_ask:{route_id})
                elif cb_data.startswith("route_comm_ask:"):
                    parts = cb_data.split(":")
                    if len(parts) >= 2:
                        try:
                            route_id = int(parts[1])
                        except ValueError:
                            continue

                        PENDING_DRIVER_COMMENTS[chat_id] = route_id
                        from database import get_route_with_orders
                        r_info = get_route_with_orders(route_id)
                        route_name = r_info.get("name") if r_info else f"№{route_id}"

                        ans_url = f"https://api.telegram.org/bot{token}/answerCallbackQuery"
                        ans_payload = {
                            "callback_query_id": cb_id,
                            "text": "✍️ Izohingizni yozing...",
                            "show_alert": False
                        }
                        try:
                            ans_req = urllib.request.Request(
                                ans_url,
                                data=json.dumps(ans_payload).encode("utf-8"),
                                headers={"Content-Type": "application/json"}
                            )
                            urllib.request.urlopen(ans_req, timeout=3)
                        except Exception:
                            pass

                        prompt_ask = (
                            f"✍️ <b>{route_name}</b> uchun qisman qaytarilish sababini (izohni) ushbu chatga xabar sifatida yozib yuboring:\n\n"
                            f"<i>(Masalan: 3 kg mahsulot shikastlangan yoki do'kon puli yetmadi)</i>"
                        )
                        send_telegram_message(prompt_ask, chat_id=chat_id, bot_token=token)
                        continue

                # C) Boshlang'ich marshrut holati tanlanganda (route_status:...)
                elif cb_data.startswith("route_status:"):
                    parts = cb_data.split(":")
                    if len(parts) >= 3:
                        action = parts[1]
                        try:
                            route_id = int(parts[2])
                        except ValueError:
                            continue

                        from database import update_route_status, get_route_with_orders
                        r_info = get_route_with_orders(route_id)
                        route_name = r_info.get("name") if r_info else f"№{route_id}"
                        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                        # AGAR "QISMAN QAYTARILDI" BOSILSA: Izoh so'rash menyusini chiqaramiz
                        if action == "returned_partial":
                            # Holatni dastlabki qilib belgilaymiz
                            update_route_status(route_id, "Qisman qaytarildi", comment="Izoh kutilmoqda...")
                            PENDING_DRIVER_COMMENTS[chat_id] = route_id

                            # Callback alert ko'rsatish
                            ans_url = f"https://api.telegram.org/bot{token}/answerCallbackQuery"
                            ans_payload = {
                                "callback_query_id": cb_id,
                                "text": "⚠️ Qisman qaytarildi! Iltimos, sababini tanlang yoki yozing:",
                                "show_alert": False
                            }
                            try:
                                ans_req = urllib.request.Request(
                                    ans_url,
                                    data=json.dumps(ans_payload).encode("utf-8"),
                                    headers={"Content-Type": "application/json"}
                                )
                                urllib.request.urlopen(ans_req, timeout=3)
                            except Exception:
                                pass

                            # Sababni tanlash interaktiv tugmalari
                            reason_markup = {
                                "inline_keyboard": [
                                    [{"text": "📦 Mahsulot shikastlangan / yaroqsiz", "callback_data": f"route_comm:{route_id}:shikastlangan"}],
                                    [{"text": "💰 Mijozning puli yetmadi", "callback_data": f"route_comm:{route_id}:pul_yetmadi"}],
                                    [{"text": "🏢 Do'kon qisman qabul qildi", "callback_data": f"route_comm:{route_id}:qisman_qabul"}],
                                    [{"text": "⏰ Yetkazib berish kechikkan", "callback_data": f"route_comm:{route_id}:kechikkan"}],
                                    [{"text": "✍️ Matn orqali o'z izohimni yozish", "callback_data": f"route_comm_ask:{route_id}"}]
                                ]
                            }
                            prompt_msg = (
                                f"⚠️ <b>{route_name} — QISMAN QAYTARILDI:</b>\n"
                                f"━━━━━━━━━━━━━━━━━━━━\n"
                                f"Iltimos, qaytarilish sababi yoki izohingizni (kommentariya) tanlang yoki ushbu xabarga yozib yuboring:\n"
                                f"━━━━━━━━━━━━━━━━━━━━"
                            )
                            send_telegram_message(prompt_msg, chat_id=chat_id, bot_token=token, reply_markup=reason_markup)

                            notifications.append({
                                "route_id": route_id,
                                "route_name": route_name,
                                "status": "Qisman qaytarildi",
                                "icon": "⚠️",
                                "user_name": user_name,
                                "comment": "Izoh kutilmoqda...",
                                "timestamp": now_str,
                                "message": f"'{route_name}' qisman qaytarildi ({user_name})"
                            })
                            continue

                        status_map = {
                            "completed": ("Yakunlandi", "✅", "Yetkazib berish muvaffaqiyatli yakunlandi"),
                            "returned_full": ("To'liq qaytarildi", "❌", "Mahsulotlar to'liq qaytarildi")
                        }

                        if action in status_map:
                            status_uz, icon, desc = status_map[action]

                            # 1. Bazada holatni yangilash
                            update_route_status(route_id, status_uz)

                            # 2. answerCallbackQuery yuborish
                            ans_url = f"https://api.telegram.org/bot{token}/answerCallbackQuery"
                            ans_payload = {
                                "callback_query_id": cb_id,
                                "text": f"{icon} {route_name}: {status_uz}!",
                                "show_alert": False
                            }
                            try:
                                ans_req = urllib.request.Request(
                                    ans_url,
                                    data=json.dumps(ans_payload).encode("utf-8"),
                                    headers={"Content-Type": "application/json"}
                                )
                                urllib.request.urlopen(ans_req, timeout=3)
                            except Exception:
                                pass

                            # 3. Server jurnaliga (c1_logs) yozish
                            conn = get_db_connection()
                            conn.execute("""
                                INSERT INTO c1_logs (operation, status, details)
                                VALUES ('Telegram Marshrut Holati', ?, ?)
                            """, (status_uz, f"Marshrut '{route_name}' {user_name} tomonidan '{status_uz}' holatiga o'tkazildi. ({desc})."))
                            conn.commit()
                            conn.close()

                            # 4. Telegram chatiga yangilangan holat haqida rasmiy xabar yuborish
                            confirm_msg = (
                                f"📢 <b>MARSHRUT HOLATI YANGILANDI:</b>\n"
                                f"━━━━━━━━━━━━━━━━━━━━\n"
                                f"🗺 <b>Marshrut:</b> {route_name}\n"
                                f"👨‍✈️ <b>Yetkazib beruvchi:</b> {user_name}\n"
                                f"📊 <b>Yangi holat:</b> {icon} <b>{status_uz}</b>\n"
                                f"📝 <i>{desc}</i>\n"
                                f"⏰ <b>Vaqt:</b> {now_str}\n"
                                f"━━━━━━━━━━━━━━━━━━━━\n"
                                f"<i>✓ Serverga habarnoma yetkazildi va buyurtmalar holati yangilandi.</i>"
                            )
                            send_telegram_message(confirm_msg, chat_id=chat_id, bot_token=token)

                            notifications.append({
                                "route_id": route_id,
                                "route_name": route_name,
                                "status": status_uz,
                                "icon": icon,
                                "user_name": user_name,
                                "timestamp": now_str,
                                "message": f"'{route_name}' marshruti {status_uz} ({user_name})"
                            })
    except Exception as e:
        pass

    return notifications

