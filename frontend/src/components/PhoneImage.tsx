import { useState } from 'react';

/** Real product photo when the API gives one; drawn phone otherwise (or if the photo fails to load). */
export function PhoneImage({ src, alt, size = 'normal' }: { src: string | null; alt: string; size?: 'normal' | 'large' }) {
  const [broken, setBroken] = useState(false);
  if (src && !broken) {
    return <img className={`phone-photo ${size}`} src={src} alt={alt} loading="lazy" onError={() => setBroken(true)} />;
  }
  return (
    <div className={size === 'large' ? 'phone-illustration large' : 'phone-illustration'} aria-hidden="true">
      <span className="camera" />
      <span className="camera second" />
    </div>
  );
}
