/** What the catalog lists: phones (Gold namespace gold) or laptops (gold_laptops, API ?category=laptops). */
export type Kind = 'phones' | 'laptops';

export const category = (kind: Kind) => (kind === 'laptops' ? 'laptops' : 'mobiles');
export const listPath = (kind: Kind) => (kind === 'laptops' ? '/laptops' : '/phones');
export const itemPath = (kind: Kind, id: string) => `${kind === 'laptops' ? '/laptop' : '/product'}/${encodeURIComponent(id)}`;
