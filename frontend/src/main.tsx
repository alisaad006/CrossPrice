import React, { Suspense, lazy, useEffect, useMemo, useState } from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import '@fontsource-variable/geist';
import { Layout } from './components/Layout';
import { Home } from './pages/Home';
import { Phones } from './pages/Phones';
import { NotFound } from './pages/NotFound';
// 4 Dec 2026: pages other than home and the catalog load when first opened (the charts library alone is ~400 KB)
const Compare = lazy(() => import('./pages/Compare').then((m) => ({ default: m.Compare })));
const Product = lazy(() => import('./pages/Product').then((m) => ({ default: m.Product })));
const About = lazy(() => import('./pages/About').then((m) => ({ default: m.About })));
const Insights = lazy(() => import('./pages/Insights').then((m) => ({ default: m.Insights })));
const Privacy = lazy(() => import('./pages/Legal').then((m) => ({ default: m.Privacy })));
const Terms = lazy(() => import('./pages/Legal').then((m) => ({ default: m.Terms })));
const Laptops = lazy(() => import('./pages/Laptops').then((m) => ({ default: m.Laptops })));
const Laptop = lazy(() => import('./pages/Laptops').then((m) => ({ default: m.Laptop })));
const page = (el: React.ReactNode) => <Suspense fallback={<div className="container page" aria-busy="true" />}>{el}</Suspense>;
import { groupOffers } from './lib/adapter';
import { isApiMode, productProvider } from './lib/api';
import type { Offer } from './types/product';
import { hideSplash, startSplashFallback } from './lib/splash';
import { applyLang, t, useLang } from './lib/i18n';
import './styles.css';

function App() {
  const lang = useLang();   // a new language re-draws every page (key below); the loaded prices are kept
  const [offers, setOffers] = useState<Offer[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    productProvider
      .getOffers()
      .then((data) => {
        if (!alive) return;
        setOffers(data);
        setError(false);
      })
      .catch((e) => {
        if (!alive) return;
        if (isApiMode) console.error('[CrossPrice] could not load offers:', e);
        setError(true);
      })
      .finally(() => {
        if (!alive) return;
        setLoading(false);
        hideSplash();          // the first page has its prices: the splash can go
      });
    return () => {
      alive = false;
    };
  }, [attempt]);

  const groups = useMemo(() => groupOffers(offers), [offers]);

  return (
    <BrowserRouter>
      <Routes key={lang}>
        <Route element={<Layout />}>
          <Route index element={<Home groups={groups} loading={loading} />} />
          <Route path="phones" element={<Phones groups={groups} loading={loading} />} />
          <Route path="compare" element={page(<Compare groups={groups} loading={loading} />)} />
          <Route path="product/:id" element={page(<Product groups={groups} loading={loading} />)} />
          <Route path="laptops" element={page(<Laptops />)} />
          <Route path="laptop/:id" element={page(<Laptop />)} />
          <Route path="insights" element={page(<Insights />)} />
          <Route path="about" element={page(<About />)} />
          <Route path="privacy" element={page(<Privacy />)} />
          <Route path="terms" element={page(<Terms />)} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
      {error && (
        <div className="api-error" role="alert">
          <span>{t('Prices did not load. Check your connection, then try again.')}</span>
          <button className="button" type="button" onClick={() => setAttempt((n) => n + 1)}>{t('Try again')}</button>
        </div>
      )}
    </BrowserRouter>
  );
}

applyLang();
startSplashFallback();
ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
