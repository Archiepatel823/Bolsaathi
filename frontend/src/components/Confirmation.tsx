import { useEffect, useRef } from 'react';
import { money, type Confirmation as Proposal } from '../types';
export function Confirmation({proposal,busy,confirm,close}:{proposal:Proposal;busy:boolean;confirm:()=>void;close:()=>void}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(()=>{dialog.current?.showModal();},[]);
  return <dialog ref={dialog} onCancel={e=>{e.preventDefault();if(!busy)close();}} aria-labelledby="confirm-title"><p className="eyebrow">PLEASE REVIEW</p><h2 id="confirm-title">{proposal.action==='place_order'?'Place this demo order?':proposal.action==='cancel_order'?'Cancel this demo order?':'Submit this demo return?'}</h2>{proposal.summary.order_number && <p>{proposal.summary.order_number}</p>}{proposal.summary.items?.map((i,n)=><p key={n}>{i.quantity} × {i.name} · {i.size}</p>)}{proposal.summary.total!==undefined && <p className="confirm-total">Total {money(proposal.summary.total)}</p>}{proposal.summary.reason && <p>Reason: {proposal.summary.reason}</p>}<p className="muted">This is a simulation. No payment, delivery or actual refund will occur.</p><div className="dialog-actions"><button disabled={busy} onClick={close}>Not now</button><button className="primary" disabled={busy} onClick={confirm}>{busy?'Working…':'Confirm / पुष्टि करें'}</button></div></dialog>;
}
