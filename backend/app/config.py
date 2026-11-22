import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


class Settings:
    def __init__(self) -> None:
        self.database_url = os.getenv(
            'DATABASE_URL',
            'postgresql+psycopg://postgres:postgres@localhost:5432/template_db',
        )
        self.port = int(os.getenv('PORT', '3000'))
        self.cors_origin = os.getenv('CORS_ORIGIN', 'http://localhost:5173')
        self.app_env = os.getenv('APP_ENV', 'development')

        # Game logs (one JSON line per event). Default: <project root>/saves
        default_saves = Path(__file__).resolve().parents[2] / 'saves'
        self.saves_dir = Path(os.getenv('SAVES_DIR', str(default_saves)))

        # Optional: Supabase credentials
        self.supabase_url = os.getenv('SUPABASE_URL')
        self.supabase_key = os.getenv('SUPABASE_KEY')

        # Optional: Anthropic API key
        self.anthropic_api_key = os.getenv('ANTHROPIC_API_KEY')
        # Models as "<provider>:<model>" (anthropic or openai, see app/llm.py).
        # Static-mode phrase parser.
        self.parser_model = os.getenv('PARSER_MODEL', 'anthropic:claude-haiku-5-5')
        # Agent: dynamic-mode bookkeeper and static-mode player. Haiku stands in
        # during development.
        self.agent_model = os.getenv('AGENT_MODEL', 'anthropic:claude-haiku-5-5')
        self.agent_effort = os.getenv('AGENT_EFFORT', 'high')

        # ElevenLabs voice (same setup as the hackathon_syn project)
        self.elevenlabs_api_key = os.getenv('ELEVENLABS_API_KEY')
        self.elevenlabs_voice_id = os.getenv(
            'ELEVENLABS_VOICE_ID', 'N2lVS1w4EtoT3dr4eOWO'
        )
        self.elevenlabs_stt_model = os.getenv('ELEVENLABS_STT_MODEL', 'scribe_v1')
        self.elevenlabs_stt_language = os.getenv('ELEVENLABS_STT_LANGUAGE')
        self.elevenlabs_tts_model = os.getenv(
            'ELEVENLABS_TTS_MODEL', 'eleven_flash_v2_5'
        )


settings = Settings()
