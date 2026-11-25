import { useState } from 'react';
import { ShieldCheck } from 'lucide-react';

const STEPS = [
  ['Search your phone', 'Type the phone you want, or browse all phones by brand, budget, storage and condition.'],
  ['Compare both stores', 'See the Amazon.eg and Noon prices for the exact same phone, side by side.'],
  ['Check the history', 'Find out if today’s price is a good deal before you buy.'],
  ['Buy at the best price', 'Go straight to the cheaper store and complete your order there.'],
];

const FAQ = [
  ['How often are prices updated?', 'Every day. Each phone shows when its prices were last updated.'],
  ['Why do you only compare the same storage and condition?', 'A 256GB phone and a 512GB phone are different products. We only compare offers with the same model, storage and condition, so the saving you see is real.'],
  ['Does color change the comparison?', 'No. You see the cheapest offer for that phone in any color, and the color is shown next to the price.'],
  ['Do you sell phones?', 'No. CrossPrice only compares prices. You buy directly from Amazon.eg or Noon.'],
  ['Which phones do you cover?', 'Phones from Apple, Samsung, Xiaomi (Redmi, Poco), Oppo, Huawei, Honor, Realme, Vivo and Infinix, new, refurbished and used, on Amazon.eg and Noon.'],
];

export function About() {
  const [sent, setSent] = useState(false);

  return (
    <div className="container page about-page">
      <section className="about-hero">
        <h1>Phone shopping in Egypt,<br /><span>made fair.</span></h1>
        <p>CrossPrice compares Amazon.eg and Noon every day and shows you where the same phone costs less. Free to use, no sign-up.</p>
      </section>

      <section className="section">
        <h2>How it works</h2>
        <div className="steps-grid">
          {STEPS.map(([title, body], i) => (
            <article className="surface step" key={title}>
              <span>{i + 1}</span>
              <h3>{title}</h3>
              <p>{body}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="details-grid">
        <div className="surface">
          <h2>Stores we compare</h2>
          <div className="store-row"><i className="store-dot amazon" />Amazon.eg <small>New and refurbished</small></div>
          <div className="store-row"><i className="store-dot noon" />Noon <small>New and refurbished</small></div>
          <p className="muted">More stores are coming soon.</p>
        </div>
        <div className="surface">
          <h2>Why CrossPrice</h2>
          {['Free to use, no account needed', 'Prices updated every day', 'Same phone, same storage, fair comparison', 'Local stores, prices in EGP'].map((x) => (
            <div className="check-item" key={x}><ShieldCheck size={16} />{x}</div>
          ))}
        </div>
      </section>

      <section id="faq" className="surface faq section">
        <h2>Questions people ask</h2>
        {FAQ.map(([q, a]) => (
          <details key={q}>
            <summary>{q}</summary>
            <p>{a}</p>
          </details>
        ))}
      </section>

      <section id="contact" className="surface section contact">
        <h2>Get in touch</h2>
        <p>Found a wrong price or a phone we missed? Send us a message and our team will look into it.</p>
        {sent ? (
          <p className="form-done" role="status">Thanks! Your message has been sent.</p>
        ) : (
          <form
            className="contact-form"
            onSubmit={(e) => {
              e.preventDefault();
              setSent(true); // TODO: POST to the API contact endpoint when it exists
            }}
          >
            <label>Name<input name="name" autoComplete="name" required /></label>
            <label>Email<input name="email" type="email" autoComplete="email" required /></label>
            <label className="wide">Message<textarea name="message" rows={4} required /></label>
            <button className="button primary" type="submit">Send message</button>
          </form>
        )}
      </section>

      <section id="privacy" className="surface section">
        <h2>Privacy policy</h2>
        <p>[Privacy policy text — to be provided]</p>
      </section>
      <section id="terms" className="surface section">
        <h2>Terms of use</h2>
        <p>[Terms of use text — to be provided]</p>
      </section>
    </div>
  );
}
