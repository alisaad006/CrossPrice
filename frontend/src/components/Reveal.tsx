import { useEffect, useRef, type ElementType, type ReactNode } from 'react';

/** Rises 32px and fades in once when it enters the viewport (IntersectionObserver, never a scroll listener). */
export function Reveal({ as: Tag = 'div', className = '', children, ...rest }: {
  as?: ElementType; className?: string; children: ReactNode; [k: string]: unknown;
}) {
  const ref = useRef<HTMLElement | null>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (typeof IntersectionObserver === 'undefined') { el.classList.add('in'); return; }
    const io = new IntersectionObserver((entries) => {
      for (const e of entries) {
        if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
      }
    }, { rootMargin: '0px 0px -10% 0px' });
    io.observe(el);
    return () => { io.disconnect(); };
  }, []);
  return <Tag ref={ref} className={`reveal ${className}`.trim()} {...rest}>{children}</Tag>;
}
