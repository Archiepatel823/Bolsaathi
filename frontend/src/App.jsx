import { useCallback, useEffect, useRef, useState } from 'react'
import { ArrowDown, ArrowRight, AudioLines, Check, ChevronDown, CircleHelp, Headphones, LoaderCircle, Mic, PackageCheck, Plus, Search, Send, ShoppingBag, ShoppingCart, Sparkles, Volume2, X } from 'lucide-react'
import { api } from './api'

function encodeWav(samples, sampleRate) {
  const buffer = new ArrayBuffer(44 + samples.length * 2), view = new DataView(buffer)
  const write = (offset, value) => [...value].forEach((c, i) => view.setUint8(offset + i, c.charCodeAt(0)))
  write(0, 'RIFF'); view.setUint32(4, 36 + samples.length * 2, true); write(8, 'WAVE'); write(12, 'fmt ')
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true); view.setUint32(24, sampleRate, true)
  view.setUint32(28, sampleRate * 2, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true); write(36, 'data'); view.setUint32(40, samples.length * 2, true)
  let offset = 44
  for (let i = 0; i < samples.length; i++, offset += 2) { const s = Math.max(-1, Math.min(1, samples[i])); view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true) }
  return new Blob([buffer], { type: 'audio/wav' })
}

function useRecorder() {
  const [recording, setRecording] = useState(false), [error, setError] = useState('')
  const ctx = useRef(null), processor = useRef(null), stream = useRef(null), chunks = useRef([])
  const start = async () => {
    setError('')
    try {
      stream.current = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } })
      ctx.current = new AudioContext(); const input = ctx.current.createMediaStreamSource(stream.current)
      processor.current = ctx.current.createScriptProcessor(4096, 1, 1); chunks.current = []
      processor.current.onaudioprocess = e => chunks.current.push(new Float32Array(e.inputBuffer.getChannelData(0)))
      const silentOutput = ctx.current.createGain(); silentOutput.gain.value = 0
      input.connect(processor.current); processor.current.connect(silentOutput); silentOutput.connect(ctx.current.destination); setRecording(true)
    } catch { setError('Microphone access is unavailable. You can type your request below.') }
  }
  const stop = async () => {
    if (!recording) return null
    processor.current?.disconnect(); stream.current?.getTracks().forEach(t => t.stop()); await ctx.current?.close(); setRecording(false)
    const raw = new Float32Array(chunks.current.reduce((n, a) => n + a.length, 0)); let pos = 0
    chunks.current.forEach(a => { raw.set(a, pos); pos += a.length })
    const sourceRate = ctx.current?.sampleRate || 44100, targetRate = 16000, ratio = sourceRate / targetRate
    const out = new Float32Array(Math.floor(raw.length / ratio))
    for (let i = 0; i < out.length; i++) { const start = Math.floor(i * ratio), end = Math.floor((i + 1) * ratio); let sum = 0; for (let j = start; j < Math.max(start + 1, end); j++) sum += raw[j] || 0; out[i] = sum / Math.max(1, end - start) }
    if (!out.length) { setError('Recording was empty. Please try again.'); return null }
    return encodeWav(out, targetRate)
  }
  return { recording, error, start, stop }
}

const money = n => `₹${Number(n || 0).toLocaleString('en-IN', { maximumFractionDigits: 0 })}`

