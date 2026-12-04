import { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { ArrowRightIcon, MoonIcon, SunIcon } from '@phosphor-icons/react';
import { ChatWidget } from './ChatWidget';
import { setLang, t, useLang } from '../lib/i18n';

const THEME_KEY = 'crossprice-theme';

function readTheme(): boolean {
  try {
    const saved = localStorage.getItem(THEME_KEY);
    if (saved) return saved === 'dark';
  } catch {
    /* storage blocked */
  }
  return typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: dark)').matches;
}

/** The logo (27 Nov 2026). The nav shows the mark alone; `word` adds "CrossPrice" where the name is needed (footer). */
export function Brand({ word = false }: { word?: boolean }) {
  return (
    <Link className={word ? 'brand with-word' : 'brand'} to="/" aria-label={t('CrossPrice home')}>
      <img className="brand-logo" src="/logo.png" alt="" width={36} height={36} />
      {word && <span className="wordmark" aria-hidden="true">Cross<span>Price</span></span>}
    </Link>
  );
}

export function Layout() {
  const [dark, setDark] = useState(readTheme);
  const [menu, setMenu] = useState(false);
  const { pathname, hash } = useLocation();
  const lang = useLang();

  useEffect(() => {
    try {
      localStorage.setItem(THEME_KEY, dark ? 'dark' : 'light');
    } catch {
      /* storage blocked */
    }
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  }, [dark]);

  useEffect(() => {
    document.body.style.overflow = menu ? 'hidden' : '';
    return () => { document.body.style.overflow = ''; };
  }, [menu]);

  // Close the mobile menu and go to the top (or to #anchor) on every navigation.
  useEffect(() => {
    setMenu(false);
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView();
    else window.scrollTo(0, 0);
  }, [pathname, hash]);

  const links: [string, string][] = [['/', t('Home')], ['/phones', t('Phones')], ['/laptops', t('Laptops')], ['/compare', t('Compare')], ['/insights', t('Insights')], ['/about', t('About')]];

  return (
    // Glass look on every page: soft colour fields behind translucent panels (v3.9).
    <div className={dark ? 'app dark glass' : 'app glass'}>
      <div className="ambient" aria-hidden="true"><i className="blob b1" /><i className="blob b2" /><i className="blob b3" /><i className="blob b4" /></div>
      <a className="skip-link" href="#main">{t('Skip to content')}</a>
      <header className="nav">
        <Brand />
        <nav aria-label={t('Main')} className="nav-links">
          {links.map(([to, label]) => <NavLink key={to} to={to} end={to === '/'}>{label}</NavLink>)}
        </nav>
        <div className="nav-actions">
          <button
            className="icon-button lang-switch"
            type="button"
            lang={lang === 'ar' ? 'en' : 'ar'}
            aria-label={lang === 'ar' ? 'Switch to English' : 'التبديل إلى العربية'}
            onClick={() => setLang(lang === 'ar' ? 'en' : 'ar')}
          >
            {lang === 'ar' ? 'EN' : 'ع'}
          </button>
          <button
            className="icon-button"
            type="button"
            aria-label={dark ? t('Switch to light mode') : t('Switch to dark mode')}
            onClick={() => setDark(!dark)}
          >
            {dark ? <SunIcon size={18} /> : <MoonIcon size={18} />}
          </button>
          <Link className="button primary nav-cta" to="/compare">
            {t('Compare prices')} <ArrowRightIcon size={16} />
          </Link>
          <button
            className="icon-button mobile-menu"
            type="button"
            aria-controls="mobile-menu"
            aria-expanded={menu}
            aria-label={menu ? t('Close menu') : t('Open menu')}
            onClick={() => setMenu(!menu)}
          >
            <span className={menu ? 'burger open' : 'burger'} aria-hidden="true"><span /><span /></span>
          </button>
        </div>
      </header>

      {/* full-height mobile menu: links arrive one after another (60ms apart, 400ms at most) */}
      <nav id="mobile-menu" aria-label={t('Mobile')} className={menu ? 'mobile-panel open' : 'mobile-panel'} aria-hidden={!menu}>
        {links.map(([to, label], i) => (
          <NavLink key={to} to={to} end={to === '/'} tabIndex={menu ? 0 : -1}
            style={{ transitionDelay: menu ? `${Math.min(i * 60, 400)}ms` : '0ms' }}>{label}</NavLink>
        ))}
        <Link className="button primary" to="/compare" tabIndex={menu ? 0 : -1}>{t('Compare prices')} <ArrowRightIcon size={16} /></Link>
      </nav>

      <main id="main" tabIndex={-1}>
        <Outlet />
      </main>

      <footer className="footer">
        <div className="footer-main">
          <div>
            <Brand word />
            <p>{t('Compares the same phone or laptop on Amazon.eg and Noon every morning, so you buy at the lower price.')}</p>
          </div>
          <nav aria-label={t('Shop')}>
            <strong>{t('Shop')}</strong>
            <Link to="/phones">{t('All phones')}</Link>
            <Link to="/laptops">{t('All laptops')}</Link>
            <Link to="/compare">{t('Compare prices')}</Link>
            <Link to="/phones?condition=refurbished">{t('Refurbished phones')}</Link>
            <Link to="/laptops?condition=refurbished">{t('Refurbished laptops')}</Link>
            <Link to="/insights">{t('Market insights')}</Link>
          </nav>
          <nav aria-label={t('Company')}>
            <strong>{t('Company')}</strong>
            <Link to="/about">{t('How it works')}</Link>
            <Link to="/#faq">{t('Questions')}</Link>
            <a href="https://github.com/alisaad006/CrossPrice" target="_blank" rel="noopener noreferrer">{t('Project on GitHub')}</a>
          </nav>
          <nav aria-label={t('Legal')}>
            <strong>{t('Legal')}</strong>
            <Link to="/privacy">{t('Privacy policy')}</Link>
            <Link to="/terms">{t('Terms of use')}</Link>
          </nav>
        </div>
        <div className="footer-bottom">
          <span>© {new Date().getFullYear()} CrossPrice. {t('Not affiliated with Amazon.eg or Noon.')}</span>
          <span>{t('Prices and stock are set by each store and can change.')}</span>
        </div>
      </footer>
      <ChatWidget />
    </div>
  );
}
