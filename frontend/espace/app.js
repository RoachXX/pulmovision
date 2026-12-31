
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const titres={analyse:'Nouvelle <b>analyse</b>',historique:'Vos <b>analyses</b>',tableau:'Tableau de <b>bord</b>',parametres:'<b>Paramètres</b>'};
let H=[], image=null, courante=null, fichier=null, carteOk=false, masque=null, imgCarte=null, carteB64=null, pdf=null, enCours=null;
let ETAT={utilisateur:{nom:'',role:'',initiales:''},analyses:[],cle_active:false,avis_envoi:''};
const VERDICT={normal:'Normal',pneumonia:'Pneumonie'}, STATUT={pending:'En attente',validated:'Validée',corrected:'Corrigée'};
const minuit=d=>new Date(d.getFullYear(),d.getMonth(),d.getDate());
const element=a=>{const d=new Date(a.created_at),fin=a.status=='corrected'&&a.corrected_label?a.corrected_label:a.label;
  return{num:a.id,id:'A-'+a.id,label:a.label,jours:Math.max(0,Math.round((minuit(new Date())-minuit(d))/864e5)),cree:d,
    modele:VERDICT[a.label]||a.label,verdict:VERDICT[fin]||fin,p:Math.round(a.confidence*100),statut:STATUT[a.status]||a.status}};

/* Échanges avec Streamlit (protocole des composants, sans bibliothèque) */
const versSt=(type,donnees)=>window.parent.postMessage({isStreamlitMessage:true,type,...donnees},'*');
let rang=0,idCarte=null;
function envoyer(type,donnees={}){if(type!='carte'&&idCarte){idCarte=null;chaleur();boutonsActifs(true)}const id=Date.now()+'-'+(++rang);versSt('streamlit:setComponentValue',{dataType:'json',value:{id,type,...donnees}});return id}
function telecharger(b64,type,nom){const bin=atob(b64),o=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)o[i]=bin.charCodeAt(i);
  const u=URL.createObjectURL(new Blob([o],{type}));Object.assign(document.createElement('a'),{href:u,download:nom}).click();setTimeout(()=>URL.revokeObjectURL(u),1500)}
const relire=(a,decision)=>envoyer('relecture',{analyse_id:a.num,decision,corrected_label:decision=='correct'?(a.label=='normal'?'pneumonia':'normal'):null});
const date=j=>new Date(Date.now()-j*864e5).toLocaleDateString('fr-FR',{day:'2-digit',month:'short'});

function toast(t){const e=$('#toast');e.textContent=t;e.classList.add('on');clearTimeout(e.t);e.t=setTimeout(()=>e.classList.remove('on'),2600)}
function aller(v){
  $$('nav button').forEach(b=>{const on=b.dataset.v==v;b.classList.toggle('on',on);if(on){$('#curseur').style.top=b.offsetTop+'px'}});
  $$('.vue').forEach(s=>s.classList.toggle('on',s.id==v));
  $('#titre').innerHTML=titres[v];
  if(v=='historique')liste(); if(v=='tableau')tableau();
}
$$('nav button').forEach(b=>b.onclick=()=>aller(b.dataset.v));
addEventListener('pointermove',e=>{const c=e.target.closest&&e.target.closest('.carte');if(c){const r=c.getBoundingClientRect();c.style.setProperty('--x',e.clientX-r.left+'px');c.style.setProperty('--y',e.clientY-r.top+'px')}});

/* Import */
function vide(){$('#resultat').innerHTML='<div class="vide"><div><img src="poumons.webp" alt=""><h2>En attente d\'une radiographie</h2><p>Importez une image puis lancez l\'analyse.</p></div></div>'}
function etape(n){$$('.etapes div').forEach((d,i)=>d.classList.toggle('on',i<n))}
function dessiner(c,img){const x=c.getContext('2d');x.fillStyle='#061426';x.fillRect(0,0,640,480);const k=Math.min(640/img.width,480/img.height),w=img.width*k,h=img.height*k;x.drawImage(img,(640-w)/2,(480-h)/2,w,h)}
let demo=false;
function spots(v){H3.lesions(v);$$('.spot').forEach((p,i)=>setTimeout(()=>p.classList.toggle('on',v),i*250))}
function charger(src,estDemo,puis){const i=new Image();i.onload=()=>{image=i;demo=!!estDemo;if(estDemo)fichier=null;carteOk=false;pdf=null;enCours=null;$('#holoimg').src=src;H3.charger(i,!!estDemo);$('#zone').classList.toggle('perso',!demo);$('#lancer').disabled=false;$('#chaleur').hidden=true;courante=null;idCarte=null;spots(false);vide();etape(1);if(puis)puis()};
  i.onerror=()=>toast('Image illisible');i.src=src}
function lire(f){if(!f)return;if(!/^image\/(png|jpeg)$/.test(f.type))return toast('Format non supporté : PNG ou JPEG');if(f.size>10485760)return toast('Fichier trop volumineux (maximum 10 Mo).');
  const r=new FileReader();r.onload=()=>charger(r.result,false,()=>{fichier={nom:f.name,mime:f.type,taille:f.size,b64:r.result.split(',')[1]};meta()});r.readAsDataURL(f)}
