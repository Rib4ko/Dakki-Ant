import asyncio
import json
import base64
import logging
from typing import AsyncGenerator
import websockets
from core.config import config

logger = logging.getLogger(__name__)

class TTSService:
    def __init__(self):
        self.api_key = config.ELEVENLABS_API_KEY
        self.voice_id = config.ELEVENLABS_VOICE_ID
        self.model_id = config.ELEVENLABS_MODEL_ID
        self.ws_url = f"wss://api.elevenlabs.io/v1/text-to-speech/{self.voice_id}/stream-input?model_id={self.model_id}&output_format=pcm_16000"

    async def connect(self):
        # We no longer need to manage a background pool because connection runs concurrently
        # perfectly matching Gemini's wait time.
        pass

    async def generate_speech(self, text_generator: AsyncGenerator[str, None]) -> AsyncGenerator[bytes, None]:
        """Streams text chunks to ElevenLabs and yields audio bytes. Connects concurrently."""
        
        try:
            ws = await websockets.connect(self.ws_url)
            initial_message = {
                "text": " ",
                "voice_settings": {"stability": 0.5, "similarity_boost": 0.8},
                "xi_api_key": self.api_key,
            }
            await ws.send(json.dumps(initial_message))
            logger.info("ElevenLabs TTS connected.")
        except Exception as e:
            logger.error(f"Failed to connect to TTS: {e}")
            return
            
        async def send_text():
            try:
                async for text_chunk in text_generator:
                    if text_chunk:
                        await ws.send(json.dumps({"text": text_chunk}))
                # Send empty text to indicate end of generation
                await ws.send(json.dumps({"text": ""}))
            except Exception as e:
                logger.error(f"Error sending text to TTS: {e}")

        async def receive_audio():
            try:
                async for message in ws:
                    response = json.loads(message)
                    audio_base64 = response.get("audio")
                    if audio_base64:
                        chunk_bytes = base64.b64decode(audio_base64)
                        logger.info(f"ElevenLabs TTS: Decoded {len(chunk_bytes)} bytes of audio.")
                        yield chunk_bytes
                    if response.get("isFinal"):
                        break
            except Exception as e:
                logger.error(f"Error receiving audio from TTS: {e}")

        send_task = asyncio.create_task(send_text())
        async for audio_chunk in receive_audio():
            yield audio_chunk
        
        await send_task
        await ws.close()
        logger.info("ElevenLabs TTS disconnected after generation.")

    async def close(self):
        pass
