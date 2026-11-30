import { test, expect, type Page } from '@playwright/test';

async function details(page:Page){
  if(await page.getByLabel('Change billing details').isVisible()) await page.getByLabel('Change billing details').check();
  await page.getByLabel('Billing name').fill('Demo Customer');
  await page.getByLabel('Delivery address').fill('12 Demo Street, Pune 411001');
  await page.getByLabel(/Choose the best discount for me/).check();
  await page.getByRole('button',{name:'Review final total'}).click();
  await expect(page.getByRole('heading',{name:'Place this demo order?'})).toBeVisible();
  await page.screenshot({path:'test-results/checkout.png',fullPage:false});
}

test('guest shops, confirms once, cancels, and returns a delivered demo order', async ({page}) => {
  const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto('/');
  await expect(page.getByRole('heading',{name:'Good things for your home'})).toBeVisible();
  await page.getByRole('button',{name:'Add Amul Milk, 500 ml to cart'}).click();
  await page.getByRole('button',{name:'Review demo order'}).click();
  await details(page);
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
  await details(page);
  await page.getByRole('button',{name:'Confirm / पुष्टि करें'}).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await page.getByRole('button',{name:/My orders/}).click();
  await page.locator('.demo-controls summary').click();
  for(const stage of ['packed','dispatched','out for delivery','delivered']){
    await page.getByRole('button',{name:`Advance to ${stage}`,exact:true}).click();
    await expect(page.getByText(`${stage} · demo`,{exact:true})).toBeVisible();
  }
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
  await expect(page.locator('.product')).toHaveCount(6);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  await page.screenshot({path:'test-results/mobile.png',fullPage:true});
});

test('language choice persists and a second order requires delivery agreement', async ({page})=>{
  await page.goto('/');
  await page.getByLabel('Conversation language').selectOption('Gujarati');
  await page.reload();
  await expect(page.getByLabel('Conversation language')).toHaveValue('Gujarati');
  await page.getByRole('button',{name:'Add Amul Milk, 500 ml to cart'}).click();
  await page.getByRole('button',{name:'Review demo order'}).click();
  await details(page);
  await page.getByRole('button',{name:'Confirm / पुष्टि करें'}).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await page.getByRole('button',{name:'Add Amul Milk, 500 ml to cart'}).click();
  await page.getByRole('button',{name:'Review demo order'}).click();
  await expect(page.getByText('Use your previous billing details?')).toBeVisible();
  await expect(page.getByRole('button',{name:'Review final total'})).toBeDisabled();
  await page.getByLabel('Use saved billing details').check();
  await page.getByRole('button',{name:'Review final total'}).click();
  await expect(page.getByRole('dialog')).toContainText('12 Demo Street, Pune 411001');
});

test('desktop layout screenshot', async ({page,context})=>{
  await context.grantPermissions(['microphone']);
  await page.setViewportSize({width:1440,height:1080});
  await page.goto('/');
  await expect(page.locator('.product')).toHaveCount(48);
  await page.screenshot({path:'test-results/desktop.png',fullPage:true});
});

test('microphone starts and missing-key error shuts down capture', async ({page,context,request})=>{
  const health=await (await request.get(`${process.env.PLAYWRIGHT_API_URL||''}/api/v1/health`)).json();
  test.skip(health.data.voice_configured,'This error-path test requires an unconfigured Gemini key.');
  await context.grantPermissions(['microphone']);
  await page.goto('/');
  await page.getByRole('button',{name:'Start talking'}).click();
  await expect(page.getByRole('alert')).toContainText('Voice is not configured',{timeout:20000});
  await expect(page.getByRole('button',{name:'Start talking'})).toBeVisible();
  await expect(page.getByRole('status')).toContainText('Microphone off');
});


test('ratings and voice-ready support lifecycle',async({page})=>{
  await page.goto('/');
  await page.getByRole('button',{name:'Reviews for Amul Milk, 500 ml'}).click();
  await page.getByRole('button',{name:'4 stars',exact:true}).click();
  await page.getByLabel('Your review').fill('A useful demo review.');
  await page.getByRole('button',{name:'Save review'}).click();
  await expect(page.locator('.review-list article').filter({hasText:'Your review'}).getByText('A useful demo review.',{exact:true})).toBeVisible();
  await page.getByRole('button',{name:'Close',exact:true}).click();
  await page.getByRole('button',{name:'Support',exact:true}).click();
  await page.getByLabel('What happened?').fill('My demo milk packet was damaged.');
  await page.getByRole('button',{name:'File complaint'}).click();
  await expect(page.locator('.support article').getByText('My demo milk packet was damaged.',{exact:true})).toBeVisible();
  await page.getByText('Developer demo controls',{exact:true}).click();
  await page.getByRole('button',{name:'Mark investigating'}).click();
  await expect(page.locator('.status-badge')).toHaveText('investigating');
  await page.getByLabel(/Resolution for HELP-/).fill('Demo replacement recorded. No real delivery.');
  await page.getByRole('button',{name:'Resolve complaint'}).click();
  await expect(page.locator('.status-badge')).toHaveText('resolved');
});

test('cart mutation does not reload the catalogue or orders',async({page})=>{
  await page.goto('/');
  await expect(page.locator('.product')).toHaveCount(48);
  await page.waitForLoadState('networkidle');
  const requests:string[]=[];
  page.on('request',request=>{if(request.url().includes('/api/v1/'))requests.push(new URL(request.url()).pathname);});
  await page.getByRole('button',{name:'Add Amul Milk, 500 ml to cart'}).click();
  await expect(page.getByText('Your basket is updated.')).toBeVisible();
  expect(requests).toEqual(['/api/v1/cart/items']);
});