$('#fichier').onchange=e=>{lire(e.target.files[0]);e.target.value=''};
const z=$('#zone');
z.onkeydown=e=>{if(e.key=='Enter'||e.key==' '){e.preventDefault();$('#fichier').click()}};
z.ondragover=e=>{e.preventDefault();z.classList.add('glisse')};z.ondragleave=()=>z.classList.remove('glisse');
z.ondrop=e=>{e.preventDefault();z.classList.remove('glisse');lire(e.dataTransfer.files[0])};
$('#exemple').onclick=()=>charger('poumons.webp',true,()=>$('#lancer').click());
function meta(){if(!fichier||!image)return;const e=s=>String(s).replace(/[&<>"]/g,c=>'&#'+c.charCodeAt(0)+';');
  $('#resultat').innerHTML=`<div class="vide"><div><img src="poumons.webp" alt=""><h2>Image prête</h2><p>Cliquez sur « Lancer l'analyse ».</p></div></div><dl class="meta"><div><dt>Fichier</dt><dd>${e(fichier.nom)}</dd></div><div><dt>Taille</dt><dd>${Math.round(fichier.taille/1024)} Ko</dd></div><div><dt>Dimensions</dt><dd>${image.width} × ${image.height} px</dd></div><div><dt>Format</dt><dd>${fichier.mime=='image/png'?'PNG':'JPEG'}</dd></div></dl>`}

/* Analyse */
let minuteurs=[],debutScan=0;
function occupe(v){z.classList.toggle('scan',v);$('#lancer').disabled=v||(!demo&&!fichier);$('#exemple').disabled=v;$('#invite').hidden=v}
$('#lancer').onclick=()=>{
  if(!demo&&!fichier)return;
  occupe(true);etape(2);spots(false);$('#chaleur').hidden=true;courante=null;idCarte=null;pdf=null;carteOk=false;debutScan=Date.now();
  $('#resultat').innerHTML='<div class="centre"><span class="prog" id="prog">0 %</span><h2>Analyse en cours…</h2><div id="journal"></div></div>';
  compter($('#prog'),95,' %',3000);
  minuteurs.forEach(clearTimeout);
  minuteurs=['Lecture de l\'image','Découpage en patchs','Passage dans le Vision Transformer','Calcul de la probabilité'].map((t,i)=>setTimeout(()=>$('#journal')&&$('#journal').insertAdjacentHTML('beforeend',`<p>▸ ${t}</p>`),i*700));
  if(demo){minuteurs.push(setTimeout(()=>{occupe(false);courante={demo:true,verdict:'Pneumonie',p:94,statut:'En attente'};resultat();chaleur();etape(3);spots(true);eclats('#FF6B7A')},3200));return}
  enCours=envoyer('analyse',{nom:fichier.nom,mime:fichier.mime,b64:fichier.b64});
};
function finAnalyse(r){
  if(r.id!==enCours)return;enCours=null;
  setTimeout(()=>{minuteurs.forEach(clearTimeout);occupe(false);
    if(!r.ok){vide();meta();etape(1);$('#resultat').insertAdjacentHTML('afterbegin','<p class="alerte" id="err"></p>');$('#err').textContent=r.message;return}
    courante=r.analyse_id!=null&&H.find(a=>a.num==r.analyse_id)||{id:'',num:null,label:r.label,verdict:VERDICT[r.label],p:Math.round(r.confidence*100),statut:'En attente',cree:new Date(),jours:0};
    resultat();chaleur();etape(3);eclats(r.label=='pneumonia'?'#FF6B7A':'#6FCCC0');
    $('#generer').click(); /* comme la maquette : la carte s'affiche sans clic */
  },Math.max(0,2800-(Date.now()-debutScan)));
}
function eclats(c){const r=$('#resultat').getBoundingClientRect();for(let i=0;i<46;i++){const e=document.createElement('i');e.className='etincelle';e.style.cssText=`left:${r.left+r.width/2}px;top:${r.top+r.height*.32}px;background:${i%3?c:'#8AD6EE'}`;document.body.append(e);
  const a=Math.random()*6.28,d=90+Math.random()*220;e.animate([{transform:'none',opacity:1},{transform:`translate(${Math.cos(a)*d}px,${Math.sin(a)*d+60}px) scale(.2)`,opacity:0}],{duration:900+Math.random()*700,easing:'cubic-bezier(.15,.8,.3,1)'}).onfinish=()=>e.remove()}}
function resultat(){
  const a=courante,c=a.verdict=='Normal'?'var(--teal)':'var(--red)';
  const boutons=(a.demo||a.num!=null?'<button class="btn p" id="val">Valider</button><button class="btn" id="cor">Corriger</button>':'')+'<button class="btn" id="pdf">Exporter le rapport</button>'+(!a.demo&&pdf?'<button class="btn" id="pdf-dl">Télécharger le PDF</button>':'');
  const titre=a.verdict=='Normal'?'Aucune anomalie évocatrice de pneumonie':'Anomalie compatible avec une pneumonie';
  $('#resultat').innerHTML=`<div class="jauge"><svg viewBox="0 0 200 200"><circle cx="100" cy="100" r="85" stroke="rgba(255,255,255,.08)"/><circle class="arc" cx="100" cy="100" r="85" style="stroke:${c}"/></svg><div><span class="num" id="pc">0 %</span><span style="color:var(--mut)">probabilité</span></div></div>
  <p class="verdict" style="color:${c}">${a.verdict}</p><p class="centre">${a.demo?'<b>Démonstration fictive</b>':titre} · <span class="statut ${a.statut}">${a.statut}</span></p>
  <p class="centre petit">${a.demo?'Exemple illustratif : aucune image envoyée, rien n\'est enregistré.':'Probabilité estimée par le modèle. Prototype académique, ne remplace pas l\'avis d\'un médecin.'}${!a.demo&&a.num==null?' Analyse non enregistrée : relecture indisponible.':''}</p>
  ${ETAT.cle_active&&!a.demo?'<p class="note-douce" id="avis-r"></p>':''}
  <div class="btns" style="justify-content:center">${boutons}</div>`;
  if($('#avis-r'))$('#avis-r').textContent=ETAT.avis_envoi;
  requestAnimationFrame(()=>requestAnimationFrame(()=>$('#resultat .arc')&&($('#resultat .arc').style.strokeDashoffset=534*(1-a.p/100))));
  compter($('#pc'),a.p,' %');
  if(a.demo){ /* tout reste dans la page : rien n'est envoyé ni enregistré */
    $('#val').onclick=()=>{a.statut='Validée';resultat();toast('Verdict validé (démonstration)')};
    $('#cor').onclick=()=>{a.verdict=a.verdict=='Normal'?'Pneumonie':'Normal';a.statut='Corrigée';resultat();spots(a.verdict=='Pneumonie');peindre();toast('Verdict corrigé (démonstration)')};
    $('#pdf').onclick=()=>toast('Démonstration : aucun rapport n\'est généré');return}
  if($('#val'))$('#val').onclick=()=>relire(a,'validate');
  if($('#cor'))$('#cor').onclick=()=>relire(a,'correct');
  if($('#pdf'))$('#pdf').onclick=e=>{e.target.disabled=true;e.target.textContent='Génération du rapport…';envoyer('rapport')};
  if($('#pdf-dl'))$('#pdf-dl').onclick=()=>telecharger(pdf.b64,'application/pdf',pdf.nom);
}
function compter(el,fin,suf='',duree=900){const t0=performance.now();(function f(t){const k=Math.max(0,Math.min(1,(t-t0)/duree));el.textContent=Math.round(fin*(1-(1-k)**3))+suf;if(k<1)requestAnimationFrame(f)})(t0)}

/* Carte de chaleur */
const boutonsActifs=v=>$$('#resultat .btns button').forEach(b=>b.disabled=!v);
function chaleur(){const sim=!!(courante&&courante.demo);
  $('#chaleur').hidden=false;carteOk=sim;$('#c-avant').hidden=sim;$('#c-apres').hidden=!sim;$('#generer').disabled=false;$('#generer').textContent='Générer la carte de chaleur';
  $('#c-sim').hidden=!sim;$('#dl-carte').hidden=sim;
  $('#avis-carte').hidden=!sim; /* seule la démonstration garde une mention */
  $('#avis-carte').innerHTML=sim?'Exemple fictif · zones non issues du modèle':'';
  if(sim){placer(50);R3.balayer(50);dessiner($('#co'),image);peindre();$(`[data-v3="${P.vue}"]`).click()}
}
$('#generer').onclick=()=>{$('#generer').disabled=true;$('#generer').textContent='Calcul de la carte de chaleur…';boutonsActifs(false);idCarte=envoyer('carte')};
const charge=b64=>new Promise((ok,ko)=>{const i=new Image();i.onload=()=>ok(i);i.onerror=ko;i.src='data:image/png;base64,'+b64});
/* Retrouve l'influence (0..1) de chaque pixel : inverse de la palette de overlay_heatmap (alpha 0,45) */
function influence(o,h){
  const n=224,px=i=>{const c=document.createElement('canvas');c.width=c.height=n;const x=c.getContext('2d',{willReadFrequently:true});x.drawImage(i,0,0,n,n);return x.getImageData(0,0,n,n).data};
  const A=px(o),B=px(h),M=new Float32Array(n*n),borne=v=>Math.max(0,Math.min(1,v)),P=[...Array(33)].map((_,k)=>[3,2,1].map(d=>borne(1.5-Math.abs(4*k/32-d))*255));
  for(let i=0;i<n*n;i++){const c=[0,1,2].map(k=>(B[i*4+k]-.55*A[i*4+k])/.45);let best=1e9,m=0;
    for(let k=0;k<33;k++){const q=P[k],e=(c[0]-q[0])**2+(c[1]-q[1])**2+(c[2]-q[2])**2;if(e<best){best=e;m=k/32}}M[i]=m}
  return M;
}
/* Zones inventées, réservées à la démonstration */
const foyers=()=>courante&&courante.verdict=='Normal'?[[320,250,90]]:[[195,256,85],[453,315,85],[389,123,65]];
const hauteur=(x,y)=>{if(courante&&courante.demo)return Math.max(...foyers().map(([a,b,r])=>Math.exp(-((x-a)**2+(y-b)**2)/(r*r*.25))));
  if(!masque)return 0;const u=Math.floor((x-80)/480*224),v=Math.floor(y/480*224);return u<0||u>223||v<0||v>223?0:masque[v*224+u]};
async function recevoirCarte(r){
  const[o,h]=await Promise.all([charge(r.original),charge(r.carte)]);
  masque=influence(o,h);imgCarte=h;carteB64=r.carte;carteOk=true;
  $('#c-avant').hidden=true;$('#c-apres').hidden=false;placer(50);R3.balayer(50);dessiner($('#co'),o);peindre();$(`[data-v3="${P.vue}"]`).click();
}
function peindre(){if(!carteOk)return;const c=$('#cc'),x=c.getContext('2d');
  if(courante&&courante.demo){dessiner(c,image);x.globalAlpha=$('#force').value/100;
    for(const[px,py,r]of foyers()){const g=x.createRadialGradient(px,py,0,px,py,r);
      g.addColorStop(0,'rgba(214,40,40,.95)');g.addColorStop(.4,'rgba(255,225,77,.7)');g.addColorStop(.7,'rgba(0,180,216,.45)');g.addColorStop(1,'rgba(11,31,143,0)');x.fillStyle=g;x.fillRect(0,0,640,480)}
    x.globalAlpha=1;R3.maj();RL.maj();return}
  x.drawImage($('#co'),0,0);x.globalAlpha=Math.min(1,$('#force').value/70);
  const k=Math.min(640/imgCarte.width,480/imgCarte.height),w=imgCarte.width*k,h=imgCarte.height*k;x.drawImage(imgCarte,(640-w)/2,(480-h)/2,w,h);x.globalAlpha=1;R3.maj();RL.maj()}
$('#dl-carte').onclick=()=>telecharger(carteB64,'image/png','carte_de_chaleur.png');
const comp=$('#compar'),placer=v=>{v=Math.max(0,Math.min(100,v));comp.style.setProperty('--s',v+'%');$('#pos').value=v};
const suivre=e=>{const r=comp.getBoundingClientRect();placer((e.clientX-r.left)/r.width*100)};
comp.onpointerdown=e=>{comp.setPointerCapture(e.pointerId);suivre(e)};comp.onpointermove=e=>{if(comp.hasPointerCapture(e.pointerId))suivre(e)};
$('#pos').oninput=e=>{placer(+e.target.value);R3.balayer(+e.target.value)};$('#rot3').oninput=e=>{R3.tourner(+e.target.value);RL.tourner(+e.target.value)};$('#force').oninput=peindre;


/* ===== Radiographie en 3D avec zones rouges et balayage (WebGL) : effet visuel, pas une reconstruction ===== */
function relief(){
  const cv=$('#c3'),carte=$('#chaleur'),trait=$('#trait'),gl=cv.getContext('webgl',{premultipliedAlpha:true,antialias:false});
  const en2d=()=>{carte.classList.remove('r3d');$('.modes').hidden=true;$('#lpos').textContent='Position';return{maj(){},tourner(){},balayer(){}}};
  if(!gl)return en2d();
  const sh=(t,src)=>{const o=gl.createShader(t);gl.shaderSource(o,src);gl.compileShader(o);return o},pr=gl.createProgram();
  gl.attachShader(pr,sh(gl.VERTEX_SHADER,`attribute vec3 p;attribute float l;attribute float h;uniform vec2 rot;uniform float asp,scan,dpr,taille,cote,force;varying vec3 col;varying float al,op;
  void main(){float fil=step(1.5,h);vec3 o=p;if(fil>.5)o.y=scan;
    float cy=cos(rot.x),sy=sin(rot.x),cx=cos(rot.y),sx=sin(rot.y);
    vec3 q=vec3(cy*o.x+sy*o.z,o.y,-sy*o.x+cy*o.z);q=vec3(q.x,cx*q.y-sx*q.z,sx*q.y+cx*q.z);
    float S=.7*min(1.,asp/1.333),k=4./(4.-q.z),b=exp(-abs(p.y-scan)*26.)*(1.-fil);
    vec2 px=vec2(q.x*S*k/asp,q.y*S*k);gl_Position=vec4(px,0.,1.);
    float t=smoothstep(.12,.92,l);vec3 base=vec3(t*t*.75,.06+t*t*.9+t*.06,.14+t*.82);
    float z=fil>.5?0.:h*step(cote,px.x)*force;
    vec3 chaud=z<.5?mix(vec3(0.,.8,.9),vec3(1.,.85,.25),clamp((z-.2)/.3,0.,1.)):mix(vec3(1.,.85,.25),vec3(1.,.08,.08),clamp((z-.5)/.3,0.,1.));
    float m=smoothstep(.08,.35,z);col=mix(base,chaud,m);col=mix(col,vec3(.62,1.,.85),b);
    al=mix(.2+.65*t,.95,m)+b*.4;op=mix(.25,.9,m);
    if(fil>.5){col=vec3(.7,1.,.9);al=.9;op=.5;}
    gl_PointSize=max(1.,taille*S*k*(1.+m*.3))+fil*dpr;}`));
  gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,`precision mediump float;varying vec3 col;varying float al,op;
  void main(){float a=min(1.,(1.-smoothstep(.25,.5,length(gl_PointCoord-.5)))*al);gl_FragColor=vec4(col*a,a*op);}`));
  gl.linkProgram(pr);if(!gl.getProgramParameter(pr,gl.LINK_STATUS))return en2d();
  gl.useProgram(pr);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
  gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
  [['p',3,0],['l',1,12],['h',1,16]].forEach(([n,k,o])=>{const a=gl.getAttribLocation(pr,n);gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,k,gl.FLOAT,false,20,o)});
  const U={};['rot','asp','scan','dpr','taille','cote','force'].forEach(n=>U[n]=gl.getUniformLocation(pr,n));
  const calme=matchMedia('(prefers-reduced-motion:reduce)').matches;
  let n=0,ang=-.35,coupe=50,drag=null,incl=-.06,auto=!calme;
  function maj(){
    const P=$('#co').getContext('2d').getImageData(0,0,640,480).data,V=[];
    for(let y=0;y<480;y+=2)for(let x=0;x<640;x+=2){
      const j=(y*640+x)*4,L=(.3*P[j]+.59*P[j+1]+.11*P[j+2])/255;
      if(Math.abs(P[j]-6)+Math.abs(P[j+1]-20)+Math.abs(P[j+2]-38)<12||L<.06)continue;
      const h=hauteur(x,y);
      V.push((x-320)/640*2.667,(240-y)/480*2,(L-.45)*.7+h*.12,L,h);
    }
    for(let i=0;i<=700;i++)V.push(-1.3+i/700*2.6,0,.3,0,2); /* le fil qui balaie */
    n=V.length/5;gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(V),gl.STATIC_DRAW);
  }
  const balayer=v=>{coupe=Math.max(0,Math.min(100,v));trait.style.left=`clamp(18px,${coupe}%,calc(100% - 18px))`; /* la poignée reste entièrement visible, donc saisissable */$('#pos').value=coupe};
  const regler=()=>$('#rot3').value=Math.round(50+ang/1.2*50);
  cv.onpointerdown=e=>{drag=[e.clientX,e.clientY];auto=false;cv.setPointerCapture(e.pointerId)};
  cv.onpointermove=e=>{if(!drag)return;ang=Math.max(-1.2,Math.min(1.2,ang+(e.clientX-drag[0])*.008));incl=Math.max(-.8,Math.min(.8,incl+(e.clientY-drag[1])*.006));drag=[e.clientX,e.clientY];regler()};
  cv.onpointerup=cv.onpointercancel=()=>drag=null;
  trait.onpointerdown=e=>trait.setPointerCapture(e.pointerId);
  trait.onpointermove=e=>{if(!trait.hasPointerCapture(e.pointerId))return;const r=$('#vue3').getBoundingClientRect(),v=(e.clientX-r.left)/r.width*100;balayer(v);placer(v)};
  $$('[data-v3]').forEach(b=>b.onclick=()=>{const d=b.dataset.v3!='0';carte.classList.toggle('r3d',d);carte.classList.toggle('rel',b.dataset.v3=='2');$$('[data-v3]').forEach(q=>q.classList.toggle('on',q==b));
    $('#lpos').textContent=d?'Balayage':'Position';balayer(50);placer(50)});
  (function image_(ms){
    requestAnimationFrame(image_);
    if(!n||carte.hidden||!cv.clientWidth)return;
    const d=Math.min(devicePixelRatio,2),w=cv.clientWidth*d|0,h=cv.clientHeight*d|0;
    if(cv.width!=w||cv.height!=h){cv.width=w;cv.height=h;gl.viewport(0,0,w,h)}
    if(auto){ang=Math.sin((ms||0)/1900)*.55;regler()}
    gl.uniform2f(U.rot,ang,incl);gl.uniform1f(U.asp,w/h);gl.uniform1f(U.dpr,d);gl.uniform1f(U.cote,coupe/50-1);
    gl.uniform1f(U.force,Math.min(1.15,+$('#force').value/70));
    gl.uniform1f(U.scan,calme?-9:1.05-(((ms||0)/2800)%1)*2.1);
    gl.uniform1f(U.taille,2*2.667/640*Math.min(w,h*1.333)/2*1.15);
    gl.clear(gl.COLOR_BUFFER_BIT);gl.drawArrays(gl.POINTS,0,n);
  })(0);
  return{maj,balayer,tourner:v=>{auto=false;ang=(v-50)/50*1.2}};
}
const R3=relief();
/* ===== Relief 3D de la carte de chaleur, avec balayage : la hauteur suit les zones simulées ===== */
function reliefZones(){
  const cv=$('#c4'),carte=$('#chaleur'),gl=cv.getContext('webgl');
  const sans=()=>{$('[data-v3="2"]').hidden=true;return{maj(){},tourner(){}}};
  if(!gl)return sans();
  const sh=(t,src)=>{const o=gl.createShader(t);gl.shaderSource(o,src);gl.compileShader(o);return o},pr=gl.createProgram();
  gl.attachShader(pr,sh(gl.VERTEX_SHADER,`attribute vec3 p;attribute vec2 uv;attribute float l;uniform vec2 rot;uniform float asp;varying vec2 v;varying float e;
  void main(){float cy=cos(rot.x),sy=sin(rot.x),cx=cos(rot.y),sx=sin(rot.y);
    vec3 q=vec3(cy*p.x+sy*p.z,p.y,-sy*p.x+cy*p.z);q=vec3(q.x,cx*q.y-sx*q.z,sx*q.y+cx*q.z);
    float S=.64*min(1.,asp/1.333);v=uv;e=l;gl_Position=vec4(q.x*S*4./asp,q.y*S*4.,-q.z*(4.-q.z)*.25,4.-q.z);}`));
  gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,`precision mediump float;uniform sampler2D zones,orig;uniform float scan,cote;varying vec2 v;varying float e;void main(){
    vec3 t=gl_FragCoord.x<cote?texture2D(orig,v).rgb:texture2D(zones,v).rgb;
    if(distance(texture2D(orig,v).rgb,vec3(.024,.078,.149))<.02)discard;
    float d=v.y-scan,fil=1.-smoothstep(.003,.009,abs(d)),halo=exp(-abs(d)*22.);
    vec2 g=abs(fract(v*vec2(40.,30.))-.5);float trame=smoothstep(.44,.5,max(g.x,g.y));
    vec3 c=t*e+vec3(.35,.8,.95)*trame*(.09+halo*.5);
    c=mix(c,vec3(.35,1.,.8),halo*.3);gl_FragColor=vec4(mix(c,vec3(.85,1.,.95),fil),1.);}`));
  gl.linkProgram(pr);if(!gl.getProgramParameter(pr,gl.LINK_STATUS))return sans();
  gl.useProgram(pr);gl.enable(gl.DEPTH_TEST);
  const NX=180,NY=135,I=[];
  for(let y=0;y<NY;y++)for(let x=0;x<NX;x++){const i=y*(NX+1)+x;I.push(i,i+1,i+NX+1,i+1,i+NX+2,i+NX+1)}
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(I),gl.STATIC_DRAW);
  gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
  [['p',3,0],['uv',2,12],['l',1,20]].forEach(([n,k,o])=>{const a=gl.getAttribLocation(pr,n);gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,k,gl.FLOAT,false,24,o)});
  const tex=['zones','orig'].map((nom,i)=>{gl.activeTexture(gl.TEXTURE0+i);const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);
    for(const[k,v]of[['MIN_FILTER','LINEAR'],['WRAP_S','CLAMP_TO_EDGE'],['WRAP_T','CLAMP_TO_EDGE']])gl.texParameteri(gl.TEXTURE_2D,gl['TEXTURE_'+k],gl[v]);
    gl.uniform1i(gl.getUniformLocation(pr,nom),i);return t});
  const uRot=gl.getUniformLocation(pr,'rot'),uAsp=gl.getUniformLocation(pr,'asp'),uScan=gl.getUniformLocation(pr,'scan'),uCote=gl.getUniformLocation(pr,'cote'),calme=matchMedia('(prefers-reduced-motion:reduce)').matches;
  let pret=false,ang=-.45,incl=-.78,drag=null,auto=!calme;
  function maj(){
    const f=$('#force').value/100,P=$('#co').getContext('2d').getImageData(0,0,640,480).data,H=[],V=[];
    for(let y=0;y<=NY;y++)for(let x=0;x<=NX;x++){
      const px=x/NX*640,py=y/NY*480,j=(Math.min(479,py|0)*640+Math.min(639,px|0))*4;
      const h=hauteur(px,py);
      H.push(h*f*.8+P[j]/255*.14);
    }
    const at=(x,y)=>H[Math.max(0,Math.min(NY,y))*(NX+1)+Math.max(0,Math.min(NX,x))],pas=2.667/NX;
    for(let y=0;y<=NY;y++)for(let x=0;x<=NX;x++){
      const u=x/NX,v=y/NY,dx=(at(x+2,y)-at(x-2,y))/(4*pas),dy=(at(x,y-2)-at(x,y+2))/(4*pas);
      V.push((u-.5)*2.667,1-v*2,at(x,y),u,v,.62+.55*Math.max(0,(dx*.4-dy*.5+.77)/Math.hypot(dx,dy,1)));
    }
    gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(V),gl.STATIC_DRAW);
    ['#cc','#co'].forEach((c,i)=>{gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,tex[i]);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGB,gl.RGB,gl.UNSIGNED_BYTE,$(c))});
    pret=true;
  }
  const regler=()=>$('#rot3').value=Math.round(50+ang/1.2*50);
  cv.onpointerdown=e=>{drag=[e.clientX,e.clientY];auto=false;cv.setPointerCapture(e.pointerId)};
  cv.onpointermove=e=>{if(!drag)return;ang=Math.max(-1.2,Math.min(1.2,ang+(e.clientX-drag[0])*.008));incl=Math.max(-1.2,Math.min(.2,incl+(e.clientY-drag[1])*.006));drag=[e.clientX,e.clientY];regler()};
  cv.onpointerup=cv.onpointercancel=()=>drag=null;
  (function image_(ms){
    requestAnimationFrame(image_);
    if(!pret||carte.hidden||!cv.clientWidth)return;
    const d=Math.min(devicePixelRatio,2),w=cv.clientWidth*d|0,h=cv.clientHeight*d|0;
    if(cv.width!=w||cv.height!=h){cv.width=w;cv.height=h;gl.viewport(0,0,w,h)}
    if(auto){ang=Math.sin((ms||0)/1800)*.65;regler()}
    gl.uniform2f(uRot,ang,incl);gl.uniform1f(uAsp,w/h);gl.uniform1f(uScan,calme?-1:((ms||0)/2600)%1);gl.uniform1f(uCote,+$('#pos').value/100*w);
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.drawElements(gl.TRIANGLES,I.length,gl.UNSIGNED_SHORT,0);
  })(0);
  return{maj,tourner:v=>{auto=false;ang=(v-50)/50*1.2}};
}
const RL=reliefZones();

