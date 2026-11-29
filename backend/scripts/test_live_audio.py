"""Opt-in, quota-consuming audio evaluation. Run from backend with --manifest PATH.

Record genuine mono, signed 16-bit PCM WAV at 16 kHz. Fixtures are not synthesized
or bundled; this script exercises the actual Gemini Live session and shopping tools.
"""
import argparse
import asyncio
import json
from pathlib import Path
import sys
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from google.genai import types
from app.services.commerce import create_session
from app.voice.gemini_client import client, config
from app.voice.tools import execute_tool


async def evaluate(manifest):
    cases=json.loads(manifest.read_text(encoding='utf-8'))
    results=[]
    sdk=client()
    try:
        for scenario in cases:
            token=create_session()['token']
            calls=[]; transcripts=[]
            async with sdk.aio.live.connect(model=__import__('app.core.config',fromlist=['settings']).settings.gemini_model, config=config()) as live:
                async def receive_turn():
                    async for event in live.receive():
                        if event.tool_call:
                            for call in event.tool_call.function_calls:
                                calls.append({'name':call.name,'args':call.args})
                                result=await execute_tool(token,call)
                                await live.send_tool_response(function_responses=types.FunctionResponse(id=call.id,name=call.name,response=result))
                        if event.server_content:
                            content=event.server_content
                            if content.output_transcription: transcripts.append(content.output_transcription.text)
                            if content.turn_complete: return
                for filename in scenario['audio']:
                    with wave.open(str(manifest.parent / filename),'rb') as wav:
                        if (wav.getnchannels(),wav.getsampwidth(),wav.getframerate()) != (1,2,16000):
                            raise ValueError(f'{filename} must be mono 16-bit 16 kHz PCM WAV')
                        receiver=asyncio.create_task(receive_turn())
                        try:
                            while chunk:=wav.readframes(2048):
                                await live.send_realtime_input(audio=types.Blob(data=chunk,mime_type='audio/pcm;rate=16000'))
                                await asyncio.sleep(2048/16000)
                            await live.send_realtime_input(audio_stream_end=True)
                            await asyncio.wait_for(receiver,45)
                        finally:
                            receiver.cancel(); await asyncio.gather(receiver,return_exceptions=True)
            names=[c['name'] for c in calls]
            passed=all(n in names for n in scenario.get('expected_tools',[])) and not any(n in names for n in scenario.get('forbidden_tools',[]))
            results.append({'scenario':scenario['name'],'tool_assertions_passed':passed,'calls':calls,'assistant_transcript':''.join(transcripts),'human_review':scenario['review']})
    finally: await sdk.aio.aclose()
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--manifest',type=Path,required=True); parser.add_argument('--output',type=Path,default=Path('live-audio-results.json'))
    args=parser.parse_args()
    results=asyncio.run(evaluate(args.manifest))
    args.output.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    if not all(r['tool_assertions_passed'] for r in results): raise SystemExit(1)
