import asyncio
import logging
from typing import AsyncGenerator
from google import genai
from google.genai import types
from core.config import config
from core.prompt import DAKI_SYSTEM_PROMPT

logger = logging.getLogger(__name__)

class LLMService:
    def __init__(self):
        self.client = genai.Client(api_key=config.GEMINI_API_KEY)
        self.history = []

    async def connect(self):
        # With generate_content_stream, there's no chat session to initialize
        pass

    async def generate_response(self, text: str) -> AsyncGenerator[str, None]:
        """Sends user text to Gemini and streams back the response chunks."""
        
        # Enforce Sliding Window to deeply cap tokens (6 messages: 3 User, 3 AI)
        if len(self.history) > 6:
            self.history = self.history[-6:]
            
        self.history.append(types.Content(role="user", parts=[types.Part.from_text(text=text)]))
        
        full_response = ""
        try:
            response = await self.client.aio.models.generate_content_stream(
                model="gemini-2.5-flash",
                contents=self.history,
                config=types.GenerateContentConfig(
                    system_instruction=DAKI_SYSTEM_PROMPT,
                    temperature=0.7,
                )
            )
            
            async for chunk in response:
                if chunk.text:
                    full_response += chunk.text
                    yield chunk.text
            
            # Save the models final full response to history
            self.history.append(types.Content(role="model", parts=[types.Part.from_text(text=full_response)]))
        except Exception as e:
            # If generating fails, pop the dangling user message
            if self.history:
                self.history.pop()
            logger.error(f"LLM streaming error: {e}")
            raise
