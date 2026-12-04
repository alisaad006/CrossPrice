import { useEffect, useState } from 'react';
import { ArrowRightIcon, MagnifyingGlassIcon } from '@phosphor-icons/react';
import { useNavigate } from 'react-router-dom';
import { t } from '../lib/i18n';
import { listPath, type Kind } from '../lib/kind';
import { kindOfSearch } from '../lib/search';

export function SearchBar({ initial = '', cta = t('Search'), id, kind = 'phones' }:
  { initial?: string; cta?: string; id?: string; kind?: Kind | 'any' }) {
  const [value, setValue] = useState(initial);
  const navigate = useNavigate();

  // keep the box in sync when the URL query changes (back/forward, footer links)
  useEffect(() => setValue(initial), [initial]);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = value.trim();
    const to = listPath(kind === 'any' ? kindOfSearch(q) : kind);   // the home page searches phones and laptops
    navigate(q ? `${to}?q=${encodeURIComponent(q)}` : to);
  };

  return (
    <form className="search-bar" role="search" onSubmit={submit} id={id}>
      <MagnifyingGlassIcon size={20} aria-hidden="true" />
      <input
        type="search"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder={kind === 'laptops' ? t('Try IdeaPad, MacBook Air or RTX 4060') : kind === 'any' ? t('Try iPhone 16, Galaxy A56 or MacBook Air') : t('Try Galaxy A56 or iPhone 16')}
        aria-label={kind === 'laptops' ? t('Search laptops') : kind === 'any' ? t('Search phones and laptops') : t('Search phones')}
      />
      <button className="search-submit" type="submit" aria-label={cta}>
        <span className="label">{cta}</span>
        <ArrowRightIcon size={18} />
      </button>
    </form>
  );
}
