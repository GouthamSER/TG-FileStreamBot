# This file is a part of TG-FileStreamBot
# Coding : Goutham Josh [@GouthamSER]

import logging
import html
from pyrogram import filters, errors
from WebStreamer.vars import Var
from urllib.parse import quote
from WebStreamer.bot import StreamBot, logger
from WebStreamer.utils import get_hash, get_name
from WebStreamer.utils.file_properties import get_media_from_message
from pyrogram.enums.parse_mode import ParseMode
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton

from WebStreamer.bot.plugins.start import check_fsub, fsub_keyboard

_db_enabled = bool(Var.DATABASE_URI)
if _db_enabled:
    from WebStreamer.db import add_user

PLAYABLE_EXT = (".mkv", ".mp4", ".webm", ".avi", ".mov", ".m4v", ".ts", ".flv",
                ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wav")


def get_size_readable(size: int) -> str:
    for unit in ["B", "KiB", "MiB", "GiB", "TiB"]:
        if size < 1024:
            return f"{size:.2f} {unit}"
        size /= 1024
    return f"{size:.2f} PiB"


@StreamBot.on_deleted_messages(filters.chat(Var.BIN_CHANNEL))
async def bin_channel_delete_handler(_, messages):
    """
    Old links keep streaming after you delete the file from BIN_CHANNEL because
    ByteStreamer caches the resolved file location (access_hash/file_reference)
    for 30 min and never re-checks the message — it streams straight from that
    cached location. This evicts the deleted message_id from every cached
    ByteStreamer instance right away, so the link dies immediately instead of
    waiting up to 30 min for the cache to clear itself.
    """
    from WebStreamer.server.stream_routes import class_cache
    deleted_ids = [m.id for m in messages]
    if not deleted_ids:
        return
    evicted = 0
    for streamer in class_cache.values():
        for mid in deleted_ids:
            if streamer.cached_file_ids.pop(mid, None) is not None:
                evicted += 1
    logger.info(f"Bin channel delete: evicted {evicted} cached entr(y/ies) for message_id(s) {deleted_ids}")


@StreamBot.on_message(
    filters.private
    & (
        filters.document
        | filters.video
        | filters.audio
        | filters.animation
        | filters.voice
        | filters.video_note
        | filters.photo
        | filters.sticker
    ),
    group=4,
)
async def media_receive_handler(_, m: Message):
    if Var.ALLOWED_USERS and not ((str(m.from_user.id) in Var.ALLOWED_USERS) or (m.from_user.username in Var.ALLOWED_USERS)):
        return await m.reply("You are not <b>allowed to use</b> this <a href='https://github.com/GouthamSER/TG-FileStreamBot'>bot</a>.", quote=True)

    # FSub check
    if not await check_fsub(_, m.from_user.id):
        return await m.reply(
            "📢 <b>Please join our channel first!</b>",
            reply_markup=await fsub_keyboard(_),
            quote=True,
        )

    # Ensure user saved
    if _db_enabled:
        await add_user(m.from_user.id, m.from_user.first_name or "", m.from_user.username or "")

    try:
        log_msg = await m.forward(chat_id=Var.BIN_CHANNEL)
    except Exception:
        logger.error("Forward to BIN_CHANNEL failed", exc_info=True)
        return await m.reply("⚠️ Could not process this file. Try again later.", quote=True)

    # tag forwarded file with sender info (name, id, username) in bin channel
    sender_name = html.escape(m.from_user.first_name or "Unknown")
    sender_id = m.from_user.id
    sender_username = f"@{m.from_user.username}" if m.from_user.username else "N/A"
    try:
        await log_msg.reply_text(
            f"👤 <b>From:</b> <a href='tg://user?id={sender_id}'>{sender_name}</a>\n"
            f"🆔 <b>ID:</b> <code>{sender_id}</code>\n"
            f"🔗 <b>Username:</b> {sender_username}",
            parse_mode=ParseMode.HTML,
            quote=True,
        )
    except Exception as e:
        logger.warning(f"Failed to send sender info to bin channel: {e}")

    file_hash = get_hash(log_msg, Var.HASH_LENGTH)
    file_name = get_name(m)
    # short link: url + msgid + hash. Full filename is sent by the server in
    # Content-Disposition, so it is not needed in the URL.
    stream_link = f"{Var.URL}{log_msg.id}{file_hash}"
    logger.info(f"Generated link: {stream_link} for {m.from_user.first_name}")

    media = get_media_from_message(m)
    file_size = getattr(media, "file_size", 0) or 0
    size_str = get_size_readable(file_size) if file_size else "Unknown"

    # escape filename for safe HTML rendering — raw '<', '>', '&' in a filename
    # would otherwise break Telegram's HTML parser and the whole message would
    # fail to send ("caption error")
    safe_caption_name = html.escape(file_name)

    reply_text = (
        "<i><b>✅ Your Link Is Ready!</b></i>\n\n"
        "📄 <b>File Name:</b>\n"
        f"<code>{safe_caption_name}</code>\n\n"
        "📦 <b>File Size:</b> <code>{}</code>\n\n"
        "🔗 <b>Download Link:</b>\n<a href=\"{}\">{}</a>\n\n"
        "<u><i>📌 Note: Use FDM (PC) or FDM (Mobile) for maximum download speed.</i></u>"
    ).format(size_str, stream_link, html.escape(stream_link))

    buttons = [InlineKeyboardButton("Download 📥", url=stream_link)]
    mime = getattr(media, "mime_type", "") or ""
    if mime.startswith(("video/", "audio/")) or file_name.lower().endswith(PLAYABLE_EXT):
        watch_link = f"{Var.URL}watch/{log_msg.id}{file_hash}"
        buttons.insert(0, InlineKeyboardButton("Watch ▶️", url=watch_link))

    try:
        await m.reply_text(
            text=reply_text,
            quote=True,
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([buttons]),
        )
    except errors.ButtonUrlInvalid:
        await m.reply_text(
            text=reply_text,
            quote=True,
            parse_mode=ParseMode.HTML,
        )
    except Exception as e:
        # last-resort fallback: if HTML still somehow fails to parse, send
        # plain text instead of letting the whole reply silently error out
        logger.warning(f"Failed sending HTML caption, falling back to plain text: {e}")
        plain_text = (
            "Your Link Generated !\n\n"
            f"File Name :\n{file_name}\n\n"
            f"File size : {size_str}\n\n"
            f"Download Link: {stream_link}"
        )
        await m.reply_text(text=plain_text, quote=True)
