"""Visible-runtime text must not contain mojibake markers."""
import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _harness import game,Tally
BAD=['\u00c3','\u00c2','\u00e2']
with game(width=844,height=390,mobile=True) as (pg,errs):
 t=Tally();
 initial=pg.evaluate("document.documentElement.innerText")
 t.check('initial DOM text contains no mojibake markers',not any(ch in initial for ch in BAD))
 pg.evaluate("Game.skipHide();Game.pause();document.getElementById('banner').style.display='none'")
 pg.evaluate("Player.progress=.5;Game.renderNow()")
 painting=pg.evaluate("document.body.innerText")
 t.check('painting status is clean',not any(ch in painting for ch in BAD))
 pg.evaluate("Round.phase='seek';Round.bannerT=0;Game.renderNow()")
 seeker=pg.evaluate("document.body.innerText")
 t.check('seeker banner is clean',not any(ch in seeker for ch in BAD))
 bad=pg.evaluate("(()=>{const sels=['.stamp','#status-icon','#hint','#mk-back','.mk-map','#mk-warn','.mk-note','.disclaimer','.concept','#endpanel'];const txt=document.body.innerText+' '+sels.map(s=>{const e=document.querySelector(s);return e?(e.innerText||e.textContent||'')+' '+(e.getAttribute('title')||''):''}).join(' ');return ['\\u00c3','\\u00c2','\\u00e2'].some(ch=>txt.includes(ch))})()")
 t.check('post-boot visible DOM including result text contains no mojibake markers',bad is False)
 t.finish('utf8',errs)
