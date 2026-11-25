import { useEffect, useState } from 'react';
import { ArrowRightIcon, MagnifyingGlassIcon } from '@phosphor-icons/react';
import { useNavigate } from 'react-router-dom';

export function SearchBar({ initial = '', cta = 'Search', id }: { initial?: string; cta?: string; id?: string }) {
  const [value, setValue] = useState(initial);
  const navigate = useNavigate();

  // keep the box in sync when the URL query changes (back/forward, footer links)
  useEffect(() => setValue(initial), [initial]);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = value.trim();
    navigate(q ? `/phones?q=${encodeURIComponent(q)}` : '/phones');
  };

  return (
    <form className="search-bar" role="search" onSubmit={submit} id={id}>
      <MagnifyingGlassIcon size={20} aria-hidden="true" />
      <input
        type="search"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder="iPhone 16, Galaxy A56, Redmi Note 15…"
        aria-label="Search phones"
      />
      <button className="search-submit" type="submit" aria-label={cta}>
        <span className="label">{cta}</span>
        <ArrowRightIcon size={18} />
      </button>
    </form>
  );
}
