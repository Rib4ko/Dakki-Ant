import asyncio
import json
import logging
from typing import AsyncGenerator
import websockets
from core.config import config

logger = logging.getLogger(__name__)

class ASRService:
    def __init__(self):
        self.api_key = config.DEEPGRAM_API_KEY
        self.ws_url = (
            "wss://api.deepgram.com/v1/listen?"
            "model=nova-3&"
            "language=ar&"
            "encoding=linear16&"
            "sample_rate=16000&"
            "channels=1&"
            "interim_results=true&"
            "endpointing=400"
        )

    async def connect(self):
        headers = {"Authorization": f"Token {self.api_key}"}
        try:
            self.ws = await websockets.connect(self.ws_url, additional_headers=headers)
            logger.info("Deepgram ASR connected via raw WebSockets.")
        except Exception as e:
            logger.error(f"Failed to connect to Deepgram ASR: {e}")
            raise

    async def process_audio(self, audio_queue: asyncio.Queue) -> AsyncGenerator[dict, None]:
        """Reads audio from queue, sends to Deepgram, and yields completed transcripts with auto-recovery."""
        closed_by_user = False
        while not closed_by_user:
            try:
                if not hasattr(self, 'ws') or getattr(self.ws, 'closed', True):
                    await self.connect()

                async def send_audio():
                    nonlocal closed_by_user
                    try:
                        while True:
                            data = await audio_queue.get()
                            if data is None:
                                closed_by_user = True
                                await self.ws.send(json.dumps({"type": "CloseStream"}))
                                break
                            await self.ws.send(data)
                    except Exception as e:
                        logger.warning(f"ASR send interrupt: {e}")

                send_task = asyncio.create_task(send_audio())

                try:
                    async for message in self.ws:
                        response = json.loads(message)
                        if response.get("type") == "Results":
                            is_final = response.get("is_final", False)
                            speech_final = response.get("speech_final", False)
                            turn_complete = is_final or speech_final
                            
                            alternatives = response.get("channel", {}).get("alternatives", [])
                            if alternatives:
                                transcript = alternatives[0].get("transcript", "")
                                if transcript:
                                    yield {"text": transcript, "is_final": turn_complete}
                except Exception as e:
                    logger.warning(f"ASR receive interrupt: {e}")
                finally:
                    if not send_task.done():
                        send_task.cancel()
                
                if not closed_by_user:
                    logger.info("Reconnecting to Deepgram ASR in 2 seconds...")
                    await asyncio.sleep(2)
                    
            except Exception as e:
                logger.error(f"Critical ASR looping error: {e}")
                if not closed_by_user:
                    await asyncio.sleep(5)

    async def close(self):
        if hasattr(self, 'ws'):
            await self.ws.close()
            logger.info("Deepgram ASR disconnected.")
