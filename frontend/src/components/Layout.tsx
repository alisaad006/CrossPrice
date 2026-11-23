import { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { ArrowRight, Menu, Moon, Sun, X } from 'lucide-react';
import { ChatWidget } from './ChatWidget';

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

export function Brand() {
  return (
    <Link className="brand" to="/">
      <img className="brand-logo" src="/logo.svg" alt="" width={30} height={30} /><span>Cross<span className="brand-accent">Price</span></span>
    </Link>
  );
}

export function Layout() {
  const [dark, setDark] = useState(readTheme);
  const [menu, setMenu] = useState(false);
  const { pathname, hash } = useLocation();

  useEffect(() => {
    try {
      localStorage.setItem(THEME_KEY, dark ? 'dark' : 'light');
    } catch {
      /* storage blocked */
    }
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  }, [dark]);

  // Close the mobile menu and go to the top (or to #anchor) on every navigation.
  useEffect(() => {
    setMenu(false);
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView();
    else window.scrollTo(0, 0);
  }, [pathname, hash]);

  return (
    <div className={dark ? 'app dark' : 'app'}>
      <header className="nav">
        <Brand />
        <nav id="main-nav" aria-label="Main" className={menu ? 'nav-links open' : 'nav-links'}>
          <NavLink to="/" end>Home</NavLink>
          <NavLink to="/phones">Phones</NavLink>
          <NavLink to="/compare">Compare</NavLink>
          <NavLink to="/insights">Insights</NavLink>
          <NavLink to="/about">About</NavLink>
        </nav>
        <div className="nav-actions">
          <button
            className="icon-button"
            type="button"
            aria-label={dark ? 'Switch to light mode' : 'Switch to dark mode'}
            onClick={() => setDark(!dark)}
          >
            {dark ? <Sun size={18} /> : <Moon size={18} />}
          </button>
          <Link className="button primary nav-cta" to="/compare">
            Compare smarter <ArrowRight size={16} />
          </Link>
          <button
            className="icon-button mobile-menu"
            type="button"
            aria-controls="main-nav"
            aria-expanded={menu}
            aria-label={menu ? 'Close menu' : 'Open menu'}
            onClick={() => setMenu(!menu)}
          >
            {menu ? <X size={18} /> : <Menu size={18} />}
          </button>
        </div>
      </header>

      <main>
        <Outlet />
      </main>

      <footer className="footer">
        <div className="footer-main">
          <div>
            <Brand />
            <p>Compare iPhone prices across Amazon.eg and Noon and buy at the best price.</p>
          </div>
          <nav aria-label="Shop">
            <strong>Shop</strong>
            <Link to="/phones">All phones</Link>
            <Link to="/compare">Compare prices</Link>
            <Link to="/phones?condition=refurbished">Refurbished phones</Link>
            <Link to="/insights">Market insights</Link>
          </nav>
          <nav aria-label="Company">
            <strong>Company</strong>
            <Link to="/about">About us</Link>
            <Link to="/about#contact">Contact us</Link>
            <Link to="/about#faq">FAQ</Link>
          </nav>
          <nav aria-label="Legal">
            <strong>Legal</strong>
            <Link to="/about#privacy">Privacy policy</Link>
            <Link to="/about#terms">Terms of use</Link>
          </nav>
        </div>
        <div className="footer-bottom">
          <span>© {new Date().getFullYear()} CrossPrice. All rights reserved.</span>
          <span>Prices and availability are set by each store and may change.</span>
        </div>
      </footer>
      <ChatWidget />
    </div>
  );
}