/* Historique */
let filtre='';
let hVue=[];
function liste(){
  const q=$('#cherche').value.trim().toLowerCase(),st=$('#h-statut').value,tri=$('#h-tri').value;
  const nb=f=>H.filter(f).length,total=H.length,pn=nb(a=>a.verdict=='Pneumonie'),att=nb(a=>a.statut=='En attente');
  $('#h-kpis').innerHTML=[['Total des analyses',total,100,'#8AD6EE','',''],['Pneumonies',pn,100*pn/total,'#FF6B7A','Pneumonie',''],['Normales',total-pn,100*(total-pn)/total,'#3FD9B8','Normal',''],['À relire',att,100*att/total,'#FFC56B','','En attente']]
    .map(([t,n,part,c,f,v])=>`<button type="button" class="h-kpi${filtre==f&&st==v?' on':''}" style="--c:${c}" data-kf="${f}" data-ks="${v}"><small>${t}</small><b>${n}</b><i><u style="width:${part}%"></u></i></button>`).join('');
  hVue=H.filter(a=>(!filtre||a.verdict==filtre)&&(!st||a.statut==st)&&(a.id+' '+a.verdict+' '+a.statut+' '+a.cree.toLocaleDateString('fr-FR')).toLowerCase().includes(q))
    .sort((a,b)=>tri=='p'?b.p-a.p:tri=='a'?a.cree-b.cree||a.num-b.num:b.cree-a.cree||b.num-a.num);
  const groupe=a=>tri=='p'?'Classées par probabilité':a.jours<7?'Cette semaine':a.jours<14?'La semaine dernière':a.jours<31?'Ce mois-ci':'Plus tôt';
  let g='';
  $('#liste').innerHTML=hVue.map((a,i)=>{const G=groupe(a),titre=G!=g?`<h3 class="h-titre">${g=G}<span>${hVue.filter(x=>groupe(x)==G).length}</span></h3>`:'';
    return titre+`<article class="h-l" style="--c:${couleur(a)};animation-delay:${Math.min(i,12)*40}ms" data-id="${a.id}">
      <div class="h-jauge" style="--p:${a.p}"><span>${a.p}<small>%</small></span></div>
      <div class="h-id"><b>${a.id}</b><small>Radiographie thoracique · ${date(a.jours)}</small></div>
      <span class="h-verdict">${a.verdict}</span>
      <span class="statut ${a.statut}">${a.statut}</span>
      <div class="h-actions">${a.statut=='En attente'?'<button type="button" class="h-ok" data-act="ok">✓ Valider</button>':''}<button type="button" data-act="voir">Détails →</button></div>
    </article>`}).join('')||(!H.length?'<div class="h-vide"><b>Aucune analyse enregistrée pour le moment</b></div>':'<div class="h-vide"><b>Aucune analyse trouvée</b><p>Modifiez la recherche ou les filtres.</p><button type="button" class="btn" data-act="raz">Réinitialiser les filtres</button></div>');
}
const filtrer=f=>{filtre=f;$$('.puce').forEach(p=>p.classList.toggle('on',p.dataset.f==f))};
$('#h-statut').onchange=$('#h-tri').onchange=()=>liste();
$('#h-kpis').onclick=e=>{const b=e.target.closest('[data-kf]');if(!b)return;filtrer(b.dataset.kf);$('#h-statut').value=b.dataset.ks;liste()};
$('#liste').onclick=e=>{
  if(e.target.closest('[data-act="raz"]')){$('#cherche').value='';$('#h-statut').value='';filtrer('');return liste()}
  const l=e.target.closest('.h-l');if(!l)return;const a=H.find(x=>x.id==l.dataset.id);
  if(e.target.closest('[data-act="ok"]'))return relire(a,'validate');
  detail(a)};
