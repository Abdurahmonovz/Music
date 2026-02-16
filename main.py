import asyncio
import os
import tempfile
from pathlib import Path
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, FSInputFile
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv

from acrcloud import identify_file, parse_best_match, format_music_info
from providers import itunes_preview, youtube_search_url, spotify_search_url, deezer_search_url

# Loglashni sozlash
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# .env faylni yuklash
load_dotenv()

# Environment o'zgaruvchilarni olish
BOT_TOKEN = os.getenv("BOT_TOKEN")
ACR_HOST = os.getenv("ACR_HOST")
ACR_KEY = os.getenv("ACR_KEY")
ACR_SECRET = os.getenv("ACR_SECRET")
IG_USERNAME = os.getenv("IG_USERNAME", "virtual_kino")
IG_BOT = os.getenv("IG_BOT", "VirtualKino_bot")

# Tekshirish
if not BOT_TOKEN:
    raise RuntimeError("❌ BOT_TOKEN yo'q. .env faylga yoki Railway Variables ga qo'ying.")
if not (ACR_HOST and ACR_KEY and ACR_SECRET):
    raise RuntimeError("❌ ACR_HOST/ACR_KEY/ACR_SECRET yo'q. .env faylga yoki Variables ga qo'ying.")

# Bot va Dispatcher yaratish
storage = MemoryStorage()
dp = Dispatcher(storage=storage)


def kb_links(artist: str, title: str, apple_url: str | None = None):
    """YouTube, Spotify, Deezer va Apple Music uchun tugmalar yaratish"""
    kb = InlineKeyboardBuilder()

    # YouTube
    yt_url = youtube_search_url(artist, title)
    kb.button(text="📺 YouTube'da qidirish", url=yt_url)

    # Spotify
    spotify_url = spotify_search_url(artist, title)
    kb.button(text="🎧 Spotify'da qidirish", url=spotify_url)

    # Deezer
    deezer_url = deezer_search_url(artist, title)
    kb.button(text="▶️ Deezer'da qidirish", url=deezer_url)

    # Apple Music (agar mavjud bo'lsa)
    if apple_url:
        kb.button(text="🍎 Apple Music'da eshitish", url=apple_url)

    kb.adjust(2, 2)  # 2-2 qilib joylashtirish
    return kb.as_markup()


async def download_to_temp(bot: Bot, file_id: str, file_name: str = "audio") -> Path:
    """Telegram faylini vaqtinchalik joyga yuklab olish"""
    tg_file = await bot.get_file(file_id)
    suffix = Path(tg_file.file_path).suffix or ".audio"
    tmp_dir = Path(tempfile.gettempdir())
    local_path = tmp_dir / f"music_finder_{file_id[:8]}{suffix}"
    await bot.download_file(tg_file.file_path, destination=local_path)
    logger.info(f"Fayl yuklandi: {local_path}")
    return local_path


async def identify_async(file_path: str):
    """ACRCloud tahlilini asinxron qilib ishga tushirish"""

    def _run():
        return identify_file(
            file_path=file_path,
            host=ACR_HOST,
            access_key=ACR_KEY,
            access_secret=ACR_SECRET,
            data_type="audio",
            timeout=45,
        )

    return await asyncio.to_thread(_run)


async def itunes_preview_async(artist: str, title: str):
    """iTunes previewni asinxron qilib ishga tushirish"""

    def _run():
        return itunes_preview(artist=artist, title=title, timeout=20)

    return await asyncio.to_thread(_run)


