import { Mic, Square, Send, AudioLines } from 'lucide-react';
import { useState } from 'react';
import { useVoice } from '../hooks/useVoice';
export function VoiceAssistant({result}:{result:(data:any,name:string)=>void}) {
  const voice = useVoice(result), [text,setText] = useState('');
  const connected = !['disconnected','connecting'].includes(voice.state);
  return <section className="voice-panel" aria-labelledby="voice-title"><div className="voice-heading"><span className="assistant-icon"><AudioLines/></span><div><h2 id="voice-title">Your shopping saathi</h2><p>आप बोलिए, हम साथ हैं।</p></div></div>
    <h3>{voice.state==='disconnected'?'Tap to start a voice order':voice.state.charAt(0).toUpperCase()+voice.state.slice(1)+'…'}</h3><p className="voice-description">Tap the microphone and tell me what you need.</p>
    <details className="language-settings"><summary>Language settings</summary><label>Conversation language <select aria-label="Conversation language" value={voice.language} disabled={voice.state!=='disconnected'} onChange={e=>voice.setLanguage(e.target.value)}>{['auto','Hindi','English','Hinglish','Gujarati','Marathi','Nimadi','Assamese','Bengali','Bodo','Dogri','Kannada','Kashmiri','Konkani','Maithili','Malayalam','Manipuri','Nepali','Odia','Punjabi','Sanskrit','Santali','Sindhi','Tamil','Telugu','Urdu','Bhojpuri','Rajasthani'].map(l=><option key={l} value={l}>{l==='auto'?'Detect my language':l}</option>)}</select></label><p className="muted">Regional dialect support varies. Your assistant should ask before using another language.</p></details>
    <button className="voice-button" aria-label={voice.state==='disconnected'?'Start talking':'End conversation'} onClick={voice.state==='disconnected'?voice.start:voice.stop}>{voice.state==='disconnected'?<Mic size={52}/>:<Square size={42}/>} <span>{voice.state==='disconnected'?'Tap to talk':'End conversation'}</span></button>
    <p className="voice-example">Try “Amul ka aadha litre doodh add kar do”</p><div className="connection" role="status"><span className={connected?'online':''}/>{voice.state==='disconnected'?'Microphone off':voice.state==='connecting'?'Connecting to Gemini Live':'Gemini Live · continuous conversation'}</div>
    {voice.error && <p className="voice-error" role="alert">{voice.error}</p>}
    {voice.history.length>0 && <div className="transcripts" aria-label="Conversation history" aria-live="polite">{voice.history.map((m,i)=><p key={i} className={m.role}><b>{m.role==='user'?'You':'Saathi'}</b>{m.text}</p>)}</div>}
    {connected && <form className="text-message" onSubmit={e=>{e.preventDefault();if(text.trim()){voice.sendText(text);setText('');}}}><input aria-label="Message the assistant" placeholder="Or type a message…" maxLength={2000} value={text} onChange={e=>setText(e.target.value)}/><button aria-label="Send message" disabled={!text.trim()}><Send size={18}/></button></form>}
  </section>;
}