$('#h-csv').onclick=()=>{
  const lignes=[['Identifiant','Date','Verdict du modèle','Verdict final','Probabilité (%)','Statut'],...hVue.map(a=>[a.id,a.cree.toLocaleString('fr-FR'),a.modele,a.verdict,a.p,a.statut])];
  const u=URL.createObjectURL(new Blob(['\ufeff'+lignes.map(l=>l.join(';')).join('\r\n')],{type:'text/csv'}));
  Object.assign(document.createElement('a'),{href:u,download:'historique-pulmovision.csv'}).click();
  setTimeout(()=>URL.revokeObjectURL(u),1000);toast(hVue.length+' analyse(s) exportée(s)')};
$('#cherche').oninput=liste;
$$('.puce').forEach(b=>b.onclick=()=>{filtre=b.dataset.f;$$('.puce').forEach(p=>p.classList.toggle('on',p==b));liste()});

/* Tableau de bord */
let dJours=9999;
function tableau(){
  const s=ETAT.stats&&ETAT.stats[dJours];if(!s)return;
  const L=H.filter(a=>a.jours<dJours),n=s.total,pn=s.pneumonies,pc=v=>n?Math.round(100*v/n):0,moy=Math.round((s.proba_moyenne||0)*100);
  $('#d-kpis').innerHTML=[['Analyses',n,'',100,'#8AD6EE'],['Taux de pneumonie',pc(pn),' %',pc(pn),'#FF6B7A'],['Verdicts validés',Math.round(s.part_validee*100),' %',Math.round(s.part_validee*100),'#3FD9B8'],['Probabilité moyenne',moy,' %',moy,'#FFC56B']]
    .map(([t,v,u,part,c])=>`<div class="h-kpi" style="--c:${c}"><small>${t}</small><b data-v="${v}" data-u="${u}">0</b><i><u style="width:${part}%"></u></i></div>`).join('');
  $$('#d-kpis b').forEach(e=>compter(e,+e.dataset.v,e.dataset.u));
  /* barres empilées par jour ou par semaine */
  const jour=dGroupe=='jour',brut=jour?s.detail_jours:s.detail_semaines,MAXJ=30;
  const S=(brut||[]).slice(jour?-MAXJ:0).map(x=>({d:new Date(x.debut).toLocaleDateString('fr-FR',{day:'2-digit',month:'short',timeZone:'UTC'}),n:x.normal,p:x.pneumonia}));
  const saut=Math.ceil(S.length/10)||1; /* une date sur « saut » pour qu'elles restent lisibles */
  $('#d-titre').textContent=jour?'Analyses par jour'+(brut&&brut.length>MAXJ?` (${MAXJ} derniers)`:''):'Analyses par semaine';
  const max=Math.max(2,...S.map(x=>x.n+x.p)),haut=Math.ceil(max/2)*2;
  $('#d-barres').innerHTML=`<div class="d-axe">${[haut,haut/2,0].map(v=>`<span>${v}</span>`).join('')}</div><div class="d-cols">${S.map((x,i)=>`<div class="d-col" tabindex="0" data-t="${jour?'Le':'Semaine du'} ${x.d} : ${x.n} normal, ${x.p} pneumonie"><div class="d-pile">${x.p?`<i style="height:${x.p/haut*100}%;background:#e0566a"></i>`:''}${x.n?`<i style="height:${x.n/haut*100}%;background:#199e8f"></i>`:''}</div><small>${(S.length-1-i)%saut?'&nbsp;':x.d}</small></div>`).join('')}</div>`;
  $('#d-table').innerHTML=`<tr><th>${jour?'Jour':'Semaine du'}</th><th>Normal</th><th>Pneumonie</th></tr>`+S.map(x=>`<tr><td>${x.d}</td><td>${x.n}</td><td>${x.p}</td></tr>`).join('');
  if(!brut)$('#d-barres').innerHTML='<p class="d-vide">Données indisponibles : arrêtez puis relancez l\'API pour charger la nouvelle version.</p>';
  /* anneau */
  const C=2*Math.PI*70,arc=(v,d,c,t)=>v?`<circle cx="90" cy="90" r="70" fill="none" stroke="${c}" stroke-width="22" stroke-dasharray="${Math.max(0,v/n*C-(v<n?3:0))} ${C}" stroke-dashoffset="${-d/n*C}" data-t="${t}"/>`:'';
  $('#d-anneau').innerHTML=`<svg viewBox="0 0 180 180" width="190" height="190"><g transform="rotate(-90 90 90)">${arc(n-pn,0,'#199e8f',`Normal : ${n-pn} (${pc(n-pn)} %)`)}${arc(pn,n-pn,'#e0566a',`Pneumonie : ${pn} (${pc(pn)} %)`)}</g><text x="90" y="92" class="d-gros">${n}</text><text x="90" y="112" class="d-petit">${n>1?"analyses":"analyse"}</text></svg>`;
  $('#d-rep').innerHTML=[['Normal',n-pn,'#199e8f'],['Pneumonie',pn,'#e0566a']].map(([t,v,c])=>`<p><i style="background:${c}"></i>${t}<b>${v}</b><em>${pc(v)} %</em></p>`).join('');
  $('#d-statuts').innerHTML=[['Validée','✓'],['En attente','◷'],['Corrigée','✎']].map(([t,ic])=>{const v={'Validée':s.validees,'En attente':s.en_attente,'Corrigée':s.corrigees}[t];return`<div class="d-st"><p><span class="statut ${t}">${ic} ${t}</span><b>${v}</b></p><i><u style="width:${pc(v)}%"></u></i></div>`}).join('');
  const att=L.filter(a=>a.statut=='En attente').sort((a,b)=>(b.verdict=='Pneumonie')-(a.verdict=='Pneumonie')||b.p-a.p);
  $('#d-relire').innerHTML=att.slice(0,4).map(a=>`<div class="d-r" data-id="${a.id}" style="--c:${couleur(a)}"><b>${a.id}</b><span>${a.verdict} · ${a.p} %</span><small>${date(a.jours)}</small><button type="button" data-act="voir">Détails</button><button type="button" data-act="ok">✓ Valider</button></div>`).join('')||'<p class="d-vide">✓ Tout est relu sur cette période.</p>';
}
$$('[data-j]').forEach(b=>b.onclick=()=>{dJours=+b.dataset.j;$$('[data-j]').forEach(q=>q.classList.toggle('on',q==b));tableau()});
let dGroupe='semaine';
$$('[data-g]').forEach(b=>b.onclick=()=>{dGroupe=b.dataset.g;$$('[data-g]').forEach(q=>q.classList.toggle('on',q==b));tableau()});
$('#d-tout').onclick=()=>aller('historique');
$('#d-relire').onclick=e=>{const b=e.target.closest('[data-act]');if(!b)return;const a=H.find(x=>x.id==b.closest('[data-id]').dataset.id);
  if(b.dataset.act=='voir')return detail(a);relire(a,'validate')};
