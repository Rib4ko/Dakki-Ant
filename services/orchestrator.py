import asyncio
import logging
from services.asr_service import ASRService
from services.llm_service import LLMService
from services.tts_service import TTSService

logger = logging.getLogger(__name__)

class Orchestrator:
    def __init__(self, websocket):
        self.client_ws = websocket
        self.asr = ASRService()
        self.llm = LLMService()
        self.tts = TTSService()
        self.audio_in_queue = asyncio.Queue()
        self.current_turn_task = None

    async def start(self):
        logger.info("Starting orchestrator pipeline.")
        await self.asr.connect()
        await self.tts.connect()

        asr_task = asyncio.create_task(self._handle_asr())
        
        try:
            # We will receive binary audio from client and put into queue
            while True:
                message = await self.client_ws.receive()
                if "bytes" in message:
                    await self.audio_in_queue.put(message["bytes"])
                elif "text" in message:
                    if message["text"] == "close":
                        break
        except Exception as e:
            logger.info(f"Client disconnected or error: {e}")
        finally:
            await self.audio_in_queue.put(None) # sig asr to close
            asr_task.cancel()
            await self.asr.close()
            await self.tts.close()
    async def _handle_asr(self):
        # asr streaming yields transcript dicts with interim/final statuses
        async for result in self.asr.process_audio(self.audio_in_queue):
            transcript = result["text"]
            is_final = result["is_final"]
            
            if transcript.strip():
                # Notify UI immediately
                msg_role = "user" if is_final else "user_interim"
                await self.client_ws.send_json({"role": msg_role, "text": transcript})
                
                # Barge-in: Cancel current generating/speaking task if user speaks
                if self.current_turn_task and not self.current_turn_task.done():
                    self.current_turn_task.cancel()
                
                if is_final:
                    logger.info(f"User: {transcript}")
                    self.current_turn_task = asyncio.create_task(self._process_turn(transcript))

    async def _process_turn(self, user_text: str):

        # Decoupled LLM queue to prevent TTS from blocking LLM generation
        llm_queue = asyncio.Queue()
        
        async def fetch_llm():
            try:
                llm_gen = self.llm.generate_response(user_text)
                async for text_chunk in llm_gen:
                    await self.client_ws.send_json({"role": "ai", "text": text_chunk})
                    await llm_queue.put(text_chunk)
            except Exception as e:
                logger.error(f"Error fetching LLM: {e}")
                err_text = " عذراً، لقد استنفذنا حصة API الخاصة بـ Gemini المجانية. يرجى الانتظار دقيقة. "
                await self.client_ws.send_json({"role": "ai", "text": err_text})
                await llm_queue.put(err_text)
            finally:
                await llm_queue.put(None) # EOF marker
                
        llm_task = asyncio.create_task(fetch_llm())
        
        async def queue_to_gen():
            while True:
                chunk = await llm_queue.get()
                if chunk is None:
                    break
                yield chunk

        try:
            # Pipe independently flowing LLM chunks into Pre-warmed TTS ws
            async for audio_chunk in self.tts.generate_speech(queue_to_gen()):
                # Send binary back to client
                await self.client_ws.send_bytes(audio_chunk)
                logger.info(f"Sent {len(audio_chunk)} bytes to client browser over WebSocket.")
        except asyncio.CancelledError:
            logger.info("Process turn cancelled due to barge-in.")
            llm_task.cancel()
            raise
