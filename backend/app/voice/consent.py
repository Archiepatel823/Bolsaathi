"""Only observed user input after a reviewed quote may authorize a voice checkout."""
import re

PHRASES = {
    'ઓર્ડર કન્ફર્મ કરો', 'મારો ઓર્ડર કન્ફર્મ કરો',
    'ऑर्डर कन्फर्म करा', 'माझी ऑर्डर कन्फर्म करा',
    'confirm order', 'confirm my order', 'yes confirm order', 'yes confirm my order',
    'order confirm kar do', 'order confirm kardo', 'confirm order kar do', 'haan order confirm kar do', 'han order confirm kar do',
    'ऑर्डर कन्फर्म कर दो', 'हाँ ऑर्डर कन्फर्म कर दो', 'हां ऑर्डर कन्फर्म कर दो',
    'ऑर्डर कन्फर्म करो', 'ऑर्डर कंफर्म कर दो', 'हाँ ऑर्डर कंफर्म कर दो',
    'ऑर्डर कन्फर्म करदो', 'ऑर्डर कंफर्म करदो', 'कन्फर्म ऑर्डर', 'कंफर्म ऑर्डर',
}


class VoiceConsent:
    def __init__(self):
        self.pending = None
        self.ready = False
        self.text = ''

    def propose(self, confirmation_id):
        self.pending, self.ready, self.text = confirmation_id, False, ''

    def reviewed(self, confirmation_id):
        if confirmation_id == self.pending:
            self.ready, self.text = True, ''

    def observe(self, text):
        if self.ready: self.text += text

    def authorized(self, confirmation_id):
        phrase = re.sub(r'[.,!?।]', '', self.text.lower()).strip()
        phrase = ' '.join(phrase.split())
        return self.ready and confirmation_id == self.pending and phrase in PHRASES

    def consume(self):
        self.pending, self.ready, self.text = None, False, ''
