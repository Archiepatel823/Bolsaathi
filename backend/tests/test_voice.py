import asyncio
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock
import pytest
from google.genai import types
from app.voice.gemini_client import config
from app.voice.session_manager import VoiceManager
from app.voice import tools


def test_sdk_configuration():
    conf=config()
    assert conf.tools is not None
    assert conf.tools
    declarations=conf.tools[0].function_declarations
    assert declarations is not None
    assert len(declarations)==27
    assert conf.input_audio_transcription is not None
    assert conf.output_audio_transcription is not None
    assert not any(t.name=='confirm_action' for t in declarations)


@pytest.mark.parametrize('utterance,args', [
    ('Mujhe aadha litre doodh chahiye.',{'query':'doodh','size':'aadha litre'}),
    ('Add 500 ml milk.',{'query':'milk','size':'500 ml'}),
    ('Amul ka half litre milk add kar do.',{'query':'Amul milk','size':'half litre'}),
])
def test_mock_multilingual_tool_contract(shop,monkeypatch,utterance,args):
    # Mock provider extraction; this does NOT measure real speech recognition.
    monkeypatch.setattr(tools,'dispatch',lambda token,name,args,call_id:shop(name,args,call_id))
    result=asyncio.run(tools.execute_tool(shop.token,types.FunctionCall(id=utterance,name='search_products',args=args)))
    assert result['ok'] and result['data']['products'][0]['size']=='500 ml'


def test_mock_cart_and_cancel_and_invalid_tool(shop,monkeypatch):
    monkeypatch.setattr(tools,'dispatch',lambda token,name,args,call_id:shop(name,args,call_id))
    result=asyncio.run(tools.execute_tool(shop.token,types.FunctionCall(id='cart',name='get_cart',args={})))
    assert result['data']['items']==[]  # Mere cart mein kya hai?
    result=asyncio.run(tools.execute_tool(shop.token,types.FunctionCall(id='cancel',name='cancel_order',args={'order_id':'unknown'})))
    assert not result['ok']  # Mera order cancel kar do: missing order cannot mutate.
    result=asyncio.run(tools.execute_tool(shop.token,types.FunctionCall(id='bad',name='add_to_cart',args={'quantity':2})))
    assert not result['ok']  # Do aur packet: unresolved variant cannot mutate.


def test_receiver_handles_multiple_turns_interruptions_and_tools(monkeypatch):
    async def scenario():
        manager=VoiceManager(); ws=NS(send_json=AsyncMock())
        rounds=[
            [types.LiveServerMessage(server_content=types.LiveServerContent(input_transcription=types.Transcription(text='milk'),turn_complete=True))],
            [types.LiveServerMessage(server_content=types.LiveServerContent(interrupted=True,model_turn=types.Content(parts=[types.Part(inline_data=types.Blob(data=b'\x00\x00',mime_type='audio/pcm;rate=24000'))]))),
             types.LiveServerMessage(tool_call=types.LiveServerToolCall(function_calls=[types.FunctionCall(id='x',name='get_cart',args={})]))],
            [types.LiveServerMessage(go_away=types.LiveServerGoAway(time_left='10s'))],
        ]
        async def receive():
            for e in rounds.pop(0): yield e
        live=NS(receive=receive,send_tool_response=AsyncMock())
        monkeypatch.setattr('app.voice.session_manager.execute_tool',AsyncMock(return_value={'ok':True,'data':{'items':[]}}))
        await manager.receive(ws,live,'token','key')
        messages=[c.args[0]['type'] for c in ws.send_json.call_args_list]
        assert 'transcript' in messages and 'interrupted' in messages and 'audio' in messages and 'tool_result' in messages
        live.send_tool_response.assert_awaited_once()
    asyncio.run(scenario())
