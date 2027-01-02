"""MALTERA BLACKLIST Telegram observer and alert delivery worker."""
import asyncio
import logging
import os
import re

import aiohttp
from aiohttp import web
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiogram import Bot, Dispatcher, F
from aiogram.enums import ChatType
from aiogram.filters import CommandStart
from aiogram.types import Message, ChatMemberUpdated, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("blacklist-bot")
API_URL = (os.getenv("API_URL") or os.getenv("API_HOST") or "http://api:8000").rstrip("/")
if "://" not in API_URL:
    API_URL = "http://" + API_URL
INTERNAL_SECRET = os.getenv("BOT_INTERNAL_SECRET", "")


async def main() -> None:
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise RuntimeError("BOT_TOKEN is not configured")
    if not INTERNAL_SECRET:
        raise RuntimeError("BOT_INTERNAL_SECRET is not configured")
    bot = Bot(token=token)
    dp = Dispatcher()
    timeout = aiohttp.ClientTimeout(total=12)
    session = aiohttp.ClientSession(timeout=timeout, headers={"X-Internal-Secret": INTERNAL_SECRET})

    async def api(method: str, path: str, **kwargs):
        async with session.request(method, f"{API_URL}{path}", **kwargs) as response:
            if response.status >= 400:
                body = await response.text()
                raise RuntimeError(f"API {response.status}: {body[:300]}")
            return await response.json()

    bot_identity = await bot.get_me()
    try:
        api_identity = await api("GET", "/internal/bot-identity")
    except RuntimeError as exc:
        if "API 404:" in str(exc):
            log.warning("API bot-identity check is not deployed yet; identity will be checked after the API update")
        else:
            raise
    else:
        api_bot_id = api_identity.get("telegram_bot_id")
        if api_bot_id != bot_identity.id:
            raise RuntimeError("BOT_TOKEN mismatch: Telegram bot identities differ between API and bot services")
        log.info("API and bot credentials match (Telegram bot ID %s)", bot_identity.id)

    async def register_chat(chat):
        if chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
            return
        await api("POST", "/internal/communities", params={"chat_id": chat.id, "title": chat.title or "Telegram community", "username": chat.username})

    async def sync_chat_admins(chat_id: int):
        admins = await bot.get_chat_administrators(chat_id)
        members = [
            {"user_id": admin.user.id,
             "is_admin": admin.status == "administrator",
             "is_owner": admin.status == "creator"}
            for admin in admins if not admin.user.is_bot
        ]
        await api("POST", "/internal/community-admins/sync",
            json={"chat_id": chat_id, "members": members})

    try:
        registered = await api("GET", "/internal/communities/registered")
        for community in registered:
            try:
                await sync_chat_admins(int(community["chat_id"]))
            except Exception:
                log.warning("Could not refresh Telegram owner/admin roles for a registered community")
    except Exception:
        log.exception("Could not refresh registered community roles at startup")

    async def observe(message: Message, source: str):
        if not message.from_user or message.from_user.is_bot or message.chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
            return
        await register_chat(message.chat)
        await api("POST", "/internal/observations", json={"chat_id": message.chat.id, "title": message.chat.title or "Telegram community",
            "username": message.chat.username, "user_id": message.from_user.id, "user_username": message.from_user.username, "source": source})

    @dp.message(CommandStart())
    async def start(message: Message):
        webapp_url = os.getenv("WEBAPP_URL", "")
        keyboard = None
        if webapp_url.startswith("https://"):
            keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🕯 Переступить порог Склепа", web_app=WebAppInfo(url=webapp_url))]])
        await message.answer(
            "☠️ MALTERA BLACKLIST · СКЛЕП МАЛЬТЕРЫ\n\n"
            "Добро пожаловать в Склеп.\n"
            "Здесь собраны подтверждённые записи о случаях мошенничества в Telegram, "
            "а каждое свидетельство проходит проверку хранителями. Непроверенные обвинения "
            "не попадают в открытую летопись.\n\n"
            "Открой приложение, чтобы проверить аккаунт, изучить подтверждённые записи, "
            "подать свидетельство или оспорить существующую запись.\n\n"
            "Помни: запись относится к Telegram-аккаунту, а не к установленной личности. "
            "Отсутствие совпадения не гарантирует безопасность.",
            reply_markup=keyboard,
            disable_web_page_preview=True,
        )

    @dp.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}))
    async def track_message(message: Message):
        try:
            await observe(message, "group_message")
        except Exception:
            log.exception("Could not record group observation")

    @dp.my_chat_member()
    async def bot_added(event: ChatMemberUpdated):
        try:
            await register_chat(event.chat)
            if event.new_chat_member.status in {"left", "kicked"}:
                await api("POST", "/internal/communities/deactivate", params={"chat_id": event.chat.id})
            else:
                await api("POST", "/internal/communities/reconnected", params={"chat_id": event.chat.id})
                await sync_chat_admins(event.chat.id)
        except Exception:
            log.exception("Could not register bot community status")

    @dp.chat_member()
    async def track_member(event: ChatMemberUpdated):
        try:
            await register_chat(event.chat)
            user = event.new_chat_member.user
            if not user.is_bot:
                await api("POST", "/internal/observations", json={"chat_id": event.chat.id, "title": event.chat.title or "Telegram community",
                    "username": event.chat.username, "user_id": user.id, "user_username": user.username, "source": "chat_member_update"})
                member_status = event.new_chat_member.status
                await api("POST", "/internal/community-admins", params={"chat_id": event.chat.id, "user_id": user.id,
                    "is_admin": member_status == "administrator", "is_owner": member_status == "creator"})
                if event.old_chat_member.status in {"left", "kicked"} and member_status in {"member", "administrator", "creator"}:
                    await api("GET", f"/internal/account/{user.id}", params={"chat_id": event.chat.id})
        except Exception:
            log.exception("Could not process chat member update")

    async def delivery_worker():
        while True:
            try:
                result = await api("GET", "/internal/alerts/next")
                item = result.get("item")
                if not item:
                    await asyncio.sleep(2)
                    continue
                if item["event_type"].startswith("approved"):
                    text = (f"☠️ СКЛЕП МАЛЬТЕРЫ · ПОДТВЕРЖДЁННАЯ ЗАПИСЬ\n\nТень Telegram ID: {item['telegram_id']}\n"
                            f"Глава архива: {item['category']}\nНомер летописи: {item['reference']}\nСвидетельство: {item['summary']}\n\n"
                            "Запись относится к Telegram-аккаунту, а не к установленной личности. Изучите обстоятельства прежде, чем делать выводы.")
                elif item["event_type"].startswith("upheld"):
                    text = (f"🕯 СКЛЕП МАЛЬТЕРЫ · ИТОГ ПОВТОРНОЙ ПРОВЕРКИ\n\n"
                            f"Обращение об оспаривании летописи {item['reference']} по аккаунту ID {item['telegram_id']} рассмотрено.\n"
                            "Хранители Склепа проверили свидетельства и оставили первоначальное решение в силе.")
                elif item["event_type"].startswith("disputed"):
                    text = (f"🕯 СКЛЕП МАЛЬТЕРЫ · ЗАПИСЬ ОСПАРИВАЕТСЯ\n\n"
                            f"В Склеп поступило обращение об оспаривании записи {item['reference']} по аккаунту ID {item['telegram_id']}.\n"
                            "До завершения повторной проверки запись не считается окончательным выводом.")
                else:
                    text = f"🕯 СКЛЕП МАЛЬТЕРЫ · ЗАПИСЬ ОТОЗВАНА\n\nЗапись {item['reference']} по аккаунту ID {item['telegram_id']} отозвана хранителями. Предыдущее предупреждение больше не действует."
                try:
                    sent = await bot.send_message(item["chat_id"], text, disable_web_page_preview=True)
                except Exception as exc:
                    try:
                        result = await api("POST", f"/internal/alerts/{item['id']}/result",
                            params={"success": False, "error": str(exc)[:500]})
                    except Exception:
                        log.exception("Could not acknowledge failed Telegram delivery %s", item["id"])
                        continue
                    if result.get("state") == "failed":
                        alert_ids = {int(value.strip()) for value in os.getenv("OPS_ALERT_CHAT_IDS", "").split(",") if value.strip().isdigit()}
                        notice = (f"🕯 СКЛЕП МАЛЬТЕРЫ · ПОСЛАНИЕ НЕ ДОСТАВЛЕНО\n"
                                  f"Номер летописи: {item.get('reference', 'unknown')}\n"
                                  f"Зал сообщества: {item.get('chat_id', 'unknown')}\n"
                                  f"Причина сбоя: {str(exc)[:300]}")
                        for admin_id in alert_ids:
                            try:
                                await bot.send_message(admin_id, notice, disable_web_page_preview=True)
                            except Exception:
                                log.exception("Could not notify operations contact %s", admin_id)
                else:
                    try:
                        await api("POST", f"/internal/alerts/{item['id']}/result",
                            params={"success": True, "message_id": sent.message_id})
                    except Exception:
                        # The Telegram message is already sent. Do not report it as a
                        # failed send: doing so would create a fast duplicate retry.
                        # The lease will expire and the delivery will be retried later.
                        log.exception("Telegram message sent but delivery acknowledgement failed: %s", item["id"])
            except Exception:
                log.exception("Alert worker failure")
                await asyncio.sleep(5)

    worker = asyncio.create_task(delivery_worker())
    mode = os.getenv("BOT_MODE", "polling").lower()
    try:
        if mode == "webhook":
            base_url = os.getenv("WEBHOOK_BASE_URL", "").rstrip("/")
            if not base_url:
                hostname = os.getenv("WEBHOOK_HOSTNAME", "").strip()
                base_url = ("https://" + hostname).rstrip("/") if hostname else ""
            webhook_path = os.getenv("WEBHOOK_PATH", "/telegram/webhook")
            webhook_secret = os.getenv("WEBHOOK_SECRET", "")
            webhook_secret = webhook_secret.translate(str.maketrans({"+": "-", "/": "_"})).rstrip("=")
            host = os.getenv("WEBHOOK_HOST", "0.0.0.0")
            port = int(os.getenv("WEBHOOK_PORT", "8081"))
            if not base_url.startswith("https://"):
                raise RuntimeError("WEBHOOK_BASE_URL must be a public HTTPS URL")
            if not webhook_path.startswith("/") or not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", webhook_secret):
                raise RuntimeError("WEBHOOK_PATH must start with / and WEBHOOK_SECRET must use Telegram-safe characters")
            await bot.set_webhook(
                url=base_url + webhook_path,
                secret_token=webhook_secret,
                allowed_updates=dp.resolve_used_update_types(),
                drop_pending_updates=False,
            )
            app = web.Application(client_max_size=2 * 1024 * 1024)
            async def healthz(_request):
                return web.json_response({"status": "ok", "service": "blacklist-telegram-bot"})
            app.router.add_get("/", healthz)
            app.router.add_get("/healthz", healthz)
            handler = SimpleRequestHandler(dispatcher=dp, bot=bot, secret_token=webhook_secret)
            handler.register(app, path=webhook_path)
            setup_application(app, dp, bot=bot)
            runner = web.AppRunner(app)
            await runner.setup()
            site = web.TCPSite(runner, host=host, port=port)
            await site.start()
            log.info("Telegram webhook listening on %s:%s at %s", host, port, webhook_path)
            try:
                await asyncio.Event().wait()
            finally:
                await runner.cleanup()
                await bot.delete_webhook(drop_pending_updates=False)
        elif mode == "polling":
            await bot.delete_webhook(drop_pending_updates=False)
            await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
        else:
            raise RuntimeError("BOT_MODE must be either polling or webhook")
    finally:
        worker.cancel()
        await asyncio.gather(worker, return_exceptions=True)
        await session.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
