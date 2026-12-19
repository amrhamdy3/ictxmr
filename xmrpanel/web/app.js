(function () {
  'use strict';

  var I18N = {
    ar: {
      title: 'ICTXMR', subtitle: 'لوحة تعدين مونيرو — محفظتك تفضل على جهازك',
      hashrate: 'الهاشريت', avg10: 'متوسط 10 دقايق', m15: 'متوسط 15 دقيقة', peak: 'أعلى قيمة',
      uptime: 'مدة التشغيل', shares: 'الأسهم (Shares)', accepted: 'مقبولة', rejected: 'مرفوضة',
      rejectRate: 'نسبة الرفض', pool: 'البول', nextShare: 'أول سهم متوقع', lastSession: 'آخر جلسة',
      earnings: 'الأرباح المتوقعة', perDay: 'في اليوم', perWeek: 'في الأسبوع', perMonth: 'في الشهر',
      perDay2: 'يوم', daysPerBlock: 'بلوك واحد كل',
      advanced: 'إعدادات متقدمة', setup: 'البول والمحفظة', cost: 'الكهرباء',
      watts: 'استهلاك الجهاز (واط)', kwhPrice: 'سعر الكيلوواط/ساعة', currency: 'العملة',
      costPerDay: 'تكلفة الكهرباء / يوم', revenuePerDay: 'قيمة التعدين / يوم',
      netPerDay: 'الصافي / يوم', breakEven: 'هاشريت التعادل',
      preset: 'البول', host: 'عنوان البول', port: 'البورت', tls: 'TLS',
      wallet: 'عنوان محفظة مونيرو', walletTitle: 'عنوان محفظة مونيرو',
      walletHelp: 'لو معندكش عنوان مونيرو، اعمل واحد من المحفظة الرسمية:',
      worker: 'اسم الجهاز (اختياري)', threads: 'عدد الثريدات',
      auto: 'تلقائي (الموصى به)', save: 'حفظ', install: 'تسطيب XMRig', start: 'تشغيل التعدين',
      stop: 'إيقاف', network: 'بيانات الشبكة', difficulty: 'صعوبة الشبكة', netHash: 'هاشريت الشبكة',
      reward: 'مكافأة البلوك', price: 'سعر XMR', updated: 'آخر تحديث',
      refresh: 'تحديث', machine: 'الجهاز والشبكة', model: 'المعالج', cores: 'الأنوية', log: 'سجل XMRig',
      privacy: 'محفظتك مش بتطلع من الجهاز. اللوحة بتشتغل على 127.0.0.1 بس، والتعدين بيروح للبول اللي انت مختاره.',
      disclaimer: 'الأرقام تقديرية على المدى الطويل؛ على هاشريت صغير ممكن تعدي أيام من غير سهم مقبول، وده طبيعي.',
      statusRunning: 'شغال', statusStopped: 'متوقف', statusStarting: 'بيبدأ', statusExited: 'قفل',
      statusPreparing: 'بيتجهّز', statusDownloading: 'بننزّل', statusConnecting: 'بيتصل', statusFailed: 'فشل',
      workingFor: 'شغال من {t}', downloadOf: '{d} من {t}',
      slowDownload: 'التنزيل بياخد وقت على حسب سرعة النت. سيب اللوحة مفتوحة، هي كمّل لوحده.',
      slowStart: 'البدء الأول بياخد وقت (تجهيز RandomX واتصال البول). استنى شوية، مفيش حاجة واقفة.',
      failedHint: 'ده مش بطء، ده سبب حقيقي — صلّحه وجرّب تاني.',
      reasonConsent: 'علّم على مربع الموافقة فوق عشان الزر يشتغل.',
      reasonWorking: 'مستني الخطوات اللي فوق تخلص.',
      vNoData: 'لسه مفيش قياس هاشريت',
      vNoDataDetail: 'دوس تشغيل التعدين، وبعد دقيقتين الأرقام هنا هتبقى حقيقية من جهازك.',
      vProfit: 'ربح صافي', vLoss: 'خسارة صافية', perDayWord: 'في اليوم',
      vLossDetail: 'قيمة التعدين {rev} في اليوم والكهرباء {cost}. محتاج هاشريت {be} (×{x} من جهازك) عشان توصل للتعادل.',
      vProfitDetail: 'قيمة التعدين {rev} والكهرباء {cost}. صافي {net} في اليوم.',
      srcLive: 'قياس حي من XMRig (متوسط 10 دقايق).',
      src60: 'قياس حي من XMRig (متوسط الدقيقة).',
      srcNow: 'قياس حي من XMRig.',
      srcLast: 'المعدن متوقف — دي آخر قيمة مقاسة.',
      srcNone: 'لسه مفيش قياس.',
      earnBase: 'محسوبة على {h} وصعوبة الشبكة الحالية ({d}).',
      costMonth: 'على الشهر: {v}.', costMonthProfit: 'على الشهر: +{v}.',
      saving: 'بنحفظ…', saved: 'تم الحفظ.', installing: 'بنسطّب XMRig…', starting: 'بنشغّل…',
      stopping: 'بنوقف…', noToken: 'الرابط مش فيه توكن. شغّل اللوحة من التيرمنال وافتح الرابط اللي بيطبعه.',
      serverDown: 'اللوحة مش بترد.',
      walletOk: 'العنوان صالح.', walletBad: 'مشكلة في العنوان: {r}',
      ethAddr: 'ده عنوان Ethereum (0x...). مونيرو محتاجة عنوان بيبدأ بـ 4 (أو 8 للعنوان الفرعي).',
      needWallet: 'حط عنوان محفظة مونيرو الأول (خانة فوق).',
      rec: 'الموصى به: {n} ثريد — {why}',
      netStale: 'بيانات الشبكة قديمة ({a}).', netOk: 'المصادر: {s}',
      started: 'المعدن شغال. الهاشريت بيظهر بعد شوية ثواني.',
      stoppedOk: 'المعدن وقف.', installed: 'XMRig اتسطّب: v{v}',
      connecting: 'بنتصل بالبول…',
      waitingShare: 'متصل بالبول. أول سهم متوقع خلال ~{t} على الهاشريت الحالي.',
      waitingShareUnknown: 'متصل بالبول، بنستنى أول سهم مقبول.',
      workingOk: 'شغال وبيسلم أسهم مقبولة للبول.',
      notRunning: 'المعدن متوقف.',
      nextShareNA: '—', lastSessionFmt: '{n} سهم مقبول',
      consentText: 'أوافق على تشغيل التعدين على جهازي، وده هيستهلك كهرباء ويولّد حرارة.',
      consentFirst: 'قبل أول تشغيل: علّم على مربع الموافقة فوق.',
      credit: 'تم الإنشاء من قبل Amr Hamdy',
      xmrUnit: 'XMR', days: 'يوم', hours: 'ساعة', minutes: 'دقيقة', years: 'سنة', seconds: 'ثانية'
    },
    en: {
      title: 'ICTXMR', subtitle: 'Monero mining panel — your wallet never leaves this machine',
      hashrate: 'Hashrate', avg10: '10-minute average', m15: '15-minute average', peak: 'Peak',
      uptime: 'Uptime', shares: 'Shares', accepted: 'Accepted', rejected: 'Rejected',
      rejectRate: 'Reject rate', pool: 'Pool', nextShare: 'Next share in', lastSession: 'Last session',
      earnings: 'Expected earnings', perDay: 'Per day', perWeek: 'Per week', perMonth: 'Per month',
      perDay2: 'day', daysPerBlock: 'One block every',
      advanced: 'Advanced settings', setup: 'Pool and wallet', cost: 'Electricity',
      watts: 'Machine power draw (W)', kwhPrice: 'Price per kWh', currency: 'Currency',
      costPerDay: 'Electricity / day', revenuePerDay: 'Mining value / day',
      netPerDay: 'Net / day', breakEven: 'Break-even hashrate',
      preset: 'Pool', host: 'Pool host', port: 'Port', tls: 'TLS',
      wallet: 'Monero wallet address', walletTitle: 'Monero wallet address',
      walletHelp: 'No Monero address yet? Get one from the official wallet:',
      worker: 'Worker name (optional)', threads: 'Threads',
      auto: 'Auto (recommended)', save: 'Save', install: 'Install XMRig', start: 'Start mining',
      stop: 'Stop', network: 'Network', difficulty: 'Network difficulty', netHash: 'Network hashrate',
      reward: 'Block reward', price: 'XMR price', updated: 'Updated',
      refresh: 'Refresh', machine: 'Machine and network', model: 'CPU', cores: 'Cores', log: 'XMRig log',
      privacy: 'Your wallet stays on this machine. The panel listens on 127.0.0.1 only and mines to the pool you choose.',
      disclaimer: 'All figures are long-run averages; at low hashrate you can go days without an accepted share, and that is normal.',
      statusRunning: 'Running', statusStopped: 'Stopped', statusStarting: 'Starting', statusExited: 'Exited',
      statusPreparing: 'Preparing', statusDownloading: 'Downloading', statusConnecting: 'Connecting', statusFailed: 'Failed',
      workingFor: 'working for {t}', downloadOf: '{d} of {t}',
      slowDownload: 'The download takes as long as your connection needs. Keep the panel open; it carries on by itself.',
      slowStart: 'A first start takes a while (RandomX setup and the pool handshake). Nothing is stuck.',
      failedHint: 'That is a real failure, not slowness. Fix it and press Start again.',
      reasonConsent: 'Tick the consent box above to enable this button.',
      reasonWorking: 'Waiting for the steps above to finish.',
      vNoData: 'No hashrate measured yet',
      vNoDataDetail: 'Press Start; after two minutes these numbers come from your machine.',
      vProfit: 'Net profit', vLoss: 'Net loss', perDayWord: 'per day',
      vLossDetail: 'Mining is worth {rev} per day and electricity costs {cost}. You would need about {be} (×{x} this machine) to break even.',
      vProfitDetail: 'Mining is worth {rev} and electricity costs {cost}. Net {net} per day.',
      srcLive: 'Live from XMRig (10-minute average).', src60: 'Live from XMRig (60-second average).', srcNow: 'Live from XMRig.',
      srcLast: 'Miner stopped — last measured value.', srcNone: 'Not measured yet.',
      earnBase: 'Based on {h} at the current network difficulty ({d}).',
      costMonth: 'Per month: {v}.', costMonthProfit: 'Per month: +{v}.',
      saving: 'Saving…', saved: 'Saved.', installing: 'Installing XMRig…', starting: 'Starting…',
      stopping: 'Stopping…', noToken: 'The link has no token. Start the panel from the terminal and open the printed link.',
      serverDown: 'Panel is not responding.',
      walletOk: 'Address is valid.', walletBad: 'Address problem: {r}',
      ethAddr: 'That is an Ethereum address (0x...). Monero needs one starting with 4 (or 8 for a subaddress).',
      needWallet: 'Enter your Monero address first (field above).',
      rec: 'Recommended: {n} threads — {why}',
      netStale: 'Network data is stale ({a}).', netOk: 'Sources: {s}',
      started: 'Miner running. Hashrate appears within a few seconds.',
      stoppedOk: 'Miner stopped.', installed: 'XMRig installed: v{v}',
      connecting: 'Connecting to the pool…',
      waitingShare: 'Connected. First share expected in about {t} at this hashrate.',
      waitingShareUnknown: 'Connected, waiting for the first accepted share.',
      workingOk: 'Running and delivering accepted shares to the pool.',
      notRunning: 'Miner is stopped.',
      nextShareNA: '—', lastSessionFmt: '{n} accepted',
      consentText: 'I agree to start mining on this machine; it will use electricity and produce heat.',
      consentFirst: 'Before the first start: tick the consent box above.',
      credit: 'Created by Amr Hamdy',
      xmrUnit: 'XMR', days: 'days', hours: 'h', minutes: 'min', years: 'years', seconds: 's'
    }
  };

  var params = new URLSearchParams(location.search);
  var token = params.get('token') || sessionStorage.getItem('xmrpanel_token') || '';
  if (params.get('token')) { sessionStorage.setItem('xmrpanel_token', token); }
  var lang = localStorage.getItem('xmrpanel_lang') || 'ar';
  var state = null;
  var busy = false;

  function t(key, vars) {
    var dict = I18N[lang] || I18N.ar;
    var s = dict[key];
    if (s === undefined) { s = (I18N.en[key] !== undefined ? I18N.en[key] : key); }
    if (vars) { Object.keys(vars).forEach(function (k) { s = s.replace('{' + k + '}', vars[k]); }); }
    return s;
  }
  function $(id) { return document.getElementById(id); }
  function setText(id, value) { var el = $(id); if (el && el.textContent !== value) { el.textContent = value; } }
  function nf(n, d) {
    if (!isFinite(n)) { return '—'; }
    return Number(n).toLocaleString('en-US', { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 });
  }
  function hashrate(h) {
    if (!h || !isFinite(h)) { return '0 H/s'; }
    var units = ['H/s', 'kH/s', 'MH/s', 'GH/s'], i = 0, v = h;
    while (v >= 1000 && i < units.length - 1) { v /= 1000; i++; }
    return nf(v, v < 10 ? 2 : 1) + ' ' + units[i];
  }
  function xmr(v) {
    if (!v || !isFinite(v)) { return '0'; }
    if (v < 1e-4) { return v.toExponential(2); }
    if (v < 0.01) { return nf(v, 6); }
    return nf(v, 4);
  }
  function money(v, cur) {
    if (v === null || v === undefined || !isFinite(v)) { return '—'; }
    var abs = Math.abs(v);
    if (cur === 'USD') { return (v < 0 ? '-' : '') + '$' + nf(abs, abs < 1 ? 4 : 2); }
    return (v < 0 ? '-' : '') + nf(abs, abs < 1 ? 4 : 2) + ' ج.م';
  }
  function duration(sec) {
    sec = Math.max(0, Math.floor(sec || 0));
    var h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
    return (h > 0 ? h + ':' : '') + String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
  }
  function secs(s) {
    if (!s || !isFinite(s)) { return '—'; }
    if (s < 90) { return nf(s, 0) + ' ' + t('seconds'); }
    if (s < 5400) { return nf(s / 60, 0) + ' ' + t('minutes'); }
    if (s < 172800) { return nf(s / 3600, 1) + ' ' + t('hours'); }
    return nf(s / 86400, 1) + ' ' + t('days');
  }
  function days(d) {
    if (!d || !isFinite(d)) { return '—'; }
    if (d < 1) { return nf(d * 24, 1) + ' ' + t('hours'); }
    if (d < 60) { return nf(d, 1) + ' ' + t('days'); }
    if (d < 730) { return nf(d / 30.4, 1) + ' ' + (lang === 'ar' ? 'شهر' : 'months'); }
    return nf(d / 365, 1) + ' ' + t('years');
  }

  function applyLang() {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
    document.querySelectorAll('[data-i18n]').forEach(function (el) {
      el.textContent = t(el.getAttribute('data-i18n'));
    });
    $('lang-btn').textContent = lang === 'ar' ? 'EN' : 'ع';
    if (state) { render(state); }
  }

  function api(path, body) {
    var opts = { headers: { 'X-Panel-Token': token } };
    if (body) {
      opts.method = 'POST';
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body);
    }
    return fetch(path, opts).then(function (r) {
      return r.json().catch(function () { return { ok: false, error: { en: 'Bad response', ar: 'رد غير صالح' } }; });
    });
  }
  function errText(err) {
    if (!err) { return ''; }
    if (typeof err === 'string') { return err; }
    return err[lang] || err.en || '';
  }
  function isFocused(id) { return document.activeElement && document.activeElement.id === id; }
  function setMsg(text, cls) {
    var el = $('setup-msg');
    el.className = 'hint ' + (cls || '');
    el.textContent = text || '';
  }

  function render(s) {
    state = s;
    var m = s.miner || {}, e = s.earnings || {}, net = s.network || {}, cfg = s.config || {};
    var job = s.start_job || {};
    var st = m.state || 'stopped';
    var chip = st;
    if (job.active) {
      chip = job.stage === 'connecting' ? 'connecting'
        : job.stage === 'downloading' ? 'downloading' : 'preparing';
    }
    else if (job.stage === 'failed' && st !== 'running') { chip = 'failed'; }
    var pill = $('status-pill');
    pill.className = 'pill ' + chip;
    pill.textContent = t('status' + chip.charAt(0).toUpperCase() + chip.slice(1));
    renderProgress(job);

    var consentRow = $('consent-row');
    if (consentRow) { consentRow.hidden = !!cfg.consent_given; }
    var walletSet = !!cfg.wallet_set;
    $('wallet-card').hidden = walletSet;
    var summary = $('wallet-summary');
    summary.hidden = !walletSet;
    if (walletSet) { summary.textContent = cfg.wallet_masked; }

    setText('hs-now', hashrate(m.hashrate && m.hashrate.now));
    setText('hs-avg10', hashrate(e.avg_10m));
    setText('hs-15m', hashrate(m.hashrate && m.hashrate['15m']));
    setText('hs-peak', hashrate(m.hashrate && m.hashrate.highest));
    setText('uptime', st === 'running' ? duration(m.uptime) : '—');
    setText('hs-source', t(e.hashrate_source === 'live_avg_10m' ? 'srcLive'
      : e.hashrate_source === 'live_avg_60s' ? 'src60'
      : e.hashrate_source === 'live_now' ? 'srcNow'
      : e.hashrate_source === 'last_session' ? 'srcLast' : 'srcNone'));

    var sh = m.shares || {};
    setText('sh-accepted', nf(sh.accepted || 0));
    setText('sh-rejected', nf(sh.rejected || 0));
    setText('sh-rejectpct', nf(sh.reject_pct || 0, 2) + ' %');
    setText('sh-pool', m.pool || ((cfg.pool && cfg.pool.host) ? cfg.pool.host + ':' + cfg.pool.port : '—'));
    var eta = e.share_eta_seconds;
    setText('sh-next', eta ? secs(eta) : t('nextShareNA'));
    var ls = s.last_session || {};
    setText('sh-last', ls.accepted !== undefined ? t('lastSessionFmt', { n: ls.accepted }) : '—');

    var line = $('state-line');
    if (job.active) {
      // The step the start is on right now, not a generic "starting".
      line.textContent = (job.stage_text && (job.stage_text[lang] || job.stage_text.en)) || t('starting');
      line.className = 'state-line warn';
    } else if (job.stage === 'failed' && job.error) {
      line.textContent = errText(job.error);
      line.className = 'state-line bad';
    } else if (m.error && (st === 'exited' || st === 'starting')) {
      // XMRig died or its API stopped answering: that used to be invisible.
      line.textContent = errText(m.error);
      line.className = 'state-line bad';
    } else if (st === 'starting') { line.textContent = t('connecting'); line.className = 'state-line warn'; }
    else if (st === 'running') {
      if ((sh.accepted || 0) > 0) { line.textContent = t('workingOk'); line.className = 'state-line ok'; }
      else if (eta) { line.textContent = t('waitingShare', { t: secs(eta) }); line.className = 'state-line warn'; }
      else { line.textContent = t('waitingShareUnknown'); line.className = 'state-line warn'; }
    } else { line.textContent = t('notRunning'); line.className = 'state-line'; }

    setText('xmr-day', xmr(e.xmr_day) + ' ' + t('xmrUnit'));
    setText('xmr-week', xmr(e.xmr_week) + ' ' + t('xmrUnit'));
    setText('xmr-month', xmr(e.xmr_month) + ' ' + t('xmrUnit'));
    setText('usd-day', money(e.usd_day, 'USD'));
    // This row always reads EGP, so it must use the EGP price even when the
    // electricity cost is set in dollars (price_local is dollars then).
    setText('egp-day', money((e.xmr_day && net.price_egp) ? e.xmr_day * net.price_egp : 0, 'EGP'));
    setText('days-block', days(e.days_per_block));
    setText('earn-source', t('earnBase', { h: hashrate(e.hashrate), d: nf(net.difficulty || 0) }));

    var verdict = $('verdict');
    verdict.className = 'verdict';
    if (!e.hashrate || e.hashrate <= 0) {
      verdict.className = 'verdict muted';
      setText('verdict-label', t('vNoData'));
      setText('verdict-detail', t('vNoDataDetail'));
    } else if (e.profitable) {
      verdict.className = 'verdict profit';
      setText('verdict-label', t('vProfit') + ' ' + money(e.net_day, e.currency) + ' ' + t('perDayWord'));
      setText('verdict-detail', t('vProfitDetail', { rev: money(e.local_day, e.currency),
        cost: money(e.cost_day, e.currency), net: money(e.net_day, e.currency) }));
    } else {
      verdict.className = 'verdict loss';
      setText('verdict-label', t('vLoss') + ' ' + money(e.net_day, e.currency) + ' ' + t('perDayWord'));
      setText('verdict-detail', t('vLossDetail', { rev: money(e.local_day, e.currency),
        cost: money(e.cost_day, e.currency), be: hashrate(e.break_even_hashrate),
        x: e.hashrate > 0 ? nf(e.break_even_hashrate / e.hashrate, 0) : '—' }));
    }

    if (!isFocused('in-host') && cfg.pool) { $('in-host').value = cfg.pool.host || ''; }
    if (!isFocused('in-port') && cfg.pool) { $('in-port').value = cfg.pool.port || ''; }
    if (cfg.pool) { $('in-tls').checked = !!cfg.pool.tls; }
    if (!isFocused('in-worker')) { $('in-worker').value = cfg.worker || ''; }
    if (!isFocused('in-threads')) { $('in-threads').value = cfg.threads || ''; }
    $('in-auto').checked = !!cfg.threads_is_auto;
    $('in-threads').disabled = !!cfg.threads_is_auto;
    if (!isFocused('in-watts')) { $('in-watts').value = cfg.electricity ? cfg.electricity.watts : ''; }
    if (!isFocused('in-price')) { $('in-price').value = cfg.electricity ? cfg.electricity.price_per_kwh : ''; }
    if (!isFocused('in-currency') && cfg.electricity) { $('in-currency').value = cfg.electricity.currency || 'EGP'; }
    setText('cost-day', money(e.cost_day, e.currency));
    setText('rev-day', money(e.local_day, e.currency));
    setText('net-day', money(e.net_day, e.currency));
    setText('breakeven', e.break_even_hashrate > 0
      ? hashrate(e.break_even_hashrate) + (e.hashrate > 0 ? ' (×' + nf(e.break_even_hashrate / e.hashrate, 1) + ')' : '')
      : '—');
    setText('cost-hint', e.net_day < 0 ? t('costMonth', { v: money(e.net_month, e.currency) })
      : t('costMonthProfit', { v: money(e.net_month, e.currency) }));
    var rec = s.recommend || {};
    setText('rec-text', t('rec', { n: rec.threads, why: (rec.text && rec.text[lang]) || '' }));

    var wc = s.wallet_check, wm = $('wallet-msg');
    var typed = ($('in-wallet').value || $('in-wallet2').value || '').trim();
    if (typed && /^0x/i.test(typed)) { wm.className = 'hint err'; wm.textContent = t('ethAddr'); }
    else if (wc) {
      wm.className = 'hint ' + (wc.valid && wc.network === 'mainnet' ? 'ok' : 'err');
      wm.textContent = (wc.valid && wc.network === 'mainnet') ? t('walletOk')
        : t('walletBad', { r: lang === 'ar' ? wc.reason_ar : wc.reason_en });
    } else { wm.textContent = ''; wm.className = 'hint'; }

    setText('net-diff', nf(net.difficulty || 0));
    setText('net-hash', hashrate(net.net_hashrate));
    setText('net-reward', nf(net.reward || 0, 6) + ' XMR');
    setText('net-price', net.price_usd ? '$' + nf(net.price_usd, 2) + ' / ' + nf(net.price_egp, 0) + ' ج.م' : '—');
    setText('net-age', (net.age_seconds === null || net.age_seconds === undefined) ? '—' : nf(net.age_seconds) + 's');
    var ns = (net.sources || []).map(function (x) { return x.name; }).join(' + ');
    setText('net-source', net.stale ? t('netStale', { a: nf(net.age_seconds) + 's' }) : t('netOk', { s: ns || '—' }));
    setText('cpu-model', (s.cpu && s.cpu.model) || '—');
    setText('cpu-cores', s.cpu ? (s.cpu.physical_cores + ' / ' + s.cpu.logical_cores) : '—');
    setText('cpu-l3', s.cpu ? nf(s.cpu.l3_mb, 1) + ' MiB' : '—');
    setText('xmrig-ver', s.binary && s.binary.found ? ('v' + (s.binary.version || '?')) : '—');
    $('btn-install').style.display = (s.binary && s.binary.found) ? 'none' : '';

    var logEl = $('log');
    if (logEl.textContent !== (s.log || '')) { logEl.textContent = s.log || ''; logEl.scrollTop = logEl.scrollHeight; }
    drawSpark(s.history || []);
    updateButtons();
  }

  function updateButtons() {
    var s = state; if (!s) { return; }
    var job = s.start_job || {};
    var working = !!job.active;
    var running = s.miner && (s.miner.state === 'running' || s.miner.state === 'starting');
    var needsConsent = !(s.config && s.config.consent_given);
    var consentOk = !needsConsent || ($('in-consent') && $('in-consent').checked);
    // XMRig missing is no longer a reason to disable Start: pressing it now
    // downloads the miner and shows the download. A disabled button that never
    // explains itself is what made this look broken.
    $('btn-start').disabled = busy || working || running || !consentOk;
    $('btn-stop').disabled = busy || (!running && !working);
    var reason = '';
    if (!consentOk) { reason = t('reasonConsent'); }
    setText('btn-hint', reason);
  }

  function mb(n) {
    if (!n || !isFinite(n)) { return '—'; }
    return (n / (1024 * 1024)).toFixed(1) + ' MB';
  }

  function renderProgress(job) {
    var box = $('progress');
    if (!box) { return; }
    var show = !!(job && (job.active || job.stage === 'failed'));
    box.hidden = !show;
    // The progress block carries the message while it is up; repeating it in
    // the state line underneath only makes the panel look broken twice.
    var line = $('state-line');
    if (line) { line.hidden = show; }
    if (!show) { return; }
    var failed = job.stage === 'failed';
    box.className = 'progress' + (failed ? ' failed' : '');
    setText('progress-stage', (job.stage_text && (job.stage_text[lang] || job.stage_text.en)) || '');
    var spinner = $('progress-spinner');
    if (spinner) { spinner.hidden = !job.active; }
    var wrap = $('progress-bar-wrap'), bar = $('progress-bar'), d = job.download || {};
    wrap.hidden = false;
    if (d.total > 0 && (job.stage === 'downloading' || failed)) {
      wrap.className = 'bar';
      bar.style.width = Math.max(2, Math.min(100, Math.round(100 * d.done / d.total))) + '%';
      setText('progress-time', t('downloadOf', { d: mb(d.done), t: mb(d.total) }));
    } else if (job.active) {
      wrap.className = 'bar indeterminate'; bar.style.width = '';
      setText('progress-time', job.elapsed ? t('workingFor', { t: secs(job.elapsed) }) : '');
    } else if (failed) {
      wrap.hidden = true;
      setText('progress-time', '');
    } else {
      wrap.className = 'bar'; bar.style.width = '';
      setText('progress-time', '');
    }
    var detail = '';
    if (failed) { detail = errText(job.error) + ' ' + t('failedHint'); }
    else if (job.slow) { detail = (job.stage === 'downloading') ? t('slowDownload') : t('slowStart'); }
    else if (job.note) { detail = errText(job.note); }
    setText('progress-detail', detail);
    $('progress-detail').className = 'hint' + (failed ? ' err' : '');
  }

  function drawSpark(points) {
    var c = $('spark'); if (!c) { return; }
    var dpr = window.devicePixelRatio || 1, w = c.clientWidth || 300, h = 64;
    if (c.width !== Math.floor(w * dpr) || c.height !== Math.floor(h * dpr)) {
      c.width = Math.floor(w * dpr); c.height = Math.floor(h * dpr);
    }
    var ctx = c.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    if (!points.length) { return; }
    var max = Math.max.apply(null, points.map(function (p) { return p.h; })) || 1, n = points.length;
    var x = function (i) { return (n === 1 ? 0 : (i / (n - 1)) * w); };
    var y = function (v) { return h - 4 - (v / max) * (h - 10); };
    var rtl = document.documentElement.dir === 'rtl';
    ctx.beginPath();
    points.forEach(function (p, i) {
      var px = rtl ? w - x(i) : x(i);
      if (i === 0) { ctx.moveTo(px, y(p.h)); } else { ctx.lineTo(px, y(p.h)); }
    });
    ctx.strokeStyle = '#ff7a18'; ctx.lineWidth = 2; ctx.lineJoin = 'round'; ctx.stroke();
    ctx.lineTo(rtl ? 0 : w, h); ctx.lineTo(rtl ? w : 0, h); ctx.closePath();
    var grad = ctx.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, 'rgba(255,122,24,.35)'); grad.addColorStop(1, 'rgba(255,122,24,0)');
    ctx.fillStyle = grad; ctx.fill();
  }

  function poll() {
    if (!token) { setMsg(t('noToken'), 'err'); return; }
    api('/api/state').then(function (s) {
      if (s && s.ok) { render(s); }
      else if (s && s.error) { setMsg(errText(s.error), 'err'); }
    }).catch(function () { setMsg(t('serverDown'), 'err'); });
  }

  function withBusy(fn, msg) {
    if (busy) { return Promise.resolve(null); }
    busy = true; updateButtons(); setMsg(msg, '');
    return fn().then(function (res) {
      busy = false;
      if (res && res.state) { render(res.state); }
      if (res && res.ok === false) { setMsg(errText(res.error), 'err'); }
      updateButtons();
      return res;
    }).catch(function (err) {
      busy = false; updateButtons(); setMsg(String(err), 'err'); return null;
    });
  }

  function walletValue() {
    return ($('in-wallet').value || $('in-wallet2').value || '').trim();
  }

  function collectConfig() {
    var body = {
      pool: { host: $('in-host').value.trim(), port: parseInt($('in-port').value, 10) || 0,
              tls: $('in-tls').checked, preset: $('in-preset').value },
      worker: $('in-worker').value.trim(),
      threads: $('in-auto').checked ? null : (parseInt($('in-threads').value, 10) || null),
      electricity: { watts: parseFloat($('in-watts').value) || 0,
                     price_per_kwh: parseFloat($('in-price').value) || 0,
                     currency: $('in-currency').value },
      language: lang
    };
    var w = walletValue();
    if (w) { body.wallet = w; }
    return body;
  }

  function buildPresets(s) {
    var sel = $('in-preset');
    if (sel.options.length) { return; }
    (s.presets || []).forEach(function (p) {
      var o = document.createElement('option');
      o.value = p.id; o.textContent = p.name; sel.appendChild(o);
    });
  }

  function bind() {
    $('lang-btn').addEventListener('click', function () {
      lang = lang === 'ar' ? 'en' : 'ar';
      localStorage.setItem('xmrpanel_lang', lang);
      applyLang();
      if (token) { api('/api/config', { language: lang }).catch(function () {}); }
    });

    $('btn-save').addEventListener('click', function () {
      withBusy(function () { return api('/api/config', collectConfig()); }, t('saving'))
        .then(function (res) { if (res && res.ok) { setMsg(t('saved'), 'ok'); } });
    });

    $('btn-install').addEventListener('click', function () {
      // The install runs in the background and reports through the same steps
      // block as a start, so the button answers at once.
      withBusy(function () { return api('/api/install', {}); }, '')
        .then(function (res) { if (res && res.ok) { setMsg('', ''); } });
    });

    $('btn-start').addEventListener('click', function () {
      if (!walletValue() && !(state && state.config && state.config.wallet_set)) {
        setMsg(t('needWallet'), 'err'); return;
      }
      if (state && state.config && !state.config.consent_given && !$('in-consent').checked) {
        setMsg(t('consentFirst'), 'err'); return;
      }
      withBusy(function () {
        return api('/api/config', collectConfig()).then(function (res) {
          if (res && res.ok === false) { return res; }
          return api('/api/miner/start', { consent: true });
        });
      }, '').then(function (res) {
        if (!res) { return; }
        if (res.ok) {
          // The steps block above is the progress now; a second "starting" line
          // would only compete with it.
          setMsg('', '');
          if (res.state) { render(res.state); }
        }
      });
    });

    $('btn-stop').addEventListener('click', function () {
      withBusy(function () { return api('/api/miner/stop', {}); }, t('stopping'))
        .then(function (res) { if (res && res.ok) { setMsg(t('stoppedOk'), 'ok'); } });
    });

    $('btn-refresh').addEventListener('click', function () {
      withBusy(function () { return api('/api/network/refresh', {}); }, '');
    });

    $('in-auto').addEventListener('change', function () {
      $('in-threads').disabled = $('in-auto').checked;
      if ($('in-auto').checked && state && state.recommend) { $('in-threads').value = state.recommend.threads; }
    });

    $('in-preset').addEventListener('change', function () {
      var s = state; if (!s) { return; }
      var chosen = (s.presets || []).filter(function (p) { return p.id === $('in-preset').value; })[0];
      if (chosen && chosen.host) {
        // A pool that publishes a TLS port gets TLS, and the port that goes
        // with it; picking a preset must not quietly drop the encryption.
        $('in-host').value = chosen.host;
        $('in-tls').checked = !!chosen.tls_port;
        $('in-port').value = chosen.tls_port || chosen.port;
      }
    });

    ['in-wallet', 'in-wallet2'].forEach(function (id) {
      $(id).addEventListener('input', function () {
        var other = (id === 'in-wallet') ? 'in-wallet2' : 'in-wallet';
        $(other).value = $(id).value;
      });
    });
  }

  var origRender = render;
  render = function (s) { buildPresets(s); origRender(s); };

  if (location.search) {
    try { history.replaceState(null, '', location.pathname); } catch (e) { /* ignore */ }
  }
  $('in-consent').addEventListener('change', updateButtons);
  applyLang();
  bind();
  // Poll faster while a start is working, so every step shows up as it happens.
  function loop() {
    var wait = (state && state.start_job && state.start_job.active) ? 1000 : 3000;
    setTimeout(function () { poll(); loop(); }, wait);
  }
  poll();
  loop();
})();
