"""Voice via ElevenLabs: Scribe speech-to-text and streaming text-to-speech.

Adapted from the hackathon_syn project, where this setup is known to work.
"""

from collections.abc import AsyncIterator
from typing import Any

import httpx
from fastapi import APIRouter, File, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import Field

from ..config import settings
from ..game.base import CamelModel

router = APIRouter(prefix='/api/voice', tags=['voice'])

ELEVENLABS = 'https://api.elevenlabs.io/v1'


def api_key() -> str:
    """The ElevenLabs key, or a 501 explaining it's missing."""
    if not settings.elevenlabs_api_key:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail={'error': 'Voice disabled', 'message': 'Set ELEVENLABS_API_KEY'},
        )
    return settings.elevenlabs_api_key


async def transcribe(audio: UploadFile, diarize: bool = False) -> dict[str, Any]:
    """Raw Scribe response for an uploaded recording."""
    key = api_key()
    content = await audio.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={'error': 'Empty audio', 'message': 'The recording was empty'},
        )
    files = {
        'file': (
            audio.filename or 'speech.webm',
            content,
            audio.content_type or 'audio/webm',
        )
    }
    data = {
        'model_id': settings.elevenlabs_stt_model,
        'tag_audio_events': 'false',
        'diarize': 'true' if diarize else 'false',
    }
    if settings.elevenlabs_stt_language:
        data['language_code'] = settings.elevenlabs_stt_language
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            f'{ELEVENLABS}/speech-to-text',
            headers={'xi-api-key': key},
            files=files,
            data=data,
        )
    if response.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                'error': 'Speech-to-text failed',
                'message': f'{response.status_code}: {response.text[:200]}',
            },
        )
    return response.json()


@router.post('/stt')
async def speech_to_text(audio: UploadFile = File(...)) -> dict:
    """Transcribe a push-to-talk recording."""
    result = await transcribe(audio)
    return {'data': {'text': (result.get('text') or '').strip()}}


class TtsRequest(CamelModel):
    """Text to speak."""

    text: str = Field(min_length=1, max_length=2500)


@router.post('/tts')
async def text_to_speech(payload: TtsRequest) -> StreamingResponse:
    """Stream spoken audio (MP3) for a readback."""
    key = api_key()
    client = httpx.AsyncClient(timeout=60)
    request = client.build_request(
        'POST',
        f'{ELEVENLABS}/text-to-speech/{settings.elevenlabs_voice_id}/stream',
        headers={'xi-api-key': key, 'accept': 'audio/mpeg'},
        json={'text': payload.text, 'model_id': settings.elevenlabs_tts_model},
        params={'output_format': 'mp3_44100_128'},
    )
    response = await client.send(request, stream=True)
    if response.status_code >= 400:
        detail = (await response.aread())[:200]
        await response.aclose()
        await client.aclose()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                'error': 'Text-to-speech failed',
                'message': f'{response.status_code}: {detail!r}',
            },
        )

    async def chunks() -> AsyncIterator[bytes]:
        try:
            async for chunk in response.aiter_bytes():
                yield chunk
        finally:
            await response.aclose()
            await client.aclose()

    return StreamingResponse(chunks(), media_type='audio/mpeg')


def speaker_lines(words: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """Group Scribe's diarized words into (speaker label, text) lines."""
    lines: list[list[str]] = []
    for word in words:
        if word.get('type') == 'audio_event':
            continue
        speaker_id = word.get('speaker_id') or 'speaker_0'
        if lines and lines[-1][0] == speaker_id:
            lines[-1][1] += word.get('text', '')
        else:
            lines.append([speaker_id, word.get('text', '')])
    # ponytail: Scribe's speaker ids restart per chunk, so labels aren't stable.
    return [
        (
            f'Sprecher {int(s.rsplit("_", 1)[-1]) + 1}' if s[-1].isdigit() else s,
            t.strip(),
        )
        for s, t in lines
        if t.strip()
    ]