const bulle=(el,x,y)=>{const t=$('#d-bulle');if(!el){t.hidden=true;return}t.textContent=el.dataset.t;t.hidden=false;t.style.left=Math.min(x+14,innerWidth-t.offsetWidth-10)+'px';t.style.top=y-44+'px'};
$('#tableau').addEventListener('pointermove',e=>bulle(e.target.closest('[data-t]'),e.clientX,e.clientY));
$('#tableau').addEventListener('pointerleave',()=>bulle());
$('#tableau').addEventListener('focusin',e=>{const c=e.target.closest('[data-t]');if(c){const r=c.getBoundingClientRect();bulle(c,r.left,r.top+50)}});
$('#tableau').addEventListener('focusout',()=>bulle());

/* Paramètres : la clé reste en mémoire ; seuls le profil et l'affichage sont gardés dans ce navigateur */
const P0={anim:true,replie:false,vue:'1',int:70,apparence:'clair',accent:'ocean'};
let P={...P0};try{P={...P0,...JSON.parse(localStorage.getItem('pv-prefs-2')||'{}')}}catch(e){}
const sauver=()=>{try{localStorage.setItem('pv-prefs-2',JSON.stringify(P))}catch(e){}};
function appliquer(){
  const U=ETAT.utilisateur,ini=U.initiales;
  $('.profil .av').textContent=$('#p-av').textContent=ini;
  $('.profil .txt b').textContent=$('#p-nom-vu').textContent=U.nom;$('.profil small').textContent=$('#p-role-vu').textContent=U.role;
  $('#p-anim').checked=P.anim;$('#p-replie').checked=P.replie;
  document.body.classList.toggle('calme',!P.anim);
  document.documentElement.dataset.theme=P.apparence;
  document.documentElement.dataset.accent=P.accent;
  $$('#p-accent button').forEach(b=>b.classList.toggle('on',b.dataset.a==P.accent));
  $$('#p-theme button').forEach(b=>b.classList.toggle('on',b.dataset.th==P.apparence));
  if($('.app').classList.contains('replie')!=P.replie)$('#replier').click();
  $('#p-int').value=$('#force').value=P.int;$('#p-int-vu').textContent=P.int+' %';
  $$('#p-vue button').forEach(b=>b.classList.toggle('on',b.dataset.v==P.vue));
}
$$('#p-theme button').forEach(b=>b.onclick=()=>{P.apparence=b.dataset.th;sauver();appliquer()});
$$('#p-accent button').forEach(b=>b.onclick=()=>{P.accent=b.dataset.a;sauver();appliquer()});
$('#p-anim').onchange=e=>{P.anim=e.target.checked;sauver();appliquer()};
$('#p-replie').onchange=e=>{P.replie=e.target.checked;sauver();appliquer()};
$('#p-int').oninput=e=>{P.int=+e.target.value;sauver();appliquer()};
$$('#p-vue button').forEach(b=>b.onclick=()=>{P.vue=b.dataset.v;sauver();appliquer();$(`[data-v3="${P.vue}"]`).click()});
$('#p-raz').onclick=()=>{P={...P0};sauver();appliquer();$(`[data-v3="${P.vue}"]`).click();toast('Préférences réinitialisées')};
$('#p-csv').onclick=()=>{$('#cherche').value='';$('#h-statut').value='';filtrer('');liste();$('#h-csv').click()};
const etatCle=on=>{$('#cle').placeholder=on?'•••••••• Clé enregistrée pour la session':'Clé API Gemini';$('#p-etat').textContent=on?'Actif':'Inactif';$('#p-etat').classList.toggle('on',on);$('#etatcle').textContent=on?'Une clé est active pour cette session.':'Aucune clé : le rapport sera généré sans compte rendu. La clé n\'est jamais enregistrée.'};
$('#oeil').onclick=()=>{const c=$('#cle'),v=c.type=='password';c.type=v?'text':'password';$('#oeil').textContent=v?'Masquer':'Afficher'};
$('#garder').onclick=()=>{const v=$('#cle').value.trim();if(!v)return toast('Saisissez une clé');envoyer('cle',{cle:v});$('#cle').value=''};
$('#oter').onclick=()=>{$('#cle').value='';envoyer('cle',{cle:''})};

