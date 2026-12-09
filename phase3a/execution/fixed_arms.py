"""Exact prepare function from the accepted fixed-arm benchmark."""

def prepare(page, arm):
    if arm != 'default':
        page.emulate_media(media='screen')
    if arm == 'blanket':
        for fraction in (.33, .67, 1.0):
            page.evaluate('(f) => window.scrollTo(0, f * document.documentElement.scrollHeight)', fraction)
            page.wait_for_timeout(140)
        page.evaluate("""() => {
          for (const e of [...document.querySelectorAll('details')].slice(0, 32)) e.open = true;
          let changed = 0;
          for (const e of document.querySelectorAll('*')) {
            if (changed >= 100) break;
            const s=getComputedStyle(e);
            if (e.scrollHeight > e.clientHeight+4 && /hidden|clip|auto|scroll/.test(s.overflowY)) {
              for (const [p,v] of [['height','auto'],['max-height','none'],['overflow','visible']])
                e.style.setProperty(p,v,'important');
              changed++;
            }
          }
          window.scrollTo(0,0);
        }""")
    return {'default': 0, 'screen': 1, 'blanket': 4}[arm]
