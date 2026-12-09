"""Export-policy inference from source semantics and optional explicit requirements."""
POLICIES = {'required','optional','excluded','uncertain'}


def explicit_units(units, requirements):
    by_identity = {}
    known = {u['id'] for u in units}
    paths = {u['path']:u['id'] for u in units}
    for key, policy in requirements.items():
        id = key if key in known else paths.get(key)
        if id is None or policy not in POLICIES or id in by_identity:
            raise ValueError(f'Unknown, invalid, or conflicting explicit export requirement: {key}')
        by_identity[id] = policy
    return by_identity


def infer(units, context, requirements=None, semantic=True):
    explicit = explicit_units(units, requirements or {})
    output = {}
    for unit in units:
        id, tag, role = unit['id'], unit['tag'], unit['role']
        if id in explicit:
            output[id] = dict(policy=explicit[id],confidence='explicit',origin='user',
                              evidence=['exact source unit ID or DOM path in supplied export policy'])
            continue
        state = context.get(unit['path'],{}).get('screen',{})
        roles = state.get('landmarks',[])
        if semantic and (unit['intent']=='likely_excluded' or
                         any(value in roles for value in ('navigation','menu','toolbar','search')) or
                         role in ('button','searchbox','menuitem','tab') or
                         state.get('interactive')):
            decision = ('excluded','high','navigation, search, or interactive control semantics')
        elif not semantic and not unit.get('ariaHidden'):
            decision = ('required','low','development ablation treats all exposed content as eligible')
        elif unit.get('ariaHidden') or state.get('inert'):
            decision = ('uncertain','low','accessibility-hidden or inert; export intent unresolved')
        elif semantic and ('complementary' in roles or 'contentinfo' in roles or tag in ('figcaption','summary')):
            decision = ('optional','medium','supporting landmark, figure caption, or disclosure summary')
        elif semantic and (unit['intent']=='likely_content' or any(r in roles for r in ('main','article'))):
            decision = ('required','medium','content-bearing element in main/article document hierarchy')
        elif unit.get('level') == 1 and not state.get('hidden'):
            decision = ('required','medium','visible top-level document heading')
        else:
            decision = ('uncertain','low','no corroborated content landmark or explicit export requirement')
        policy, confidence, reason = decision
        evidence = [reason]
        print_state = context.get(unit['path'],{}).get('print',{})
        if print_state.get('hidden') and not state.get('hidden'):
            evidence.append('screen/print visibility differs; this is an author signal only')
        if unit.get('headings'):
            evidence.append('source has an enclosing heading context')
        output[id] = dict(policy=policy,confidence=confidence,origin='inferred',evidence=evidence)
    return output
