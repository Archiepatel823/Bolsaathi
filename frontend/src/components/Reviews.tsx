import { useEffect, useRef, useState } from 'react';
import { Star } from 'lucide-react';
import { api } from '../services/api';
import type { Product } from '../types';

export function Reviews({product,close,updated}:{product:Product;close:()=>void;updated:()=>void}) {
  const dialog=useRef<HTMLDialogElement>(null);
  const [stars,setStars]=useState(0),[comment,setComment]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('');
  const [reviews,setReviews]=useState<{id:string;stars:number;comment:string;is_demo:boolean;mine:boolean}[]>([]);
  useEffect(()=>{dialog.current?.showModal();void api<{reviews:typeof reviews}>(`/products/${product.id}/reviews`).then(r=>{setReviews(r.reviews);const mine=r.reviews.find(i=>i.mine);if(mine){setStars(mine.stars);setComment(mine.comment);}}).catch(e=>setError(e.message));},[product.id]);
  async function save(){setBusy(true);try{const r=await api<{reviews:typeof reviews}>(`/products/${product.id}/reviews`,'PUT',{stars,comment});setReviews(r.reviews);updated();setError('');}catch(e){setError(e instanceof Error?e.message:'Could not save review.');}finally{setBusy(false);}}
  return <dialog ref={dialog} onCancel={close} aria-labelledby="reviews-title"><h2 id="reviews-title">{product.name} reviews</h2><p className="muted">Sample reviews are marked Demo. One editable review per guest and product; not verified purchases.</p><div className="stars" role="group" aria-label="Your star rating">{[1,2,3,4,5].map(n=><button key={n} aria-label={`${n} star${n>1?'s':''}`} aria-pressed={stars===n} onClick={()=>setStars(n)}><Star fill={n<=stars?'currentColor':'none'}/></button>)}</div><label>Your review<textarea value={comment} maxLength={1000} onChange={e=>setComment(e.target.value)}/></label>{error&&<p role="alert">{error}</p>}<div className="dialog-actions"><button onClick={close}>Close</button><button className="primary" disabled={!stars || busy} onClick={()=>void save()}>{busy?'Saving…':'Save review'}</button></div><div className="review-list">{reviews.map(r=><article key={r.id}><strong>{r.stars}/5 ★ {r.is_demo?'· Demo':r.mine?'· Your review':'· Guest review'}</strong><p>{r.comment}</p></article>)}</div></dialog>;
}
