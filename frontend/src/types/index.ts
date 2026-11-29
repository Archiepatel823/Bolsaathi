export interface Product { id: string; variant_id: string; name: string; brand: string; description: string; size: string; price: number; stock: number; }
export interface CartItem extends Product { item_id: string; quantity: number }
export interface Cart { items: CartItem[]; total: number }
export interface Order { id: string; order_number: string; status: string; total: number; created_at: string; items: {name:string;size:string;quantity:number;price:number}[] }
export interface Confirmation { confirmation_required: true; confirmation_id: string; action: string; summary: {items?: CartItem[]; total?:number; order_number?:string;reason?:string}; message: string }
export const money = (paise: number) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 }).format(paise / 100);
