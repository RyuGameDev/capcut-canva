import asyncio
import logging
from typing import Dict
from telegram import Bot

logger = logging.getLogger(__name__)

class PendingPrompt:
    def __init__(self, future: asyncio.Future, prompt_type: str):
        self.future = future
        self.prompt_type = prompt_type

class PromptManager:
    """
    Manajer antrean input manual pengguna (OTP / Link Reset).
    Menghubungkan proses otomasi browser yang sedang berjalan dengan interaksi chat Telegram.
    """
    def __init__(self):
        self._pending: Dict[int, PendingPrompt] = {}

    def has_pending(self, user_id: int) -> bool:
        """Memeriksa apakah user sedang ditunggu respon inputnya."""
        return user_id in self._pending and not self._pending[user_id].future.done()

    def resolve_prompt(self, user_id: int, value: str) -> bool:
        """Memasukkan respon user ke future yang sedang menunggu."""
        if user_id in self._pending:
            item = self._pending[user_id]
            if not item.future.done():
                item.future.set_result(value)
                return True
        return False

    async def ask_user(
        self,
        bot: Bot,
        chat_id: int,
        prompt_type: str,
        prompt_text: str,
        timeout_sec: int = 180,
    ) -> str:
        """
        Mengirim pesan instruksi ke user Telegram dan menunggu respon balasan teks dari user.
        Batas waktu default: 180 detik (3 menit).
        """
        loop = asyncio.get_running_loop()
        future = loop.create_future()
        self._pending[chat_id] = PendingPrompt(future, prompt_type)

        try:
            await bot.send_message(
                chat_id=chat_id,
                text=prompt_text,
                parse_mode="Markdown",
            )
            logger.info(f"[PromptManager] Menunggu input user {chat_id} untuk tipe: {prompt_type} (Timeout: {timeout_sec}s)")
            val = await asyncio.wait_for(future, timeout=timeout_sec)
            logger.info(f"[PromptManager] Respon diterima dari user {chat_id} untuk tipe: {prompt_type}")
            return val.strip()
        except asyncio.TimeoutError:
            logger.warning(f"[PromptManager] Waktu input habis ({timeout_sec}s) untuk user {chat_id} ({prompt_type})")
            raise Exception(f"Waktu habis ({timeout_sec} detik) menunggu respon input ({prompt_type}) dari Anda.")
        finally:
            self._pending.pop(chat_id, None)

prompt_manager = PromptManager()
