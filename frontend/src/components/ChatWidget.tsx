import { Component, FormEvent, ReactNode, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowUpRightIcon, RobotIcon, PaperPlaneRightIcon, XIcon } from '@phosphor-icons/react';
import { productProvider } from '../lib/api';
import { conditionLabel, formatPrice, storeLabel } from '../lib/utils';
import type { AskReply } from '../types/product';
import { itemPath } from '../lib/kind';
import { t } from '../lib/i18n';

type Message = { from: 'user'; text: string } | { from: 'bot'; reply: AskReply };

const STARTERS = ['أرخص آيفون 15 برو', 'سامسونج A56 بكام؟', 'إيه أحسن العروض النهارده؟', 'cheapest Redmi Note 14 Pro'];
const COND: Record<string, string> = { new: 'New', used: 'Used', refurbished: 'Refurbished' };

/** Keeps a chat error from blanking the whole site. */
class ChatBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? null : this.props.children;
  }
}

function Chat() {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const context = useRef<AskReply['context']>(undefined);
  const end = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    end.current?.scrollIntoView({ block: 'end' });
  }, [messages, busy, open]);

  useEffect(() => {
    if (!open) return undefined;
    input.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open]);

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
    void send(text);
  };

  return (
    <>
      {open && (
        <section className="chat-panel" role="dialog" aria-label={t('CrossPrice assistant')}>
          <header className="chat-head">
            <span className="chat-avatar"><RobotIcon size={20} /></span>
            <div>
              <strong>{t('CrossPrice Assistant')}</strong>
              <small>{t('Answers from today’s Amazon.eg & Noon prices')}</small>
            </div>
            <button type="button" className="icon-button" aria-label={t('Close chat')} onClick={() => setOpen(false)}>
              <XIcon size={17} />
            </button>
          </header>

          <div className="chat-body" aria-live="polite">
            <div className="bubble bot" dir="auto">
              <p>أهلًا! اسألني عن أي موبايل أو لابتوب بالعربي أو الإنجليزي.{'\n'}Hi! Ask me about any phone or laptop.</p>
              {messages.length === 0 && (
                <div className="chips">
                  {STARTERS.map((s) => (
                    <button key={s} type="button" className="filter-chip" dir="auto" onClick={() => void send(s)}>{s}</button>
                  ))}
                </div>
              )}
            </div>

            {messages.map((m, i) =>
              m.from === 'user' ? (
                <div key={i} className="bubble user" dir="auto">{m.text}</div>
              ) : (
                <div key={i} className="bubble bot" dir={m.reply.lang === 'ar' ? 'rtl' : 'ltr'}>
                  <p>{m.reply.answer}</p>
                  {m.reply.offers.length > 0 && (
                    <div className="ask-offers" dir="ltr">
                      {m.reply.offers.slice(0, 3).map((o, k) => (
                        <div className="ask-offer" key={`${o.product_key}-${o.source}-${k}`}>
                          <div>
                            <Link to={itemPath(o.category === 'laptops' ? 'laptops' : 'phones', o.product_key)} onClick={() => setOpen(false)}><strong>{o.category === 'laptops' && o.brand && !o.model.startsWith(o.brand) ? `${o.brand} ${o.model}` : o.model}</strong></Link>
                            <small>{[o.storage, o.condition ? (o.condition in COND ? conditionLabel(o.condition as 'new') : o.condition) : null].filter(Boolean).join(' · ')}</small>
                          </div>
                          <div className="ask-offer-price">
                            <span><i className={`store-dot ${o.source}`} />{storeLabel(o.source)}</span>
                            <strong>{formatPrice(o.price)}</strong>
                          </div>
                          {o.url ? (
                            <a className="round-link" href={o.url} target="_blank" rel="noopener noreferrer" aria-label={t('Open on {store}', { store: storeLabel(o.source) })}>
                              <ArrowUpRightIcon size={14} />
                            </a>
                          ) : <span />}
                        </div>
                      ))}
                    </div>
                  )}
                  {m.reply.suggestions && (
                    <div className="chips">
                      {m.reply.suggestions.slice(0, 4).map((s) => (
                        <button key={s} type="button" className="filter-chip" dir="auto" onClick={() => void send(s)}>{s}</button>
                      ))}
                    </div>
                  )}
                </div>
              ),
            )}
            {busy && <div className="bubble bot typing" aria-label={t('Thinking')}><span /><span /><span /></div>}
            {failed && <div className="bubble bot error">{t('The prices did not load. Send your question again in a moment.')}</div>}
            <div ref={end} />
          </div>

          <form className="chat-form" onSubmit={onSubmit}>
            <input
              ref={input}
              dir="auto"
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder={t('اسأل عن أي موبايل أو لابتوب… / Ask about any phone or laptop…')}
              aria-label={t('Your question')}
              maxLength={200}
            />
            <button className="search-submit" type="submit" aria-label={t('Send')} disabled={busy || !text.trim()}>
              <PaperPlaneRightIcon size={16} />
            </button>
          </form>
        </section>
      )}

      <button
        type="button"
        className={open ? 'chat-fab open' : 'chat-fab'}
        aria-label={open ? t('Close the assistant') : t('Ask the CrossPrice assistant')}
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        {open ? <XIcon size={24} /> : <RobotIcon size={26} />}
        {!open && <span className="chat-fab-label">{t('Ask AI')}</span>}
      </button>
    </>
  );
}

export function ChatWidget() {
  return (
    <ChatBoundary>
      <Chat />
    </ChatBoundary>
  );
}
