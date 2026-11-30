"""Demo checkout, reviews, tracking and support, shared by REST and Live tools."""
from sqlalchemy import select, func
from app.models.entities import CheckoutDraft, Review, Product, OrderEvent, SupportTicket, now
from app.core.exceptions import DomainError

STAGES = [
    ('confirmed', 'Order confirmed', 'Your demo order has been received at the store.'),
    ('packed', 'Packed at store', 'Your items are packed and ready for dispatch.'),
    ('dispatched', 'Dispatched', 'Your parcel has left the store for the local delivery hub.'),
    ('out_for_delivery', 'Out for delivery', 'Your parcel is with the demo delivery partner.'),
    ('delivered', 'Delivered', 'Your demo delivery has been marked complete.'),
]


class DemoFeatures:
    def get_language_preference(self):
        from app.voice.languages import LANGUAGES, DOCUMENTED, language_policy
        language = self.session.preferred_language
        return {'language': language, 'instruction': language_policy(language),
                'languages': list(LANGUAGES), 'provider_listed': language in DOCUMENTED,
                'note': 'Regional dialect quality varies; unlisted dialects are best effort.'}

    def set_response_language(self, language, user_requested_change=False):
        current = self.session.preferred_language
        if current != 'auto' and language != current and not user_requested_change:
            return {**self.get_language_preference(), 'change_applied': False,
                    'message': 'Keep the current response language unless the user requests or clearly switches to another language.'}
        self.session.preferred_language = language
        self.db.flush()
        return {**self.get_language_preference(), 'change_applied': True}

    def draft(self):
        draft = self.db.scalar(select(CheckoutDraft).where(CheckoutDraft.session_id == self.session.id))
        if not draft:
            draft = CheckoutDraft(session_id=self.session.id)
            self.db.add(draft); self.db.flush()
        return draft

    def set_delivery_details(self, billing_name: str, delivery_address: str):
        if len(billing_name.strip()) < 2 or len(delivery_address.strip()) < 10:
            raise DomainError('Please provide a billing name and complete delivery address.', 422)
        draft = self.draft()
        draft.billing_name, draft.delivery_address = billing_name.strip(), delivery_address.strip()
        draft.delivery_confirmed_at = now()
        self.db.flush()
        return self.get_checkout_summary()

    def reuse_saved_delivery(self):
        draft = self.draft()
        if not draft.billing_name or not draft.delivery_address:
            raise DomainError('No saved billing details are available. Ask for a name and delivery address.', 409)
        draft.delivery_confirmed_at = now()
        self.db.flush()
        return self.get_checkout_summary()

    def get_eligible_coupons(self, subtotal=None):
        subtotal = self.get_cart()['total'] if subtotal is None else subtotal
        shipping = 0 if subtotal >= 49900 or subtotal == 0 else 4000
        coupons = []
        if subtotal:
            coupons.append({'code': 'SAATHI5', 'description': '5% off items, up to ₹50', 'savings': min(subtotal * 5 // 100, 5000)})
        if subtotal >= 30000:
            coupons.append({'code': 'SAVE30', 'description': '₹30 off items on ₹300 or more', 'savings': 3000})
        if subtotal >= 50000:
            coupons.append({'code': 'BASKET10', 'description': '10% off items, up to ₹100, on ₹500 or more', 'savings': min(subtotal // 10, 10000)})
        if subtotal >= 20000 and shipping:
            coupons.append({'code': 'FREESHIP', 'description': 'Free delivery on ₹200 or more', 'savings': shipping})
        coupons.sort(key=lambda c: (-c['savings'], c['code']))
        return {'coupons': coupons, 'best_code': coupons[0]['code'] if coupons else None, 'stackable': False, 'currency': 'INR', 'amount_unit': 'paise'}

    def apply_coupon(self, code: str):
        code = code.strip().upper()
        available = self.get_eligible_coupons()
        if code not in {'AUTO', 'NONE'} and code not in {c['code'] for c in available['coupons']}:
            raise DomainError('This coupon is not eligible for your current basket.', 409)
        self.draft().coupon_choice = code
        self.db.flush()
        return self.get_checkout_summary()

    def get_checkout_summary(self):
        cart, draft = self.get_cart(), self.draft()
        offers = self.get_eligible_coupons(subtotal=cart['total'])
        chosen = offers['best_code'] if draft.coupon_choice == 'AUTO' else draft.coupon_choice
        coupon = next((c for c in offers['coupons'] if c['code'] == chosen), None)
        subtotal = cart['total']
        shipping = 0 if subtotal >= 49900 or not subtotal else 4000
        discount = coupon['savings'] if coupon else 0
        missing = []
        if not draft.billing_name: missing.append('billing_name')
        if not draft.delivery_address: missing.append('delivery_address')
        saved_delivery = bool(draft.billing_name and draft.delivery_address)
        needs_delivery_confirmation = saved_delivery and draft.delivery_confirmed_at is None
        if needs_delivery_confirmation: missing.append('delivery_confirmation')
        if draft.coupon_choice is None: missing.append('coupon_choice')
        elif chosen not in ('NONE', None) and coupon is None: missing.append('eligible_coupon')
        return {
            'items': [{**item, 'line_total': item['price'] * item['quantity']} for item in cart['items']],
            'subtotal': subtotal, 'shipping': shipping, 'extra_charges': 0, 'discount': discount,
            'total': subtotal + shipping - discount, 'coupon_code': coupon['code'] if coupon else None,
            'coupon_choice': draft.coupon_choice, 'eligible_coupons': offers['coupons'], 'best_code': offers['best_code'],
            'billing_name': draft.billing_name, 'delivery_address': draft.delivery_address,
            'saved_delivery_present': saved_delivery, 'delivery_confirmation_required': needs_delivery_confirmation,
            'delivery_question': 'Read the saved billing name and address aloud and ask whether to reuse them for this order or change them.' if needs_delivery_confirmation else None,
            'payment_method': 'cash_on_delivery', 'payment_message': 'For security, this demo uses cash on delivery only. No online payment or real cash collection occurs.',
            'missing_fields': missing, 'ready': bool(cart['items']) and not missing,
            'currency': 'INR', 'amount_unit': 'paise', 'simulated': True,
        }

    def checkout_fingerprint(self, quote):
        # Reviews and display stock are not part of consent; prices, packs, address and charges are.
        return {**{key: quote[key] for key in ('subtotal', 'shipping', 'extra_charges', 'discount', 'total', 'coupon_code', 'billing_name', 'delivery_address', 'payment_method')},
                'items': [{k: item[k] for k in ('variant_id', 'quantity', 'price', 'name', 'size')} for item in quote['items']]}

    def rating_summary(self, product_id):
        if not hasattr(self, '_ratings'):
            from sqlalchemy import case
            rows = self.db.execute(select(Review.product_id, func.avg(Review.stars), func.count(Review.id), func.sum(case((Review.is_demo.is_(True), 1), else_=0))).group_by(Review.product_id)).all()
            self._ratings = {pid: {'average': round(float(avg), 1), 'count': count, 'demo_count': demo} for pid, avg, count, demo in rows}
        return self._ratings.get(product_id, {'average': 0, 'count': 0, 'demo_count': 0})

    def get_product_reviews(self, product_id):
        if not self.db.get(Product, product_id): raise DomainError('Product not found.', 404)
        reviews = self.db.scalars(select(Review).where(Review.product_id == product_id).order_by(Review.created_at.desc()).limit(50)).all()
        return {'product_id': product_id, 'rating': self.rating_summary(product_id), 'reviews': [
            {'id': r.id, 'stars': r.stars, 'comment': r.comment, 'is_demo': r.is_demo, 'mine': r.session_id == self.session.id} for r in reviews]}

    def submit_review(self, product_id, stars, comment=''):
        if not self.db.get(Product, product_id): raise DomainError('Product not found.', 404)
        review = self.db.scalar(select(Review).where(Review.product_id == product_id, Review.session_id == self.session.id))
        if not review:
            review = Review(product_id=product_id, session_id=self.session.id, stars=stars)
            self.db.add(review)
        review.stars, review.comment = stars, comment.strip()
        self.db.flush()
        if hasattr(self, '_ratings'): del self._ratings
        return self.get_product_reviews(product_id)

    def add_order_event(self, order, stage):
        description = next((s[2] for s in STAGES if s[0] == stage), 'This demo order was cancelled.')
        self.db.add(OrderEvent(order_id=order.id, stage=stage, description=description))
        self.db.flush()

    def order_timeline(self, order):
        events = self.db.scalars(select(OrderEvent).where(OrderEvent.order_id == order.id).order_by(OrderEvent.created_at, OrderEvent.id)).all()
        index = next((i for i, s in enumerate(STAGES) if s[0] == order.status), -1)
        return {'stages': [{'key': key, 'label': label, 'description': desc, 'completed': i <= index} for i, (key, label, desc) in enumerate(STAGES)],
                'events': [{'stage': e.stage, 'description': e.description, 'at': e.created_at.isoformat()} for e in events],
                'current_description': next((s[2] for s in STAGES if s[0] == order.status), 'This demo order was cancelled.'),
                'next_stage': STAGES[index + 1][0] if 0 <= index < len(STAGES) - 1 else None}

    def advance_order_stage(self, order_id):
        order = self.order(order_id)
        stage = self.order_timeline(order)['next_stage']
        if not stage: raise DomainError('This order has no further delivery stage.', 409)
        order.status = stage
        self.add_order_event(order, stage)
        return self.track_order(order_id)

    def file_complaint(self, category, description, order_id=None):
        if len(description.strip()) < 10: raise DomainError('Please describe the issue in a little more detail.', 422)
        if order_id: self.order(order_id)
        ticket = SupportTicket(session_id=self.session.id, order_id=order_id, category=category, description=description.strip())
        self.db.add(ticket); self.db.flush()
        return self.get_complaint_status(ticket.id)

    def get_complaint_status(self, ticket_id):
        ticket = self.db.scalar(select(SupportTicket).where(SupportTicket.id == ticket_id, SupportTicket.session_id == self.session.id))
        if not ticket: raise DomainError('Complaint not found.', 404)
        return {'id': ticket.id, 'reference': ticket.reference, 'order_id': ticket.order_id, 'category': ticket.category, 'description': ticket.description,
                'status': ticket.status, 'resolution': ticket.resolution, 'created_at': ticket.created_at.isoformat(), 'simulated': True}

    def get_support_tickets(self):
        ids = self.db.scalars(select(SupportTicket.id).where(SupportTicket.session_id == self.session.id).order_by(SupportTicket.created_at.desc()))
        return {'tickets': [self.get_complaint_status(i) for i in ids]}

    def resolve_complaint(self, ticket_id, status, resolution=''):
        self.get_complaint_status(ticket_id)  # Authorize before loading for modification.
        ticket = self.db.get(SupportTicket, ticket_id)
        if ticket.status == 'resolved': raise DomainError('This complaint is already resolved.', 409)
        if status == 'resolved' and len(resolution.strip()) < 10: raise DomainError('Describe the simulated resolution (at least 10 characters).', 422)
        ticket.status, ticket.resolution = status, resolution.strip()
        self.db.flush()
        return self.get_complaint_status(ticket_id)
