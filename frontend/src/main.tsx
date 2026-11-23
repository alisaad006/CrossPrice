import React, { useEffect, useMemo, useState } from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter, Link, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { Home } from './pages/Home';
import { Phones } from './pages/Phones';
import { Compare } from './pages/Compare';
import { Product } from './pages/Product';
import { About } from './pages/About';
import { Insights } from './pages/Insights';
import { groupOffers } from './lib/adapter';
import { isApiMode, productProvider } from './lib/api';
import type { Offer } from './types/product';
import './styles.css';

function NotFound() {
  return (
    <div className="container page empty-state">
      <h1>404</h1>
      <p>This page went out of stock. The link may be old, or the phone is no longer listed.</p>
      <Link className="button primary" to="/">Back to home</Link>
    </div>
  );
}

function App() {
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
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [attempt]);

  const groups = useMemo(() => groupOffers(offers), [offers]);

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Home groups={groups} loading={loading} />} />
          <Route path="phones" element={<Phones groups={groups} loading={loading} />} />
          <Route path="compare" element={<Compare groups={groups} loading={loading} />} />
          <Route path="product/:id" element={<Product groups={groups} loading={loading} />} />
          <Route path="insights" element={<Insights />} />
          <Route path="about" element={<About />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
      {error && (
        <div className="api-error" role="alert">
          <span>We couldn’t load prices right now. Check your connection and try again.</span>
          <button className="button" type="button" onClick={() => setAttempt((n) => n + 1)}>Try again</button>
        </div>
      )}
    </BrowserRouter>
  );
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
