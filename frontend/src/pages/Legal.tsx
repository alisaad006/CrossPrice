import { usePageTitle } from '../lib/usePageTitle';
import { Link } from 'react-router-dom';
import { t } from '../lib/i18n';

const UPDATED = '25 November 2026';
const REPO = 'https://github.com/alisaad006/CrossPrice';

export function Privacy() {
  usePageTitle(t('Privacy policy'));
  return (
    <div className="container page">
      <header className="legal-head">
        <small className="breadcrumb"><Link to="/">{t('Home')}</Link> / {t('Privacy policy')}</small>
        <h1>{t('Privacy policy')}</h1>
        <p>{t('CrossPrice compares public prices. It has no accounts and does not ask for your name, email or phone number.')}</p>
      </header>
      <article className="legal">
        <p>{t('Last updated {date}.', { date: t(UPDATED) })}</p>
        <h2>{t('What we keep on your device')}</h2>
        <p>{t('Your light or dark theme and your language are saved in your browser so the site remembers them. Nothing else is stored, and there are no advertising or tracking cookies.')}</p>
        <h2>{t('What the server receives')}</h2>
        <ul>
          <li>{t('Pages and prices you open are requested from the CrossPrice API, like any website.')}</li>
          <li>{t('Questions you type into the assistant are sent to the API to be answered. They are not linked to you, but they can appear in the server logs.')}</li>
          <li>{t('The server does not sell or share these logs.')}</li>
        </ul>
        <h2>{t('Links to stores')}</h2>
        <p>{t('When you open an offer you leave CrossPrice and go to Amazon.eg or Noon. Their own privacy policies apply there.')}</p>
        <h2>{t('Questions')}</h2>
        <p>{t('Open an issue on the')} <a href={REPO} target="_blank" rel="noopener noreferrer">{t('CrossPrice project page')}</a> {t('and we will reply there.')}</p>
      </article>
    </div>
  );
}

export function Terms() {
  usePageTitle(t('Terms of use'));
  return (
    <div className="container page">
      <header className="legal-head">
        <small className="breadcrumb"><Link to="/">{t('Home')}</Link> / {t('Terms of use')}</small>
        <h1>{t('Terms of use')}</h1>
        <p>{t('CrossPrice is a free comparison tool. It does not sell phones or laptops and is not part of Amazon.eg or Noon.')}</p>
      </header>
      <article className="legal">
        <p>{t('Last updated {date}.', { date: t(UPDATED) })}</p>
        <h2>{t('Prices')}</h2>
        <p>{t('Prices are read from each store\'s public listings every morning. A store can change a price, the stock or a seller at any time, so the price on the store\'s page when you buy is the one that counts.')}</p>
        <h2>{t('Matching')}</h2>
        <p>{t('We compare offers only when the model, storage and condition match. We read these from the listing titles, which can contain mistakes. If you see a wrong match, tell us and we will fix the rule.')}</p>
        <h2>{t('Buying')}</h2>
        <p>{t('Every purchase happens on the store\'s website, under the store\'s own terms, delivery and warranty. CrossPrice is not a party to that sale.')}</p>
        <h2>{t('The assistant')}</h2>
        <p>The assistant answers from the same daily prices. It can misread a question; check the offer it links to before you buy.</p>
        <h2>{t('Contact')}</h2>
        <p>{t('Report a wrong price or match on the')} <a href={REPO} target="_blank" rel="noopener noreferrer">{t('CrossPrice project page')}</a>.</p>
      </article>
    </div>
  );
}