/* Inclinaison 3D */
addEventListener('pointermove',e=>{
  const r=z.getBoundingClientRect(),dx=(e.clientX-r.left)/r.width-.5,dy=(e.clientY-r.top)/r.height-.5;
  if(r.width&&Math.abs(dx)<.8&&Math.abs(dy)<.8){z.style.setProperty('--ry',dx*22+'deg');z.style.setProperty('--rx',-dy*16+'deg')}
  $$('.kpi').forEach(c=>{const b=c.getBoundingClientRect(),in_=e.clientX>b.left&&e.clientX<b.right&&e.clientY>b.top&&e.clientY<b.bottom;
    c.style.transform=in_?`perspective(600px) rotateY(${((e.clientX-b.left)/b.width-.5)*14}deg) rotateX(${-((e.clientY-b.top)/b.height-.5)*14}deg) translateY(-4px)`:''});
});
/* Réseau de particules */
const ciel=$('#ciel'),g=ciel.getContext('2d');let souris={x:-999,y:-999},N=[];
function tailler(){ciel.width=innerWidth;ciel.height=innerHeight;N=[...Array(Math.min(90,innerWidth/15|0))].map(()=>({x:Math.random()*innerWidth,y:Math.random()*innerHeight,vx:(Math.random()-.5)*.35,vy:(Math.random()-.5)*.35}))}
addEventListener('resize',tailler);addEventListener('pointermove',e=>souris={x:e.clientX,y:e.clientY});tailler();
(function anime(){g.clearRect(0,0,ciel.width,ciel.height);
  N.forEach((p,i)=>{p.x=(p.x+p.vx+ciel.width)%ciel.width;p.y=(p.y+p.vy+ciel.height)%ciel.height;g.fillStyle=P.apparence=='clair'?'rgba(27,127,168,.45)':'rgba(138,214,238,.7)';g.fillRect(p.x,p.y,2,2);
    for(const q of [...N.slice(i+1),souris]){const d=Math.hypot(p.x-q.x,p.y-q.y),max=q===souris?190:110;if(d<max){g.strokeStyle=`rgba(94,197,228,${(1-d/max)*.3})`;g.beginPath();g.moveTo(p.x,p.y);g.lineTo(q.x,q.y);g.stroke()}}});
  if(!matchMedia('(prefers-reduced-motion:reduce)').matches)requestAnimationFrame(anime)})();

/* ===== Hologramme 3D (WebGL, sans bibliothèque) : effet visuel, pas une reconstruction médicale ===== */
function holo3d(){
  const cv=$('#holo3d'),gl=cv.getContext('webgl',{premultipliedAlpha:true,antialias:false});
  const rien={charger(){},lesions(){},viser(){}};
  const sansWebGL=()=>{cv.remove();$('#outils').hidden=true;return rien};
  if(!gl)return sansWebGL();
  const calme=matchMedia('(prefers-reduced-motion:reduce)').matches;
  const sh=(t,src)=>{const o=gl.createShader(t);gl.shaderSource(o,src);gl.compileShader(o);return o};
  const pr=gl.createProgram();
  gl.attachShader(pr,sh(gl.VERTEX_SHADER,`attribute vec3 p;attribute vec3 c;attribute float h;
  uniform vec2 rot,res,sou;uniform float grain,t,zoom,S,scan,coupe,eclat,intro,les,dpr;varying vec3 col;varying float al;
  void main(){
    vec3 q=p;float r=fract(h*91.7);
    q.xy*=1.+.018*sin(t*1.6)*(1.-min(abs(p.x),1.));
    vec3 dir=normalize(vec3(fract(h*13.1)-.5,fract(h*37.3)-.5,fract(h*71.9)-.5));
    q+=dir*(eclat*(.04+r*r*.45)+(1.-intro)*(1.5+r*3.));
    float cy=cos(rot.x),sy=sin(rot.x),cx=cos(rot.y),sx=sin(rot.y);
    q=vec3(cy*q.x+sy*q.z,q.y,-sy*q.x+cy*q.z);q=vec3(q.x,cx*q.y-sx*q.z,sx*q.y+cx*q.z);
    float k=4./(4.-q.z)*zoom*S;vec2 px=q.xy*k+vec2(0.,28.*dpr);
    vec2 d=px-sou;float m=1.-smoothstep(0.,70.*dpr,length(d));px+=normalize(d+.001)*m*16.*dpr;
    gl_Position=vec4(px*2./res,0.,1.);
    col=c;float near=clamp((q.z+.7)/1.4,0.,1.);al=grain>0.?.6+.3*near:.28+.42*near;
    float b=scan>-5.?exp(-abs(p.y-scan)*26.):0.;col=mix(col,vec3(.62,1.,.85),b);al+=b*.6+m*.4;
    float z=0.;if(les>0.){z=max(max(1.-smoothstep(.04,.2,distance(p.xy,vec2(-.6,-.08))),1.-smoothstep(.04,.2,distance(p.xy,vec2(.63,-.34)))),1.-smoothstep(.04,.17,distance(p.xy,vec2(.33,.54))));}
    col=mix(col,vec3(1.,.42,.48),z*les*(.65+.35*sin(t*5.)));
    if(p.z>coupe)al*=.04;
    gl_PointSize=(grain>0.?max(1.,grain*k*1.25)+b*1.5*dpr+m*2.*dpr:(1.3+1.7*near+b*2.+m*2.)*dpr*sqrt(zoom));
  }`));
  gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,`precision mediump float;varying vec3 col;varying float al;
  void main(){float a=(1.-smoothstep(.2,.5,length(gl_PointCoord-.5)))*al;gl_FragColor=vec4(col*a,a);}`));
  gl.linkProgram(pr);if(!gl.getProgramParameter(pr,gl.LINK_STATUS))return sansWebGL();
  gl.useProgram(pr);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE);
  const U={};['rot','res','sou','t','zoom','S','scan','coupe','eclat','intro','les','dpr','grain'].forEach(n=>U[n]=gl.getUniformLocation(pr,n));
  const buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);
  [['p',3,0],['c',3,12],['h',1,24]].forEach(([n,k,o])=>{const l=gl.getAttribLocation(pr,n);gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,k,gl.FLOAT,false,28,o)});
  let fige=false,n=0,pas=0,t0=0,estDemo=true,intro=0,rx=0,ry=0,vx=0,zoom=1,eclat=0,eclatV=0,les=0,lesV=0,scanOn=true,sou=[1e5,1e5],drag=null,bouge=0,mode='3d';

  function charger(img,d){
    estDemo=d;const W=d?520:360,H=Math.max(60,Math.min(480,Math.round(W*img.height/img.width))),c=document.createElement('canvas');c.width=W;c.height=H;
    const x=c.getContext('2d',{willReadFrequently:true});x.drawImage(img,0,0,W,H);const P=x.getImageData(0,0,W,H).data;
    /* distance au bord : sert à gonfler la silhouette en volume */
    const D=new Float32Array(W*H);for(let i=0;i<W*H;i++)D[i]=P[i*4+3]>30&&Math.max(P[i*4],P[i*4+1],P[i*4+2])>30?99:0;
    for(let y=1;y<H-1;y++)for(let u=1;u<W-1;u++){const i=y*W+u;D[i]=Math.min(D[i],D[i-1]+1,D[i-W]+1)}
    for(let y=H-2;y>0;y--)for(let u=W-2;u>0;u--){const i=y*W+u;D[i]=Math.min(D[i],D[i+1]+1,D[i+W]+1)}
    const k=Math.min(3/W,2/H),V=[];
    for(let y=0;y<H;y++)for(let u=0;u<W;u++){
      const i=y*W+u,j=i*4,a=P[j+3]/255;if(a<.12)continue;
      const R=P[j]/255*a,G=P[j+1]/255*a,B=P[j+2]/255*a,L=.3*R+.59*G+.11*B,X=(u-W/2)*k,Y=(H/2-y)*k,h=Math.random();
      if(d){if(L<.03)continue;
        const e=Math.sqrt(Math.min(D[i],32)/32)*.24;
        V.push(X,Y,e,R,G,B,h);                                   /* face avant : l'illustration nette */
        if((u+y)%3==0)V.push(X,Y,-e,R*.55,G*.6,B*.7,Math.random());   /* face arrière */
        if(h<.012)V.push(X,Y,(Math.random()*2-1)*(e+.12),.55,.84,.93,Math.random()); /* poussière lumineuse */
      }else{if((u+y)%2||L<.06)continue;V.push(X,Y,(L-.45)*.7,.08+L*L*.7,.16+L*.8,.3+L*.75,h)}
    }
    n=V.length/7;gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(V),gl.STATIC_DRAW);pas=k;t0=performance.now();intro=calme?1:0;rx=ry=vx=0;
  }

  cv.onpointerdown=e=>{drag=[e.clientX,e.clientY];bouge=0;cv.setPointerCapture(e.pointerId)};
  cv.onpointermove=e=>{const r=cv.getBoundingClientRect(),d=Math.min(devicePixelRatio,2);sou=[(e.clientX-r.left-r.width/2)*d,(r.height/2-(e.clientY-r.top))*d];
    if(!drag)return;const dx=e.clientX-drag[0],dy=e.clientY-drag[1];drag=[e.clientX,e.clientY];bouge+=Math.abs(dx)+Math.abs(dy);vx=dx*.008;rx+=vx;ry=Math.max(-.9,Math.min(.9,ry+dy*.006))};
  cv.onpointerup=cv.onpointercancel=()=>drag=null;cv.onpointerleave=()=>sou=[1e5,1e5];
  $('#zone').addEventListener('click',e=>{if(bouge>6){e.preventDefault();bouge=0}},true);
  cv.addEventListener('wheel',e=>{if(!e.ctrlKey&&!e.shiftKey)return;e.preventDefault();zoom=Math.max(.6,Math.min(1.9,zoom-(e.deltaY||e.deltaX)*.0015))},{passive:false});

  $$('#outils [data-m]').forEach(b=>b.onclick=()=>{mode=b.dataset.m;$$('#outils [data-m]').forEach(q=>q.classList.toggle('on',q==b));
    $('#zone').classList.toggle('m3d',mode=='3d');cv.style.display=mode=='3d'?'':'none';['#beclat','#breset','#coupe','#bscan'].forEach(s=>$(s).disabled=mode!='3d')});
  $('#bscan').onclick=()=>{scanOn=!scanOn;$('#bscan').classList.toggle('on',scanOn)};
  $('#beclat').onclick=()=>{eclatV=eclatV?0:1;$('#beclat').classList.toggle('on',!!eclatV)};
  $('#breset').onclick=()=>{rx=ry=vx=0;zoom=1;eclatV=0;$('#beclat').classList.remove('on');$('#coupe').value=100};

  const M=[[-.6,-.08],[.63,-.34],[.33,.54]],marques=$$('.marq');
  (function image_(ms){
    requestAnimationFrame(image_);
    if(!$('#analyse').classList.contains('on')||mode!='3d'){marques.forEach(m=>m.classList.remove('on'));return}
    const d=Math.min(devicePixelRatio,2),cw=cv.clientWidth,ch=cv.clientHeight;if(!cw)return;
    if(cv.width!=(cw*d|0)||cv.height!=(ch*d|0)){cv.width=cw*d;cv.height=ch*d;gl.viewport(0,0,cv.width,cv.height)}
    const t=(ms||0)/1000,enScan=$('#zone').classList.contains('scan');
    intro=calme?1:1-Math.pow(1-Math.min(1,(performance.now()-t0)/1500),3);eclat+=(eclatV-eclat)*.07;les+=(lesV-les)*.08;
    if(!drag){vx*=.94;rx+=vx}
    const ang=fige?0:rx+(calme||drag?0:Math.sin(t*(enScan?1.6:.45))*(estDemo?.42:.4));
    const S=Math.min(cv.width/3.1,cv.height/2.45);
    const scan=enScan?Math.sin(t*4.2)*1.05:scanOn&&!calme?1.1-(t*.45%1)*2.2:-9;
    gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);
    gl.uniform2f(U.rot,ang,ry);gl.uniform2f(U.res,cv.width,cv.height);gl.uniform2f(U.sou,sou[0],sou[1]);
    gl.uniform1f(U.t,calme?0:t);gl.uniform1f(U.zoom,zoom);gl.uniform1f(U.S,S);gl.uniform1f(U.scan,scan);
    const cp=+$('#coupe').value;gl.uniform1f(U.coupe,cp>=100?9:cp/100*.8-.4);
    gl.uniform1f(U.eclat,eclat);gl.uniform1f(U.intro,intro);gl.uniform1f(U.les,les);gl.uniform1f(U.dpr,d);gl.uniform1f(U.grain,estDemo?pas:0);
    gl.drawArrays(gl.POINTS,0,n);
    marques.forEach((m,i)=>{let[x,y]=M[i],z=.26;const c=Math.cos(ang),s=Math.sin(ang),X=c*x+s*z,Z=-s*x+c*z,Y=Math.cos(ry)*y-Math.sin(ry)*Z,Z2=Math.sin(ry)*y+Math.cos(ry)*Z,k=4/(4-Z2)*zoom*S/d;
      m.style.transform=`translate(${cw/2+X*k}px,${ch/2-Y*k-28}px)`;m.classList.toggle('on',lesV>0&&!eclatV)});
    $('#lecture').textContent=`ROTATION ${Math.round(ang*57.3)}°\n${n.toLocaleString('fr-FR')} POINTS\n${enScan?'BALAYAGE ACTIF':'VISUALISATION'}`;
    $('#lecture').style.whiteSpace='pre';
  })();
  $('#zone').classList.add('m3d');
  const i0=new Image();i0.onload=()=>{if(!image)charger(i0,true)};i0.src=$('#holoimg').src;
  return{charger,lesions:v=>lesV=v&&estDemo?1:0,viser:i=>{fige=i>=0;marques.forEach((m,k)=>m.classList.toggle('vise',k==i))}};
}
const H3=holo3d();

