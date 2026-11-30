import { useEffect, useRef, useState } from 'react';
import { AudioSession } from '../services/audio';
import { origin, session } from '../services/api';
export function useVoice(onResult: (data:any,name:string) => void) {
  const [language,setLanguageState]=useState(()=>localStorage.getItem('bolsaathi-language')||'auto');
  function setLanguage(value:string){setLanguageState(value);localStorage.setItem('bolsaathi-language',value);}
  const [state, setState] = useState('disconnected');
  const [error, setError] = useState('');
  const [history, setHistory] = useState<{role:string;text:string}[]>([]);
  const ws = useRef<WebSocket | null>(null), audio = useRef<AudioSession | null>(null);
  const active = useRef(false), callbacks = useRef({onResult});
  callbacks.current = {onResult};
  function stop() { active.current = false; ws.current?.close(); ws.current = null; audio.current?.close(); audio.current = null; setState('disconnected'); }
  useEffect(() => () => { active.current = false; ws.current?.close(); audio.current?.close(); }, []);
  async function start() {
    if (active.current) return;
    active.current = true; setError(''); setState('connecting');
    try {
      const sound = new AudioSession(); audio.current = sound;
      let pendingReview:string|null=null, turnComplete=false;
      function acknowledgeReview(){if(pendingReview&&turnComplete&&!sound.playing.size&&ws.current?.readyState===WebSocket.OPEN){ws.current.send(JSON.stringify({type:'review_ready',confirmation_id:pendingReview}));pendingReview=null;}}
      sound.onIdle = () => { if (active.current) {setState('listening');acknowledgeReview();} };
      await sound.start(buffer => { if (ws.current?.readyState === WebSocket.OPEN && ws.current.bufferedAmount < 65536) ws.current.send(buffer); });
      const token = await session();
      if (!active.current) return;
      const url = new URL(`${origin}/api/v1/voice/session`, location.href); url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
      const socket = new WebSocket(url); ws.current = socket;
      let ready = false;
      const timer = window.setTimeout(() => { if (!ready) {setError('Voice connection timed out. Please reconnect.'); stop();} }, 20000);
      socket.onopen = () => socket.send(JSON.stringify({type:'auth', token, language}));
      socket.onmessage = event => {
        try {
          const data = JSON.parse(event.data);
          if (data.type === 'state') { ready = true; clearTimeout(timer); setState(data.state); }
          if (data.type === 'error') { setError(data.message); stop(); }
          if (data.type === 'audio') { turnComplete=false;sound.play(data.data); setState('speaking'); }
          if (data.type === 'interrupted') { pendingReview=null; sound.interrupt(); setState('listening'); }
          if (data.type === 'turn_complete') {turnComplete=true;acknowledgeReview();if(!sound.playing.size)setState('listening');}
          if (data.type === 'transcript') setHistory(items => {
            const copy = [...items];
            if (copy.at(-1)?.role === data.role) copy[copy.length-1] = {role:data.role,text:copy[copy.length-1].text + data.text};
            else copy.push({role:data.role,text:data.text});
            return copy.slice(-40);
          });
          if (data.type === 'tool_result') {
            if(data.ok && data.name==='set_response_language') setLanguage(data.data.language);
            if(data.ok){callbacks.current.onResult(data.data,data.name);setError('');}
            if(data.data?.confirmation_required&&data.data.action==='place_order'){pendingReview=data.data.confirmation_id;turnComplete=false;}
            if (!data.ok) setError(data.error?.message || 'The shopping action failed.');
          }
        } catch (e) { setError(e instanceof Error ? e.message : 'Audio playback failed.'); stop(); }
      };
      socket.onerror = () => setError('Voice connection failed. Check the backend and reconnect.');
      socket.onclose = () => { clearTimeout(timer); if (active.current) { setError('Voice disconnected. Reconnect to continue; your cart is saved.'); stop(); } };
    } catch (e) { setError(e instanceof DOMException && e.name === 'NotAllowedError' ? 'Microphone permission was denied. Allow microphone access in your browser and try again.' : e instanceof Error ? e.message : 'Could not start the microphone.'); stop(); }
  }
  function sendText(text: string) { if (ws.current?.readyState === WebSocket.OPEN) { ws.current.send(JSON.stringify({type:'text',text})); setHistory(h=>[...h,{role:'user',text}]); setState('processing'); } }
  return {state,error,history,start,stop,sendText,language,setLanguage};
}
