import { useEffect, useRef, useState } from 'react';

/**
 * The large tagline section: words start muted and light up one at a time, in reading order, as the section
 * scrolls past a line at 70% of the viewport height. One scroll listener, throttled with requestAnimationFrame.
 * With "reduce motion" the text is shown at full colour straight away (CSS).
 */
export function TaglineReveal({ lines, note }: { lines: string[]; note?: string }) {
  const ref = useRef<HTMLParagraphElement | null>(null);
  const words = lines.flatMap((line, l) => line.split(' ').map((w, i) => ({ w, key: `${l}-${i}`, last: i === line.split(' ').length - 1 && l < lines.length - 1 })));
  const [lit, setLit] = useState(0);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) { setLit(words.length); return; }
    let frame = 0;
    const update = () => {
      frame = 0;
      const box = el.getBoundingClientRect();
      const trigger = window.innerHeight * 0.7;
      const progress = (trigger - box.top) / Math.max(1, box.height);
      setLit(Math.max(0, Math.min(words.length, Math.round(progress * words.length))));
    };
    const onScroll = () => { if (!frame) frame = requestAnimationFrame(update); };
    update();
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll);
    return () => {
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', onScroll);
      if (frame) cancelAnimationFrame(frame);
    };
  }, [words.length]);

  return (
    <section className="tagline container" aria-label={lines.join(' ')}>
      <p ref={ref} aria-hidden="true">
        {words.map(({ w, key, last }, i) => (
          <span key={key}>
            <span className={i < lit ? 'w lit' : 'w'}>{w}</span>
            {last ? <br /> : ' '}
          </span>
        ))}
      </p>
      {note && <small>{note}</small>}
    </section>
  );
}
