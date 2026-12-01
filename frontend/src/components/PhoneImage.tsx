import { useState } from 'react';

/** Real product photo when the API gives one; drawn phone otherwise (or if the photo fails to load). */
export function PhoneImage({ src, alt, size = 'normal', laptop = false }:
  { src: string | null; alt: string; size?: 'normal' | 'large'; laptop?: boolean }) {
  const [broken, setBroken] = useState(false);
  if (src && !broken) {
    return <img className={`phone-photo ${size}`} src={src} alt={alt} loading="lazy" onError={() => setBroken(true)} />;
  }
  if (laptop) {
    return (
      <div className={size === 'large' ? 'laptop-illustration large' : 'laptop-illustration'} aria-hidden="true">
        <span className="screen" />
        <span className="base" />
      </div>
    );
  }
  return (
    <div className={size === 'large' ? 'phone-illustration large' : 'phone-illustration'} aria-hidden="true">
      <span className="camera" />
      <span className="camera second" />
    </div>
  );
}