/* Relief des cartes au survol */
if(matchMedia('(hover:hover) and (prefers-reduced-motion:no-preference)').matches)$$('.carte:not(.kpi):not(#chaleur)').forEach(c=>{
  c.addEventListener('pointermove',e=>{const r=c.getBoundingClientRect(),x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5,a=Math.min(6,2600/r.width);
    c.classList.add('survol');c.style.transform=`perspective(1100px) rotateY(${x*a}deg) rotateX(${-y*a}deg) translateY(-4px)`});
  c.addEventListener('pointerleave',()=>{c.classList.remove('survol');c.style.transform=''})});
$$('.kpi,#chaleur').forEach(c=>{c.onpointerenter=()=>c.classList.add('survol');c.onpointerleave=()=>c.classList.remove('survol')});
addEventListener('pointerdown',e=>{const b=e.target.closest&&e.target.closest('.btn:not(:disabled)');if(!b)return;const r=b.getBoundingClientRect(),v=document.createElement('span');v.className='vague';v.style.left=e.clientX-r.left+'px';v.style.top=e.clientY-r.top+'px';b.append(v);setTimeout(()=>v.remove(),700)});


/* ===== Poste de lecture : film, zones, notifications, commandes ===== */
const couleur=a=>a.verdict=='Normal'?'#3FD9B8':'#FF6B7A';
/* Notifications : une analyse ouverte est marquée comme lue (mémorisé dans ce navigateur) */
let lus=new Set();try{lus=new Set(JSON.parse(localStorage.getItem('pv-lus')||'[]'))}catch(e){}
function marquerLu(a){if(a.num==null||lus.has(a.num))return;lus.add(a.num);try{localStorage.setItem('pv-lus',JSON.stringify([...lus].slice(-1000)))}catch(e){}actualiser()}
function detail(a){marquerLu(a);$('#detail dl').innerHTML=[['Identifiant',a.id],['Date',a.cree.toLocaleString('fr-FR')],['Verdict du modèle',a.modele],...(a.statut=='Corrigée'?[['Verdict corrigé',a.verdict]]:[]),['Probabilité du modèle',a.p+' %'],['Statut',a.statut]].map(([k,v])=>`<div><dt>${k}</dt><dd>${v}</dd></div>`).join('');
  $('#d-val').onclick=()=>{$('#detail').close();relire(a,'validate')};$('#d-cor').onclick=()=>{$('#detail').close();relire(a,'correct')};$('#detail').showModal()}
function actualiser(){
  const att=H.filter(a=>a.statut=='En attente');
  const neuf=att.filter(a=>!lus.has(a.num));
  $('#attente').textContent=att.length;$('#pastille').textContent=neuf.length||'';$('#n-historique').textContent=H.length;
  $('#film').innerHTML=H.slice(0,6).map(a=>`<button class="fiche" data-id="${a.id}"><div class="anneau-m" style="--p:${a.p};--c:${couleur(a)}">${a.p}%</div><b>${a.id}</b><small style="color:${couleur(a)}">${a.verdict}</small><br><small>${date(a.jours)}</small></button>`).join('');
  $('#notifs').innerHTML=neuf.map(a=>`<button data-id="${a.id}"><span>${a.id}</span><span style="color:${couleur(a)}">${a.verdict}</span></button>`).join('')||'<p style="padding:12px">Aucune nouvelle notification.</p>';
}
const ouvrirId=e=>{const b=e.target.closest('[data-id]');if(b){$('#notifs').hidden=true;detail(H.find(a=>a.id==b.dataset.id))}};
$('#film').onclick=ouvrirId;$('#notifs').onclick=ouvrirId;
$('#cloche').onclick=e=>{e.stopPropagation();$('#notifs').hidden=!$('#notifs').hidden};
addEventListener('click',e=>{if(!e.target.closest('#notifs'))$('#notifs').hidden=true});
const resultat0=resultat;
resultat=function(){resultat0();H3.viser(-1);
  if(demo&&courante.verdict=='Pneumonie'){$('#resultat').insertAdjacentHTML('beforeend','<div class="zones">'+[['A',86],['B',91],['C',72]].map(([z,v],i)=>`<button data-z="${i}"><i></i>Zone ${z}<span style="width:${v*.9}px" title="influence simulée"></span></button>`).join('')+'</div>');
    $$('.zones button').forEach(b=>{b.onpointerenter=b.onfocus=()=>H3.viser(+b.dataset.z);b.onpointerleave=b.onblur=()=>H3.viser(-1)})}
  actualiser()};
