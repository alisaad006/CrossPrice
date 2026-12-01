import { Phones } from './Phones';
import { Product } from './Product';
import { useLaptops } from '../lib/useLaptops';
import { t } from '../lib/i18n';

/** /laptops: the same catalog as /phones, filled from Gold's laptops namespace. */
export function Laptops() {
  const { groups, loading, failed } = useLaptops();
  return (
    <>
      <Phones kind="laptops" groups={groups} loading={loading} />
      {failed && <div className="api-error" role="alert"><span>{t('Laptop prices did not load. Try again in a moment.')}</span></div>}
    </>
  );
}

/** /laptop/:id */
export function Laptop() {
  const { groups, loading } = useLaptops();
  return <Product kind="laptops" groups={groups} loading={loading} />;
}
