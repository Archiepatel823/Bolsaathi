import { Mic, Square, Send, AudioLines } from 'lucide-react';
import { useState } from 'react';
import { useVoice } from '../hooks/useVoice';
import type { Confirmation } from '../types';
export function VoiceAssistant({refresh,confirm}:{refresh:()=>void;confirm:(c:Confirmation)=>void}) {
  const voice = useVoice(refresh,confirm), [text,setText] = useState('');
  const connected = !['disconnected','connecting'].includes(voice.state);
  return <section className="voice-panel" aria-labelledby="voice-title"><div className="voice-heading"><span className="assistant-icon"><AudioLines/></span><div><h2 id="voice-title">Your shopping saathi</h2><p>आप बोलिए, हम साथ हैं।</p></div></div>
    <div className={`voice-orb ${connected?'active':''}`}><Mic size={34}/></div><h3>{voice.state==='disconnected'?'A familiar voice. A helping hand.':voice.state.charAt(0).toUpperCase()+voice.state.slice(1)+'…'}</h3><p className="voice-description">Speak naturally in Hindi, English or a little of both.</p>
    <button className="voice-button" onClick={voice.state==='disconnected'?voice.start:voice.stop}>{voice.state==='disconnected'?<Mic size={20}/>:<Square size={18}/>} {voice.state==='disconnected'?'Start talking':'End conversation'}</button>
    <p className="voice-example">Try “Amul ka aadha litre doodh add kar do”</p><div className="connection" role="status"><span className={connected?'online':''}/>{voice.state==='disconnected'?'Microphone off':voice.state==='connecting'?'Connecting to Gemini Live':'Gemini Live · continuous conversation'}</div>
    {voice.error && <p className="voice-error" role="alert">{voice.error}</p>}
    {voice.history.length>0 && <div className="transcripts" aria-label="Conversation history" aria-live="polite">{voice.history.map((m,i)=><p key={i} className={m.role}><b>{m.role==='user'?'You':'Saathi'}</b>{m.text}</p>)}</div>}
    {connected && <form className="text-message" onSubmit={e=>{e.preventDefault();if(text.trim()){voice.sendText(text);setText('');}}}><input aria-label="Message the assistant" placeholder="Or type a message…" maxLength={2000} value={text} onChange={e=>setText(e.target.value)}/><button aria-label="Send message" disabled={!text.trim()}><Send size={18}/></button></form>}
  </section>;
}
