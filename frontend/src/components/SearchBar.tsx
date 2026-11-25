import { useEffect, useState } from 'react';
import { ArrowRight, Search } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

export function SearchBar({ initial = '' }: { initial?: string }) {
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
    <form className="search-bar" role="search" onSubmit={submit}>
      <Search size={18} aria-hidden="true" />
      <input
        type="search"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder="Search a phone: iPhone 16, Galaxy A56, Redmi Note 14…"
        aria-label="Search phones"
      />
      <button className="search-submit" type="submit" aria-label="Search">
        <ArrowRight />
      </button>
    </form>
  );
}
