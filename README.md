# Daki AI Voice Agent

Daki is a high-performance, conversational AI agent designed to automate the Cash-on-Delivery (COD) confirmation process for Moroccan e-commerce businesses. It heavily optimizes for Moroccan Darija and code-switching (Darija/French).

## Getting Started

### 1. Prerequisites
Make sure you have Python 3.10+ installed on your system.

### 2. Installation
Install all the required Python libraries using pip:
```bash
pip install -r requirements.txt
```

### 3. Environment Configuration
Create a `.env` file in the root directory and ensure the following keys are set:
```ini
DEEPGRAM_API_KEY=your_deepgram_api_key
GEMINI_API_KEY=your_gemini_api_key
ELEVENLABS_API_KEY=your_elevenlabs_api_key
ELEVENLABS_VOICE_ID=EXAVITQu4vr4xnSDxMaL
```
*(The default Voice ID belongs to Bella, a free-tier friendly ElevenLabs voice).*

### 4. Running the Application
Launch the Uvicorn ASGI server to handle WebSockets and HTTP routes:
```bash
python -m uvicorn main:app --reload
```

### 5. Using the Agent
1. Open your web browser and navigate to: **http://127.0.0.1:8000**
2. Click **Start Conversation** to allow microphone permissions.
3. Start speaking in Moroccan Darija/French!

---

For an in-depth breakdown of how the real-time AI pipeline functions, refer to `TECHNICAL_ARCHITECTURE.md`.
