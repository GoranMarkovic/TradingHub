const {chromium}=require('playwright');
(async()=>{
 const browser=await chromium.launch({channel:'msedge'});
 try{
 const page=await browser.newPage();
 page.setDefaultTimeout(10000);
 await page.goto('http://127.0.0.1:5180/');
 await page.locator('input[type=password]').fill(process.env.ADMIN_PASSWORD);
 await page.getByText('Sign in →').click();
 await page.getByText('Portfolio equity').waitFor();
 await page.waitForLoadState('networkidle');
 if(process.argv.includes('--pulse')){
    const click=name=>page.getByRole('button',{name,exact:true}).click();
    await click('Strategy Optimizer');
    const runs=page.getByLabel('Optimization run');
    await runs.selectOption(await runs.locator('option').filter({hasText:/v7 .*1358 days/}).first().getAttribute('value'));
    await page.getByText('Pulse · confirmed pullbacks').waitFor();
    await page.getByText('Short periods · 1358 days').waitFor();
    for(const n of [1358,365,180,90]){
        await click(n+' days');
        await page.getByText('Strategy leaderboard · '+n+' days',{exact:false}).waitFor();
        const row=await page.locator('tr.focus').innerText();
        if(!row.includes('Pulse · Standard'))throw Error('Missing Pulse row');
        console.log(n,row);
    }
    for(const [preset,rsi] of [['Standard',45],['Open',50]]){
        await click('Draft '+preset);
        await page.locator('#DipRsi').waitFor();
        if(Number(await page.locator('#DipRsi').inputValue())!==rsi ||
           Number(await page.locator('#ConfirmVolume').inputValue())!==1 ||
           Number(await page.locator('#RallyHours').inputValue())!==120)throw Error('Pulse draft mismatch');
        await click('Cancel');
    }
    if(process.argv.includes('--queue-pulse')){
        await click('Run Pulse v7');
        await page.getByText(/Optimization queued\./).waitFor();
    }
    await click('Overview');
 }
 if(process.argv.includes('--rally')){
    const click=name=>page.getByRole('button',{name,exact:true}).click();
    await click('Strategy Optimizer');
    const runs=page.getByLabel('Optimization run');
    await runs.selectOption(await runs.locator('option').filter({hasText:/v6 .*1358 days/}).first().getAttribute('value'));
    await page.getByText('Rally · BTC upside').waitFor();
    await page.getByText('Rally trades by weekly BTC gain').waitFor();
    await page.getByText(/Rally entries by pair/).click();
    for(const n of [1358,365,180,90]){
        await click(n+' days');
        await page.getByText('Strategy leaderboard · '+n+' days',{exact:false}).waitFor();
        const row=await page.locator('tr.focus').innerText();
        if(!row.includes('Rally · Standard'))throw Error('Missing Rally row');
        console.log(n,row);
    }
    await click('Draft Strong');
    await page.locator('#RallyMin').waitFor();
    if(Number(await page.locator('#RallyMin').inputValue())!==6 ||
       Number(await page.locator('#RallyTarget').inputValue())!==12 ||
       Number(await page.locator('#Hours').inputValue())!==24 ||
       Number(await page.locator('#RallyHours').inputValue())!==168)throw Error('Strong draft mismatch');
    await click('Cancel');
    if(process.argv.includes('--queue-rally')){
        await click('Run Rally v6');
        await page.getByText(/Optimization queued\./).waitFor();
    }
    await click('Overview');
 }
 if(process.argv.includes('--rebound')){
    const click=name=>page.getByRole('button',{name,exact:true}).click();
    await click('Strategy Optimizer');
    const runs=page.getByLabel('Optimization run');
    await runs.selectOption(await runs.locator('option').filter({hasText:/v5 .*1358 days/}).first().getAttribute('value'));
    await page.getByText('Rebound · BTC regimes').waitFor();
    for(const n of [1358,365,180,90]){
        await click(n+' days');
        await page.getByText('Strategy leaderboard · '+n+' days',{exact:false}).waitFor();
        const row=await page.locator('tr.focus').innerText();
        if(!row.includes('Rebound · Standard'))throw Error('Missing Standard row');
        console.log(n,row);
    }
    await click('Draft Shared');
    await page.locator('#ShareRisk').waitFor();
    if(Number(await page.locator('#ShareRisk').inputValue())!==1 ||
       Number(await page.locator('#Band').inputValue())!==3 ||
       Number(await page.getByLabel('Stop loss %').inputValue())!==8 ||
       Number(await page.locator('#Hours').inputValue())!==24)throw Error('Shared draft mismatch');
    await click('Cancel');
    if(process.argv.includes('--queue-rebound')){
        await click('Run Rebound v5');
        await page.getByText(/Optimization queued\./).waitFor();
    }
    await click('Overview');
 }
 if(process.argv.includes('--recovery')){
    const click=name=>page.getByRole('button',{name,exact:true}).click();
    await click('Strategy Optimizer');
    const runs=page.getByLabel('Optimization run');
    await runs.selectOption(await runs.locator('option').filter({hasText:/v4 .*365 days/}).first().getAttribute('value'));
    await page.getByText('Recovery · fixed profiles').waitFor();
    if(!(await page.locator('tr.focus').innerText()).includes('Recovery · Standard'))throw Error('Missing Recovery result');
    if(process.argv.includes('--queue-recovery')){
        await click('90 days');
        await click('Run Recovery study');
        await page.getByText(/Optimization queued\./).waitFor();
    }
    await click('Draft One');
    await page.locator('#Drop').waitFor();
    if(Number(await page.locator('#Drop').inputValue())!==6 ||
       Number(await page.locator('#RiskPct').inputValue())!==0.5 ||
       Number(await page.getByLabel('Position limit').inputValue())!==1 ||
       Number(await page.getByLabel('Minimum candles after').inputValue())!==96)throw Error('Recovery draft mismatch');
    await click('Cancel');
    await click('Draft Core');
    await page.locator('#Drop').waitFor();
    if(Number(await page.locator('#Drop').inputValue())!==8 ||
       Number(await page.getByLabel('Position limit').inputValue())!==1 ||
       await page.getByLabel('Pairs, comma separated').inputValue()!=='BTC/USDT,ETH/USDT,SOL/USDT')throw Error('Core draft mismatch');
    await click('Cancel');
    await click('Draft Three');
    await page.locator('#Drop').waitFor();
    if(Number(await page.locator('#Drop').inputValue())!==6 ||
       Number(await page.getByLabel('Position limit').inputValue())!==3 ||
       await page.getByLabel('Pairs, comma separated').inputValue()!=='BTC/USDT,ETH/USDT,SOL/USDT')throw Error('Three draft mismatch');
    await click('Cancel');
    await click('Overview');
    console.log('Verified Recovery report and single-position settings');
 }
 if(process.argv.includes('--optimizer-v3')){
    const click=name=>page.getByRole('button',{name,exact:true}).click();
    await click('Strategy Optimizer');
    const runs=page.getByLabel('Optimization run');
    await runs.selectOption(await runs.locator('option').filter({hasText:/v3 .*365 days/}).first().getAttribute('value'));
    await page.getByText(/Rotation \+ Pullback/).first().waitFor();
    for(const n of [90,180,365]){
        await click(n+' days');
        await page.getByText('Strategy leaderboard · '+n+' days',{exact:false}).waitFor();
        const result=await page.locator('tr.focus').innerText();
        if(!result.includes('Optimizer v3')) throw Error('V3 report missing');
        console.log(result);
    }
    await click('Overview');
 }
 if(process.argv.includes('--optimizer-v2')){
    const click=name=>page.getByRole('button',{name,exact:true}).click();
    await click('Strategy Optimizer');
    await page.getByRole('button',{name:'Run optimizer v2'}).waitFor();
    const runs=page.getByLabel('Optimization run');
    await runs.selectOption(await runs.locator('option').filter({hasText:/v2 .*365 days/}).first().getAttribute('value'));
    await page.getByText('Automatic paper validation').waitFor();
    for(const n of [90,180,365]){
        await click(n+' days');
        await page.getByText('Strategy leaderboard · '+n+' days',{exact:false}).waitFor();
        console.log(await page.locator('tr.focus').innerText());
    }
    await page.getByText(/Cash · Buy/).waitFor();
    await click('Overview');
 }
 if(process.argv.includes('--optimizer')){
    await page.getByRole('button',{name:'Strategy Optimizer'}).click();
    await page.getByRole('button',{name:'Run optimizer v1'}).waitFor();
    const runs=page.getByLabel('Optimization run');
    const full=await runs.locator('option').filter({hasText:/v1 .*365 days/}).first().getAttribute('value');
    await runs.selectOption(full);
    for(const n of [90,180,365]){
        await page.getByRole('button',{name:n+' days',exact:true}).click();
        await page.getByText('Strategy leaderboard · '+n+' days',{exact:false}).waitFor();
        console.log(await page.locator('tr.focus').innerText());
    }
    await page.getByRole('button',{name:'Copy settings'}).first().click();
    await page.locator('#FeeMultiple').waitFor();
    if(Number(await page.locator('#FeeMultiple').inputValue())<1)throw Error('Missing fee gate');
    await page.getByText('Cancel',{exact:true}).click();
    await page.getByRole('button',{name:'Overview'}).click();
 }
 await page.getByText('+ Create bot').click();
 if(process.argv.includes('--rotation')){
    await page.locator('select').first().selectOption('Rotation');
    await page.getByRole('button',{name:'Apply MTF + adaptive risk'}).click();
    await page.getByLabel('ATR multiplier').waitFor();
    if(await page.locator('#Threshold').inputValue()!=='7'
        || await page.locator('#TopPairs').inputValue()!=='2'
        || await page.locator('#PartialPct').inputValue()!=='50'
        || await page.locator('#TargetAtr').inputValue()!=='4')throw Error('Rotation settings mismatch');
    await page.getByLabel('Name',{exact:true}).fill('Rotation Standard adaptive');
    await page.locator('.editor select').last().selectOption('365');
    await page.getByRole('button',{name:'Test draft'}).click();
    await page.getByText(/Draft queued/).waitFor();
 }
 if(process.argv.includes('--walk')){
    await page.locator('select').first().selectOption('Trend');
    await page.getByLabel('Multi-timeframe analysis').check();
    await page.getByRole('button',{name:'Apply adaptive settings'}).click();
    await page.getByLabel('ATR multiplier').waitFor();
    if(await page.getByLabel('ATR multiplier').inputValue()!=='4'
        || !await page.getByLabel('Require a fresh buy signal').isChecked()
        || !await page.getByLabel('Add 1× ATR').isChecked()
        || await page.getByLabel('Start trailing at').inputValue()!=='1'
        || await page.getByLabel('Minimum candles after').inputValue()!=='8'
        || await page.getByLabel('Cooldown candles').inputValue()!=='1')throw Error('Invalid adaptive settings');
    await page.getByLabel('Name',{exact:true}).fill('EMA Trend adaptive walk-forward');
    await page.locator('.editor select').last().selectOption('90');
    await page.getByRole('button',{name:'Walk-forward test'}).click();
    await page.getByText(/Walk-forward queued/).waitFor();
 }
 if(process.argv.includes('--combo')){
    await page.locator('select').first().selectOption('Trend');
    await page.getByLabel('Multi-timeframe analysis').check();
    await page.getByRole('button',{name:'Apply tested settings'}).click();
    await page.getByLabel('ATR multiplier').waitFor();
    if(!await page.getByLabel('BTC market filter').isChecked()
        || await page.getByLabel('1h RSI minimum').inputValue()!=='45'
        || await page.getByLabel('Cooldown candles').inputValue()!=='4'
        || await page.getByLabel('ATR multiplier').inputValue()!=='2'
        || await page.getByLabel('Trailing stop').isEnabled())throw Error('Invalid risk settings');
    await page.getByLabel('Name',{exact:true}).fill('Trend Standard · MTF45 BTC ATR Cooldown');
    await page.locator('.editor select').last().selectOption('90');
    await page.getByRole('button',{name:'Test draft'}).click();
    await page.getByText(/Draft queued/).waitFor();
 }
 if(process.argv.includes('--mtf')){
    await page.locator('select').first().selectOption('Pullback');
    await page.getByRole('button',{name:'Slow',exact:true}).click();
    const frame=page.locator('select').nth(1);
    await frame.selectOption('5m');
    const toggle=page.getByLabel('Multi-timeframe analysis');
    await toggle.check();
    await page.getByLabel('1h RSI minimum').waitFor();
    if(await frame.isEnabled() || await frame.inputValue()!=='15m')throw Error('Base interval not locked');
    await toggle.uncheck();
    await page.getByLabel('1h RSI minimum').waitFor({state:'hidden'});
    if(await frame.inputValue()!=='5m') throw Error('Base interval not restored');
    await frame.selectOption('15m');
    for(const enabled of [false,true]){
       if(enabled) await toggle.check();
       const name='Pullback Slow · '+(enabled?'MTF':'Control');
       await page.getByLabel('Name',{exact:true}).fill(name);
       await page.getByRole('button',{name:'Test draft'}).click();
       await page.getByText(/Draft queued/).waitFor();
       console.log('Queued '+name);
       await page.getByRole('button',{name:'Slow',exact:true}).click();
       await page.getByText(/Draft queued/).waitFor({state:'hidden'});
    }
 }
 if(process.argv.includes('--mtf-trend')){
    await page.locator('select').first().selectOption('Trend');
    await page.getByLabel('Multi-timeframe analysis').check();
    await page.getByLabel('Name',{exact:true}).fill('Trend Standard · MTF');
    await page.getByRole('button',{name:'Test draft'}).click();
    await page.getByText(/Draft queued/).waitFor();
 }
 if(process.argv.includes('--regime')){
    await page.locator('select').first().selectOption('Regime');
    await page.getByRole('button',{name:'Standard',exact:true}).click();
    const period=page.locator('.editor select').last();
    for(const days of ['90','180','365']){
        await period.selectOption(days);
        await page.getByLabel('Name',{exact:true}).fill('Market Regime Standard '+days);
        await page.getByRole('button',{name:'Test draft'}).click();
        await page.getByText(/Draft queued/).waitFor();
        console.log('Queued '+days);
        await page.getByRole('button',{name:'Standard',exact:true}).click();
        await page.getByText(/Draft queued/).waitFor({state:'hidden'});
    }
 }
 if(process.argv.includes('--advanced')){
    await page.locator('select').first().selectOption('Advanced');
    await page.getByLabel('ADX at or above threshold').check();
    await page.getByText('Choose only one ADX filter.').waitFor();
    for(const name of ['Range recovery','Trend breakout']){
        await page.getByRole('button',{name,exact:true}).click();
        await page.getByLabel('Name',{exact:true}).fill('Advanced · '+name);
        await page.getByText('Draft queued.',{exact:false}).waitFor({state:'hidden'});
        await page.getByRole('button',{name:'Test draft'}).click();
        await page.getByText(/Draft queued/).waitFor();
        console.log('Queued '+name);
    }
 }
 if(process.argv.includes('--lab')){
    await page.locator('select').first().selectOption('Breakout');
    await page.locator('#Exit').fill('24');
    await page.locator('#Exit').blur();
    await page.getByText(/Exit window must/).waitFor();
    await page.getByRole('button',{name:'Slow',exact:true}).click();
    await page.getByRole('button',{name:'Compare profiles'}).click();
    await page.getByText(/Three profiles queued/).waitFor();
    await page.getByText('Cancel').click();
    await page.getByText('Backtesting',{exact:true}).first().click();
    const result=page.locator('article').filter({hasText:'Breakout Bot · Slow'}).first();
    await result.getByText('Tune a copy').click();
    await page.locator('#Window').waitFor();
    if(await page.locator('#Window').inputValue()!=='50') throw Error('Profile mismatch');
 }
 await page.getByText('Cancel').click();
 await page.getByText('Cancel').waitFor({state:'hidden'});
 if(process.argv.includes('--backtest')){
 await page.getByText('Backtesting').click();
 await page.getByText('Run backtest').first().click();
 await page.getByText('Queued or running').first().waitFor();
 }
 if(process.argv.includes('--pause')){
   const row=page.locator('article').filter({hasText:'Trend Bot'});
   for(const [button,status] of [['Pause','Paused'],['Resume','Running']]){
     const target=row.getByRole('button',{name:button,exact:true});
     if(await target.count()) await target.click();
     await row.locator('div').filter({hasText:new RegExp('^'+status+'\\s*Last sync')}).waitFor({timeout:70000});
     console.log('Confirmed',status);
   }
 }
 if(process.argv.includes('--three')){
 for(const [strategy,threshold] of [['Trend',25],['Reversion',30]]){
    const name=strategy+' Bot';
    if(!await page.getByText(name,{exact:true}).count()){
      await page.getByText('+ Create bot').click();
      await page.getByLabel('Name',{exact:true}).fill(name);
      await page.locator('select').first().selectOption(strategy);
      await page.getByLabel(/threshold/).fill(String(threshold));
      await page.getByText('Save bot').click();
    }
    const row=page.locator('article').filter({hasText:name});
    await row.waitFor();
    const start=row.getByRole('button',{name:'Start',exact:true});
    if(await start.count()) await start.click();
    await row.getByText('Pause',{exact:true}).waitFor();
 }
 }
 if(process.argv.includes('--start')){
 await page.getByRole('button',{name:'Start',exact:true}).first().click();
 await page.getByText(/Starting/).first().waitFor();
 }
 console.log(await page.locator('main').innerText());
 }finally{await browser.close()}
})();