@dp.message(CommandStart())
async def start_command(m: Message):
    """Start komandasi - botni ishga tushirish"""
    # start parametrlarini tekshirish (referral uchun)
    text = (
        "🎵 <b>Musiqa Finder Bot</b>\n\n"
        "Menga <b>ovozli xabar</b> yoki <b>audio fayl</b> (mp3, ogg, wav) yuboring — "
        "men darhol qo'shiq nomi va ijrochisini topib beraman!\n\n"
        "✅ Eng yaxshi natija uchun 5–15 soniyali, shovqinsiz audio yuboring."
    )

    if m.text and " " in m.text:
        param = m.text.split(" ", 1)[1].strip().lower()
        if param in ("ig", "insta", "instagram"):
            text += (
                "\n\n🔥 Instagram'dan kelganlar uchun:\n"
                f"👉 <b>@{IG_USERNAME}</b>\n"
                f"👉 Bot: <b>@{IG_BOT}</b>\n"
            )

    await m.answer(text, parse_mode="HTML")


@dp.message(Command("help"))
async def help_command(m: Message):
    """Yordam komandasi"""
    await m.answer(
        "🎧 <b>Qanday ishlaydi?</b>\n\n"
        "1. Ovozli xabar yozib yuboring yoki audio fayl tashlang\n"
        "2. Bot ACRCloud orqali musiqani taniydi\n"
        "3. Qo'shiq nomi va ijrochisini yozib beradi\n"
        "4. Agar mavjud bo'lsa, 30 soniyali preview yuboradi\n"
        "5. YouTube, Spotify va Deezer'da qidirish tugmalari\n\n"
        "✅ <b>Maslahat:</b> Eng yaxshi natija uchun qo'shiqning eng baland joyidan 10-15 soniya yuboring.",
        parse_mode="HTML"
    )


@dp.message(Command("about"))
async def about_command(m: Message):
    """Bot haqida ma'lumot"""
    await m.answer(
        "ℹ️ <b>Musiqa Finder Bot</b>\n\n"
        "• <b>Versiya:</b> 1.0.0\n"
        "• <b>Texnologiya:</b> ACRCloud Music Recognition\n"
        "• <b>Platformalar:</b> YouTube, Spotify, Deezer, Apple Music\n"
        "• <b>Yaratuvchi:</b> @VirtualKino_bot\n\n"
        "🎵 50M+ qo'shiq bazasi",
        parse_mode="HTML"
    )


async def handle_audio_like(m: Message, bot: Bot, file_id: str, file_type: str = "audio"):
    """Audio va ovozli xabarlarni qayta ishlash"""
    status_msg = await m.answer("🔎 <b>Tekshiryapman...</b>\n\nBu 5-20 soniya vaqt olishi mumkin.", parse_mode="HTML")

    try:
        # Faylni yuklab olish
        path = await download_to_temp(bot, file_id, file_type)

        # ACRCloud orqali tahlil qilish
        await status_msg.edit_text("🎵 <b>Musiqani aniqlayapman...</b>", parse_mode="HTML")
        acr_json = await identify_async(str(path))
        best = parse_best_match(acr_json)

        if not best:
            await status_msg.edit_text(
                "❌ <b>Topilmadi!</b>\n\n"
                "Boshqa parcha yuborib ko'ring:\n"
                "• 5–15 soniya uzunlikda bo'lsin\n"
                "• Qo'shiqning eng baland joyidan yozing\n"
                "• Shovqinsiz bo'lsin",
                parse_mode="HTML"
            )
            return

        # Topilgan ma'lumotni chiroyli qilib ko'rsatish
        await status_msg.edit_text(
            format_music_info(best),
            parse_mode="HTML"
        )

        artist = best.get("artist") or ""
        title = best.get("title") or ""

        # iTunes preview qidirish
        preview = await itunes_preview_async(artist, title)

        # Platforma tugmalarini yaratish
        apple_url = preview.get("track_view_url") if preview else None
        await m.answer(
            "👇 <b>Qo'shiqni eshitish uchun havolalar:</b>",
            reply_markup=kb_links(artist, title, apple_url),
            parse_mode="HTML"
        )

        # Agar preview mavjud bo'lsa, yuborish
        if preview and preview.get("preview_url"):
            try:
                caption = (
                    f"▶️ <b>Preview (30 soniya)</b>\n"
                    f"🎵 {artist} — {title}\n\n"
                    f"📌 Instagram: @{IG_USERNAME}"
                )
                await bot.send_audio(
                    chat_id=m.chat.id,
                    audio=preview["preview_url"],
                    caption=caption,
                    parse_mode="HTML"
                )
            except Exception as e:
                logger.error(f"Preview yuborishda xato: {e}")
                await m.answer("ℹ️ Preview yuborishda xatolik, lekin link orqali eshitishingiz mumkin.")
        else:
            await m.answer("ℹ️ Bu qo'shiq uchun 30s preview topilmadi. Link orqali to'liq eshitasiz.")

        # Instagram CTA
        await m.answer(
            f"🔥 <b>Yangi kino lavhalari va trend soundlar:</b>\n"
            f"Instagram: <b>@{IG_USERNAME}</b>\n"
            f"Telegram: <b>@{IG_BOT}</b>",
            parse_mode="HTML"
        )

    except Exception as e:
        logger.exception("Xatolik yuz berdi")
        await status_msg.edit_text(
            f"⚠️ <b>Xatolik yuz berdi!</b>\n\n"
            f"Sabab: {str(e)[:100]}...\n\n"
            "Iltimos, keyinroq qayta urinib ko'ring.",
            parse_mode="HTML"
        )
    finally:
        # Vaqtinchalik faylni o'chirish
        try:
            if 'path' in locals() and path.exists():
                path.unlink()
                logger.info(f"Vaqtinchalik fayl o'chirildi: {path}")
        except Exception as e:
            logger.error(f"Faylni o'chirishda xato: {e}")


