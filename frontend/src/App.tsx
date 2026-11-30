import { useCallback, useEffect, useState } from 'react';
import { AudioLines, ShoppingBag, Package, ShieldCheck, Languages } from 'lucide-react';
import { api } from './services/api';
import { type Product, type Cart as CartType, type Order, type Quote, type Ticket, type Confirmation as Proposal } from './types';
import { Catalogue } from './components/Catalogue';
import { Cart } from './components/Cart';
import { VoiceAssistant } from './components/VoiceAssistant';
import { Orders } from './components/Orders';
import { Confirmation } from './components/Confirmation';
import { Checkout } from './components/Checkout';
import { Support } from './components/Support';
import { Reviews } from './components/Reviews';

export default function App() {
  const [products,setProducts]=useState<Product[]>([]),[cart,setCart]=useState<CartType>({items:[],total:0}),[orders,setOrders]=useState<Order[]>([]);
  const [checkout,setCheckout]=useState<Quote|null>(null),[review,setReview]=useState<Product|null>(null),[tickets,setTickets]=useState<Ticket[]>([]);
  const [query,setQuery]=useState(''),[tab,setTab]=useState('shop'),[busy,setBusy]=useState(false),[loading,setLoading]=useState(true),[error,setError]=useState(''),[notice,setNotice]=useState(''),[proposal,setProposal]=useState<Proposal|null>(null);
  const refresh=useCallback(async()=>{try {const [p,c,o]=await Promise.all([api<{products:Product[]}>('/products'),api<CartType>('/cart'),api<{orders:Order[]}>('/orders')]);setProducts(p.products);setCart(c);setOrders(o.orders);setError('');} catch(e){setError(e instanceof Error?e.message:'Could not load shopping data.');}finally{setLoading(false);}},[]);
  useEffect(()=>{void refresh();},[refresh]);
  async function loadProducts(){const r=await api<{products:Product[]}>('/products');setProducts(r.products);}
  async function loadOrders(){const r=await api<{orders:Order[]}>('/orders');setOrders(r.orders);}
  async function loadTickets(){const r=await api<{tickets:Ticket[]}>('/support/tickets');setTickets(r.tickets);}
  async function openTab(next:string){setTab(next);try{if(next==='orders')await loadOrders();if(next==='support')await loadTickets();}catch(e){setError(e instanceof Error?e.message:'Could not load records.');}}
  function handleResult(result: any, name='') {
    if(name==='get_order_history')setOrders(result.orders);
    if(name==='track_order')setOrders(orders=>orders.some(o=>o.id===result.id)?orders.map(o=>o.id===result.id?result:o):[result,...orders]);
    if(result.confirmation_required){setCheckout(null);setProposal(result);}
    else if(result.checkout_required){setCheckout(result.summary);}
    else if(result.missing_fields){setCheckout(result);}
    if(result.items && result.currency && !('subtotal' in result))setCart(result);
    if(name==='confirm_order'){setProposal(null);setCheckout(null);setNotice('Demo order confirmed. Cash on delivery.');setCart({items:[],total:0});void loadProducts().catch(e=>setError(e.message));void loadOrders().catch(e=>setError(e.message));}
    if(name==='file_complaint'||name==='get_complaint_status'){setNotice(`Complaint ${result.reference}: ${result.status}`);void loadTickets().catch(e=>setError(e.message));}
    if(['add_to_cart','update_cart','remove_from_cart','clear_cart'].includes(name)){setProposal(null);setCheckout(null);}
  }
  async function act(path:string,method='POST',body?:unknown) {
    if(busy)return;setBusy(true);setError('');setNotice('');
    try {
      const result=await api<any>(path,method,body);
      if(path.startsWith('/cart')){setCart(result);setProposal(null);setCheckout(null);setNotice('Your basket is updated.');}
      else {
        handleResult(result);
        if(path==='/confirmations'){setProposal(null);setCheckout(null);if(proposal?.action==='place_order'){setCart({items:[],total:0});void loadProducts().catch(e=>setError(e.message));}await loadOrders();setNotice(`Demo status: ${result.status}`);}
        else if(path.startsWith('/orders/')&&!result.confirmation_required){await loadOrders();setNotice(`Demo status: ${result.status}`);}
        else if(path.startsWith('/support/')){await loadTickets();setNotice(`Complaint ${result.reference}: ${result.status}`);}
      }
    }catch(e){setError(e instanceof Error?e.message:'Action failed.');}finally{setBusy(false);}
  }
  async function openCheckout(){setBusy(true);setError('');try{setCheckout(await api<Quote>('/checkout'));}catch(e){setError(e instanceof Error?e.message:'Could not review order.');}finally{setBusy(false);}}
  async function saveCheckout(name:string,address:string,coupon:string){
    setBusy(true);setError('');try{
      await api('/checkout/delivery','PUT',{billing_name:name,delivery_address:address});
      await api('/checkout/coupon','PUT',{code:coupon});
      handleResult(await api('/orders','POST'));
    }catch(e){setError(e instanceof Error?e.message:'Could not prepare checkout.');}finally{setBusy(false);}
  }
  const filtered=products.filter(p=>`${p.name} ${p.brand} ${p.aliases}`.toLowerCase().includes(query.toLowerCase()));
  return <><header className="header"><a className="logo" href="/" aria-label="BolSaathi home"><span><AudioLines size={26}/></span>Bol<span className="logo-light">Saathi</span></a><nav aria-label="Main navigation"><button className={tab==='shop'?'selected':''} onClick={()=>void openTab('shop')}><ShoppingBag size={18}/> Shop essentials</button><button className={tab==='orders'?'selected':''} onClick={()=>void openTab('orders')}><Package size={18}/> My orders {orders.length>0&&<span className="nav-count">{orders.length}</span>}</button><button className={tab==='support'?'selected':''} onClick={()=>void openTab('support')}>Support</button></nav><span className="demo-pill">DEMO STORE</span></header>
    <main><section className="hero"><div><p className="eyebrow"><span className="little-line"/> EVERYDAY SHOPPING, MADE HUMAN</p><h1>Aap boliye.<br/><span>Shopping ho jayegi.</span></h1><p>Your everyday essentials, just a conversation away.<br className="desktop-break"/> A little help, in the language that feels like home.</p><div className="hero-features"><span><Languages size={18}/> Hindi · English · Hinglish</span><span><ShieldCheck size={18}/> You’re always in control</span></div></div><div className="hero-note"><span className="note-icon">“</span><p>“Mujhe aadha litre<br/>doodh chahiye.”</p><span>बस इतना कहना है।</span><div className="wave" aria-hidden="true">{Array.from({length:17},(_,i)=><i key={i} style={{height:`${12+Math.sin(i*1.7)**2*32}px`}}/>)}</div></div></section>
    {error&&<div className="alert" role="alert">{error} <button onClick={()=>void refresh()}>Retry loading</button></div>}{notice&&<div className="notice" role="status">{notice}</div>}
    <div className="layout"><div>{loading?<div className="empty" role="status">Loading your essentials…</div>:tab==='shop'?<Catalogue products={filtered} query={query} setQuery={setQuery} busy={busy} review={setReview} add={p=>void act('/cart/items','POST',{variant_id:p.variant_id,quantity:1})}/>:tab==='support'?<Support tickets={tickets} orders={orders} busy={busy} file={body=>void act('/support/tickets','POST',body)} resolve={(id,status,resolution)=>void act(`/support/tickets/${id}`,'PATCH',{status,resolution})}/>:<Orders orders={orders} busy={busy} action={(id,action,reason)=>void act(`/orders/${id}/${action==='return-status'?'returns':action}`,action==='return-status'?'GET':'POST',reason?{reason}:undefined)}/>}<div className="trust-note"><ShieldCheck size={20}/><p>A little reassurance: every order needs your confirmation.<br/><span>This demo never charges you or sends a delivery.</span></p></div></div><aside><VoiceAssistant result={handleResult}/><Cart cart={cart} busy={busy} checkout={()=>void openCheckout()} update={(id,n)=>void act(`/cart/items/${id}`,n?'PATCH':'DELETE',n?{quantity:n}:undefined)}/></aside></div></main><footer><span>BolSaathi <span className="muted">· A little help, every day.</span></span><span>Made for conversations. Built for everyone.</span></footer>
    {checkout&&<Checkout error={error} quote={checkout} busy={busy} save={saveCheckout} close={()=>setCheckout(null)}/>}
    {review&&<Reviews product={review} close={()=>setReview(null)} updated={()=>void refresh()}/>}
    {proposal&&<Confirmation error={error} proposal={proposal} busy={busy} close={()=>setProposal(null)} confirm={()=>void act('/confirmations','POST',{confirmation_id:proposal.confirmation_id})}/>}</>;
}
