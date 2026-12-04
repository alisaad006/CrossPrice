import { usePageTitle } from '../lib/usePageTitle';
import { Link } from 'react-router-dom';
import { CheckCircleIcon, GithubLogoIcon } from '@phosphor-icons/react';
import { Reveal } from '../components/Reveal';
import { t } from '../lib/i18n';

const PIPELINE: [string, string][] = [
  ['Read', 'Noon at 7:00, Amazon.eg at 7:30'],
  ['Clean', 'Not a phone or laptop, no price? Set aside'],
  ['Match', 'Same model, specs and condition'],
  ['Show', 'The lower price, everywhere'],
];

export function About() {
  usePageTitle(t('About'));
  return (
    <div className="container page about-page">
      <section className="about-hero">
        <h1>{t('Phone and laptop prices in Egypt,')}<br />{t('side by side')}</h1>
        <p>{t('Amazon.eg vs Noon, every morning. Free, no account, nothing to sell.')}</p>
      </section>

      <Reveal as="section" aria-labelledby="pipeline-title">
        <div className="section-heading">
          <div>
            <span className="kicker">{t('Behind the prices')}</span>
            <h2 id="pipeline-title">{t('How a price gets here')}</h2>
          </div>
        </div>
        <ol className="steps" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
          {PIPELINE.map(([title, body], i) => (
            <li className="step-card" key={title}>
              <span className="step-num">{i + 1}</span>
              <h3>{t(title)}</h3>
              <p>{t(body)}</p>
            </li>
          ))}
        </ol>
      </Reveal>

      <Reveal as="section" className="details-grid section">
        <div className="surface">
          <h2>{t('Stores we compare')}</h2>
          <div className="store-row"><i className="store-dot amazon" />{t('Amazon.eg')} <small>{t('New, refurbished and used')}</small></div>
          <div className="store-row"><i className="store-dot noon" />{t('Noon')} <small>{t('New, refurbished and used')}</small></div>
          <p className="muted" style={{ marginTop: 'var(--s-200)' }}>{t('Phones: Apple, Samsung, Xiaomi, Oppo, Huawei, Honor, Realme, Vivo and Infinix.')}<br />{t('Laptops: Lenovo, HP, Dell, ASUS, Acer, Apple, MSI and more.')}</p>
        </div>
        <div className="surface">
          <h2>{t('What we promise')}</h2>
          {['Free to use, no account needed', 'Prices read every morning', 'Same model, specs and condition only', 'Links go straight to the store'].map((x) => (
            <div className="check-item" key={x}><CheckCircleIcon size={16} weight="fill" />{t(x)}</div>
          ))}
        </div>
      </Reveal>

      <Reveal as="section" id="contact" className="surface section">
        <h2>{t('Found a wrong price or match?')}</h2>
        <p>{t('Titles on store pages can be messy, so a product can be read wrong now and then. Report it on the project page with the link to the listing and we will fix the rule.')}</p>
        <a className="button secondary" style={{ marginTop: 'var(--s-200)' }} href="https://github.com/alisaad006/CrossPrice/issues" target="_blank" rel="noopener noreferrer">
          <GithubLogoIcon size={18} /> {t('Report it on GitHub')}
        </a>
        <p className="muted" style={{ marginTop: 'var(--s-200)' }}>
          {t('More questions are answered on the')} <Link className="text-link" to="/#faq">{t('home page')}</Link>{t('. Read the')} <Link className="text-link" to="/privacy">{t('privacy policy')}</Link> {t('and')} <Link className="text-link" to="/terms">{t('terms of use')}</Link>.
        </p>
      </Reveal>
    </div>
  );
}
