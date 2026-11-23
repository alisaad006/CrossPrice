import { FormEvent, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowUpRight, Send, Sparkles } from 'lucide-react';
import { productProvider } from '../lib/api';
import { formatPrice, storeLabel } from '../lib/utils';
import type { AskReply } from '../types/product';

type Message = { from: 'user'; text: string } | { from: 'bot'; reply: AskReply };

const STARTERS = [
  'أرخص آيفون 15 برو',
  'آيفون 16 بكام؟',
  'أمازون ولا نون لآيفون 17 برو ماكس؟',
  'معايا 40 ألف أجيب إيه؟',
  'cheapest iPhone 16 Pro 256GB',
  'best deals today',
];

const COND: Record<string, string> = { new: 'New', used: 'Used', refurbished: 'Refurbished' };

export function Ask() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const context = useRef<AskReply['context']>(undefined);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }), [messages, busy]);

  async function send(question: string) {
    const q = question.trim();
    if (!q || busy) return;
    setMessages((m) => [...m, { from: 'user', text: q }]);
    setText('');
    setBusy(true);
    setFailed(false);
    try {
      const reply = await productProvider.ask(q, context.current);
      if (reply.context) context.current = reply.context;
      setMessages((m) => [...m, { from: 'bot', reply }]);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    send(text);
  };

  return (
    <div className="container page ask-page">
      <div className="page-head">
        <div>
          <small className="breadcrumb">Home / Ask</small>
          <h1>Ask CrossPrice<span>.</span></h1>
          <p>Ask in Arabic or English. Every answer comes from today’s Amazon.eg and Noon prices.</p>
        </div>
      </div>

      <div className="chat surface" aria-live="polite">
        {messages.length === 0 && (
          <div className="chat-empty">
            <span className="benefit-icon"><Sparkles size={20} /></span>
            <h3>What are you looking for?</h3>
            <p className="muted">Try one of these:</p>
            <div className="chips">
              {STARTERS.map((s) => (
                <button key={s} type="button" className="filter-chip" dir="auto" onClick={() => send(s)}>{s}</button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m, i) =>
          m.from === 'user' ? (
            <div key={i} className="bubble user" dir="auto">{m.text}</div>
          ) : (
            <div key={i} className="bubble bot" dir={m.reply.lang === 'ar' ? 'rtl' : 'ltr'}>
              <p>{m.reply.answer}</p>
              {m.reply.offers.length > 0 && (
                <div className="ask-offers" dir="ltr">
                  {m.reply.offers.slice(0, 4).map((o, k) => (
                    <div className="ask-offer" key={`${o.product_key}-${o.source}-${k}`}>
                      <div>
                        <Link to={`/product/${o.product_key}`}><strong>{o.model}</strong></Link>
                        <small>{[o.storage, o.condition ? COND[o.condition] ?? o.condition : null].filter(Boolean).join(' · ')}</small>
                      </div>
                      <div className="ask-offer-price">
                        <span><i className={`store-dot ${o.source}`} />{storeLabel(o.source)}</span>
                        <strong>{formatPrice(o.price)}</strong>
                      </div>
                      {o.url && (
                        <a className="round-link" href={o.url} target="_blank" rel="noopener noreferrer" aria-label={`Open on ${storeLabel(o.source)}`}>
                          <ArrowUpRight size={15} />
                        </a>
                      )}
                    </div>
                  ))}
                </div>
              )}
              {m.reply.suggestions && (
                <div className="chips">
                  {m.reply.suggestions.map((s) => (
                    <button key={s} type="button" className="filter-chip" dir="auto" onClick={() => send(s)}>{s}</button>
                  ))}
                </div>
              )}
            </div>
          ),
        )}
        {busy && <div className="bubble bot typing" aria-label="Thinking"><span /><span /><span /></div>}
        {failed && <div className="bubble bot error">Sorry, I couldn’t reach the prices right now. Please try again.</div>}
        <div ref={end} />
      </div>

      <form className="ask-form" onSubmit={onSubmit}>
        <input
          dir="auto"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Ask about any iPhone… / اسأل عن أي آيفون…"
          aria-label="Your question"
          maxLength={200}
        />
        <button className="search-submit" type="submit" aria-label="Send" disabled={busy || !text.trim()}>
          <Send size={17} />
        </button>
      </form>
    </div>
  );
}
