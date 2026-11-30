from google import genai
from google.genai import types
from app.core.config import settings
from app.voice.agent_instructions import instructions
from app.voice.tools import declarations


def client():
    return genai.Client(api_key=settings.gemini_api_key, http_options={'api_version': 'v1beta'})


def config(handle=None, language='auto'):
    return types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO], system_instruction=instructions(language),
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        tools=[types.Tool(function_declarations=declarations())],
        session_resumption=types.SessionResumptionConfig(handle=handle),
        context_window_compression=types.ContextWindowCompressionConfig(sliding_window=types.SlidingWindow()),
    )
