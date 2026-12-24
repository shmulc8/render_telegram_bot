import asyncio
import os
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

import httpx
from telegram.ext import ApplicationBuilder


class WebhookTest(IsolatedAsyncioTestCase):
    async def test_health_and_telegram_update(self):
        with patch.dict(os.environ, BOT_TOKEN="1234:offline",
                        RENDER_EXTERNAL_URL="https://example.invalid"):
            import async_bot

        # Keep the real ASGI routes and Telegram parser, without contacting Telegram.
        with patch.object(ApplicationBuilder, "build") as build, \
                patch.object(async_bot.uvicorn, "Server") as server:
            app = build.return_value
            app.bot.set_webhook = AsyncMock()
            app.start = AsyncMock()
            app.stop = AsyncMock()
            app.update_queue = asyncio.Queue()
            server.return_value.serve = AsyncMock()
            await async_bot.main()

        app.bot.set_webhook.assert_awaited_once_with(url="https://example.invalid/telegram")
        transport = httpx.ASGITransport(app=server.call_args.args[0].app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            health = await client.get("/healthcheck")
            self.assertEqual(health.status_code, 200)
            self.assertEqual(health.text, "Bot is running!")
            self.assertEqual((await client.get("/telegram")).status_code, 405)
            response = await client.post("/telegram", json={"update_id": 123})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(app.update_queue.get_nowait().update_id, 123)
