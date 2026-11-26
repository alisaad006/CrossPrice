import { usePageTitle } from '../lib/usePageTitle';
import { Link } from 'react-router-dom';
import { CheckCircleIcon, GithubLogoIcon } from '@phosphor-icons/react';
import { Reveal } from '../components/Reveal';

const PIPELINE: [string, string][] = [
  ['Read both stores', 'Every morning a scraper reads the phone listings on Noon at 7:00 and on Amazon.eg at 7:30 Cairo time, for nine brands.'],
  ['Clean and check', 'Each title is read into brand, model, storage and condition. Listings that are not phones, or that have no price or storage, are set aside instead of shown.'],
  ['Match like for like', 'Offers are grouped only when the model, storage and condition match, then the lowest price on each store is kept.'],
  ['Show the lower price', 'The site, the market insights and the assistant all read the same daily tables, so every answer agrees.'],
];

export function About() {
  usePageTitle('About');
  return (
    <div className="container page about-page">
      <section className="about-hero">
        <h1>Phone prices in Egypt,<br />side by side</h1>
        <p>CrossPrice compares Amazon.eg and Noon every morning and shows you where the same phone costs less. It is free, it has no accounts, and it does not sell anything.</p>
      </section>

      <Reveal as="section" aria-labelledby="pipeline-title">
        <div className="section-heading">
          <div>
            <span className="kicker">Behind the prices</span>
            <h2 id="pipeline-title">How a price gets here</h2>
          </div>
        </div>
        <ol className="steps" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
          {PIPELINE.map(([title, body], i) => (
            <li className="step-card" key={title}>
              <span className="step-num">{i + 1}</span>
              <h3>{title}</h3>
              <p>{body}</p>
            </li>
          ))}
        </ol>
      </Reveal>

      <Reveal as="section" className="details-grid section">
        <div className="surface">
          <h2>Stores we compare</h2>
          <div className="store-row"><i className="store-dot amazon" />Amazon.eg <small>New, refurbished and used</small></div>
          <div className="store-row"><i className="store-dot noon" />Noon <small>New, refurbished and used</small></div>
          <p className="muted" style={{ marginTop: 'var(--s-200)' }}>Brands: Apple, Samsung, Xiaomi, Oppo, Huawei, Honor, Realme, Vivo and Infinix.</p>
        </div>
        <div className="surface">
          <h2>What we promise</h2>
          {['Free to use, no account needed', 'Prices read every morning', 'Same model, storage and condition only', 'Links go straight to the store'].map((x) => (
            <div className="check-item" key={x}><CheckCircleIcon size={16} weight="fill" />{x}</div>
          ))}
        </div>
      </Reveal>

      <Reveal as="section" id="contact" className="surface section">
        <h2>Found a wrong price or match?</h2>
        <p>Titles on store pages can be messy, so a phone can be read wrong now and then. Report it on the project page with the link to the listing and we will fix the rule.</p>
        <a className="button secondary" style={{ marginTop: 'var(--s-200)' }} href="https://github.com/alisaad006/CrossPrice/issues" target="_blank" rel="noopener noreferrer">
          <GithubLogoIcon size={18} /> Report it on GitHub
        </a>
        <p className="muted" style={{ marginTop: 'var(--s-200)' }}>
          More questions are answered on the <Link className="text-link" to="/#faq">home page</Link>. Read the <Link className="text-link" to="/privacy">privacy policy</Link> and <Link className="text-link" to="/terms">terms of use</Link>. 
        </p>
      </Reveal>
    </div>
  );
}
