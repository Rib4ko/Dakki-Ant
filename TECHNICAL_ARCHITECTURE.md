# Daki AI Technical Architecture

The core engineering focus of Daki is **Real-Time Responsiveness**. To simulate human-like conversational flows over the web, the entire application was decoupled to operate concurrently without blocking the async event loop.

## 1. Bi-Directional WebSocket Streaming
We eliminated traditional HTTP REST polling. The frontend `demo.html` establishes a continuous, duplex WebSocket connection `ws://.../ws/chat`.
- The user's microphone natively captures audio at Float32, which the browser downsamples using a `ScriptProcessor` into `16kHz Int16 PCM` binary frames and shoots them down the WebSocket.
- The server bounces AI voice files back up the socket as binary ArrayBuffers, which string together seamlessly via an `AudioContext` play queue on the web.

## 2. ASR (The Ear): Deepgram Nova-3 
We utilize Deepgram's `Nova-3` model tailored for Arabic (`language=ar`) with a few highly-advanced flags:
1. **`interim_results=true`**: Deepgram acts phenomenally fast by estimating words *mid-speech*. We pipe these JSON structs instantly to the browser UI, enabling the "Siri-like" effect where transcribed words appear right as the user breathes them.
2. **`endpointing=300`**: We force Deepgram to flag a `speech_final` termination the split second a user pauses for 300 milliseconds. 

*(Backpressure Protection)*: Handling ASR over WebSockets is tricky—if the text generation blocks the pipeline, the incoming Deepgram streams overflow and crash. We solved this by farming out the AI generation loop (`process_turn`) into an untethered `asyncio.create_task()`, allowing Deepgram to drain safely forever.

## 3. LLM (The Brain): Gemini 2.5 Flash
Google Gemini is highly optimized for complex logic and reasoning. 
To beat the "Time-To-First-Token" (TTFT) network latency, we wrote a standalone `fetch_llm()` background worker. The moment the user stops speaking, Gemini streams generated characters immediately into an `asyncio.Queue()`. 

Simultaneously, the frontend picks up these streaming chunks to visually render the bot's response using HTML `dir="auto"`, which solves the frustrating issue of Right-to-Left Arabic mingling with Left-to-Right French words! 

## 4. TTS (The Voice): ElevenLabs WebSocket API
Normally, ElevenLabs requires a 3-second delay to establish the WebSocket handshake. 
Because our LLM is completely decoupled using an `asyncio.Queue()`, the TTS system initializes its network handshake *concurrently* alongside Gemini's generation phase. 

By utilizing the `eleven_flash_v2_5` model internally and piping data through standard format (`pcm_16000`), the 3-second overhead vanishes. The user hears the bot speak precisely as the first chunk of text drops.
