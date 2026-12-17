// Use only on isolated Compose projects with an empty production database.
const {chromium}=require('playwright');
const fs=require('node:fs');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'msedge'});
 try{
  const p=await browser.newPage();
  p.setDefaultTimeout(9000);
  const click=name=>p.getByRole('button',{name,exact:true}).click();
  await p.goto('http://127.0.0.1:15180/');
  await p.locator('input[type=password]').fill(process.env.ADMIN_PASSWORD);
  await p.getByText('Sign in →').click();
  await p.getByText('Portfolio equity').waitFor();
  if(process.argv.includes('--export')){
   await click('Strategy Optimizer');
   await p.locator('summary').filter({hasText:'Strategy promotion'}).click();
   fs.writeFileSync('.local/check.pub',await p.locator('details code').first().innerText());
   await click('Approve Pulse · Standard');
   const download=p.waitForEvent('download');
   await p.getByText(/Download signed/).click();
   await (await download).saveAs('.local/check.json');
  }else{
   await click('Bots');
   assert.equal(await p.getByText('Strategy Optimizer').count(),0);
   const input=p.locator('input[type=file]');
   const bytes=fs.readFileSync('.local/check.json');
   await input.setInputFiles({name:'invalid.json',mimeType:'application/json',buffer:Buffer.from(bytes.toString().replace('Pulse','Other'))});
   await p.getByText(/Import rejected/).waitFor();
   await input.setInputFiles('.local/check.json');
   await p.getByText('Approved · V7').waitFor();
   await click('Start');
   await p.getByText('Pause',{exact:true}).waitFor();
  }
  console.log('Promotion smoke passed');
 }finally{await browser.close()}
})();
