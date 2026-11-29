import { Minus, Plus, ShoppingBasket, Trash2 } from 'lucide-react';
import { money, type Cart as CartType } from '../types';
export function Cart({cart,busy,update,checkout}:{cart:CartType;busy:boolean;update:(id:string,n:number)=>void;checkout:()=>void}) {
  const count = cart.items.reduce((n,i)=>n+i.quantity,0);
  return <section className="cart-panel"><div className="section-head"><h2><ShoppingBasket size={23}/> Your basket</h2><span className="badge">{count}</span></div>
    {!count ? <div className="empty"><ShoppingBasket size={34}/><p>A little empty, for now.</p><span>Say what you need, or add an essential.</span></div> : cart.items.map(i=><div className="cart-item" key={i.variant_id}><div><h3>{i.name}</h3><p className="muted">{i.size} · {money(i.price)} each</p><div className="quantity"><button disabled={busy} aria-label={`Remove one ${i.name}`} onClick={()=>update(i.variant_id,i.quantity-1)}>{i.quantity===1?<Trash2 size={15}/>:<Minus size={15}/>}</button><span>{i.quantity}</span><button disabled={busy || i.quantity>=i.stock} aria-label={`Add one ${i.name}`} onClick={()=>update(i.variant_id,i.quantity+1)}><Plus size={15}/></button></div></div><strong>{money(i.price*i.quantity)}</strong></div>)}
    <div className="cart-total"><span>Subtotal</span><strong>{money(cart.total)}</strong></div><p className="demo-note">Demo order · No payment or delivery</p><button className="primary full" disabled={busy || !count} onClick={checkout}>Review demo order</button>
  </section>;
}