export default function App() {
  const [products, setProducts] = useState([]), [cart, setCart] = useState({ items: [], total: 0, item_count: 0 }), [orders, setOrders] = useState([])
  const [query, setQuery] = useState(''), [sort, setSort] = useState('relevance'), [tab, setTab] = useState('shop'), [busy, setBusy] = useState(false), [toast, setToast] = useState('')
  const [messages, setMessages] = useState([{ role: 'assistant', text: 'Namaste! Aaj kya mangwana hai? Hindi, English ya Hinglish mein boliye ya type kijiye.' }])
  const [draft, setDraft] = useState(''), [transcript, setTranscript] = useState(''), [service, setService] = useState(null)
  const listRef = useRef(null), recorder = useRecorder()
  const refresh = useCallback(async () => {
    try { const [p, c, o, h] = await Promise.all([api.products(), api.cart(), api.orders(), fetch(`${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}/api/health`).then(r => r.json())]); setProducts(p.products); setCart(c); setOrders(o.orders); setService(h) }
    catch (e) { setToast(e.message) }
  }, [])
  useEffect(() => { refresh() }, [refresh])
  useEffect(() => { listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: 'smooth' }) }, [messages, busy])
  const flash = text => { setToast(text); window.setTimeout(() => setToast(''), 3200) }
  const add = async p => { try { setCart(await api.add(p.id)); flash(`${p.name} added to your basket`) } catch (e) { flash(e.message) } }
  const search = async (text = query) => { setQuery(text); try { setProducts((await api.products(text, sort)).products) } catch (e) { flash(e.message) } }
  const speak = text => { if (!('speechSynthesis' in window)) return; window.speechSynthesis.cancel(); const u = new SpeechSynthesisUtterance(text); u.lang = /[\u0900-\u097F]/.test(text) ? 'hi-IN' : 'en-IN'; u.rate = 0.94; window.speechSynthesis.speak(u) }
  const submit = async (text = draft) => {
    const value = text.trim(); if (!value || busy) return
    setDraft(''); setTranscript(''); setMessages(m => [...m, { role: 'user', text: value }]); setBusy(true)
    try {
      const result = await api.chat(value)
      setMessages(m => [...m, { role: 'assistant', text: result.message, provider: result.provider, confirmation: result.requires_confirmation }])
      if (result.data?.products?.length) setProducts(result.data.products)
      await refresh()
      if (result.provider !== 'gemini') setService(s => s ? { ...s, assistant: 'demo-fallback' } : s)
    } catch (e) { setMessages(m => [...m, { role: 'assistant', text: `${e.message} You can try again or use the catalogue.` }]) }
    finally { setBusy(false) }
  }
  const voice = async () => {
    if (recorder.recording) {
      setBusy(true)
      try { const wav = await recorder.stop(); if (!wav) return; const res = await api.transcribe(wav); setTranscript(res.text); setDraft(res.text) }
      catch (e) { flash(e.message) }
      finally { setBusy(false) }
    } else await recorder.start()
  }
  const confirm = () => submit('Haan, confirm')
  const update = async (item, quantity) => { try { setCart(quantity < 1 ? await api.remove(item.product_id) : await api.update(item.product_id, quantity)) } catch (e) { flash(e.message) } }

  return <div className="app-shell">
    <header className="topbar"><a className="brand" href="#shop"><span className="brand-mark"><AudioLines size={21}/></span><span>Bol<span>Saathi</span><small>SHOPPING MADE SIMPLE</small></span></a><div className="top-actions"><span className="language"><span className="live-dot"/> Hindi · English · Hinglish <ChevronDown size={14}/></span><button className="icon-btn help" onClick={() => { setTab('help'); document.querySelector('#assistant')?.scrollIntoView({ behavior: 'smooth' }) }} aria-label="Help"><CircleHelp size={19}/></button><button className="cart-pill" onClick={() => setTab(tab === 'cart' ? 'shop' : 'cart')}><ShoppingCart size={17}/><span>Basket</span><b>{cart.item_count}</b></button></div></header>
    <main>
      <section className="hero"><div className="hero-copy"><div className="eyebrow"><Sparkles size={14}/> YOUR FRIENDLY SHOPPING SAATHI</div><h1>Ghar ka samaan,<br/><em>bas boliye.</em></h1><p>Apni zubaan mein boliye. Hum dhoondhenge, aapke liye.</p><div className="hero-tags"><span>● Simple to use</span><span>● Made for everyone</span></div></div><div className="hero-art" aria-hidden="true"><div className="sun"/><div className="bag-art"><ShoppingBag size={52} strokeWidth={1.2}/><span className="leaf">✳</span></div><div className="art-note note-one">Aapki list, aapki zubaan</div><div className="art-note note-two">Namaste! 🙏</div></div></section>

      <div className="content-grid"><section className="catalogue" id="shop">
        <div className="section-heading"><div><div className="eyebrow muted">THE EVERYDAY ESSENTIALS</div><h2>{tab === 'cart' ? 'Aapka basket' : tab === 'orders' ? 'Aapke orders' : tab === 'help' ? 'Hum kaise madad karein?' : 'Aaj kya chahiye?'}</h2></div><div className="tabs"><button className={tab === 'shop' ? 'active' : ''} onClick={() => setTab('shop')}>Shop</button><button className={tab === 'cart' ? 'active' : ''} onClick={() => setTab('cart')}>Basket <span>{cart.item_count}</span></button><button className={tab === 'orders' ? 'active' : ''} onClick={() => setTab('orders')}>Orders</button></div></div>
        {tab === 'shop' && <><div className="search-row"><div className="searchbox"><Search size={18}/><input value={query} onChange={e => setQuery(e.target.value)} onKeyDown={e => e.key === 'Enter' && search()} placeholder="Search atta, doodh, chai patti…"/><button aria-label="Search" onClick={() => search()}><ArrowRight size={17}/></button></div><select value={sort} onChange={e => { setSort(e.target.value); api.products(query, e.target.value).then(r => setProducts(r.products)) }}><option value="relevance">Popular</option><option value="price">Price: low to high</option></select></div><div className="product-grid">{products.map((p, i) => <article className="product-card" key={p.id}><div className={`product-visual visual-${i % 4}`}><span className="product-symbol">{p.category === 'Dairy' ? '🥛' : p.category === 'Beverages' ? '🍵' : '🌾'}</span><span className="stock">{p.stock > 0 ? 'In stock' : 'Sold out'}</span></div><div className="product-info"><div className="brand-name">{p.brand} <span>· {p.category}</span></div><h3>{p.name}</h3><p className="unit">{p.unit}</p><div className="product-buy"><div><b>{money(p.price)}</b><small>per {p.unit}</small></div><button className="add-button" onClick={() => add(p)} disabled={!p.stock} aria-label={`Add ${p.name}`}><Plus size={17}/> Add</button></div></div></article>)}</div>{!products.length && <div className="empty"><Search size={26}/><p>No products found. Try another word, or ask your Saathi.</p></div>}</>}
        {tab === 'cart' && <div className="cart-view">{cart.items.length ? <>{cart.items.map(item => <div className="cart-row" key={item.product_id}><div className="mini-product">🛍️</div><div className="cart-name"><b>{item.name}</b><small>{money(item.price)} · {item.unit}</small></div><div className="stepper"><button onClick={() => update(item, item.quantity - 1)}>−</button><span>{item.quantity}</span><button onClick={() => update(item, item.quantity + 1)}>+</button></div><b>{money(item.line_total)}</b></div>)}<div className="cart-total"><span>Basket total</span><b>{money(cart.total)}</b></div><p className="demo-note">Demo checkout only · No payment will be taken</p><button className="checkout" onClick={() => { setTab('shop'); submit('Place order') }}><PackageCheck size={18}/> Continue with voice assistant <ArrowRight size={17}/></button></> : <div className="empty"><ShoppingCart size={27}/><p>Your basket is empty. Add something you need.</p><button className="text-btn" onClick={() => setTab('shop')}>Browse groceries <ArrowRight size={16}/></button></div>}</div>}
        {tab === 'orders' && <div className="orders-view">{orders.length ? orders.map(o => <div className="order-row" key={o.id}><div className="order-icon"><PackageCheck size={20}/></div><div><b>{o.id}</b><small>{new Date(o.created_at + 'Z').toLocaleString('en-IN', { dateStyle: 'medium' })} · {money(o.total)}</small></div><span className="status">{o.status}</span></div>) : <div className="empty"><PackageCheck size={27}/><p>Your demo orders will appear here.</p></div>}<p className="demo-note">Orders are simulated for this demo. No retailer or delivery service is connected.</p></div>}
        {tab === 'help' && <div className="help-view"><div className="help-line"><span>01</span><div><b>Bolkar dhoondhiye</b><p>Hindi, English, ya Hinglish mein grocery ka naam boliye.</p></div></div><div className="help-line"><span>02</span><div><b>Basket manage kijiye</b><p>“Mere cart mein kya hai?” ya “Amul doodh add karo.”</p></div></div><div className="help-line"><span>03</span><div><b>Demo order confirm kijiye</b><p>Order, cancellation, aur return requests se pehle aapse confirmation li jayegi.</p></div></div><button className="text-btn" onClick={() => setTab('shop')}>Start shopping <ArrowRight size={16}/></button></div>}
      </section>

      <aside className="assistant-card" id="assistant"><div className="assistant-head"><div className="saathi-avatar"><AudioLines size={20}/><span/></div><div><h3>Aapka Saathi</h3><p><span className="live-dot"/> Yahin hoon, boliye</p></div><button className="icon-btn sound-btn" title="Read last answer aloud" onClick={() => { const last = [...messages].reverse().find(m => m.role === 'assistant'); if (last) speak(last.text) }}><Volume2 size={17}/></button></div><div className="chat-body" ref={listRef}>{messages.map((m,i) => <div className={`message ${m.role}`} key={i}><div className="bubble">{m.text}{m.provider && <small className="provider">{m.provider === 'gemini' ? 'Gemini assistant' : 'Demo assistant'}</small>}{m.confirmation && <button className="confirm-btn" onClick={confirm}><Check size={16}/> Haan, confirm kijiye</button>}</div></div>)}{busy && <div className="message assistant"><div className="bubble typing"><i/><i/><i/></div></div>}</div><div className="voice-area"><div className="voice-prompt">{recorder.recording ? <><span className="recording-dot"/> Sun raha hoon… bolna khatam ho to stop karein</> : busy ? <><LoaderCircle className="spin" size={15}/> Aapki baat samajh raha hoon…</> : <><span className="prompt-star">✳</span> Tap karke boliye — Hindi, English, Hinglish</>}</div><button className={`mic-button ${recorder.recording ? 'recording' : ''}`} onClick={voice} disabled={busy} aria-label={recorder.recording ? 'Stop recording' : 'Start voice input'}>{busy ? <LoaderCircle className="spin" size={24}/> : recorder.recording ? <X size={25}/> : <Mic size={25}/>}</button><span className="mic-caption">{recorder.recording ? 'STOP' : 'TAP TO SPEAK'}</span>{(recorder.error || service?.voice === 'unconfigured') && <div className="voice-hint">{recorder.error || 'Voice service needs a Wispr API key.'} <span>Type below any time.</span></div>}</div><div className="chat-compose">{transcript && <div className="transcript-preview"><span>Heard:</span> {transcript}<button onClick={() => setTranscript('')} aria-label="Clear transcript"><X size={13}/></button></div>}<div className="compose-row"><input value={draft} onChange={e => setDraft(e.target.value)} onKeyDown={e => e.key === 'Enter' && submit()} placeholder="Ya yahan type kijiye…" aria-label="Type your message"/><button onClick={() => submit()} disabled={!draft.trim() || busy} aria-label="Send"><Send size={17}/></button></div><div className="privacy-line"><span>🔒</span> Your voice is only used to understand your request</div></div><div className="assistant-footer"><Headphones size={13}/> Made for simple, friendly shopping</div></aside></div>
      <section className="trust-strip"><div><span>◉</span><b>Easy for everyone</b><small>Large, clear controls</small></div><div><span>⌁</span><b>Your language</b><small>Hindi, English & Hinglish</small></div><div><span>♡</span><b>Safe by design</b><small>Confirm before ordering</small></div><div><span>✳</span><b>Simple & secure</b><small>No payment details stored</small></div></section>
    </main><footer><a className="brand footer-brand"><span className="brand-mark"><AudioLines size={18}/></span><span>Bol<span>Saathi</span><small>SHOPPING MADE SIMPLE</small></span></a><p>Made with care for everyday shopping <span>♥</span></p><span className="demo-label">DEMO EXPERIENCE</span></footer>{toast && <div className="toast"><Check size={16}/>{toast}<button onClick={() => setToast('')}><X size={14}/></button></div>}
  </div>
}
