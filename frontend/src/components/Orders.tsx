import { useState } from 'react';
import { PackageCheck } from 'lucide-react';
import { money, type Order } from '../types';
export function Orders({orders,busy,action}:{orders:Order[];busy:boolean;action:(id:string,action:string,reason?:string)=>void}) {
  const [reasons,setReasons] = useState<Record<string,string>>({});
  return <section className="orders"><p className="eyebrow">ALL IN ONE PLACE</p><h2>Your demo orders</h2>{!orders.length && <div className="empty"><PackageCheck size={40}/><p>Your first order is just a conversation away.</p></div>}{orders.map(o=><article className="order-card" key={o.id}>
    <div className="section-head"><div><h3>{o.order_number}</h3><p className="muted">{new Date(o.created_at+'Z').toLocaleString()}</p></div><span className="status-badge">{o.status.replaceAll('_',' ')} · demo</span></div>
    <p>{o.timeline.current_description}</p><ol className="timeline">{o.timeline.stages.map(s=><li key={s.key} className={s.completed?'complete':''}><span>{s.completed?'✓':'○'}</span><div><strong>{s.label}</strong><small>{s.description}</small></div></li>)}</ol>
    <details><summary>Tracking history</summary>{o.timeline.events.map((e,i)=><p key={i}>{new Date(e.at+'Z').toLocaleString()} · {e.description}</p>)}</details>
    {o.items.map((i,n)=><p key={n}>{i.quantity} × {i.name} <span className="muted">({i.size})</span> · {money(i.price*i.quantity)}</p>)}
    <p className="muted">Items {money(o.subtotal)} + delivery {money(o.shipping)} − discount {money(o.discount)} {o.coupon_code && `(${o.coupon_code})`}</p><strong>Total {money(o.total)}</strong><p>{o.billing_name} · {o.delivery_address}</p><p className="muted">Cash on delivery · simulated</p>
    <div className="order-actions">{['confirmed','packed'].includes(o.status)&&<button disabled={busy} onClick={()=>action(o.id,'cancel')}>Cancel order</button>}{o.status==='delivered'&&<><input aria-label={`Return reason for ${o.order_number}`} placeholder="Reason for return" maxLength={500} value={reasons[o.id]||''} onChange={e=>setReasons({...reasons,[o.id]:e.target.value})}/><button disabled={busy||(reasons[o.id]||'').trim().length<3} onClick={()=>action(o.id,'returns',reasons[o.id])}>Request return</button><button disabled={busy} onClick={()=>action(o.id,'return-status')}>Return status</button></>}</div>
    {o.timeline.next_stage&&<details className="demo-controls"><summary>Developer demo controls</summary><p className="muted">Advance this guest's simulated order, then ask Saathi where it is.</p><button disabled={busy} onClick={()=>action(o.id,'advance-stage')}>Advance to {o.timeline.next_stage.replaceAll('_',' ')}</button></details>}
  </article>)}</section>;
}
