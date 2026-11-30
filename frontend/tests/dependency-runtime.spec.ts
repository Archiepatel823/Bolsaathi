import { expect, test } from '@playwright/test';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { ShoppingBag } from 'lucide-react';

test('React DOM renders an accessible Lucide icon', () => {
  const markup = renderToStaticMarkup(
    createElement(ShoppingBag, { role: 'img', 'aria-label': 'Shopping bag' }),
  );

  expect(markup).toContain('<svg');
  expect(markup).toContain('aria-label="Shopping bag"');
});
