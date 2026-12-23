# This file is a part of TG-FileStreamBot
# Coding : Goutham Josh [@GouthamSER]


import time
import asyncio

try:  # faster event loop (not available on Windows)
    import uvloop
    asyncio.set_event_loop(uvloop.new_event_loop())
except ImportError:
    pass

from .vars import Var
from WebStreamer.bot.clients import StreamBot

__version__ = "2.2.4"
StartTime = time.time()
