import { Plus, Search, ShoppingBag } from 'lucide-react';
import { money, type Product } from '../types';
const symbols: Record<string,string> = {milk:'🥛',atta:'🌾',butter:'🧈',tea:'🍵',oil:'🌻',rice:'🍚',salt:'🧂'};
export function Catalogue({products,query,setQuery,add,busy}:{products:Product[];query:string;setQuery:(q:string)=>void;add:(p:Product)=>void;busy:boolean}) {
  return <section className="catalogue" aria-labelledby="catalogue-title"><div className="section-head"><div><p className="eyebrow">THE EVERYDAY EDIT</p><h2 id="catalogue-title">Good things for your home</h2></div><span className="count">{products.length} essentials</span></div>
    <label className="search"><Search size={21}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search milk, atta, chai…" aria-label="Search products"/><kbd>हिंदी / English</kbd></label>
    <div className="product-grid">{products.map(p => <article className="product" key={p.variant_id}><div className={`product-art art-${p.name.toLowerCase().split(' ').at(-1)}`}><span aria-hidden="true">{Object.entries(symbols).find(([key])=>p.name.toLowerCase().includes(key))?.[1] || '🛍️'}</span><span className="pack-label">{p.brand}<small>{p.size}</small></span></div><div className="product-content"><p className="brand">{p.brand}</p><h3>{p.name}</h3><p className="muted">{p.size} · {p.stock > 0 ? 'In stock' : 'Sold out'}</p><div className="product-bottom"><strong>{money(p.price)}</strong><button className="add-button" disabled={busy || !p.stock} onClick={()=>add(p)} aria-label={`Add ${p.name}, ${p.size} to cart`}><Plus size={18}/> Add</button></div></div></article>)}</div>
    {!products.length && <div className="empty"><ShoppingBag/><p>No matching essentials. Try a product or brand name.</p></div>}
  </section>;
}
