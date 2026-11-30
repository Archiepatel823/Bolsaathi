"""Language preference names, not provider language-code assertions."""
LANGUAGES = (
    'auto', 'Hindi', 'English', 'Hinglish', 'Gujarati', 'Marathi', 'Nimadi',
    'Assamese', 'Bengali', 'Bodo', 'Dogri', 'Kannada', 'Kashmiri', 'Konkani',
    'Maithili', 'Malayalam', 'Manipuri', 'Nepali', 'Odia', 'Punjabi', 'Sanskrit',
    'Santali', 'Sindhi', 'Tamil', 'Telugu', 'Urdu', 'Bhojpuri', 'Rajasthani',
)
# Listed in Google's Live capabilities language table checked 2026-11-30.
DOCUMENTED = {'Hindi', 'English', 'Gujarati', 'Marathi', 'Assamese', 'Bengali',
              'Kannada', 'Malayalam', 'Nepali', 'Odia', 'Punjabi', 'Sindhi', 'Tamil', 'Telugu', 'Urdu'}


def language_policy(preference: str) -> str:
    language = preference if preference in LANGUAGES else 'auto'
    if language == 'auto':
        return 'Response language: AUTO. Detect the language of each substantial user utterance. Reply in that same language; call set_response_language before replying on the first turn and whenever the user clearly switches languages. Continue using the latest language. Ask briefly only if uncertain; do not default to Hindi.'
    caution = '' if language in DOCUMENTED or language == 'Hinglish' else ' This language/dialect is best effort, not a verified provider guarantee. If you cannot understand or speak it reliably, explain briefly and ask which alternative the user prefers; never silently substitute Hindi.'
    return f'Response language: {language}. Speak ALL replies, checkout summaries, tool errors, numbers and comparison explanations in the language of the user’s latest substantial utterance. Start in {language}; when the user clearly switches languages, call set_response_language before replying and continue in the new language. Brand names and a few borrowed words do not count as a switch.' + caution
