import { describe, expect, it } from 'vitest';
import { kindOfSearch, matchesSearch, searchWords } from '../src/lib/search';

describe('search words (Arabic, no spaces, Arabic digits)', () => {
  it('turns Arabic brand and model words into the catalog words', () => {
    expect(searchWords('ايفون 16')).toEqual(['iphone', '16']);
    expect(searchWords('سامسونج a56')).toEqual(['samsung', 'a56']);
    expect(searchWords('ريدمي نوت ١٤')).toEqual(['redmi', 'note', '14']);
    expect(searchWords('ماك بوك اير')).toEqual(['macbook', 'book', 'air']);
    expect(searchWords('جالاكسي اس 25 الترا')).toEqual(['galaxy', 's25', 'ultra']);
    expect(searchWords('لابتوب اتش بي')).toEqual(['hp']);
  });

  it('splits letters from numbers', () => {
    expect(searchWords('iphone16')).toEqual(['iphone', '16']);
    expect(searchWords('iPhone16 Pro 256GB')).toEqual(['iphone', '16', 'pro', '256']);
    expect(searchWords('rtx4060')).toEqual(['rtx', '4060']);
  });

  it('matches every word, with or without spaces', () => {
    const name = 'Apple iPhone 16 Pro 256GB';
    expect(matchesSearch(name, searchWords('ايفون16 برو'))).toBe(true);
    expect(matchesSearch('Samsung Galaxy A56 256GB', searchWords('جالاكسي a 56'))).toBe(true);
    expect(matchesSearch('Apple MacBook Air 13 M4 16GB RAM', searchWords('ماك بوك اير'))).toBe(true);
    expect(matchesSearch(name, searchWords('ايفون 15'))).toBe(false);
  });

  it('opens laptops for laptop words and makers, phones otherwise', () => {
    expect(kindOfSearch('لابتوب جيمنج')).toBe('laptops');
    expect(kindOfSearch('Lenovo LOQ')).toBe('laptops');
    expect(kindOfSearch('rtx 4060')).toBe('laptops');
    expect(kindOfSearch('ماك بوك')).toBe('laptops');
    expect(kindOfSearch('ايفون 16')).toBe('phones');
    expect(kindOfSearch('سامسونج')).toBe('phones');
    expect(kindOfSearch('موبايل لينوفو')).toBe('phones');
  });
});