@dp.message(F.voice)
async def voice_handler(m: Message, bot: Bot):
    """Ovozli xabarlarni qayta ishlash"""
    await handle_audio_like(m, bot, m.voice.file_id, "voice")


@dp.message(F.audio)
async def audio_handler(m: Message, bot: Bot):
    """Audio fayllarni qayta ishlash"""
    await handle_audio_like(m, bot, m.audio.file_id, "audio")


@dp.message(F.document)
async def document_handler(m: Message, bot: Bot):
    """Hujjat sifatida yuborilgan audio fayllarni qayta ishlash"""
    # Audio formatlarni tekshirish
    name = (m.document.file_name or "").lower()
    audio_extensions = (".mp3", ".m4a", ".wav", ".ogg", ".flac", ".aac", ".mp4", ".opus")

    if not any(name.endswith(ext) for ext in audio_extensions):
        await m.answer(
            "📎 <b>Noto'g'ri format!</b>\n\n"
            "Faqat audio fayllar qabul qilinadi:\n"
            f"{', '.join(audio_extensions)}",
            parse_mode="HTML"
        )
        return

    await handle_audio_like(m, bot, m.document.file_id, "document")


@dp.message()
async def unknown_handler(m: Message):
    """Noma'lum xabarlarni qayta ishlash"""
    await m.answer(
        "❓ <b>Tushunarsiz buyruq</b>\n\n"
        "Menga faqat ovozli xabar yoki audio fayl yuboring.\n"
        "Yoki /help ni bosing yoki @LOGO_55 ga murojat qiling.",
        parse_mode="HTML"
    )


async def main():
    """Botni ishga tushirish"""
    logger.info("Bot ishga tushyapti...")
    logger.info(f"ACRCloud Host: {ACR_HOST}")
    logger.info(f"ACRCloud Key: {ACR_KEY[:5]}...{ACR_KEY[-5:] if len(ACR_KEY) > 10 else ''}")

    bot = Bot(token=BOT_TOKEN)

    try:
        # Bot ma'lumotlarini olish
        bot_info = await bot.get_me()
        logger.info(f"Bot: @{bot_info.username} ishga tushdi!")

        # Pollingni boshlash
        await dp.start_polling(bot)
    finally:
        # Botni to'xtatish
        await bot.session.close()
        logger.info("Bot to'xtatildi")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot foydalanuvchi tomonidan to'xtatildi")
    except Exception as e:
        logger.exception(f"Kutilmagan xatolik: {e}")