/* OFL native UI marked */
/* Synthesized tones or validated local theme clips; no microphone or telemetry. */
(() => {
  'use strict';
  const __oflT_6afb2b90=text=>window.OFLTranslate?.(text)||text;
  const configNode = document.getElementById('kiosk-audio');
  if (!configNode) return;
  const config = JSON.parse(configNode.textContent);
  const pathOf = url => {
    const parsed = new URL(url, location.href);
    if (parsed.origin !== location.origin || !parsed.pathname.startsWith(config.base || '')) return '';
    return parsed.pathname.slice((config.base || '').length) || '/';
  };
  let context = null;
  let countdownGeneration = 0, quietUntil = 0;
  const countdownVoices = new Set();
  const Audio = window.AudioContext || window.webkitAudioContext;
  const steps = Array.isArray(config.countdown_steps) ? config.countdown_steps : [];
  const themeAudio = url => {
    const path = pathOf(url);
    return path.startsWith('/habillage/ressource/') ? new URL(url,location.href).href : null;
  };
  function loadSteps() {
    if (!Audio || !config.enabled || !config.countdown || !config.volume || !steps.length) return [];
    const Offline = window.OfflineAudioContext || window.webkitOfflineAudioContext;
    let decoder;
    try { if (Offline) decoder = new Offline(1, 1, 24000); } catch (_) {}
    return steps.map(src => {
      const url = themeAudio(src);
      if (!url) return Promise.resolve(null);
      return fetch(url,{credentials:'same-origin',redirect:'error'}).then(response => {
        if (!response.ok) return null;
        return response.arrayBuffer().then(bytes => (decoder || context)?.decodeAudioData(bytes));
      }).catch(() => null);
    });
  }
  const stepBuffers = loadSteps();
  let clip=null;
  if (config.enabled && config.countdown && config.custom_countdown) {
    const url=new URL(config.custom_countdown,location.href);
    if(url.origin===location.origin && url.pathname.includes('/habillage/ressource/')) {
      clip=new window.Audio(url.href);clip.preload='none';clip.volume=Math.min(1,config.volume/100);
    }
  }
  const notes = {
    navigation: [[430, 0, .035]], management: [[390, 0, .04], [510, .035, .04]],
    arrival: [[440, 0, .055], [660, .055, .075]],
    departure: [[560, 0, .06], [370, .055, .08]],
    visitor: [[520, 0, .045], [650, .045, .065]],
    error: [[280, 0, .085]], warning: [[330, 0, .055], [310, .07, .055]],
    tick: [[390, 0, .025]], tock: [[310, 0, .03]], finish: [[390, 0, .04], [300, .04, .05]]
  };
  const seasonal = {
    easter: {navigation:[[540,0,.03]],management:[[540,0,.035],[720,.04,.04]],arrival:[[600,0,.055],[800,.055,.07]],departure:[[720,0,.055],[480,.055,.07]],visitor:[[640,0,.04],[800,.045,.055],[960,.09,.055]],error:[[300,0,.065]],warning:[[400,0,.045],[360,.055,.045]],tick:[[600,0,.022]],tock:[[520,0,.024]],finish:[[660,0,.03],[480,.04,.05]]},
    valentine: {navigation:[[396,0,.035]],management:[[396,0,.035],[528,.04,.045]],arrival:[[440,0,.06],[660,.06,.075]],departure:[[528,0,.06],[352,.06,.075]],visitor:[[440,0,.045],[550,.05,.06],[660,.10,.055]],error:[[264,0,.07]],warning:[[330,0,.045],[294,.06,.05]],tick:[[440,0,.025]],tock:[[396,0,.028]],finish:[[528,0,.035],[352,.045,.055]]},
    summer: {navigation:[[360,0,.035]],management:[[360,0,.035],[540,.04,.04]],arrival:[[480,0,.055],[720,.055,.07]],departure:[[540,0,.06],[360,.055,.075]],visitor:[[600,0,.045],[750,.05,.06]],error:[[270,0,.06]],warning:[[320,0,.05],[280,.06,.05]],tick:[[420,0,.02]],tock:[[350,0,.025]],finish:[[450,0,.035],[340,.04,.045]]},
    steampunk: {navigation:[[320,0,.025]],management:[[320,0,.025],[460,.035,.04]],arrival:[[360,0,.05],[540,.055,.065]],departure:[[480,0,.055],[320,.06,.065]],visitor:[[450,0,.04],[600,.05,.055]],error:[[240,0,.06]],warning:[[300,0,.04],[270,.06,.045]],tick:[[520,0,.018]],tock:[[340,0,.023]],finish:[[390,0,.025],[260,.035,.04]]}
  };
  function stopCountdown() {
    countdownGeneration++;
    if(clip) { clip.pause();clip.currentTime=0; }
    for (const voice of countdownVoices) { try { voice.stop(); } catch (_) {} }
    countdownVoices.clear();
  }
  function unlock() {
    if (!Audio || !config.enabled) return;
    try {
      if (!context) context = new Audio();
      if (context.state === 'suspended') context.resume().catch(() => {});
    } catch (_) { /* The kiosk always remains usable. */ }
  }
  function play(action, test = false, countdown = false) {
    if (!notes[action] || (!config.enabled && !test) || !Audio) return false;
    if (countdown && (document.hidden || !config.countdown || performance.now() < quietUntil)) return false;
    if (!countdown) { stopCountdown(); quietUntil = performance.now() + 180; }
    const generation = countdownGeneration;
    let volume = config.volume / 100, ambience = config.ambience;
    if (test) {
      volume = Number(document.querySelector('[name="kiosk_sound_volume"]').value) / 100;
      const value = document.querySelector('[name="kiosk_sound_ambience"]').value;
      ambience = value === 'auto' ? (config.visual_ambience || config.ambience) : value;
    }
    if (!volume) return false;
    try {
      if (!context && test) context = new Audio(); // Test click is a real gesture.
      if (!context) return false;
      if (context.state === 'suspended') { context.resume().then(() => tone()).catch(() => {}); }
      else tone();
      function tone() {
        if (context.state !== 'running' || (countdown && (generation !== countdownGeneration || document.hidden))) return;
        const shift = ambience === 'halloween' ? .78 : ambience === 'christmas' ? 1.15 : 1;
        for (const [frequency, offset, duration] of (seasonal[ambience]?.[action] || notes[action])) {
          const oscillator = context.createOscillator(), gain = context.createGain();
          const start = context.currentTime + offset;
          oscillator.type = ['summer','steampunk'].includes(ambience) ? 'triangle' : 'sine'; oscillator.frequency.setValueAtTime(frequency * shift, start);
          if (ambience === 'halloween') oscillator.frequency.exponentialRampToValueAtTime(frequency * shift * .94, start + duration);
          gain.gain.setValueAtTime(0, start); gain.gain.linearRampToValueAtTime(volume * (countdown ? .055 : .13), start + .008);
          gain.gain.exponentialRampToValueAtTime(.0001, start + duration);
          oscillator.connect(gain); gain.connect(context.destination);
          oscillator.start(start); oscillator.stop(start + duration + .01);
          if (countdown) countdownVoices.add(oscillator);
          oscillator.onended = () => { countdownVoices.delete(oscillator); oscillator.disconnect(); gain.disconnect(); };
        }
      }
      return true;
    } catch (_) { return false; }
  }
  document.querySelectorAll('[data-sound-test]').forEach(button => button.addEventListener('click', () => {
    const okay = play(button.dataset.soundTest, true);
    const status = document.getElementById('sound-test-status');
    if (status) status.textContent = okay ? __oflT_6afb2b90("Test demandé. Si aucun son n’est audible, vérifiez le volume de l’appareil.") : __oflT_6afb2b90("Son indisponible ou volume nul. La borne reste utilisable.");
  }));
  const confirmByFetch = !!(config.enabled && Audio || config.voice?.enabled && window.OFLVoice?.available);
  if (!confirmByFetch) return; // Neither sounds nor speech require interception.
  document.addEventListener('pointerdown', unlock, {capture: true});
  document.addEventListener('keydown', unlock, {capture: true});
  document.addEventListener('click', event => {
    const link = event.target.closest('a');
    if (!link) return;
    const path = pathOf(link.href);
    if (path === '/identification') play('navigation');
    else if (path === '/admin' || path === '/admin/connexion' || path === '/gestion') play('management');
  });
  const pending = new WeakSet();
  const matches = form => form.method.toLowerCase() === 'post' && /^\/(identification|visiteurs|usagers\/\d+\/(presence|depart-rapide))$/.test(pathOf(form.action));
  async function submit(form) {
    if (!matches(form)) { HTMLFormElement.prototype.submit.call(form); return; }
    if (pending.has(form)) return;
    pending.add(form); unlock();
    const data = new FormData(form); data.set('kiosk_action', config.token);
    if (pathOf(form.action) === '/visiteurs') play('navigation');
    try {
      const response = await fetch(form.action, {method: 'POST', body: data, headers: {'X-OFL-Kiosk': '1'}, credentials: 'same-origin'});
      if (!response.ok) throw new Error(__oflT_6afb2b90("Action non confirmée"));
      const result = await response.json();
      const target = new URL(result.location, location.origin);
      if (target.origin !== location.origin) throw new Error(__oflT_6afb2b90("Destination incorrecte"));
      if (result.event) play(result.event);
      if (result.voice) window.OFLVoice?.handoff(result.voice, target);
      // No timer and no audio wait: navigation and attendance never wait on sound.
      location.assign(target.href);
    } catch (_) {
      play('error');
      let status = document.getElementById('kiosk-action-status');
      if (!status) { status = document.createElement('p'); status.id = 'kiosk-action-status'; status.setAttribute('role', 'alert'); form.after(status); }
      status.textContent = __oflT_6afb2b90("Confirmation indisponible. Réessayez cette action ou actualisez la page. Aucun son de réussite n’a été joué.");
      pending.delete(form); delete form.dataset.submitting;
      form.querySelectorAll('button').forEach(button => { button.disabled = false; });
    }
  }
  // Driven exclusively by the existing departure timer: no timer or business action here.
  let lastSecond = null;
  let clipStarted = false;
  let stepCursor = 0;
  let lastStep = -1;
  function departureStep(seconds) {
    if (seconds <= 0 || !stepBuffers.length || document.hidden || !context || performance.now() < quietUntil) return;
    const generation = countdownGeneration, requestedAt = performance.now();
    if (stepCursor % stepBuffers.length === lastStep) stepCursor++;
    const index = stepCursor++ % stepBuffers.length;
    const next = stepBuffers[index];
    next.then(async buffer => {
      if (!buffer || document.hidden || generation !== countdownGeneration) return;
      if (context.state === 'suspended') await context.resume();
      if (context.state !== 'running' || generation !== countdownGeneration || seconds !== lastSecond ||
          document.hidden || performance.now() - requestedAt > 180) return;
      const source = context.createBufferSource(), gain = context.createGain();
      source.buffer = buffer;
      gain.gain.value = Math.max(0, Math.min(1, config.volume / 100));
      source.connect(gain); gain.connect(context.destination);
      countdownVoices.add(source);
      source.onended = () => { countdownVoices.delete(source); source.disconnect(); gain.disconnect(); };
      source.start();
      lastStep = index;
    }).catch(() => {}); // A missing file or blocked autoplay must not interrupt a departure.
  }
  window.OFLKiosk = {submit, stopCountdown: () => {lastSecond = null; clipStarted=false;stopCountdown();}, countdown: seconds => {
    if (seconds === lastSecond) return;
    lastSecond = seconds;
    if (steps.length) { departureStep(seconds); return; }
    if(clip && clip.volume>0 && !document.hidden && seconds>0) {
      if(!clipStarted) { clipStarted=true;clip.play().catch(()=>{clip=null;}); }
      return;
    }
    play(seconds === 0 ? 'finish' : seconds % 2 ? 'tock' : 'tick', false, true);
  }};
  document.addEventListener('submit', event => {
    if (matches(event.target)) { event.preventDefault(); submit(event.target); }
  }, {capture: true});
  document.addEventListener('visibilitychange', () => { if (document.hidden) stopCountdown(); });
  window.addEventListener('pagehide', () => { stopCountdown(); if (context) context.close().catch(() => {}); });
})();