const vide0=vide;vide=function(){vide0();H3&&H3.viser(-1)};
$('#replier').onclick=()=>{$('.app').classList.toggle('replie');setTimeout(()=>{tailler();aller($('.vue.on').id)},460)};
$('#tout').onclick=()=>aller('historique');
$$('[data-go]').forEach(b=>b.onclick=()=>{aller(b.dataset.go);document.body.scrollTo({top:0,behavior:'smooth'})});
if($('#haut'))$('#haut').onclick=()=>document.body.scrollTo({top:0,behavior:'smooth'});
$('#plein').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen().catch(()=>toast('Plein écran indisponible ici'));
function horloge(){const d=new Date();$('#hh').textContent=d.toLocaleTimeString('fr-FR',{hour:'2-digit',minute:'2-digit'});$('#jj').textContent=d.toLocaleDateString('fr-FR',{weekday:'long',day:'numeric',month:'long'})}
horloge();setInterval(horloge,15000);
const demonstration=()=>{aller('analyse');document.body.scrollTo({top:0});if(!$('#exemple').disabled)$('#exemple').click()};
const ACTIONS=[['Lancer la démonstration','D',demonstration],['Importer une radiographie','',()=>{aller('analyse');$('#fichier').click()}],
  ['Ouvrir l\'analyse','',()=>aller('analyse')],['Ouvrir l\'historique','',()=>aller('historique')],['Ouvrir le tableau de bord','',()=>aller('tableau')],['Ouvrir les paramètres','',()=>aller('parametres')],
  ['Recentrer l\'hologramme','R',()=>$('#breset').click()],['Éclater l\'hologramme','',()=>{aller('analyse');$('#beclat').click()}],['Replier la barre latérale','',()=>$('#replier').click()],['Se déconnecter','',()=>envoyer('deconnexion')]];
let sel=0,vus=[];
function commandes(){const q=$('#cmd-q').value.toLowerCase();vus=ACTIONS.filter(a=>a[0].toLowerCase().includes(q));sel=Math.min(sel,Math.max(0,vus.length-1));
  $('#cmd-l').innerHTML=vus.map((a,i)=>`<button type="button" data-i="${i}" class="${i==sel?'vise':''}"><span>${a[0]}</span>${a[1]?`<kbd>${a[1]}</kbd>`:''}</button>`).join('')||'<p style="padding:12px;color:var(--mut)">Aucune action.</p>'}
const executer=i=>{const a=vus[i];$('#cmd').close();if(a)a[2]()};
const ouvrirCmd=()=>{if($('#cmd').open)return;$('#cmd-q').value='';sel=0;commandes();$('#cmd').showModal()};
$('#ouvrir-cmd').onclick=ouvrirCmd;$('#cmd-q').oninput=()=>{sel=0;commandes()};
$('#cmd-l').onclick=e=>{const b=e.target.closest('[data-i]');if(b)executer(+b.dataset.i)};
$('#cmd').onclick=e=>{if(e.target==$('#cmd'))$('#cmd').close()};
$('#cmd-q').onkeydown=e=>{if(e.key=='ArrowDown'||e.key=='ArrowUp'){e.preventDefault();sel=(sel+(e.key=='ArrowDown'?1:-1)+vus.length)%(vus.length||1);commandes()}if(e.key=='Enter'){e.preventDefault();executer(sel)}};
addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()=='k'){e.preventDefault();return ouvrirCmd()}
  if(e.ctrlKey||e.metaKey||e.altKey||/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)||document.querySelector('dialog[open]'))return;
  if(e.key=='d')demonstration();if(e.key=='r')$('#breset').click()});
actualiser();
vide();aller('analyse');
appliquer();$(`[data-v3="${P.vue}"]`).click();

/* ===== Wow : bannières, icônes, courbes et compteurs ===== */
(()=>{
  const calme=matchMedia('(prefers-reduced-motion:reduce)').matches, logo=$('#holoimg').src, sains='sains.webp';
  const ecg='<svg class="w-ecg" viewBox="0 0 460 44" preserveAspectRatio="none"><path pathLength="800" d="M0 24H90l12-10 10 22 14-34 14 36 10-14H250l10-8 10 16 12-28 12 30 8-10H460"/></svg>';
  const banniere=(id,sur,titre,texte)=>$('#'+id).insertAdjacentHTML('afterbegin',`<div class="w-hero"><div><span class="w-sur">${sur}</span><h2>${titre}</h2><p>${texte}</p>${ecg}</div><div class="w-orbite"><i></i><i></i><div class="w-souffle"><div class="w-3d">${[-4,-2,0,2,4].map(z=>`<img src="${sains}" alt="" style="--z:${z}px;--o:${z?.22:1}">`).join("")}</div></div></div></div>`);
  banniere('parametres','Votre espace','Un atelier <b>à vos couleurs</b>','Thème, palette, vue 3D et compte rendu : tout se règle ici.');
  banniere('historique','Archive médicale','Chaque souffle <b>garde sa trace</b>','Retrouvez, filtrez et validez vos radiographies en un instant.');
  banniere('tableau','Vue d’ensemble','Votre activité, <b>en pleine lumière</b>','Les tendances, les alertes et la relecture réunies sur un seul écran.');
  const icones=['M3 12h4l3-8 4 16 3-8h4','M12 3l10 18H2L12 3zM12 10v5M12 18h.01','M4 12l5 5L20 6','M12 7v5l3 2M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0'];
  const ondes=['M0 40C30 38 40 18 70 22s40 20 70 8 40-24 60-18','M0 30C25 10 50 44 80 30s35-26 70-12 30 14 50-6','M0 44C40 40 50 34 80 30s30-4 60-14 40-6 60-12','M0 26C30 34 50 12 80 18s40 24 70 10 30-20 50-14'];
  const compter=b=>{const m=(b.dataset.fin||=b.textContent).match(/^(\d+)(.*)$/s);if(!m||calme)return;const fin=+m[1],suite=m[2],t0=performance.now(),j=b.jeton=(b.jeton||0)+1;
    const pas=t=>{if(b.jeton!==j)return;const k=Math.min(1,Math.max(0,(t-t0)/900));b.textContent=Math.round(fin*(1-(1-k)**3))+suite;if(k<1)requestAnimationFrame(pas)};requestAnimationFrame(pas)};
  const habiller=boite=>boite.querySelectorAll('.h-kpi:not([data-w])').forEach((c,i)=>{c.dataset.w=1;
    c.insertAdjacentHTML('beforeend',`<svg class="w-ic" viewBox="0 0 24 24"><path d="${icones[i%4]}"/></svg><svg class="w-onde" viewBox="0 0 200 50" preserveAspectRatio="none"><path class="r" d="${ondes[i%4]}V50H0Z"/><path class="t" d="${ondes[i%4]}"/></svg><span class="w-eclat"></span>`);
    if(boite.id=='h-kpis')compter(c.querySelector('b'))});
  const vignettes=()=>$$('#historique .h-l').forEach(l=>{if(!l.querySelector('.w-vig'))l.children[0].insertAdjacentHTML('afterend',`<span class="w-vig"><img src="${logo}" alt=""></span>`);
    const v=l.querySelector('.w-vig img'), src=sains&&!l.getAttribute('style').includes('FF6B7A')?sains:logo; if(v.getAttribute('src')!==src)v.src=src});
  const suivre=(el,f)=>{new MutationObserver(f).observe(el,{childList:true,subtree:true});f()};
  suivre($('#h-kpis'),()=>habiller($('#h-kpis')));
  suivre($('#d-kpis'),()=>habiller($('#d-kpis')));
  suivre($('#liste'),vignettes);
  // rejoue les compteurs à chaque ouverture de la page
  ['historique'].forEach(id=>{let vu=false;new MutationObserver(()=>{const on=$('#'+id).classList.contains('on');if(on&&!vu)$$('#'+id+' .h-kpi b').forEach(compter);vu=on}).observe($('#'+id),{attributes:true,attributeFilter:['class']})});
})();

/* Compte */
$('#profil').onclick=e=>{e.stopPropagation();$('#menu-deco').hidden=!$('#menu-deco').hidden};
$('#profil').onkeydown=e=>{if(e.key=='Enter')$('#profil').click()};
addEventListener('click',e=>{if(!e.target.closest('#menu-deco'))$('#menu-deco').hidden=true});
$$('[data-deco]').forEach(b=>b.onclick=()=>envoyer('deconnexion'));

let dernier=null,pret=false;
function rendre(etat){
  ETAT=etat;H=etat.analyses.map(element);
  $('#avis-envoi').textContent=etat.avis_envoi;etatCle(etat.cle_active);appliquer();actualiser();
  /* rafraîchissement automatique : ne redessiner que si les données ont changé */
  const empreinte=JSON.stringify([etat.analyses,etat.stats]);
  if(empreinte!==rendre.empreinte){rendre.empreinte=empreinte;const vue=$('.vue.on').id;if(vue=='historique')liste();if(vue=='tableau')tableau()}
  if(!pret){pret=true;if(etat.vue&&etat.vue!='analyse')aller(etat.vue)}
  if(etat.erreur_liste&&etat.erreur_liste!==rendre.err)toast(etat.erreur_liste);rendre.err=etat.erreur_liste;
  const r=etat.retour;if(!r||r.id===dernier)return;dernier=r.id;
  if(r.type=='analyse')return finAnalyse(r);
  if(r.message)toast(r.message);
  if(r.type=='carte'&&r.id===idCarte){idCarte=null;boutonsActifs(true);if(r.ok)recevoirCarte(r);else chaleur()}
  if(r.type=='rapport'){if(r.ok){pdf={b64:r.pdf,nom:r.nom};telecharger(r.pdf,'application/pdf',r.nom)}if(courante)resultat()}
  if(r.type=='relecture'&&r.ok){pdf=null;if(courante&&courante.num==r.analyse_id){courante=H.find(a=>a.num==r.analyse_id)||courante;resultat()}}
}
addEventListener('message',e=>{if(e.source===window.parent&&e.data&&e.data.type=='streamlit:render')rendre(e.data.args.etat)});
versSt('streamlit:componentReady',{apiVersion:1});
