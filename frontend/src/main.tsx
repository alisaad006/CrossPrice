import React, { useEffect, useMemo, useState } from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import '@fontsource-variable/geist';
import { Layout } from './components/Layout';
import { Home } from './pages/Home';
import { Phones } from './pages/Phones';
import { Compare } from './pages/Compare';
import { Product } from './pages/Product';
import { About } from './pages/About';
import { Insights } from './pages/Insights';
import { NotFound } from './pages/NotFound';
import { Privacy, Terms } from './pages/Legal';
import { Laptop, Laptops } from './pages/Laptops';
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
          <Route path="compare" element={<Compare groups={groups} loading={loading} />} />
          <Route path="product/:id" element={<Product groups={groups} loading={loading} />} />
          <Route path="laptops" element={<Laptops />} />
          <Route path="laptop/:id" element={<Laptop />} />
          <Route path="insights" element={<Insights />} />
          <Route path="about" element={<About />} />
          <Route path="privacy" element={<Privacy />} />
          <Route path="terms" element={<Terms />} />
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
