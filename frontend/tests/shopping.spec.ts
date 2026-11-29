import { test, expect } from '@playwright/test';

test('guest shops, confirms once, cancels, and returns a delivered demo order', async ({page}) => {
  const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto('/');
  await expect(page.getByRole('heading',{name:'Good things for your home'})).toBeVisible();
  await page.getByRole('button',{name:'Add Amul Milk, 500 ml to cart'}).click();
  await page.getByRole('button',{name:'Review demo order'}).click();
  await expect(page.getByRole('dialog')).toContainText('₹29');
  await page.getByRole('button',{name:'Confirm / पुष्टि करें'}).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await page.getByRole('button',{name:/My orders/}).click();
  await page.getByRole('button',{name:'Cancel order',exact:true}).click();
  await page.getByRole('button',{name:'Confirm / पुष्टि करें'}).click();
  await expect(page.getByText('cancelled · demo')).toBeVisible();
  await page.getByRole('button',{name:'Shop essentials'}).click();
  await page.getByRole('button',{name:'Add Amul Milk, 500 ml to cart'}).click();
  await page.reload();
  await expect(page.getByRole('button',{name:'Review demo order'})).toBeEnabled();
  await page.getByRole('button',{name:'Review demo order'}).click();
  await page.getByRole('button',{name:'Confirm / पुष्टि करें'}).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await page.getByRole('button',{name:/My orders/}).click();
  await page.getByRole('button',{name:'Simulate delivery'}).click();
  await page.getByRole('textbox',{name:/Return reason/}).fill('Damaged packaging');
  await page.getByRole('button',{name:'Request return'}).click();
  await expect(page.getByRole('dialog')).toContainText('Damaged packaging');
  await page.getByRole('button',{name:'Confirm / पुष्टि करें'}).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await page.getByRole('button',{name:'Return status'}).click();
  await expect(page.getByText('Demo status: requested')).toBeVisible();
  expect(errors).toEqual([]);
});

test('mobile layout fits and search filters the catalogue', async ({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.goto('/');
  await expect(page.getByRole('button',{name:'Add Amul Milk, 500 ml to cart'})).toBeAttached();
  await page.getByRole('textbox',{name:'Search products'}).fill('milk');
  await expect(page.locator('.product')).toHaveCount(1);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  await page.screenshot({path:'test-results/mobile.png',fullPage:true});
});

test('desktop layout screenshot', async ({page,context})=>{
  await context.grantPermissions(['microphone']);
  await page.setViewportSize({width:1440,height:1080});
  await page.goto('/');
  await expect(page.locator('.product')).toHaveCount(8);
  await page.screenshot({path:'test-results/desktop.png',fullPage:true});
});

test('microphone starts and missing-key error shuts down capture', async ({page,context,request})=>{
  const health=await (await request.get('/api/v1/health')).json();
  test.skip(health.data.voice_configured,'This error-path test requires an unconfigured Gemini key.');
  await context.grantPermissions(['microphone']);
  await page.goto('/');
  await page.getByRole('button',{name:'Start talking'}).click();
  await expect(page.getByRole('alert')).toContainText('Voice is not configured',{timeout:20000});
  await expect(page.getByRole('button',{name:'Start talking'})).toBeVisible();
  await expect(page.getByRole('status')).toContainText('Microphone off');
});
