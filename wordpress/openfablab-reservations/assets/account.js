/* Personal data stays in memory and in text nodes, never HTML or web storage. */
(() => {
  'use strict';
  const i18n=window.OpenFabLabPublicI18n, words=window.OpenFabLabAccountLanguages?.[i18n?.language]||{};
  const tr = text => Object.hasOwn(words,text)?words[text]:i18n?.t(text)||text;
  const node = (tag,text) => { const e=document.createElement(tag); if(text!=null)e.textContent=tr(text);return e; };
  const literal = (tag,text) => {const e=document.createElement(tag);e.textContent=text||'';return e;};
  const randomKey = () => Array.from(crypto.getRandomValues(new Uint8Array(24)),b=>b.toString(16).padStart(2,'0')).join('');
  const pause = ms => new Promise(resolve=>setTimeout(resolve,ms));
  // Only a CSRF proof in memory; never store a profile or a ticket in browser storage.
  const sessions = new Map();
  const icons={info:'M5 20v-2a4 4 0 0 1 4-4h6a4 4 0 0 1 4 4v2M12 10a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z',
    family:'M2 20v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2M8 10a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM22 20v-2a4 4 0 0 0-4-4h-1m-1-10a3 3 0 0 1 0 6',
    bookings:'M7 3v4m10-4v4M4 10h16M4 5h16v15H4Z',
    qr:'M3 3h6v6H3zM15 3h6v6h-6zM3 15h6v6H3zM15 15h3v3h3v3h-6zM21 12v3M12 21h3',
    mail:'M3 5h18v14H3zM3 7l9 6 9-6', shield:'M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6zM9 12l2 2 4-4',
    chart:'M4 5v15h16M8 16v-4m4 4V8m4 8V5', file:'M6 3h8l4 4v14H6zM14 3v5h4M9 12h6m-6 4h6'};
  function icon(key){
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    const path=document.createElementNS(svg.namespaceURI,'path');
    svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');
    path.setAttribute('d',icons[key]);svg.append(path);return svg;
  }
  document.querySelectorAll('.ofl-account').forEach(root => {
    const env=root.dataset.env,api=root.dataset.api,status=root.querySelector('[role=status]'),body=root.querySelector('.ofl-account-body');
    root.lang=i18n?.language||'fr';root.querySelector('h2').textContent=tr('Mon compte');root.setAttribute('aria-label',tr('Mon compte'));
    i18n?.ready(root,root.querySelector('header'));
    let csrf,me,options={},busy=false,animations=[],expiration,section=body,publicAction='',catalogue,optionsRequest;
    const intentKey='ofl-account-intent-'+env;
    function intent(value) { try {
      if(value!==undefined)sessionStorage.setItem(intentKey,JSON.stringify({value,until:Date.now()+1800000}));
      const v=JSON.parse(sessionStorage.getItem(intentKey)||'null');return v&&v.until>Date.now()?v.value:0;
    } catch(_) {return value||0;} }
    const initial=Number(new URLSearchParams(location.search).get('ofl_animation'));
    if(Number.isSafeInteger(initial)&&initial>0)intent(initial);
    function fromHash(){
      const value=location.hash.match(/^#ofl-account=([A-Za-z0-9_-]{43})$/)?.[1];
      if(value)history.replaceState(null,'',location.pathname+location.search);
      return value;
    }
    let ticket=fromHash();
    const signal=(text='',kind='info',personal=false)=>{
      status.textContent=personal?text:tr(text);status.dataset.kind=kind;status.hidden=!text;
    };
    const loading='Chargement de votre espace personnel…';
    const locale={fr:'fr-FR',en:'en-GB',de:'de-DE',es:'es-ES',fi:'fi-FI'}[root.lang]||'fr-FR';
    const formats=new Intl.DateTimeFormat(locale,{dateStyle:'short',timeZone:'UTC'});
    const dateText=value=>/^\d{4}-\d{2}-\d{2}$/.test(value||'')?formats.format(new Date(value+'T12:00:00Z')):value;
    async function req(route,data,retry=true) {
      const r=await fetch(api+route,{credentials:'same-origin',cache:'no-store',referrerPolicy:'no-referrer',
        ...(data?{method:'POST',headers:{'Content-Type':'application/json','X-OpenFabLab-CSRF':csrf},body:JSON.stringify(data)}:{})});
      const v=await r.json();
      // A 429 from our same-origin permission check means no action was admitted.
      // Keep the SAME request key; never blindly retry an ambiguous network failure.
      if(r.status===429 && retry && Number.isInteger(v.data?.retry_after) && v.data.retry_after>=1 && v.data.retry_after<=61){
        signal('Veuillez patienter quelques instants.','loading');await pause(1000*v.data.retry_after);
        return req(route,data,false);
      }
      if(!r.ok)throw Error(v.message||tr('Connexion indisponible.'));return v;
    }
    async function session(){
      if(!sessions.has(env)){
        const pending=req('session?account=1&environment='+env).catch(error=>{sessions.delete(env);throw error;});
        sessions.set(env,pending);
      }
      const value=await sessions.get(env);
      if(!value.csrf)throw Error(tr('Connexion indisponible.'));
      if(Number(value.csrf.split('.')[0])*1000<Date.now()+30000){sessions.delete(env);return session();}
      csrf=value.csrf;
      return value;
    }
    async function call(op,fields={}) {
      await session();
      const key=randomKey(),base={environment:env,request_key:key,lang:window.OpenFabLabPublicI18n?.language||'fr'};
      await req('account',{...fields,...base,op});
      for(let i=0;i<60;i++) {
        await pause([550,700,750,950,1200,1600][i]||2500);
        const r=await req('status',{...base,account:true});
        if(r.state==='done'){if(!r.result.ok){if(r.result.auth_required&&me)landing();throw Error(r.result.message);}return r.result.value;}
        if(r.state==='expired')throw Error(r.message);
      }
      throw Error(tr('Le service met plus de temps que prévu. Vérifiez votre espace avant de réessayer.'));
    }
    async function run(fn) {
      if(busy)return;busy=true;body.setAttribute('aria-busy','true');signal(loading,'loading');
      const slow=setTimeout(()=>signal('Veuillez patienter quelques instants.','loading'),4500);
      try{await fn();if(status.dataset.kind==='loading')signal();}
      catch(e){signal(e instanceof TypeError?'Connexion interrompue. Réessayez lorsque le service revient.':e.message,'error');}
      finally{clearTimeout(slow);busy=false;body.removeAttribute('aria-busy');}
    }
    function button(parent,title,action,variant='secondary') {const b=node('button',title);b.type='button';b.className='ofl-account-btn is-'+variant;b.addEventListener('click',action);parent.append(b);return b;}
    function card(parent,title,name='section') {
      const el=node(name);el.className='ofl-account-card';if(title)el.append(node('h3',title));parent.append(el);return el;
    }
    function grid(parent,name='ofl-account-grid') {const el=node('div');el.className=name;parent.append(el);return el;}
    function field(form,name,label,type='text',required=true,personal=false) {
      const l=node('label'),i=node('input');l.className=type==='checkbox'?'ofl-account-check':'ofl-account-field';i.type=type;i.name=name;i.required=required;i.maxLength={first_name:80,last_name:80,city:100,postal_code:12,nationality:80,phone:30,phone_country_code:7}[name]||254;
      if(type==='checkbox')l.append(i,personal?literal('span',label):node('span',label));
      else if(type==='date'){
        const wrap=node('span');wrap.className='ofl-account-date';
        const hint=literal('small',new Intl.DateTimeFormat(locale,{year:'numeric',month:'2-digit',day:'2-digit',timeZone:'UTC'})
          .formatToParts(new Date('2004-10-23T12:00:00Z')).map(part=>({day:tr('JJ'),month:tr('MM'),year:tr('AAAA')}[part.type]||part.value)).join(''));
        hint.setAttribute('aria-hidden','true');wrap.append(i,hint);l.append(node('span',label),wrap);
        const update=()=>{wrap.dataset.empty=i.value?'0':'1';};
        i.addEventListener('input',update);i.addEventListener('change',update);update();
      } else l.append(personal?literal('span',label):node('span',label),i);
      form.append(l);return i;
    }
    function form(title,submit,onSubmit,parent=section){
      const f=card(parent,title,'form');const b=node('button',submit);b.className='ofl-account-btn is-primary';b.type='submit';
      f.addEventListener('submit',e=>{e.preventDefault();if(!busy){b.disabled=true;run(()=>onSubmit(f)).finally(()=>{b.disabled=false;});}});
      return {f,finish:(actions)=> (actions||grid(f,'ofl-account-actions')).append(b)};
    }
    const values=f=>Object.fromEntries(new FormData(f));
    function phoneFields(parent,required=false){
      const group=grid(parent,'ofl-account-phone');
      const code=field(group,'phone_country_code','Indicatif','tel',false);
      code.autocomplete='tel-country-code';code.value='+33';code.setAttribute('aria-label',tr('Indicatif'));
      group.querySelector('label > span').classList.add('ofl-account-sr-only');
      const phone=field(group,'phone',collectionLabel('Téléphone',required),'tel',required,true);phone.autocomplete='tel-national';
      const label=phone.closest('label').querySelector('span');
      const setRequired=value=>{phone.required=value;label.textContent=collectionLabel('Téléphone',value);};
      return {code,phone,setRequired};
    }
    const collection = () => me?.collection || options.collection || {};
    const mode = name => collection().fields?.[name] || 'optional';
    const collectionLabel = (label,required) => tr(label)+(required?' *':'');
    function group(parent,label,key){
      const part=node('section');part.className='ofl-account-form-part';
      const heading=node('h4',label);heading.prepend(icon(key));
      part.append(heading);parent.append(part);return part;
    }
    const addressFields=[['postal_code','Code postal','postal-code'],['city','Commune de domicile','address-level2']];
    const visibleAddress=()=>addressFields.filter(([name])=>mode(name)!=='hidden');
    function coordinates(parent){
      const fields=visibleAddress();
      if(!fields.length)return;
      const row=grid(parent);
      for(const [name,label,autocomplete] of fields){
        const required=mode(name)==='required';
        field(row,name,collectionLabel(label,required),'text',required,true).autocomplete=autocomplete;
      }
    }
    function httpsLink(parent,title,value,key){
      if(!value)return;
      try {
        const url=new URL(value);
        if(url.protocol!=='https:'||url.username||url.password)return;
        const a=node('a',title);a.href=url.href;a.target='_blank';a.rel='noopener noreferrer';
        a.className='ofl-account-booking-link';a.prepend(icon(key));parent.append(a);
      } catch(_) { /* A malformed legacy link is not shown. */ }
    }
    function privacy(parent){
      const panel=node('section');panel.className='ofl-account-privacy';
      const heading=node('h4','Protection des données');heading.prepend(icon('shield'));panel.append(heading);
      panel.append(node('p','Le FabLab utilise ces informations pour gérer les comptes et les réservations.'));
      const notice=options.notice||{}, details=node('dl');
      details.className='ofl-account-data';
      for(const [key,label] of [['controller','Responsable du traitement'],['contact','Contact pour vos données'],
        ['purposes','Finalités de la collecte'],['legal_basis','Base légale définie par la structure'],
        ['recipients','Catégories de destinataires'],['retention','Durées de conservation applicables'],
        ['rights','Modalités d’exercice des droits']]){
        if(notice[key])details.append(node('dt',label),literal('dd',notice[key]));
      }
      const links=grid(panel,'ofl-account-actions');
      httpsLink(links,'Consulter la notice',notice.url||root.dataset.privacy,'shield');
      httpsLink(links,'Consulter la charte',notice.charter_url,'file');
      if(!links.children.length)links.remove();
      if(details.children.length){
        const more=node('details');more.append(node('summary','Informations de confidentialité'),details);
        panel.append(more);
      }
      parent.append(panel);
    }
    function personFields(parent,child=false){
      const names=grid(parent);field(names,'first_name',collectionLabel('Prénom',true),'text',true,true).autocomplete='given-name';field(names,'last_name',collectionLabel('Nom',true),'text',true,true).autocomplete='family-name';
      const row=grid(parent);
      if(child)field(row,'birth_date',collectionLabel('Date de naissance',true),'date',true,true).autocomplete='bday';
      else {
        const rules=collection().contact_rules||{}, now=Number(rules.today?.slice(0,4))||new Date().getFullYear();
        const year=field(row,'birth_year',collectionLabel('Année de naissance',true),'number',true,true);
        year.autocomplete='bday-year';year.min=1900;year.max=now;year.inputMode='numeric';
        const exact=field(row,'birth_date','Date de naissance','date',false);
        exact.autocomplete='bday';
        if(rules.today)exact.max=rules.today;
        const help=node('small','Pour les mineurs, indiquez la date de naissance complète.');
        help.className='ofl-account-field-help';
        parent.append(help);
        const helpId='ofl-birth-help-'+randomKey();
        help.id=helpId;year.setAttribute('aria-describedby',helpId);exact.setAttribute('aria-describedby',helpId);
        const syncBirth=()=>{
          const entered=Number(year.value), close=entered>=1900&&entered<=now&&now-entered<=Math.max(18,rules.responsible_age||18);
          year.readOnly=!!exact.value;
          if(exact.value)year.value=exact.value.slice(0,4);
          year.required=!exact.value&&!close;
          exact.required=close;
          year.closest('label').firstElementChild.textContent=collectionLabel('Année de naissance',year.required);
          exact.closest('label').firstElementChild.textContent=collectionLabel('Date de naissance',exact.required);
          help.textContent=tr(close?'Indiquez votre date complète pour vérifier les règles d’âge.':'Pour les mineurs, indiquez la date de naissance complète.');
        };
        exact.addEventListener('input',syncBirth);
        exact.addEventListener('change',syncBirth);
        year.addEventListener('input',syncBirth);
      }
    }
    function statFields(parent){
      if(mode('gender')!=='hidden'||mode('nationality')!=='hidden'){
        const more=grid(parent);
        if(mode('nationality')!=='hidden'){
          field(more,'nationality',collectionLabel('Nationalité',mode('nationality')==='required'),'text',mode('nationality')==='required',true)
            .autocomplete='country-name';
        }
        if(mode('gender')!=='hidden'){
          const label=node('label'),gender=node('select');label.className='ofl-account-field';gender.name='gender';
          gender.required=mode('gender')==='required';
          for(const [v,t] of [['','Non renseigné'],['female','Femme'],['male','Homme'],['non_binary','Non-binaire']]){
            const option=node('option',t);option.value=v;gender.append(option);
          }
          label.append(literal('span',collectionLabel('Genre',gender.required)),gender);more.append(label);
        }
      }
    }
    function landing() {
      clearTimeout(expiration);me=null;publicAction='';body.replaceChildren();section=body;
      const hero=card(body,'Bienvenue dans votre espace personnel');
      hero.append(node('p','Retrouvez vos informations, votre famille et vos réservations au même endroit.'));
      const nav=grid(hero,'ofl-account-actions');
      button(nav,'J’ai déjà un compte',()=>entry('login'),'primary');
      if(options.signup)button(nav,'Créer mon compte',()=>run(async()=>{
        await getOptions('options');
        entry('signup');
      }));
      button(nav,'Identifiant oublié ?',()=>entry('recover'),'quiet');
      hero.append(node('small','Sans adresse e-mail vérifiable ou en cas de coordonnées partagées, contactez votre FabLab.'));
    }
    function signupConfirmation(){
      signal();publicAction='signup-complete';body.replaceChildren();section=body;
      const panel=card(body,null);panel.classList.add('ofl-account-signup-result');
      const emblem=node('span');emblem.className='ofl-account-mail-emblem';emblem.append(icon('mail'));
      const heading=node('h3','Consultez vos e-mails');heading.tabIndex=-1;
      panel.append(emblem,heading,node('p','Si votre demande peut être traitée, vous recevrez un lien de confirmation par e-mail.'));
      const steps=node('ol');
      for(const text of ['Ouvrez votre boîte e-mail.','Cliquez sur le lien de confirmation.','Suivez les étapes pour terminer votre inscription.'])steps.append(node('li',text));
      panel.append(steps);
      const guidance=node('aside');guidance.className='ofl-account-note';guidance.append(icon('mail'),
        node('p','Ouvrez le lien dans le même navigateur et sur le même appareil que pour votre inscription. N’utilisez pas de fenêtre privée.'));
      panel.append(guidance,node('small','Rien reçu ? Vérifiez vos courriers indésirables, puis contactez votre FabLab si nécessaire.'));
      const actions=grid(panel,'ofl-account-actions');
      button(actions,'Retour à la connexion',()=>entry('login'));
      heading.focus();
    }
    function entry(op){
      signal();publicAction=op;body.replaceChildren();section=body;
      const title={login:'Connexion',signup:'Créer mon compte',recover:'Retrouver mon identifiant'}[op];
      const {f,finish}=form(title,{login:'Recevoir un lien de connexion',signup:'Créer mon compte',recover:'Recevoir mon identifiant'}[op],async f=>{
        const r=await call(op,{...values(f),consent:!!f.elements.consent?.checked});
        if(op==='signup')signupConfirmation();
        else {landing();signal(r.message,'success');}
      });
      if(op==='signup'){
        f.classList.add('ofl-account-signup');
        personFields(group(f,'Identité','info'));
        const contacts=group(f,'Coordonnées','mail');
        field(contacts,'email',collectionLabel('Adresse e-mail',true),'email',true,true).autocomplete='email';
        contacts.append(node('small','Votre adresse e-mail vous permettra d’accéder à votre espace personnel et de gérer vos réservations.'));
        const phone=phoneFields(contacts);
        const syncPhone=()=>{
          const rules=collection().contact_rules||{}, day=rules.today||new Date().toISOString().slice(0,10);
          const exact=f.elements.birth_date.value,year=Number(exact.slice(0,4)||f.elements.birth_year.value);
          const years=year>=1900 ? Number(day.slice(0,4))-year-(exact&&exact.slice(5)>day.slice(5)?1:0) : null;
          const inherited=years===null?rules.unknown:years<rules.autonomy?rules.dependent:years<rules.responsible_age?rules.autonomous:rules.responsible;
          let mode=!rules.today ? collection().adult_contact : (years!==null&&years>=18&&rules.adult) || inherited;
          if(years===null)mode=rules.adult||collection().adult_contact||mode;
          phone.setRequired(['phone','both'].includes(mode));
        };
        for(const name of ['birth_year','birth_date'])f.elements[name].addEventListener('input',syncPhone);
        syncPhone();
        if(['gender','nationality','postal_code','city'].some(key=>mode(key)!=='hidden')){
          const more=group(f,'Informations complémentaires','chart');coordinates(more);statFields(more);
        }
        privacy(f);
        field(f,'consent','J’ai pris connaissance des informations de confidentialité du FabLab.','checkbox');
        const note=node('aside');note.className='ofl-account-note';
        note.append(icon('mail'),node('p','Un lien de confirmation vous sera envoyé par e-mail pour finaliser votre inscription.'));
        f.append(note,node('small','* Champs obligatoires.'));
        const actions=grid(f,'ofl-account-actions');
        button(actions,'Retour à la connexion',()=>entry('login'));
        finish(actions);
      }else{
        field(f,'email','Adresse e-mail','email').autocomplete='email';
        finish();
        button(f,'Retour à Mon compte',()=>{signal();landing();},'quiet');
      }
    }
    function privateNav(active){
      body.replaceChildren();const nav=node('nav');nav.className='ofl-account-tabs';nav.setAttribute('aria-label',tr('Mon espace'));body.append(nav);
      for(const [id,title,view] of [['info','Mes informations',info],['family','Ma famille',family],['bookings','Mes réservations',reservations]]){
        const tab=button(nav,title,()=>{
          signal();view();body.querySelector('[aria-current=page]')?.focus();
          if(id==='bookings'&&!animations.length)loadCatalogue().then(()=>{
            if(animations.length && tab.textContent===body.querySelector('[aria-current=page]')?.textContent)reservations();
          });
        },'tab');
        tab.prepend(icon(id));
        if(active===id)tab.setAttribute('aria-current','page');
      }
      if(me.people[0]?.public_id){
        const shortcut=button(nav,'Mon QR Code',()=>{signal();codeView();body.querySelector('.ofl-account-qr button')?.focus();},'quiet');
        shortcut.prepend(icon('qr'));if(active==='qr')shortcut.setAttribute('aria-current','page');
      }
      button(nav,'Déconnexion',()=>run(async()=>{await call('logout');sessions.delete(env);landing();signal('Vous êtes déconnecté.');}),'quiet');
      section=grid(body,'ofl-account-section');
    }
    function codeView(){
      privateNav('qr');
      qr(card(section,'Mon identifiant et mon QR Code'),me.people[0],true);
    }
    function qr(parent,person,immediate=false){
      if(!person?.public_id)return;
      parent.append(literal('p',tr('Identifiant à la borne')+' · '+person.public_id));
      const region=grid(parent,'ofl-account-qr');
      const display=button(region,'Afficher le QR Code',()=>run(async()=>{
        const result=await call('qr',{person:person.id});
        if(!/^[A-Za-z0-9+/]{20,4096}={0,2}$/.test(result.png||''))throw Error('QR Code indisponible.');
        region.replaceChildren();
        const img=node('img');img.src='data:image/png;base64,'+result.png;img.alt=tr('QR Code pour la borne');img.width=immediate?208:144;img.height=immediate?208:144;
        const download=node('a','Télécharger le QR Code');download.href=img.src;download.download='OpenFabLab-QR.png';
        region.append(img,download);download.focus({preventScroll:true});
      }));
      if(immediate)display.click();
    }
    function calendarDownload(booking,container){
      run(async()=>{
        const result=await call('calendar',{booking});
        if(!/^[A-Za-z0-9+/]{80,65536}={0,2}$/.test(result.ics||''))throw Error('Calendrier indisponible.');
        const previous=container.querySelector('.ofl-account-ics');
        if(previous)previous.remove();
        const anchor=node('a','Télécharger le fichier calendrier');
        anchor.download='animation-openfablab.ics';anchor.href='data:text/calendar;charset=utf-8;base64,'+result.ics;
        anchor.className='ofl-account-booking-link ofl-account-ics';container.append(anchor);
        anchor.focus({preventScroll:true});anchor.click();
        setTimeout(()=>anchor.remove(),120000);
      });
    }
    function info(){
      privateNav('info');
      const details=card(section,'Mes informations'), profile=me.me;
      details.append(literal('p',profile.first_name+' '+profile.last_name));
      const dl=node('dl');dl.className='ofl-account-data';details.append(dl);
      const phone=[profile.phone_country_code,profile.phone].filter(Boolean).join(' ');
      for(const [label,value] of [['Adresse e-mail',profile.email],['Téléphone',profile.phone&&phone],['Commune de domicile',[profile.postal_code,profile.city].filter(Boolean).join(' ')]])
        dl.append(node('dt',label),literal('dd',value||tr('Non renseigné')));
      const controls=grid(details,'ofl-account-actions'),editor=grid(section,'ofl-account-section');
      for(const [op,label,submit] of [['phone','Modifier mon téléphone','Enregistrer mon téléphone'],['email','Modifier mon adresse e-mail','Modifier mon adresse e-mail']]){
        button(controls,label,()=>{
          editor.replaceChildren();signal();
          const {f,finish}=form(label,submit,async f=>{
            const result=await call(op,values(f));
            // The email change only sends a link; the displayed address is
            // not changed until the link is verified.
            if(op==='phone')await refresh();
            info();signal(result.message,'success');},editor);
          if(op==='phone'){const {code,phone}=phoneFields(f,!!profile.phone&&['phone','both'].includes(collection().adult_contact));code.value=profile.phone_country_code||'+33';phone.value=profile.phone||'';phone.focus();}
          else field(f,'email',collectionLabel('Nouvelle adresse e-mail',true),'email',true,true).focus();
          finish();button(f,'Annuler',()=>editor.replaceChildren(),'quiet');
        });
      }
    }
    function family(){
      privateNav('family');const panel=card(section,'Ma famille'),kids=me.people.slice(1);
      for(const person of me.booking_adults||[]){
        const item=card(panel);
        item.append(literal('h4',person.first_name+' '+person.last_name),node('p','Membre adulte · réservation autorisée'));
      }
      if(!kids.length&&!me.booking_adults?.length)panel.append(node('p','Aucun enfant rattaché pour le moment.'));
      for(const person of kids){const item=card(panel);item.append(literal('h4',person.first_name+' '+person.last_name));qr(item,person);}
      const actions=grid(panel,'ofl-account-actions');
      if(intent())button(actions,'Reprendre ma réservation',reservations);
      if(me.can_manage_family===false)return;
      const editor=grid(section,'ofl-account-section');
      button(actions,'Ajouter un enfant',()=>{
        editor.replaceChildren();signal();
        const {f,finish}=form('Ajouter un enfant','Ajouter mon enfant',async f=>{
          const result=await call('child',{...values(f),consent:f.elements.consent.checked,
            same_address:f.elements.same_address?.checked===true,same_contact:f.elements.same_contact.checked});
          await refresh();family();signal(result.message,'success');},editor);
        f.classList.add('ofl-account-signup');
        personFields(group(f,'Identité','info'),true);
        const contacts=group(f,'Coordonnées','mail');
        const sameContact=field(contacts,'same_contact','Utiliser mes coordonnées pour mon enfant.','checkbox',false);
        const contact=grid(contacts,'ofl-account-section');field(contact,'email','Adresse e-mail','email',false);phoneFields(contact);
        const addressNames=visibleAddress();
        const more=['gender','nationality','postal_code','city'].some(key=>mode(key)!=='hidden')?group(f,'Informations complémentaires','chart'):null;
        const sameAddress=addressNames.length?field(more,'same_address','Mon enfant réside à la même adresse que moi.','checkbox',false):null;
        const address=sameAddress?grid(more,'ofl-account-section'):null;
        if(address)coordinates(address);
        if(more)statFields(more);
        const present=value=>typeof value==='string'&&value.trim().length>0;
        const parent=me.me;
        for(const [box,container,available] of [[sameAddress,address,addressNames.every(([name])=>present(parent[name]))],
                                                [sameContact,contact,present(parent.email)&&present(parent.phone)]]){
          if(!box)continue;
          box.checked=available;
          const update=()=>{container.hidden=box.checked;container.querySelectorAll('input').forEach(i=>{i.disabled=box.checked;});};
          box.addEventListener('change',update);update();
        }
        field(f,'consent','Je suis autorisé à gérer les inscriptions de cet enfant.','checkbox');
        f.append(node('small','* Champs obligatoires.'));finish();
        button(f,'Annuler',()=>editor.replaceChildren(),'quiet');
        f.elements.first_name.focus();
      });
    }
    function renderQuota(panel){
      const quota=me.booking_quota;
      if(!Number.isSafeInteger(quota?.maximum)||quota.maximum<1||!Array.isArray(quota.participants))return;
      const options=me.people.flatMap(p=>{
        const q=quota.participants.find(r=>r.person===p.id&&Number.isSafeInteger(r.active)&&Number.isSafeInteger(r.remaining));
        return q?[{p,q}]:[];
      });
      if(!options.length)return;
      const wrap=node('section');wrap.className='ofl-account-quota';
      const select=node('select'), lbl=node('label','Participant');
      select.setAttribute('aria-label',tr('Participant'));lbl.append(select);
      for(const [i,{p}] of options.entries()){
        const option=literal('option',p.first_name+' '+p.last_name);option.value=i;select.append(option);
      }
      if(options.length>1)wrap.append(lbl);
      const summary=node('p');summary.setAttribute('aria-live','polite');
      const meter=node('progress');meter.max=quota.maximum;meter.setAttribute('aria-label',tr('Réservations actives'));
      const details=node('p');
      const remainder=node('p');
      function redraw(){
        const {q}=options[Number(select.value)||0];
        summary.textContent=tr('Réservations actives')+' : '+q.active+' / '+quota.maximum;
        meter.value=Math.min(q.active,quota.maximum);
        remainder.textContent=tr('Places restantes dans le quota')+' : '+q.remaining;
        details.textContent=q.active>quota.maximum?tr('Vos réservations précédentes sont conservées.'):
          q.remaining===0?tr('Une réservation terminée ou annulée libère une place dans le quota.'):
          '';
      }
      select.addEventListener('change',redraw);
      wrap.append(summary,meter,remainder,details,node('p',quota.includes_waitlist?
        'Les inscriptions en liste d’attente sont incluses.':'La liste d’attente ne compte pas avant qu’une place vous soit proposée.'));
      redraw();panel.append(wrap);
    }

    function reservations(){
      privateNav('bookings');
      const panel=card(section,'Mes réservations');
      renderQuota(panel);
      const labels={confirmed:'Confirmée',waitlisted:'Liste d’attente',offer_pending:'Place proposée : consultez votre e-mail.',
        cancelled:'Annulée',declined:'Refusée',expired:'Expirée',present:'Présent',absent:'Absent'};
      const waiting=b=>['waitlisted','offer_pending'].includes(b.status);
      const future=me.reservations.filter(b=>b.date>=me.today).sort((a,b)=>(a.date+a.hours).localeCompare(b.date+b.hours));
      const byTime=[['À venir',future.filter(b=>!waiting(b))],['Sur liste d’attente',future.filter(waiting)],['Historique',me.reservations.filter(b=>b.date<me.today)]];
      const controls=new Set(),calendars=new Set();
      for(const [heading,bookings] of byTime){if(!bookings.length)continue;
      let area=panel;
      if(heading==='Historique'){area=node('details');area.className='ofl-account-booking-history';area.append(node('summary',heading));panel.append(area);}
      else panel.append(node('h4',heading));
      const list=node('ul');list.className='ofl-account-bookings';area.append(list);
      for(const b of bookings){const li=node('li'),badge=node('span',labels[b.status]||b.status);
        badge.className='ofl-account-badge';li.append(literal('strong',b.title),literal('p',[dateText(b.date),b.hours,b.person].filter(Boolean).join(' · ')),badge);list.append(li);
        if(b.information_url){try{
          const url=new URL(b.information_url);
          if(['https:','http:'].includes(url.protocol)&&!url.username&&!url.password){
            const link=node('a','En savoir plus sur l’animation');link.href=url.href;link.rel='noreferrer';link.className='ofl-account-booking-link';
            li.append(link);
          }
        }catch(_){/* Old reservations may not have a usable information link. */}}
        const event=b.cancel||b.calendar;
        if(typeof b.calendar==='string'&&b.calendar&&!calendars.has(event)){calendars.add(event);button(li,'Ajouter à mon calendrier (.ics)',()=>calendarDownload(b.calendar,li),'quiet');}
        if(!b.cancel||controls.has(b.cancel))continue;controls.add(b.cancel);
        if(b.cancel && b.status==='offer_pending')for(const [op,label] of [['accept_offer','Accepter les places'],['decline_offer','Décliner les places']])
          button(li,label,()=>{if(window.confirm(tr('Confirmer cette décision pour tout le groupe ?')))run(async()=>{
            await call(op,{group:b.cancel,consent:true});await refresh();reservations();signal(op==='accept_offer'?'Votre place a été confirmée.':'Vous avez décliné les places proposées.','success');});});
        if(b.cancel)button(li,'Annuler la réservation du groupe',()=>{if(window.confirm(tr('Confirmer l’annulation du groupe ?')))run(async()=>{
          await call('cancel',{group:b.cancel,consent:true});await refresh();reservations();signal('Votre réservation a été annulée.','success');});});}}
      if(!me.reservations.length)panel.append(node('p','Aucune réservation pour le moment.'));
      if(future.some(b=>b.calendar))panel.append(node('small','Le calendrier importé ne se met pas à jour automatiquement si l’animation change.'));
      if(env==='production'){
        const configured=window.OpenFabLabPublic?.bookingPage;
        if(configured){
          try{
            const url=new URL(configured);
            if(url.origin===location.origin&&!url.username&&!url.password){
              const link=node('a','Voir la page Réservation');link.href=url.href;link.className='ofl-account-booking-link';
              panel.append(link);
            }
          }catch(_){/* Keep the account usable if there is no configured reservations page. */}
        }
      }
      if(!animations.length)return;
      const reserve=card(section,'Réserver une animation');
      const picker=node('select'),label=node('label','Choisir une animation');label.className='ofl-account-field';reserve.append(label);label.append(picker);
      const prompt=node('option','Sélectionner une animation');prompt.value='';picker.append(prompt);
      for(const a of animations){const option=literal('option',dateText(a.date)+' · '+a.title);option.value=a.service_id;picker.append(option);}
      if(animations.some(a=>a.service_id===intent()))picker.value=intent();
      const redraw=()=>{const old=reserve.querySelector('form');if(old)old.remove();
        const a=animations.find(i=>i.service_id===Number(picker.value));if(!a)return;
        const {f,finish}=form('Participants','Confirmer ma réservation',async f=>{const ids=[...f.querySelectorAll('[name=person]:checked')].map(e=>Number(e.value));
          if(!['reservation','waiting'].includes(i18n.bookingMode(a,f.elements.slot?.value,ids.length)))throw Error(tr('Cette sélection ne peut pas être réservée.'));
          const r=await call('reserve',{service_id:a.service_id,participants:ids,slot_uuid:f.elements.slot?.value||null,consent:f.elements.consent.checked,
            ...(f.elements.guardian_waitlist?.checked?{guardian_waitlist:true}:{})});
          if(!['confirmed','waitlisted'].includes(r.status))throw Error(tr('Vérifiez le résultat de votre demande.'));
          await refresh();reservations();signal(r.guardian_waitlist&&r.status==='waitlisted'?'Seul l’enfant est en attente. La place confirmée du responsable est conservée. Aucune place n’est garantie.':r.status==='confirmed'?'Votre réservation a bien été enregistrée.':'Inscription en liste d’attente confirmée. Aucune place n’est encore réservée.','success');},reserve);
        f.append(node('p','Chaque participant et chaque accompagnateur occupe une place. Les places sont revérifiées à la confirmation.'));
        if(a.minimum_age!=null)f.append(node('p',tr('Âge minimum')+' : '+a.minimum_age));
        if(me.autonomy!=null)f.append(node('p',tr('Accompagnement requis avant')+' : '+me.autonomy));
        if(me.guardian_waitlist===true&&a.waitlist_enabled){
          const label=node('label','Inscrire seulement l’enfant en attente : son responsable est déjà confirmé sur ce créneau.');
          const input=node('input');input.type='checkbox';input.name='guardian_waitlist';label.prepend(input);f.append(label);
        }
        if(a.slots?.length){const l=node('label','Créneau'),s=node('select');s.name='slot';s.required=true;l.append(s);f.append(l);
          const blank=node('option','Choisir un créneau');blank.value='';s.append(blank);
          for(const slot of a.slots){const state=i18n.bookingState(slot,a.waitlist_enabled);
            const note=state==='waiting'?'Liste d’attente ouverte':state==='available'?'Places disponibles':'Inscriptions closes';
            const o=literal('option',(slot.label||slot.starts_at)+' · '+tr(note));o.value=slot.slot_uuid;
            o.disabled=!['available','waiting'].includes(state);s.append(o);}}
        const count=node('output');count.setAttribute('aria-live','polite');
        for(const p of [...me.people,...(me.booking_adults||[])]){const box=field(f,'person',p.first_name+' '+p.last_name+(me.booking_adults?.includes(p)?' · '+tr('Membre adulte'):''),'checkbox',false,true);
          box.value=p.id;
          const quota=me.booking_quota?.participants?.find(q=>q.person===p.id);
          if(Number.isSafeInteger(quota?.active)&&Number.isSafeInteger(me.booking_quota.maximum))
            box.closest('label')?.append(node('small',tr('Réservations actives')+' : '+quota.active+' / '+me.booking_quota.maximum));
        }
        count.textContent=tr('Places demandées')+' : 0';f.append(count);
        const statusNote=node('p','');statusNote.setAttribute('aria-live','polite');f.append(statusNote);
        button(f,'Ajouter un enfant',family);field(f,'consent','Je confirme la sélection des participants.','checkbox');finish();
        const submit=f.querySelector('button[type=submit]');
        const update=()=>{
          const total=f.querySelectorAll('[name=person]:checked').length;
          const mode=i18n.bookingMode(a,f.elements.slot?.value,total);
          count.textContent=tr('Places demandées')+' : '+total;
          submit.textContent=tr(i18n.bookingLabel(mode));
          submit.disabled=!['reservation','waiting'].includes(mode);
          statusNote.textContent=mode==='waiting'?tr('Aucune place ne sera confirmée à cette étape.'):
            mode==='closed'?tr('Cette sélection ne peut pas être réservée.'):'';
        };
        f.addEventListener('change',update);update();};
      picker.addEventListener('change',()=>{intent(Number(picker.value));signal();redraw();});redraw();
    }
    async function refresh(profile){me=profile||await call('overview');clearTimeout(expiration);
      expiration=setTimeout(()=>{landing();signal('Session expirée ou indisponible. Identifiez-vous à nouveau.');},Math.max(0,me.session_seconds)*1000);}
    function confirmView(){
      publicAction='confirm';body.replaceChildren();section=body;
      const panel=card(body,'Poursuivre ma demande');
      panel.append(node('p','Validez la demande commencée dans ce navigateur. Cette étape empêche les robots de messagerie d’utiliser votre lien.'));
      const actions=grid(panel,'ofl-account-actions');
      const confirm=button(actions,'Valider et continuer',()=>run(async()=>{
        const result=await call('confirm',{ticket,include_profile:true});ticket=null;
        if(result.profile||result.signed_in){await present(result.profile);return;}
        // Previous application versions return only a message after confirming.
        if(!options.bootstrap){await startAfterLegacyConfirmation(result.message);return;}
        landing();signal(result.message,'success');
      }),'primary');
      button(actions,'Retour à Mon compte',()=>{ticket=null;signal();landing();},'quiet');
      panel.append(node('small','Vous êtes sur un autre appareil ? Revenez au navigateur de départ ou demandez un nouveau lien depuis cet appareil.'));
      confirm.focus();
    }
    function loadCatalogue(){
      if(!catalogue)catalogue=req('animations?environment='+env)
        .then(data=>{animations=(data.animations||[]).filter(a=>['available','waiting'].includes(i18n.bookingState(a)));})
        .catch(()=>{catalogue=null;});
      return catalogue;
    }
    async function startAfterLegacyConfirmation(message){
      const value=await call('options');options=value;
      if(value.signed_in)await present();else {landing();signal(message,'success');}
    }
    function getOptions(op){
      if(!optionsRequest)optionsRequest=call(op).then(value=>{
        options={...value,bootstrap:options.bootstrap};return value;
      }).catch(error=>{optionsRequest=null;throw error;});
      return optionsRequest;
    }
    async function present(profile){
      await refresh(profile);
      if(intent()){
        await loadCatalogue();
        reservations();
      }else{
        info();
        void loadCatalogue();
      }
        signal(tr('Bienvenue, {prénom} !').replace('{prénom}',me.me.first_name),'success',true);
    }
    async function start() {
      const state=await session();
      const capability=state.portal?.bootstrap===true;
      options={signup:state.portal?.signup===true,bootstrap:capability};
      if(ticket){if(!publicAction)confirmView();return;}
      if(capability && state.known_browser===false){if(!publicAction)landing();return;}
      if(!publicAction)signal(loading,'loading');
      const value=await getOptions(capability?'bootstrap':'options');
      if(publicAction)return;
      if(!value.signed_in){landing();if(status.dataset.kind==='loading')signal();return;}
      await present(value.profile);
    }
    if(ticket)confirmView();else landing();
    start().catch(e=>{if(!busy)signal(e.message,'error');});
    window.addEventListener('hashchange',()=>{
      const value=fromHash();
      if(value){ticket=value;signal();confirmView();}
    });
    window.addEventListener('pagehide',()=>{body.replaceChildren();me=null;ticket=null;});
    window.addEventListener('pageshow',e=>{if(e.persisted)location.reload();});
  });
})();
