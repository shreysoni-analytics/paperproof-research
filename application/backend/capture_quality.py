"""Conservative, read-only signals about the source captured by the application."""
import re


ACCESS = re.compile(
    r"verify (?:that )?you(?: are|'re) (?:a )?human|checking your browser|"
    r"confirm (?:that )?you(?: are|'re) (?:a )?human|make sure you(?: are|'re) not a robot|"
    r"unusual traffic|security challenge|access denied|complete the security check"
)
LOGIN = re.compile(r"(?:please )?(?:sign[ -]?in|log[ -]?in)(?: to (?:continue|access|view)[\w .'-]*)?")
CONSENT_HEADING = re.compile(r"before you continue(?: to [\w .'-]+)?|(?:cookie |privacy )?consent(?: required)?")
CONSENT_ACTION = re.compile(r"accept all|allow all|agree and continue|reject all|decline|manage (?:cookies|preferences)")
ERROR = re.compile(
    r"(?:(?:error |http )?(?:400|401|403|404|410|429|5\d\d)(?:\s*[:\-–]\s*.*| not found)?)|"
    r"(?:page |file )?not found|(?:internal )?server error|bad gateway|(?:service |site )?(?:temporarily )?unavailable|"
    r"something went wrong|this page (?:isn't|is not) available"
)
SCRIPT_NOTICE = re.compile(r"(?:enable|turn on) javascript|(?:requires|needs) javascript|javascript is disabled")


def collect_preview_signals(page):
    """Read the same replay rendered into the source preview, without activating it."""
    return page.evaluate("""() => {
      const visible = el => el.getClientRects().length > 0 && getComputedStyle(el).visibility === 'visible';
      const labels = selector => Array.from(document.querySelectorAll(selector)).filter(visible)
        .slice(0, 24).map(el => (el.value || el.innerText || el.getAttribute('aria-label') || '').slice(0, 240));
      return {
        title: document.title.slice(0, 240),
        headings: labels('h1, [role="alert"]'),
        actions: labels('button, [role="button"], input[type="submit"]'),
        text: (document.body?.innerText || '').slice(0, 24000),
        password: Array.from(document.querySelectorAll('input[type="password"]')).some(visible),
        hasScript: !!document.querySelector('script[src], script:not([type]), script[type="module"]'),
        hasImage: Array.from(document.images).some(el => el.naturalWidth > 1 && visible(el)),
      };
    }""")


def assess_capture(evidence, *, replay_failures=0, omitted_resources=0, trusted_demo=False):
    def normalized(value):
        return ' '.join(value.casefold().replace('’', "'").split())

    text=normalized(evidence['text'])
    headings=[normalized(value) for value in [evidence['title'], *evidence['headings']]]
    actions=[normalized(value) for value in evidence['actions']]
    words=len(re.findall(r'\w+',text))
    brief=words<=100
    signals=[]

    if (any(ACCESS.search(value) or value=='robot check' for value in headings) or brief and ACCESS.search(text) or
        words<=55 and 'continue shopping' in actions and
        ('continue shopping' in headings or 'click the button below to continue' in text)):
        signals.append({'kind':'access_interstitial',
                        'message':'The capture looks like an access check or a page shown before the intended website.'})

    if (any(LOGIN.fullmatch(value) for value in headings) and (brief or evidence['password']) or
        brief and evidence['password'] and any(LOGIN.fullmatch(value) for value in actions)):
        signals.append({'kind':'login','message':'The captured page may require sign-in before showing the intended content.'})

    consent_action=any(CONSENT_ACTION.fullmatch(value) for value in actions)
    if brief and (any(CONSENT_HEADING.fullmatch(value) for value in headings) and
                  (consent_action or 'cookies' in text or 'privacy' in text) or
                  'we use cookies' in text and consent_action):
        signals.append({'kind':'consent',
                        'message':'A consent prompt may be taking the place of the requested content.'})

    if any(ERROR.fullmatch(value.rstrip('.')) for value in headings):
        signals.append({'kind':'error_page','message':'The captured page presents an error message in its title or heading.'})

    if not trusted_demo and words<=8 and not evidence['hasImage']:
        signals.append({'kind':'sparse_content','message':'The captured page has very little readable text. Check that it is the intended page.'})

    if replay_failures or omitted_resources:
        parts=[]
        if omitted_resources:
            parts.append(f'{omitted_resources} linked resource requests were omitted during capture.')
        if replay_failures:
            parts.append(f'{replay_failures} distinct requests were blocked during offline preview.')
        signals.append({'kind':'missing_resources','message':' '.join(parts)})

    if not trusted_demo and (brief and SCRIPT_NOTICE.search(text) or words<=20 and evidence['hasScript']):
        signals.append({'kind':'javascript_dependency',
                        'message':'This page may depend on JavaScript to show its content. Scripts were disabled during offline replay.'})

    return {'status':'review' if signals else 'captured',
            'headline':'The captured page may not represent the intended webpage.' if signals else 'Source preview available.',
            'signals':signals}
