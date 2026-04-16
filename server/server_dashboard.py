"""GENESIS Dashboard — Simulador visual del mundo vivo."""

DASHBOARD_HTML = r'''<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>GENESIS</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{background:#08090d;color:#99a;font-family:monospace;font-size:12px;overflow:hidden;height:100vh}
canvas{position:fixed;top:32px;left:0;cursor:grab;touch-action:none}
#hud{position:fixed;top:0;left:0;right:0;height:32px;background:rgba(8,9,13,0.9);border-bottom:1px solid #1a1c24;display:flex;align-items:center;padding:0 12px;gap:14px;z-index:10;font-size:12px}
#hud b{color:#dde}
.hudBtn{background:#17201e;color:#9ff;border:1px solid #2b5750;border-radius:6px;padding:4px 8px;font:inherit;font-size:10px;cursor:pointer}
.hudBtn.on{background:#4ec;color:#001}
#P{position:fixed;top:32px;right:0;width:370px;height:calc(100vh - 32px);background:rgba(8,9,13,0.94);border-left:1px solid #1a1c24;display:flex;flex-direction:column;z-index:10}
#tabs{display:flex;border-bottom:1px solid #1a1c24}
#tabs button{flex:1;background:none;border:none;border-bottom:2px solid transparent;color:#445;padding:9px 4px;cursor:pointer;font:inherit;font-size:10px;letter-spacing:0.5px}
#tabs button.on{color:#ccd;border-bottom-color:#4ec}
#pc{flex:1;overflow-y:auto;padding:10px}
.cd{background:#0d1018;border:1px solid #16181f;border-radius:6px;padding:10px;margin-bottom:8px}
.ct{font-weight:bold;margin-bottom:6px;font-size:11px}
.dl{font-size:11px;padding:3px 0;border-left:2px solid #1e2028;padding-left:8px;margin:3px 0;color:#99a;line-height:1.5}
.ownLine{border-left-color:#4ec;color:#bfeee5}
.heardLine{border-left-color:#778;color:#b8bdc8}
.out{font-size:11px;color:#4ec;margin-top:6px}
.kn{font-size:11px;color:#fd0;margin-top:3px}
.nk{font-size:11px;color:#f6a;margin-top:3px}
#conn{position:fixed;inset:0;background:#08090d;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:14px;z-index:100}
#conn input{background:#12141c;border:1px solid #2a2c34;color:#ccd;padding:10px;border-radius:4px;font:inherit;width:300px;text-align:center}
#conn button{background:#4ec;color:#000;border:none;padding:8px 20px;border-radius:4px;cursor:pointer;font:inherit;font-weight:bold}
textarea.sys{width:100%;min-height:120px;background:#080a10;border:1px solid #242833;color:#ccd;border-radius:6px;padding:8px;font:inherit;font-size:11px;line-height:1.45;resize:vertical}
.miniBtn{background:#4ec;color:#001;border:none;border-radius:6px;padding:6px 9px;font:inherit;font-size:10px;font-weight:bold;cursor:pointer}
.miniBtn.alt{background:transparent;color:#ccd;border:1px solid #333846}
#tip{position:fixed;background:rgba(12,14,20,0.95);border:1px solid #2a2c34;border-radius:4px;padding:6px 10px;font-size:11px;pointer-events:none;z-index:50;display:none;color:#ccd;line-height:1.6;max-width:250px}
#P{font-size:12px}
#P summary,#P button,#P .cd,#P .ct,#P .dl{font-size:11px!important}
#P [style*="font-size:9px"]{font-size:10px!important}
#P [style*="font-size:10px"]{font-size:11px!important}
#P [style*="font-size:14px"]{font-size:15px!important}
#P .thoughtText{font-size:11px!important;line-height:1.55!important}
#P .introspectionText{font-size:12px!important;line-height:1.5!important}
#conn [style*="font-size:22px"]{font-size:23px!important}
</style></head><body>
<div id="conn"><div style="font-size:22px;color:#dde;letter-spacing:5px;font-weight:bold">GENESIS</div><p style="color:#445">Simulador de Civilizacion Autonoma</p><input id="url" value="__GENESIS_WS_URL__"><button onclick="go()">Conectar</button></div>
<canvas id="c"></canvas>
<div id="hud" style="display:none">
<span style="color:#dde;font-weight:bold;letter-spacing:2px">GENESIS</span>
  <span>Tick <b id="hTick">0</b></span><span id="hDate"></span><span>Pop <b style="color:#4ec" id="hPop">0</b></span><span>Eventos <b style="color:#f66" id="hEv">0</b></span>
  <button id="newsBtn" class="hudBtn" style="display:none" onclick="startNewsPlacement()">Colocar noticia</button><span id="newsHint" style="color:#fd0;display:none">click en el mapa</span>
  <button id="linksBtn" class="hudBtn on" onclick="toggleRelationLinks()">Lazos</button>
  <span style="margin-left:auto;color:#556"><b style="color:#4e8">amistad</b> / <b style="color:#f8a">amor</b> / <b style="color:#aaa">enemistad</b></span>
</div>
<div id="P" style="display:none">
<div id="tabs">
<button class="on" onclick="stab(0)">INDIVIDUO</button>
<button onclick="stab(1)">CONVERSACIONES</button>
<button onclick="stab(2)">DIOS</button>
<button onclick="stab(3)">OBSERVADOR</button>
<button onclick="stab(4)">RESUMEN</button>
</div>
<div id="pc">
<div id="t0"><div class="cd" style="color:#334;text-align:center;padding:30px">Click en una entidad</div></div>
<div id="t1" style="display:none"><div class="cd" style="color:#334;text-align:center;padding:20px">Esperando conversaciones...</div></div>
<div id="t2" style="display:none"><div class="cd" style="color:#334;text-align:center;padding:20px">Sin eventos divinos</div></div>
<div id="t3" style="display:none"><div class="cd" style="color:#334;text-align:center;padding:20px">Sin informes del observador</div></div>
<div id="t4" style="display:none"><div class="cd" style="color:#334;text-align:center;padding:20px">Resumen del mundo</div></div>
</div></div>
<div id="tip"></div>
<script src="https://cdn.jsdelivr.net/npm/pixi.js@7.4.2/dist/pixi.min.js"></script>
<script>
let ws,W,H,dpr,sel=null,editingPromptFor=null,historyTimer=null;
let app=null,mapLayer=null,linkLayer=null,effectLayer=null,entityLayer=null,labelLayer=null,lastRenderAt=0,showLinks=true;
const TARGET_FRAME_MS=33;
const MAX_RELATION_LINKS=260;
const E={};// entidades visuales interpoladas
const convos=[],gods=[],stories=[],observerReports=[];
const seenConvos=new Set(),seenStories=new Set(),seenGods=new Set(),seenObserverReports=new Set(),openConvDetails=new Set(),individualConvCache={},individualConvLoading={};
const MAX_CONV=1000;
let world={},tick=0;
let camX=0,camY=0,isDragging=false,dragMoved=false,dragStartX=0,dragStartY=0,lastMouseX=0,lastMouseY=0,pendingNews=null;
let observerStatus={};
const CC={};let ci=0;
const COLS=['#4ecdc4','#ff6b6b','#a29bfe','#ffeaa7','#fd79a8','#6c5ce7','#00b894','#e17055','#74b9ff','#55efc4'];
function cc(id){if(!CC[id])CC[id]=COLS[ci++%COLS.length];return CC[id]}

function defaultWsUrl(){
  const input=document.getElementById('url');
  const configured=input?(input.value||'').trim():'';
  const placeholder='__'+'GENESIS_WS_URL'+'__';
  if(configured&&!configured.includes(placeholder)&&!configured.includes('localhost'))return configured;
  const proto=location.protocol==='https:'?'wss':'ws';
  return proto+'://'+location.host+'/ws';
}
document.addEventListener('DOMContentLoaded',()=>{
  const input=document.getElementById('url');
  const placeholder='__'+'GENESIS_WS_URL'+'__';
  if(input&&(!input.value||input.value.includes(placeholder)||input.value.includes('localhost'))){
    input.value=defaultWsUrl();
  }
  if(isLocalDashboard()){
    const b=document.getElementById('newsBtn');
    if(b)b.style.display='inline-block';
  }
});

function isLocalDashboard(){
  return ['localhost','127.0.0.1','::1'].includes(location.hostname);
}

function go(){
  ws=new WebSocket(document.getElementById('url').value);
  ws.onopen=()=>{document.getElementById('conn').style.display='none';document.getElementById('hud').style.display='flex';document.getElementById('P').style.display='flex';ws.send(JSON.stringify({type:'register',name:'Dashboard',viewer:true}));setup();loadHistory();if(historyTimer)clearInterval(historyTimer);historyTimer=setInterval(loadHistory,30000)};
  ws.onmessage=e=>recv(JSON.parse(e.data));
  ws.onclose=()=>document.title='GENESIS (desconectado)';
}

function setup(){
  const c=document.getElementById('c');dpr=window.devicePixelRatio||1;
  if(!window.PIXI){
    document.getElementById('t0').innerHTML='<div class="cd" style="color:#f88">No se pudo cargar PixiJS. Revisa la conexion a internet o el CDN.</div>';
    return;
  }
  app=new PIXI.Application({view:c,width:1,height:1,backgroundAlpha:0,antialias:true,autoDensity:true,resolution:dpr});
  app.renderer.roundPixels=false;
  PIXI.settings.SCALE_MODE=PIXI.SCALE_MODES.NEAREST;
  mapLayer=new PIXI.Container();
  linkLayer=new PIXI.Container();
  effectLayer=new PIXI.Container();
  entityLayer=new PIXI.Container();
  labelLayer=new PIXI.Container();
  app.stage.addChild(mapLayer,linkLayer,effectLayer,entityLayer,labelLayer);
  resize();window.onresize=resize;
  c.addEventListener('mousedown',pointerDown);
  c.addEventListener('mousemove',pointerMove);
  c.addEventListener('mouseup',pointerUp);
  c.addEventListener('mouseleave',pointerUp);
  c.addEventListener('wheel',wheelMap,{passive:false});
  loop();
}

function resize(){
  W=window.innerWidth-370;H=window.innerHeight-32;
  const c=document.getElementById('c');c.style.width=W+'px';c.style.height=H+'px';
  if(app)app.renderer.resize(W,H);
  clampCamera();
}

function recv(d){
  if(d.type==='world_state'){
    world=d;tick=d.tick||0;
    clampCamera();
    document.getElementById('hTick').textContent=d.tick;
    document.getElementById('hDate').textContent=(d.date||'')+' '+(d.season||'');
    document.getElementById('hPop').textContent=(d.individuals||[]).length;
    document.getElementById('hEv').textContent=(d.active_events||[]).length;
    syncEnts(d.individuals||[]);
    if(sel&&E[sel]&&!isPromptFocused())showIns(E[sel]);
    updSum();
  }
  if(d.type==='motion_state'){
    tick=d.tick||tick;
    world.world_width=d.world_width||world.world_width;
    world.world_height=d.world_height||world.world_height;
    if(d.map)world.map=d.map;
    clampCamera();
    document.getElementById('hTick').textContent=tick;
    syncMotion(d.individuals||[]);
    if(sel&&E[sel]&&!isPromptFocused())showIns(E[sel]);
  }
  if(d.type==='conversation'){
    addConversation(d);
    updConv();
    if(sel&&E[sel]&&!isPromptFocused())showIns(E[sel]);
  }
  if(d.type==='god_event'){addGodEvent(d.event||d);updGod()}
  if(d.type==='birth_event'){if(world.recent_births)world.recent_births.push(d.birth);updSum()}
  if(d.type==='story_summary'){
    const s=normalizeStorySummary(d.summary||d),key=storyKey(s);
    if(!seenStories.has(key)){seenStories.add(key);stories.unshift(s);if(stories.length>30)stories.pop()}
    updGod();updSum()
  }
  if(d.type==='observer_report'){
    if(d.report)addObserverReport(d.report);
    loadObserverReports()
  }
  if(d.type==='news_read'){
    addGodEvent({id:'news-read-'+(d.tick||tick)+'-'+(d.individual_id||'?'),name:(d.individual_name||'?')+' leyo una noticia',description:(d.news&&d.news.text)||'',severity:0.04,type:'news_read',tick:d.tick||tick});
    updGod();
  }
}

function isPromptFocused(){return document.activeElement&&document.activeElement.id==='sysPromptBox'}
function apiBase(){
  return document.getElementById('url').value
    .replace(/^wss:\/\//,'https://')
    .replace(/^ws:\/\//,'http://')
    .replace(/\/ws$/,'');
}
function esc(v){return String(v??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]))}
function cleanIdentityText(v){
  let text=String(v??'').trim();
  if(!text||text==='null')return '';
  const banned=/\b(juego|simulaci[oó]n|agente|jugador|modelo|llm)\b/i;
  if(!banned.test(text))return text;
  text=text.split(/(?<=[.!?])\s+/).filter(s=>!banned.test(s)).join(' ').trim();
  return banned.test(text)?'':text;
}
function worldWidth(){return Number(world.world_width||(world.map&&world.map.width)||1000)}
function worldHeight(){return Number(world.world_height||(world.map&&world.map.height)||1000)}
function worldSide(){return Math.max(worldWidth(),worldHeight())}
function isoScale(){return Math.max(0.34,Math.min(1.05,(W||900)/Math.max(1,worldSide()*2)*1.52))}
function isoOriginX(){return worldSide()*isoScale()+90}
function isoOriginY(){return 54}
function isoBounds(){
  const s=isoScale(),side=worldSide();
  return {w:side*2*s+180,h:side*s+170};
}
function clampCamera(){
  const b=isoBounds();
  const maxX=Math.max(0,b.w-W);
  const maxY=Math.max(0,b.h-H);
  camX=Math.max(0,Math.min(maxX,camX));
  camY=Math.max(0,Math.min(maxY,camY));
}
function toScreen(x,y){
  const s=isoScale();
  const wx=Number(x||0),wy=Number(y||0);
  return {x:(wx-wy)*s+isoOriginX()-camX,y:(wx+wy)*s*0.5+isoOriginY()-camY};
}
function screenToWorld(x,y){
  const s=isoScale();
  const px=x+camX-isoOriginX(),py=y+camY-isoOriginY();
  const sum=py/(s*0.5),diff=px/s;
  return {x:Math.max(0,Math.min(worldWidth(),(sum+diff)/2)),y:Math.max(0,Math.min(worldHeight(),(sum-diff)/2))};
}

function parseMaybeJson(v,fallback){
  if(Array.isArray(v)||typeof v==='object')return v??fallback;
  if(typeof v!=='string')return fallback;
  try{return JSON.parse(v||'null')??fallback}catch(e){return fallback}
}

function ensureArray(v){return Array.isArray(v)?v:(v?[String(v)]:[])}

function normalizeStorySummary(row){
  const raw=parseMaybeJson(row&&row.raw,null);
  let s=(raw&&typeof raw==='object'&&!Array.isArray(raw))?{...row,...raw}:{...(row||{})};
  const themes=parseMaybeJson(s.themes,{});
  ['relationship_changes','emergent_patterns','knowledge_and_culture','conflicts','romance_and_family','births_and_deaths','next_watchlist'].forEach(k=>{
    s[k]=ensureArray(s[k]??themes[k]);
  });
  s.timeline=ensureArray(s.timeline);
  s.participants=ensureArray(s.participants);
  s.source_counts=s.source_counts||themes.source_counts||{};
  s.title=s.title||'Cronica del mundo';
  s.summary=s.summary||s.divine_reflection||'';
  return s;
}

function storyKey(s){return 'story:'+(s.id||s.tick+'|'+(s.title||'')+'|'+(s.timestamp||''))}

function godKey(g){return 'god:'+(g.id||g.cycle+'|'+(g.timestamp||'')+'|'+(g.name||''))}

function addGodEvent(raw){
  const g={...(raw||{})};
  if(!g.timestamp)g.timestamp=Date.now()/1000;
  const key=godKey(g);
  if(seenGods.has(key))return false;
  seenGods.add(key);
  gods.unshift(g);
  gods.sort((a,b)=>
    ((Number(b.tick)||0)-(Number(a.tick)||0))||
    ((Number(b.cycle)||0)-(Number(a.cycle)||0))||
    ((Number(b.timestamp)||0)-(Number(a.timestamp)||0))
  );
  if(gods.length>50)gods.length=50;
  return true;
}

function normalizeObserverReport(row){
  const nested=row&&row.report&&typeof row.report==='object'?row.report:null;
  let r=nested?{...row,...nested}:{...(row||{})};
  r.report_title=r.report_title||r.title||`Informe sociologico ${r.period||'?'}`;
  r.report_text=r.report_text||r.executive_summary||r.summary||'';
  ['conclusions','hypotheses','observed_patterns','patterns_detected','uncertainties','next_observations','research_questions','predictions'].forEach(k=>{
    r[k]=Array.isArray(r[k])?r[k]:(r[k]?[r[k]]:[]);
  });
  return r;
}

function observerKey(r){
  return 'obs:'+(r.period||'?')+'|'+(r.tick||'?')+'|'+(r.file||r.report_title||'')+'|'+(r.timestamp||'');
}

function addObserverReport(raw){
  const r=normalizeObserverReport(raw);
  const key=observerKey(r);
  if(seenObserverReports.has(key))return false;
  seenObserverReports.add(key);
  observerReports.unshift(r);
  observerReports.sort((a,b)=>
    ((Number(b.tick)||0)-(Number(a.tick)||0))||
    ((Number(b.period)||0)-(Number(a.period)||0))||
    ((Number(b.timestamp)||0)-(Number(a.timestamp)||0))
  );
  if(observerReports.length>40)observerReports.length=40;
  return true;
}

function toggleRelationLinks(){
  showLinks=!showLinks;
  const b=document.getElementById('linksBtn');
  if(b)b.classList.toggle('on',showLinks);
}

function normalizeConversation(row){
  function isPlaceholderText(v){
    const text=String(v||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
    return [
      'lo que dices en voz alta',
      'lo que digo en voz alta',
      'cadena vacia',
      'que dices o null',
      'pensamiento privado breve',
      'estado actual breve',
      'gesto observable breve',
      'intencion breve',
      'algo que aprendiste',
      'saber concreto que intentaste compartir'
    ].some(x=>text.includes(x));
  }
  function isTechnicalFallbackTurn(t){
    const speech=String(t&&t.speech||'').trim();
    const body=String(t&&t.body_language||'').toLowerCase();
    const thought=String(t&&t.inner_thought||'').toLowerCase();
    return !!(t&&(
      t._llm_failed||t._skip_dialogue||t.intent==='fallo_tecnico_llm'||
      isPlaceholderText(speech)||isPlaceholderText(body)||isPlaceholderText(thought)||!((speech||body).trim())||
      (!speech&&body.includes('mira alrededor con cautela'))||
      (!speech&&thought.includes('no encuentro palabras'))
    ));
  }
  function cleanTurns(value){
    return parseMaybeJson(value,[]).filter(t=>!isTechnicalFallbackTurn(t));
  }
  function cleanDialogue(value){
    return parseMaybeJson(value,[]).filter(line=>{
      const text=String(line||'').toLowerCase();
      return !isPlaceholderText(text)&&!text.includes('guarda silencio')&&!text.includes('mira alrededor con cautela')&&!text.includes('no encuentro palabras');
    });
  }
  if(row.participant_a!==undefined||row.participant_b!==undefined){
    const parsedTurns=cleanTurns(row.turns);
    return {
      id:row.id,
      tick:row.tick,
      participants:[row.participant_a,row.participant_b].filter(Boolean),
      participant_ids:[row.participant_a_id,row.participant_b_id].filter(Boolean),
      turns:parsedTurns,
      dialogue:parsedTurns.length?[]:cleanDialogue(row.dialogue),
      outcome:row.outcome||'',
      knowledge_exchanged:row.knowledge_exchanged||null,
      new_knowledge:row.new_knowledge||null,
      relationship:row.relationship||'',
      conflict:!!row.conflict,
      romantic:!!row.romantic,
      thoughts:parseMaybeJson(row.thoughts,{}),
      timestamp:row.timestamp||0,
    };
  }
  row.turns=cleanTurns(row.turns);
  row.dialogue=row.turns.length?[]:cleanDialogue(row.dialogue);
  row.participants=Array.isArray(row.participants)?row.participants:[];
  row.participant_ids=Array.isArray(row.participant_ids)?row.participant_ids:[];
  row.thoughts=parseMaybeJson(row.thoughts,{});
  return row;
}

function convKey(c){
  if(c.id!==undefined&&c.id!==null)return 'db:'+c.id;
  return 'live:'+convFingerprint(c);
}

function convFingerprint(c){
  const payload=(c.turns&&c.turns.length)?c.turns:(c.dialogue||[]);
  return (c.tick||'?')+'|'+(c.participants||[]).join('|')+'|'+JSON.stringify(payload);
}

function addConversation(raw){
  const c=normalizeConversation(raw);
  const key=convKey(c);
  const fp='fp:'+convFingerprint(c);
  if(seenConvos.has(key)||seenConvos.has(fp))return false;
  seenConvos.add(key);
  seenConvos.add(fp);
  convos.unshift(c);
  if(convos.length>MAX_CONV)convos.length=MAX_CONV;
  return true;
}

function convHasIndividual(c,d){
  const ids=c.participant_ids||[];
  if(d.id&&ids.includes(d.id))return true;
  const names=c.participants||[];
  return !!d.name&&names.includes(d.name);
}

function stableKey(s){
  let h=0;
  for(let i=0;i<s.length;i++)h=((h<<5)-h+s.charCodeAt(i))|0;
  return 'k'+Math.abs(h);
}

function toggleConvDetail(key,isOpen){
  if(isOpen)openConvDetails.add(key);
  else openConvDetails.delete(key);
}

function syncEnts(list){
  const alive=new Set();
  list.forEach(i=>{
    alive.add(i.id);
    const nx=Number(i.x||0),ny=Number(i.y||0);
    if(!E[i.id]){
      // El servidor es la autoridad de movimiento; el visor solo interpola.
      E[i.id]={x:nx,y:ny,tx:nx,ty:ny,vx:0,vy:0,d:i,trail:[]};
    }else{
      const e=E[i.id];
      e.tx=nx;e.ty=ny;
      e.d=i;
    }
  });
  for(const k in E)if(!alive.has(k))delete E[k];
  if(sel&&!E[sel])sel=null;
}

function syncMotion(list){
  const alive=new Set();
  list.forEach(i=>{
    const id=i.id;
    if(!id)return;
    alive.add(id);
    const nx=Number(i.x||0),ny=Number(i.y||0);
    if(!E[id]){
      E[id]={x:nx,y:ny,tx:nx,ty:ny,vx:Number(i.vx||0),vy:Number(i.vy||0),d:{id,name:i.name||'?',civ:i.civ||'',x:nx,y:ny,type:'human',sex:'?',generation:1,health:50},trail:[]};
      return;
    }
    const e=E[id];
    e.tx=nx;e.ty=ny;e.vx=Number(i.vx||e.vx||0);e.vy=Number(i.vy||e.vy||0);
    e.d.x=nx;e.d.y=ny;e.d.vx=e.vx;e.d.vy=e.vy;
    if(i.activity)e.d.activity=i.activity;
  });
  for(const k in E)if(!alive.has(k))delete E[k];
  if(sel&&!E[sel])sel=null;
}

function stab(n){
  document.querySelectorAll('#tabs button').forEach((b,i)=>b.classList.toggle('on',i===n));
  for(let i=0;i<5;i++)document.getElementById('t'+i).style.display=i===n?'block':'none';
}

// Interpolacion visual 60fps: sin fisica local ni fuerzas propias.
function legacyCanvasLoop(){
  for(const id in E){
    const e=E[id];
    const dx=(e.tx??e.x)-e.x,dy=(e.ty??e.y)-e.y;
    const dist=Math.sqrt(dx*dx+dy*dy);
    const alpha=dist>80?0.24:0.18;
    if(dist<0.35){e.x=e.tx??e.x;e.y=e.ty??e.y}
    else{e.x+=dx*alpha;e.y+=dy*alpha}
    e.vx=dx*alpha;
    e.vy=dy*alpha;
  }

  // Render
  ctx.clearRect(0,0,W,H);

  // Biomas y expansiones del mapa
  const ww=worldWidth(),wh=worldHeight(),rw=ww/2,rh=(world.map&&world.map.row_height)||ww/3;
  const base=[
    ['#0c1016','Montanias'],['#091209','Bosque'],
    ['#0e1209','Pradera'],['#161009','Desierto'],
    ['#090e16','Costa'],['#050e05','Selva']
  ];
  const rows=Math.ceil(wh/rh);
  for(let row=0;row<rows;row++){
    for(let col=0;col<2;col++){
      const idx=row*2+col;
      const baseItem=base[idx]||[(row%2?'#0b1114':'#10110b'),`Expansion ${row-2}.${col+1}`];
      const x=sx(col*rw),y=sy(row*rh),w=rw*mapScale(),h=rh*mapScale();
      if(y>H||y+h<0)continue;
      ctx.fillStyle=baseItem[0];ctx.fillRect(x,y,w,h);
      ctx.strokeStyle='rgba(255,255,255,0.035)';ctx.strokeRect(x,y,w,h);
      ctx.fillStyle='rgba(255,255,255,0.045)';ctx.font='11px monospace';ctx.fillText(baseItem[1],x+8,y+18);
    }
  }

  // Líneas solo para relaciones reales (no proximidad random)
  const ids=Object.keys(E);
  const drawnLinks=new Set();
  function drawLink(kind,aid,bid,color,width,dash){
    if(!E[aid]||!E[bid])return;
    const key=kind+':'+[aid,bid].sort().join('|');
    if(drawnLinks.has(key))return;
    drawnLinks.add(key);
    ctx.beginPath();ctx.moveTo(sx(E[aid].x),sy(E[aid].y));ctx.lineTo(sx(E[bid].x),sy(E[bid].y));
    ctx.strokeStyle=color;ctx.lineWidth=width;
    if(dash)ctx.setLineDash(dash);
    ctx.stroke();
    if(dash)ctx.setLineDash([]);
  }
  for(let i=0;i<ids.length;i++){
    const a=E[ids[i]];
    const ad=a.d;
    (ad.rivals||[]).forEach(rid=>drawLink('enemy',ids[i],rid,'rgba(170,175,185,0.34)',1.2,[5,4]));
    [...(ad.friends||[]),...(ad.friend_ids||[])].forEach(fid=>{
      if(fid!==ad.partner_id&&!(ad.romantic_targets||[]).includes(fid)){
        drawLink('friend',ids[i],fid,'rgba(78,230,150,0.32)',1.3,null);
      }
    });
    if(ad.partner_id)drawLink('love',ids[i],ad.partner_id,'rgba(255,120,185,0.56)',2.2,null);
    (ad.romantic_targets||[]).forEach(tid=>{
      if(tid!==ad.partner_id)drawLink('love',ids[i],tid,'rgba(255,150,205,0.28)',1.4,null);
    });
  }
  // Eventos del dios (zonas)
  (world.active_events||[]).forEach(ev=>{
    if(!ev.location)return;
    const ex=sx(ev.location.x),ey=sy(ev.location.y),er=(ev.location.radius||80)*mapScale();
    ctx.beginPath();ctx.arc(ex,ey,er,0,6.28);
    ctx.fillStyle=`rgba(255,50,30,${(ev.severity||0.3)*0.08})`;ctx.fill();
    ctx.strokeStyle=`rgba(255,80,40,${(ev.severity||0.3)*0.15})`;ctx.stroke();
    ctx.fillStyle='rgba(255,150,80,0.3)';ctx.font='9px monospace';ctx.fillText(ev.name||'',ex-20,ey-er-4);
  });

  // Items del Dios en el terreno
  (world.terrain_items||[]).forEach(t=>{
    const tx=sx(t.x),ty=sy(t.y),tr=Math.max(6,(t.radius||20)*mapScale());
    const good=t.effect==='heal'||t.effect==='mood'||t.effect==='fertility'||t.effect==='knowledge'||t.effect==='news';
    const g=ctx.createRadialGradient(tx,ty,0,tx,ty,tr);
    const news=t.effect==='news';
    g.addColorStop(0,news?'rgba(255,220,80,0.30)':good?'rgba(100,255,150,0.25)':'rgba(255,80,80,0.25)');
    g.addColorStop(1,news?'rgba(255,220,80,0)':good?'rgba(100,255,150,0)':'rgba(255,80,80,0)');
    ctx.fillStyle=g;ctx.beginPath();ctx.arc(tx,ty,tr,0,6.28);ctx.fill();
    ctx.beginPath();ctx.arc(tx,ty,3,0,6.28);ctx.fillStyle=news?'#fd0':good?'#6f8':'#f66';ctx.fill();
    if(news){ctx.fillStyle='#fd0';ctx.font='9px monospace';ctx.fillText('noticia',tx+6,ty-6)}
  });

  // Entidades
  for(const id in E){
    const e=E[id],d=e.d;
    const px=sx(e.x),py=sy(e.y);
    if(px<-40||px>W+40||py<-40||py>H+40)continue;
    const col=cc(d.civ||'?');
    const r=9;

    // Seleccionado
    if(sel===id){
      ctx.beginPath();ctx.arc(px,py,r+7,0,6.28);
      ctx.strokeStyle='rgba(255,255,255,0.5)';ctx.lineWidth=1.5;ctx.setLineDash([4,3]);ctx.stroke();ctx.setLineDash([]);
      ctx.fillStyle='#dde';ctx.font='11px monospace';
      ctx.fillText(d.name||'?',px+r+8,py+4);
    }

    // Arco de salud
    const hp=(d.health||50)/100;
    ctx.beginPath();ctx.arc(px,py,r+2.5,-1.57,-1.57+hp*6.28);
    ctx.strokeStyle=hp>0.5?'rgba(68,230,130,0.35)':'rgba(255,68,68,0.4)';ctx.lineWidth=2;ctx.stroke();

    // Body - color por sexo, tamaño por atractivo
    const isFemale=d.sex==='female';
    const isRobot=d.type==='robot';
    ctx.fillStyle=col;
    if(isRobot){
      ctx.save();ctx.translate(px,py);ctx.rotate(Math.PI/4);ctx.fillRect(-r*.8,-r*.8,r*1.6,r*1.6);ctx.restore();
      ctx.fillStyle='#fd0';ctx.font='7px monospace';ctx.textAlign='center';ctx.fillText('IA',px,py+2);ctx.textAlign='left';
    }else{
      ctx.beginPath();ctx.arc(px,py,r,0,6.28);ctx.fill();
      ctx.fillStyle=isFemale?'#f8a':'#8af';ctx.font='8px monospace';ctx.textAlign='center';ctx.fillText(isFemale?'F':'M',px,py+3);ctx.textAlign='left';
    }

    // Punto de conocimiento
    if((d.knowledge_count||0)>1){ctx.beginPath();ctx.arc(px,py-r-5,2.5,0,6.28);ctx.fillStyle='#fd0';ctx.fill()}

    // Rotulo de nombre
    const genTag=d.name||'?';
    ctx.font='8px monospace';
    const tw=Math.min(110,ctx.measureText(genTag).width);
    ctx.fillStyle='rgba(5,7,10,0.82)';
    ctx.fillRect(px-tw/2-3,py+r+4,tw+6,10);
    ctx.strokeStyle='rgba(232,240,255,0.24)';
    ctx.strokeRect(px-tw/2-3,py+r+4,tw+6,10);
    ctx.fillStyle='#f2f5ff';
    ctx.textAlign='center';
    ctx.fillText(genTag,px,py+r+12);
    ctx.textAlign='left';

  }

  requestAnimationFrame(loop);
}

function colorNum(hex){return Number(String(hex||'#ffffff').replace('#','0x'))}
function clearLayer(layer){
  if(!layer)return;
  const children=layer.removeChildren();
  children.forEach(child=>{
    if(!child||child.destroyed)return;
    try{
      child.destroy({children:true,texture:child instanceof PIXI.Text,baseTexture:false});
    }catch(e){
      child.destroy({children:true});
    }
  });
}
function hashText(v){
  let h=2166136261;
  const s=String(v||'?');
  for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)}
  return h>>>0;
}
function textNode(txt,x,y,style,anchorX=0,anchorY=0){
  const st={...(style||{})};
  const alpha=st.alpha??1;
  delete st.alpha;
  const t=new PIXI.Text(String(txt??''),st);
  t.anchor.set(anchorX,anchorY);
  t.x=x;t.y=y;
  t.alpha=alpha;
  labelLayer.addChild(t);
  return t;
}
function isoRectPoints(x,y,w,h){
  return [toScreen(x,y),toScreen(x+w,y),toScreen(x+w,y+h),toScreen(x,y+h)];
}
function drawIsoPoly(g,pts,fill,alpha=1,line=0xffffff,lineAlpha=0.08,lineWidth=1){
  g.lineStyle(lineWidth,line,lineAlpha);
  g.beginFill(fill,alpha);
  g.moveTo(pts[0].x,pts[0].y);
  for(let i=1;i<pts.length;i++)g.lineTo(pts[i].x,pts[i].y);
  g.lineTo(pts[0].x,pts[0].y);
  g.endFill();
}
function lineBetween(g,a,b,dash=null){
  const p1=toScreen(a.x,a.y),p2=toScreen(b.x,b.y);
  if(!dash){g.moveTo(p1.x,p1.y);g.lineTo(p2.x,p2.y);return}
  const dx=p2.x-p1.x,dy=p2.y-p1.y,len=Math.hypot(dx,dy)||1;
  const ux=dx/len,uy=dy/len;
  let t=0;
  while(t<len){
    const n=Math.min(dash[0],len-t);
    g.moveTo(p1.x+ux*t,p1.y+uy*t);
    g.lineTo(p1.x+ux*(t+n),p1.y+uy*(t+n));
    t+=dash[0]+dash[1];
  }
}
function drawBiomeDecor(g,row,col,idx,x,y,w,h){
  const seed=hashText(row+':'+col+':'+idx);
  const count=idx<6?18:10;
  for(let n=0;n<count;n++){
    const rx=((seed*(n+17)*9301+n*49297)%997)/997;
    const ry=((seed*(n+31)*2333+n*19391)%991)/991;
    const p=toScreen(x+rx*w,y+ry*h);
    if(p.x<-60||p.x>W+60||p.y<-60||p.y>H+60)continue;
    const s=Math.max(1.8,isoScale()*5.5);
    if(idx===0){
      g.lineStyle(1,0xaeb4b8,0.18);g.beginFill(0x6d7278,0.30);
      g.drawPolygon([p.x,p.y-s*1.9,p.x+s*1.8,p.y+s*.8,p.x-s*1.8,p.y+s*.8]);g.endFill();
    }else if(idx===1||idx===5){
      g.beginFill(idx===1?0x1f7a50:0x249258,0.32);g.drawPolygon([p.x,p.y-s*2.6,p.x+s*1.7,p.y,p.x-s*1.7,p.y]);g.endFill();
      g.beginFill(0x4b3a2c,0.35);g.drawRect(p.x-s*.25,p.y-s*.1,s*.5,s*1.4);g.endFill();
    }else if(idx===3){
      g.lineStyle(1,0xd7bf78,0.18);g.moveTo(p.x-s*2,p.y);g.quadraticCurveTo(p.x,p.y-s*.8,p.x+s*2,p.y);
    }else if(idx===4){
      g.beginFill(0x78c8db,0.18);g.drawEllipse(p.x,p.y,s*1.8,s*.7);g.endFill();
    }else{
      g.beginFill(0xbdd06b,0.18);g.drawEllipse(p.x,p.y,s,s*.5);g.endFill();
    }
  }
}
function terrainForCell(row,col,grid){
  const nx=col/Math.max(1,grid-1),ny=row/Math.max(1,grid-1);
  if(nx<0.32&&ny<0.32)return [0x6f7d84,0x48545b,'Montanias',0];
  if(nx>0.62&&ny<0.34)return [0x2f8f5b,0x17613e,'Bosque',1];
  if(nx>0.58&&ny>0.38&&ny<0.72)return [0xd8b75f,0xa37f38,'Desierto',3];
  if(nx<0.34&&ny>0.62)return [0x48a7bd,0x2b748b,'Costa',4];
  if(nx>0.60&&ny>0.62)return [0x2ea466,0x156943,'Selva',5];
  return [0x8fbf45,0x5f852e,'Pradera',2];
}
function drawBoardBevel(g,side){
  const pts=isoRectPoints(0,0,side,side);
  const top=pts[0],right=pts[1],bottom=pts[2],left=pts[3];
  const drop=Math.max(12,isoScale()*34);
  g.beginFill(0x13292e,0.68);
  g.drawPolygon([right.x,right.y,bottom.x,bottom.y,bottom.x,bottom.y+drop,right.x,right.y+drop*0.45]);
  g.endFill();
  g.beginFill(0x081316,0.76);
  g.drawPolygon([left.x,left.y,bottom.x,bottom.y,bottom.x,bottom.y+drop,left.x,left.y+drop*0.45]);
  g.endFill();
  g.lineStyle(3,0xe8d28b,0.38);
  g.moveTo(top.x,top.y);g.lineTo(right.x,right.y);g.lineTo(bottom.x,bottom.y);g.lineTo(left.x,left.y);g.lineTo(top.x,top.y);
}
function drawIsoEllipse(g,x,y,r,color,alpha,lineColor,lineAlpha){
  const p=toScreen(x,y),s=isoScale(),rx=Math.max(8,r*s),ry=Math.max(4,r*s*0.5);
  for(let i=4;i>=1;i--){g.beginFill(color,alpha*i/10);g.drawEllipse(p.x,p.y,rx*i/4,ry*i/4);g.endFill()}
  if(lineColor){g.lineStyle(1,lineColor,lineAlpha);g.drawEllipse(p.x,p.y,rx,ry)}
}
function drawCuteHuman(g,p,d,e,accent,shadowRx){
  const female=d.sex==='female';
  const moving=Math.hypot(e.vx||0,e.vy||0)>0.05;
  const t=performance.now()/150+hashText(d.id||d.name||'?')*0.01;
  const bob=moving?Math.sin(t)*1.0:Math.sin(t*0.45)*0.25;
  const h=Math.max(18,Math.min(28,shadowRx*1.45));
  const w=Math.max(12,Math.min(20,shadowRx*0.90));
  const baseY=p.y-1+bob;
  const skin=female?0xf2b38d:0xdca77d;
  const hair=female?0x7a3d2b:0x2f2a2b;
  const outfit=female?0xff77ad:0x5aa4ff;
  const pants=female?0xf35f9f:0x33415f;
  const shoe=0x252832;
  const outline=0x10151d;
  const headR=w*0.34;
  const headY=baseY-h+headR*0.9;
  const torsoY=baseY-h*0.58;
  const torsoW=w*0.78;
  const torsoH=h*0.38;
  g.lineStyle(1.4,outline,0.82);
  g.beginFill(shoe,0.95);
  g.drawRoundedRect(p.x-w*0.31,baseY-h*0.22,w*0.22,h*0.22,2);
  g.drawRoundedRect(p.x+w*0.09,baseY-h*0.22,w*0.22,h*0.22,2);
  g.endFill();
  if(female){
    g.beginFill(pants,0.96);
    g.drawPolygon([p.x,p.y-h*0.48,p.x+torsoW*0.64,baseY-h*0.08,p.x-torsoW*0.64,baseY-h*0.08]);
    g.endFill();
  }else{
    g.beginFill(pants,0.96);
    g.drawRoundedRect(p.x-w*0.30,baseY-h*0.42,w*0.23,h*0.27,2);
    g.drawRoundedRect(p.x+w*0.07,baseY-h*0.42,w*0.23,h*0.27,2);
    g.endFill();
  }
  g.beginFill(outfit,0.98);
  g.drawRoundedRect(p.x-torsoW/2,torsoY,torsoW,torsoH,female?5:4);
  g.endFill();
  g.beginFill(accent,0.90);
  if(female)g.drawCircle(p.x+torsoW*0.18,torsoY+torsoH*0.35,2.2);
  else g.drawRoundedRect(p.x-torsoW*0.18,torsoY+2,torsoW*0.36,torsoH*0.22,2);
  g.endFill();
  g.beginFill(skin,0.98);
  g.drawCircle(p.x-w*0.53,torsoY+torsoH*0.36,2.2);
  g.drawCircle(p.x+w*0.53,torsoY+torsoH*0.36,2.2);
  g.drawCircle(p.x,headY,headR);
  g.endFill();
  g.beginFill(hair,0.98);
  if(female){
    g.drawCircle(p.x-headR*0.76,headY-headR*0.10,headR*0.72);
    g.drawCircle(p.x+headR*0.76,headY-headR*0.10,headR*0.72);
    g.drawCircle(p.x,headY-headR*0.55,headR*0.98);
    g.drawCircle(p.x+headR*1.28,headY+headR*0.15,headR*0.45);
  }else{
    g.drawEllipse(p.x,headY-headR*0.45,headR*1.05,headR*0.72);
    g.drawCircle(p.x-headR*0.55,headY-headR*0.28,headR*0.45);
  }
  g.endFill();
  g.beginFill(0x1d2832,1);
  g.drawCircle(p.x-headR*0.33,headY+headR*0.08,1.15);
  g.drawCircle(p.x+headR*0.33,headY+headR*0.08,1.15);
  g.endFill();
  g.lineStyle(1.1,0x9d5f5f,0.85);
  g.moveTo(p.x-headR*0.23,headY+headR*0.42);
  g.quadraticCurveTo(p.x,headY+headR*0.60,p.x+headR*0.23,headY+headR*0.42);
  return {height:h,badgeY:-h*0.86};
}
function drawCuteRobot(g,p,d,e,accent,shadowRx){
  const moving=Math.hypot(e.vx||0,e.vy||0)>0.05;
  const t=performance.now()/180+hashText(d.id||d.name||'?')*0.01;
  const bob=moving?Math.sin(t)*0.8:Math.sin(t*0.4)*0.18;
  const h=Math.max(18,Math.min(28,shadowRx*1.42));
  const w=Math.max(13,Math.min(21,shadowRx*0.95));
  const baseY=p.y-1+bob;
  const bodyY=baseY-h*0.70;
  const bodyH=h*0.58;
  const body=0xbfd7e5;
  const edge=0x26323d;
  const face=0x78f2ff;
  g.lineStyle(1.5,edge,0.90);
  g.beginFill(0x44515d,0.92);
  g.drawRoundedRect(p.x-w*0.38,baseY-h*0.19,w*0.22,h*0.18,2);
  g.drawRoundedRect(p.x+w*0.16,baseY-h*0.19,w*0.22,h*0.18,2);
  g.endFill();
  g.beginFill(body,0.98);
  g.drawRoundedRect(p.x-w/2,bodyY,w,bodyH,5);
  g.endFill();
  g.beginFill(accent,0.95);
  g.drawRoundedRect(p.x-w*0.24,bodyY+bodyH*0.57,w*0.48,bodyH*0.16,3);
  g.endFill();
  g.beginFill(face,0.92);
  g.drawRoundedRect(p.x-w*0.32,bodyY+bodyH*0.17,w*0.64,bodyH*0.27,4);
  g.endFill();
  g.beginFill(0x10242c,1);
  g.drawCircle(p.x-w*0.15,bodyY+bodyH*0.30,1.5);
  g.drawCircle(p.x+w*0.15,bodyY+bodyH*0.30,1.5);
  g.endFill();
  g.lineStyle(1.1,0x10242c,0.80);
  g.moveTo(p.x-w*0.10,bodyY+bodyH*0.39);
  g.lineTo(p.x+w*0.10,bodyY+bodyH*0.39);
  g.lineStyle(1.2,edge,0.75);
  g.moveTo(p.x,bodyY-1);g.lineTo(p.x,bodyY-h*0.11);
  g.beginFill(0xffde59,0.95);g.drawCircle(p.x,bodyY-h*0.13,2.4);g.endFill();
  g.beginFill(0xd8f4ff,0.98);
  g.drawCircle(p.x-w*0.62,bodyY+bodyH*0.50,2.2);
  g.drawCircle(p.x+w*0.62,bodyY+bodyH*0.50,2.2);
  g.endFill();
  return {height:h,badgeY:-h*0.78};
}

function loop(){
  const now=performance.now();
  if(now-lastRenderAt<TARGET_FRAME_MS){requestAnimationFrame(loop);return}
  lastRenderAt=now;
  for(const id in E){
    const e=E[id];
    const dx=(e.tx??e.x)-e.x,dy=(e.ty??e.y)-e.y;
    const dist=Math.sqrt(dx*dx+dy*dy);
    const alpha=dist>80?0.24:0.18;
    if(dist<0.35){e.x=e.tx??e.x;e.y=e.ty??e.y}
    else{e.x+=dx*alpha;e.y+=dy*alpha}
    e.vx=dx*alpha;
    e.vy=dy*alpha;
  }
  if(!app){requestAnimationFrame(loop);return}

  clearLayer(mapLayer);clearLayer(linkLayer);clearLayer(effectLayer);clearLayer(entityLayer);clearLayer(labelLayer);
  const mg=new PIXI.Graphics(),lg=new PIXI.Graphics(),eg=new PIXI.Graphics();
  mapLayer.addChild(mg);linkLayer.addChild(lg);effectLayer.addChild(eg);

  const ww=worldWidth(),wh=worldHeight(),side=worldSide();
  const cellBase=(world.map&&world.map.row_height)||side/5;
  const grid=Math.max(5,Math.min(10,Math.ceil(side/Math.max(160,cellBase))));
  const cell=side/grid;
  const waterPts=isoRectPoints(-80,-80,side+160,side+160);
  drawIsoPoly(mg,waterPts,0x153949,0.22,0x6ac7d9,0.10,1);
  for(let row=0;row<grid;row++){
    for(let col=0;col<grid;col++){
      const x=col*cell,y=row*cell,w=cell,h=cell;
      const pts=isoRectPoints(x,y,w,h);
      if(pts.every(p=>p.x<-140||p.x>W+140||p.y<-140||p.y>H+140))continue;
      const b=terrainForCell(row,col,grid);
      const shade=((row+col)%2)*0.045;
      drawIsoPoly(mg,pts,b[0],0.91-shade,b[1],0.42,1.2);
      const bottom=pts[2],left=pts[3],right=pts[1];
      mg.lineStyle(1.6,b[1],0.20);mg.moveTo(left.x,left.y);mg.lineTo(bottom.x,bottom.y);mg.lineTo(right.x,right.y);
      drawBiomeDecor(mg,row,col,b[3],x,y,w,h);
    }
  }
  drawBoardBevel(mg,side);
  [
    ['Montanias',side*0.16,side*0.14],
    ['Bosque',side*0.82,side*0.16],
    ['Pradera',side*0.45,side*0.46],
    ['Desierto',side*0.78,side*0.52],
    ['Costa',side*0.20,side*0.80],
    ['Selva',side*0.78,side*0.80]
  ].forEach(([name,x,y])=>{
    const p=toScreen(x,y);
    textNode(name,p.x,p.y,{fontFamily:'monospace',fontSize:10,fill:0xf8f3d8,alpha:0.52,stroke:0x071013,strokeThickness:3},0.5,0.5);
  });

  const ids=Object.keys(E);
  const drawnLinks=new Set();
  let relationLinkCount=0;
  function drawLink(kind,aid,bid,color,width,dash,force=false){
    if(!showLinks&&!force)return;
    if(!E[aid]||!E[bid])return;
    const key=kind+':'+[aid,bid].sort().join('|');
    if(drawnLinks.has(key))return;
    if(!force&&relationLinkCount>=MAX_RELATION_LINKS)return;
    drawnLinks.add(key);
    relationLinkCount++;
    lg.lineStyle(width+2,0x05070a,0.48);lineBetween(lg,E[aid],E[bid],dash);
    lg.lineStyle(width,color,0.72);lineBetween(lg,E[aid],E[bid],dash);
  }
  for(let i=0;i<ids.length;i++){
    const a=E[ids[i]],ad=a.d;
    const force=!!sel&&(ids[i]===sel);
    (ad.rivals||[]).forEach(rid=>drawLink('enemy',ids[i],rid,0xb9bcc4,force?2.1:1.5,[6,5],force||rid===sel));
    [...(ad.friends||[]),...(ad.friend_ids||[])].forEach(fid=>{
      if(fid!==ad.partner_id&&!(ad.romantic_targets||[]).includes(fid))drawLink('friend',ids[i],fid,0x50e89a,force?2.0:1.5,null,force||fid===sel);
    });
    if(ad.partner_id)drawLink('love',ids[i],ad.partner_id,0xff86bf,force?2.8:2.4,null,force||ad.partner_id===sel);
    (ad.romantic_targets||[]).forEach(tid=>{if(tid!==ad.partner_id)drawLink('love',ids[i],tid,0xff9ed0,force?2.1:1.6,null,force||tid===sel)});
  }

  (world.active_events||[]).forEach(ev=>{
    if(!ev.location)return;
    drawIsoEllipse(eg,ev.location.x,ev.location.y,ev.location.radius||80,0xff4a2e,Math.max(0.05,(ev.severity||0.3)*0.12),0xff875b,0.26);
    const p=toScreen(ev.location.x,ev.location.y);
    textNode(ev.name||'',p.x,p.y-(ev.location.radius||80)*isoScale()*0.5-12,{fontFamily:'monospace',fontSize:9,fill:0xffb083,alpha:0.75,stroke:0x09090c,strokeThickness:3},0.5,1);
  });

  (world.terrain_items||[]).forEach(t=>{
    const good=t.effect==='heal'||t.effect==='mood'||t.effect==='fertility'||t.effect==='knowledge'||t.effect==='news';
    const news=t.effect==='news';
    drawIsoEllipse(eg,t.x,t.y,t.radius||20,news?0xffde4f:good?0x66ff99:0xff6666,news?0.28:0.22,news?0xffdf6f:good?0x89ffb0:0xff7777,0.45);
    const p=toScreen(t.x,t.y);
    eg.beginFill(news?0xffdd33:good?0x75ff9c:0xff6a6a,0.92);eg.drawCircle(p.x,p.y,4.5);eg.endFill();
    if(news)textNode('noticia',p.x+12,p.y-8,{fontFamily:'monospace',fontSize:9,fill:0xffe075,alpha:0.9,stroke:0x070707,strokeThickness:3});
  });

  const ents=Object.keys(E).map(id=>({id,e:E[id]})).sort((a,b)=>(a.e.x+a.e.y)-(b.e.x+b.e.y));
  const showAllNameTags=ents.length<=220;
  ents.forEach(({id,e})=>{
    const d=e.d,p=toScreen(e.x,e.y);
    if(p.x<-70||p.x>W+70||p.y<-90||p.y>H+90)return;
    const col=colorNum(cc(d.civ||'?'));
    const isRobot=d.type==='robot';
    const hp=Math.max(0,Math.min(1,(d.health||50)/100));
    const scale=Math.max(2.2,Math.min(4.2,isoScale()*4.8));
    const shadowRx=Math.max(11,Math.min(18,15*scale/3));
    const shadowRy=Math.max(4,Math.min(8,6*scale/3));
    const g=new PIXI.Graphics();
    entityLayer.addChild(g);
    g.beginFill(0x020306,0.42);g.drawEllipse(p.x,p.y+4,shadowRx,shadowRy);g.endFill();
    if(sel===id){
      g.lineStyle(2,0xffffff,0.55);g.drawEllipse(p.x,p.y+2,shadowRx+5,shadowRy+3);
    }
    const avatar=isRobot?drawCuteRobot(g,p,d,e,col,shadowRx):drawCuteHuman(g,p,d,e,col,shadowRx);
    const hpCx=p.x,hpCy=p.y-avatar.height-5,hpR=Math.max(5.5,shadowRx*0.40);
    g.lineStyle(2,hp>0.5?0x49e489:0xff5b62,0.62);
    g.moveTo(hpCx,hpCy-hpR);
    g.arc(hpCx,hpCy,hpR,-1.57,-1.57+hp*6.28);
    if(isRobot)textNode('IA',p.x,p.y+avatar.badgeY,{fontFamily:'monospace',fontSize:7,fill:0x071014,fontWeight:'bold'},0.5,0.5);
    if((d.knowledge_count||0)>1){g.beginFill(0xffdd33,0.92);g.drawCircle(p.x,p.y-avatar.height-12,3.3);g.endFill()}
    if(showAllNameTags||sel===id){
      const nameTag=d.name||'?';
      const bg=new PIXI.Graphics();
      const tw=Math.max(26,Math.min(120,nameTag.length*7+10));
      bg.beginFill(0x05070a,0.82);bg.drawRoundedRect(p.x-tw/2,p.y+10,tw,13,4);bg.endFill();
      bg.lineStyle(1,0xe8f0ff,0.24);bg.drawRoundedRect(p.x-tw/2,p.y+10,tw,13,4);
      labelLayer.addChild(bg);
      textNode(nameTag,p.x,p.y+16,{fontFamily:'monospace',fontSize:9,fill:0xf2f5ff},0.5,0.5);
    }
  });

  requestAnimationFrame(loop);
}

function pointerDown(ev){
  isDragging=true;dragMoved=false;dragStartX=lastMouseX=ev.offsetX;dragStartY=lastMouseY=ev.offsetY;
  const c=document.getElementById('c');c.style.cursor=pendingNews?'crosshair':'grabbing';
}

function pointerMove(ev){
  if(isDragging&&!pendingNews){
    const dx=ev.offsetX-lastMouseX,dy=ev.offsetY-lastMouseY;
    if(Math.hypot(ev.offsetX-dragStartX,ev.offsetY-dragStartY)>4)dragMoved=true;
    camX-=dx;camY-=dy;lastMouseX=ev.offsetX;lastMouseY=ev.offsetY;clampCamera();
    return;
  }
  hover(ev);
}

function pointerUp(ev){
  const wasDragging=isDragging;
  isDragging=false;
  const c=document.getElementById('c');c.style.cursor=pendingNews?'crosshair':'grab';
  if(ev.type==='mouseleave')return;
  if(wasDragging&&!dragMoved)click(ev);
}

function wheelMap(ev){
  ev.preventDefault();
  camY+=ev.deltaY;
  camX+=ev.deltaX;
  clampCamera();
}

function startNewsPlacement(){
  if(!isLocalDashboard())return;
  const text=prompt('Texto de la noticia que quedara en el terreno');
  if(!text||!text.trim())return;
  const ticks=prompt('Duracion en ticks', '180');
  pendingNews={text:text.trim(),duration_ticks:Number(ticks)||180,radius:45};
  document.getElementById('newsHint').style.display='inline';
  document.getElementById('newsBtn').classList.add('on');
  document.getElementById('c').style.cursor='crosshair';
}

async function placeNewsAt(mx,my){
  const p=screenToWorld(mx,my),news=pendingNews;
  pendingNews=null;
  document.getElementById('newsHint').style.display='none';
  document.getElementById('newsBtn').classList.remove('on');
  document.getElementById('c').style.cursor='grab';
  try{
    const r=await fetch(apiBase()+'/terrain/news',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...news,x:p.x,y:p.y})});
    const data=await r.json();
    if(!data.ok)alert(data.detail||data.error||'No se pudo colocar la noticia');
  }catch(e){alert('No se pudo colocar la noticia: '+e)}
}

function click(ev){
  const mx=ev.offsetX,my=ev.offsetY;
  if(pendingNews){placeNewsAt(mx,my);return}
  let best=null,bd=999;
  for(const id in E){const e=E[id];const p=toScreen(e.x,e.y);const d=Math.hypot(p.x-mx,p.y-my);if(d<24&&d<bd){bd=d;best=id}}
  if(best&&sel===best){sel=null;document.getElementById('t0').innerHTML='<div class="cd" style="color:#334;text-align:center;padding:30px">Click en una entidad</div>'}
  else if(best){sel=best;showIns(E[best]);stab(0)}
  else{sel=null;document.getElementById('t0').innerHTML='<div class="cd" style="color:#334;text-align:center;padding:30px">Click en una entidad</div>'}
}

function hover(ev){
  const mx=ev.offsetX,my=ev.offsetY;
  let best=null,bd=999;
  for(const id in E){const e=E[id];const p=toScreen(e.x,e.y);const d=Math.hypot(p.x-mx,p.y-my);if(d<24&&d<bd){bd=d;best=id}}
  const t=document.getElementById('tip');
  if(best){const d=E[best].d;t.style.display='block';t.style.left=(ev.clientX+14)+'px';t.style.top=(ev.clientY-10)+'px';
    t.innerHTML=`<b style="color:#eef">${d.name||'?'}</b><br>${d.profession||'?'}<br>${d.language||'?'} | HP:${d.health?d.health.toFixed(0):'?'} | Saberes:${d.knowledge_count||0}`}
  else t.style.display='none';
}

function formatConversationForIndividual(c,d){
  const names=(c.participants||[]).filter(Boolean).join(' y ')||'encuentro';
  const meta=`Tick ${c.tick||'?'} · ${names}`;
  const rawLines=(c.turns&&c.turns.length)
    ? c.turns.map(t=>({
        text:(t.speaker_name||'?')+': '+(t.speech||t.body_language||'(silencio)'),
        speaker_id:t.speaker_id,
        speaker_name:t.speaker_name||''
      }))
    : (c.dialogue||[]).map(raw=>({text:String(raw||''),speaker_id:null,speaker_name:String(raw||'').split(':')[0]}));
  const lines=rawLines.map(line=>{
    const text=String(line.text||'');
    const own=(d.id&&line.speaker_id===d.id)||(d.name&&text.startsWith(d.name+':'));
    const label=own?'Dijo':'Le dijeron';
    const cls=own?'ownLine':'heardLine';
    return `<div class="dl ${cls}"><b>${label}</b> ${esc(text)}</div>`;
  }).join('')||'<div class="dl heardLine">No hubo palabras registradas.</div>';
  const icons=(c.conflict?' ⚔️':'')+(c.romantic?' 💕':'');
  const detailKey=stableKey(individualConversationKey(d)+'|'+convFingerprint(c));
  const open=openConvDetails.has(detailKey)?' open':'';
  return `<details${open} ontoggle="toggleConvDetail('${detailKey}',this.open)" style="border-top:1px solid #16181f;padding-top:6px;margin-top:6px">
    <summary style="cursor:pointer;color:#ccd;font-size:10px">${icons} ${esc(meta)}</summary>
    <div style="margin-top:6px">${lines}</div>
    ${c.outcome?`<div class="out">${esc(c.outcome)}</div>`:''}
  </details>`;
}

function individualConversationKey(d){return d.id||d.name||'?'}

function renderIndividualConversations(d){
  const key=individualConversationKey(d);
  const merged=new Map();
  (individualConvCache[key]||[]).forEach(c=>merged.set(convFingerprint(c),c));
  convos.filter(c=>convHasIndividual(c,d)).forEach(c=>merged.set(convFingerprint(c),c));
  const list=[...merged.values()].sort((a,b)=>(Number(b.tick)||0)-(Number(a.tick)||0));
  if(!list.length){
    return individualConvLoading[key]
      ? '<div style="font-size:10px;color:#556">Cargando conversaciones...</div>'
      : '<div style="font-size:10px;color:#556">Sin conversaciones registradas.</div>';
  }
  return `<div style="font-size:9px;color:#778;margin-bottom:6px">${list.length} conversaciones registradas</div>`+
    list.map(c=>formatConversationForIndividual(c,d)).join('');
}

function conversationLinesForIndividual(c){
  const rawLines=(c.turns&&c.turns.length)
    ? c.turns.map(t=>({
        text:(t.speaker_name||'?')+': '+(t.speech||t.body_language||'(silencio)'),
        speaker_id:t.speaker_id,
        speaker_name:t.speaker_name||'',
        inner_thought:t.inner_thought||''
      }))
    : (c.dialogue||[]).map(raw=>({text:String(raw||''),speaker_id:null,speaker_name:String(raw||'').split(':')[0]}));
  return rawLines.filter(line=>String(line.text||'').trim());
}

function conversationThoughtLines(c){
  const byName=new Map();
  Object.entries(c.thoughts||{}).forEach(([name,thought])=>{
    const text=String(thought||'').trim();
    if(text&&text!=='null')byName.set(name,text);
  });
  (c.turns||[]).forEach(t=>{
    const name=t.speaker_name||'?';
    const text=String(t.inner_thought||'').trim();
    if(!text||text==='null')return;
    const prev=byName.get(name);
    if(!prev)byName.set(name,text);
    else if(!prev.includes(text))byName.set(name,prev+' | '+text);
  });
  return [...byName.entries()].map(([name,thought])=>({name,thought}));
}

function introspectionEventsForIndividual(d){
  const rows=Array.isArray(d.introspections)?d.introspections:[];
  return rows.filter(x=>x&&typeof x==='object').map((x,idx)=>({
    type:'introspection',
    tick:Number(x.tick??0),
    idx,
    self_understanding:x.self_understanding||'',
    private_goal:x.private_goal||'',
    emotional_summary:x.emotional_summary||'',
    social_focus:x.social_focus||'',
    next_intent:x.next_intent||'',
    desire_update:x.desire_update||'',
    fear_update:x.fear_update||'',
    memory_to_preserve:x.memory_to_preserve||''
  })).filter(x=>
    x.self_understanding||x.private_goal||x.emotional_summary||x.social_focus||
    x.next_intent||x.desire_update||x.fear_update||x.memory_to_preserve
  );
}

function otherNamesForIndividual(c,d){
  const ids=c.participant_ids||[];
  const names=c.participants||[];
  const others=[];
  names.forEach((name,i)=>{
    const pid=ids[i];
    if((d.id&&pid===d.id)||(d.name&&name===d.name))return;
    if(name&&name!=='?')others.push(name);
  });
  return [...new Set(others)];
}

function encounterGroupKey(c,d){
  const ids=(c.participant_ids&&c.participant_ids.length?c.participant_ids:c.participants||[]).map(String).sort().join('|');
  const lines=conversationLinesForIndividual(c);
  const firstExchange=lines.slice(0,2).map(l=>l.text).join('|')||convFingerprint(c);
  return stableKey((ids||individualConversationKey(d))+'|'+firstExchange);
}

function buildIndividualEncounters(d){
  const key=individualConversationKey(d);
  const merged=new Map();
  (individualConvCache[key]||[]).forEach(c=>merged.set(convFingerprint(c),c));
  convos.filter(c=>convHasIndividual(c,d)).forEach(c=>merged.set(convFingerprint(c),c));
  const groups=new Map();
  [...merged.values()].filter(c=>convHasIndividual(c,d)).sort((a,b)=>(Number(a.tick)||0)-(Number(b.tick)||0)).forEach(c=>{
    const gkey=encounterGroupKey(c,d);
    const g=groups.get(gkey)||{key:gkey,lineMap:new Map(),otherNames:new Set(),minTick:Number(c.tick)||0,maxTick:Number(c.tick)||0,outcomes:[],knowledge:[],newKnowledge:[],conflict:false,romantic:false};
    otherNamesForIndividual(c,d).forEach(n=>g.otherNames.add(n));
    conversationLinesForIndividual(c).forEach(line=>{
      const lk=(line.speaker_id||line.speaker_name||'?')+'|'+line.text;
      if(!g.lineMap.has(lk))g.lineMap.set(lk,line);
    });
    g.minTick=Math.min(g.minTick,Number(c.tick)||0);
    g.maxTick=Math.max(g.maxTick,Number(c.tick)||0);
    if(c.outcome&&!g.outcomes.includes(c.outcome))g.outcomes.push(c.outcome);
    if(c.knowledge_exchanged&&!g.knowledge.includes(c.knowledge_exchanged))g.knowledge.push(c.knowledge_exchanged);
    if(c.new_knowledge&&!g.newKnowledge.includes(c.new_knowledge))g.newKnowledge.push(c.new_knowledge);
    g.conflict=g.conflict||!!c.conflict;
    g.romantic=g.romantic||!!c.romantic;
    groups.set(gkey,g);
  });
  const chronological=[...groups.values()].sort((a,b)=>(a.minTick||0)-(b.minTick||0));
  chronological.forEach((g,i)=>g.number=i+1);
  return chronological.sort((a,b)=>(b.maxTick||0)-(a.maxTick||0));
}

function toggleEncounter(key){
  if(openConvDetails.has(key))openConvDetails.delete(key);
  else openConvDetails.add(key);
  if(sel&&E[sel])showIns(E[sel]);
}

function formatConversationForIndividual(enc,d){
  const other=[...enc.otherNames].join(', ')||'alguien';
  const turnCount=enc.lineMap.size;
  const title=`Encuentro ${enc.number} - ${other}`;
  const detailKey=individualConversationKey(d)+'|'+enc.key;
  const open=openConvDetails.has(detailKey);
  const lines=[...enc.lineMap.values()].map(line=>{
    const text=String(line.text||'');
    const own=(d.id&&line.speaker_id===d.id)||(d.name&&text.startsWith(d.name+':'));
    const label=own?'Dijo':'Le dijeron';
    const cls=own?'ownLine':'heardLine';
    const thought=own&&line.inner_thought?`<div class="thoughtText" style="font-size:9px;color:#667;font-style:italic;margin:2px 0 5px 10px">penso: ${esc(line.inner_thought)}</div>`:'';
    return `<div class="dl ${cls}"><b>${label}</b> ${esc(text)}</div>${thought}`;
  }).join('')||'<div class="dl heardLine">No hubo palabras registradas.</div>';
  const icons=(enc.conflict?' !':'')+(enc.romantic?' <3':'');
  return `<div style="border-top:1px solid #16181f;padding-top:6px;margin-top:6px">
    <button type="button" onclick="toggleEncounter('${detailKey}')" style="width:100%;text-align:left;cursor:pointer;color:#ccd;background:#0a0c12;border:1px solid #1a1d26;border-radius:6px;padding:6px 7px;font:inherit;font-size:10px">
      <span style="color:#eef">${icons} ${esc(title)}</span>
      <span style="float:right;color:#667">Tick ${esc(enc.minTick||'?')} - ${open?'cerrar':'abrir'} - ${turnCount} dialogos</span>
    </button>
    ${open?`<div style="margin-top:6px">${lines}</div>
      ${enc.outcomes.length?`<div class="out">${esc(enc.outcomes[enc.outcomes.length-1])}</div>`:''}
      ${enc.knowledge.length?`<div class="kn">${esc(enc.knowledge.join('; '))}</div>`:''}
      ${enc.newKnowledge.length?`<div class="nk">${esc(enc.newKnowledge.join('; '))}</div>`:''}`:''}
  </div>`;
}

function renderIndividualConversations(d){
  const key=individualConversationKey(d);
  const list=buildIndividualEncounters(d);
  if(!list.length){
    return individualConvLoading[key]
      ? '<div style="font-size:10px;color:#556">Cargando conversaciones...</div>'
      : '<div style="font-size:10px;color:#556">Sin conversaciones registradas.</div>';
  }
  return `<div style="font-size:9px;color:#778;margin-bottom:6px">${list.length} encuentros registrados</div>`+
    list.map(enc=>formatConversationForIndividual(enc,d)).join('');
}

function formatIntrospectionEvent(ev,number){
  const row=(label,value,color='#9ab')=>{
    const text=label==='Soy'?cleanIdentityText(value):String(value||'').trim();
    return text&&text!=='null'?`<div class="introspectionText" style="font-size:10px;color:${color};line-height:1.45;margin-top:3px"><b style="color:#667">${label}</b> ${esc(text)}</div>`:'';
  };
  return `<div style="border-top:1px solid #16181f;padding-top:8px;margin-top:8px">
    <div style="font-size:10px;color:#d7d2ff;margin-bottom:5px"><b>Introspeccion ${number}</b> <span style="color:#667">Tick ${ev.tick||'?'}</span></div>
    ${row('Soy',ev.self_understanding,'#c9d2ff')}
    ${row('Meta',ev.private_goal,'#b9d7b9')}
    ${row('Siento',ev.emotional_summary,'#d8b4d8')}
    ${row('Foco',ev.social_focus,'#9fd0d0')}
    ${row('Deseo',ev.desire_update,'#d9c47b')}
    ${row('Miedo',ev.fear_update,'#d99b9b')}
    ${row('Luego',ev.next_intent,'#9ab')}
    ${row('Recuerdo',ev.memory_to_preserve,'#b9a98c')}
  </div>`;
}

function renderIndividualTimeline(d){
  const key=individualConversationKey(d);
  const encounters=buildIndividualEncounters(d).map(enc=>({
    type:'encounter',
    tick:Number(enc.minTick)||0,
    order:0,
    enc
  }));
  const intros=introspectionEventsForIndividual(d).map((ev,idx)=>({
    ...ev,
    order:1,
    number:idx+1
  }));
  const items=[...encounters,...intros].sort((a,b)=>
    ((Number(a.tick)||0)-(Number(b.tick)||0))||
    ((Number(a.order)||0)-(Number(b.order)||0))
  );
  if(!items.length){
    return individualConvLoading[key]
      ? '<div style="font-size:10px;color:#556">Cargando historia personal...</div>'
      : '<div style="font-size:10px;color:#556">Sin conversaciones ni introspecciones registradas.</div>';
  }
  const convCount=encounters.length,introCount=intros.length;
  return `<div style="font-size:9px;color:#778;margin-bottom:6px">${convCount} encuentros · ${introCount} introspecciones · orden cronologico</div>`+
    items.map(item=>item.type==='encounter'
      ? formatConversationForIndividual(item.enc,d)
      : formatIntrospectionEvent(item,item.number)
    ).join('');
}

async function ensureIndividualConversations(d){
  const key=individualConversationKey(d);
  const cached=individualConvCache[key];
  if(cached&&Date.now()-(cached.loadedAt||0)<15000)return;
  if(individualConvLoading[key])return;
  individualConvLoading[key]=true;
  try{
    const p=new URLSearchParams({limit:String(MAX_CONV)});
    if(d.id)p.set('participant_id',d.id);
    if(d.name)p.set('participant',d.name);
    const r=await fetch(apiBase()+'/conversations?'+p.toString());
    const rows=await r.json();
    if(Array.isArray(rows)){
      const items=rows.map(normalizeConversation);
      items.loadedAt=Date.now();
      individualConvCache[key]=items;
      if(sel===d.id&&E[d.id])showIns(E[d.id]);
    }
  }catch(e){console.log('No individual conversations:',e)}
  finally{individualConvLoading[key]=false}
}

function showIns(e){
  const d=e.d,hp=d.health||50,hap=(d.happiness||0.5)*100;
  const sx=d.sex==='female'?'♀':'♂';
  const pn=d.partner_id&&E[d.partner_id]?E[d.partner_id].d.name:'ninguna';
  const rv=(d.rivals||[]).map(r=>E[r]?E[r].d.name:'?').join(', ')||'ninguno';
  const rt=(d.romantic_targets||[]).map(r=>E[r]?E[r].d.name:'?').join(', ')||'nadie';
  const fr=[...(d.friends||[]),...(d.friend_ids||[])].map(r=>E[r]?E[r].d.name:'?').join(', ')||(d.friends_count?String(d.friends_count):'ninguno');
  const traits=(d.public_traits||[]).join(', ')||'sin rasgos visibles registrados';
  const gen=Number(d.generation||1);
  const genLabel=d.generation_label||`Generacion ${gen}`;
  const kind=d.type==='robot'?'ROBOT':(d.sex==='female'?'MUJER':'HOMBRE');
  const kindColor=d.type==='robot'?'#ffdd00':(d.sex==='female'?'#ff88aa':'#88aaff');
  const energy=(d.energy!==null&&d.energy!==undefined)?`<span style="color:#556">Energia</span><span>${Number(d.energy).toFixed(0)}%</span>`:'';
  const selfText=cleanIdentityText(d.self_understanding);
  const mind=(selfText||d.private_goal||d.last_thought)?`<div style="margin-top:10px;border-top:1px solid #16181f;padding-top:8px;font-size:10px;line-height:1.45">
    ${selfText?`<div><span style="color:#556">Soy</span> ${esc(selfText)}</div>`:''}
    ${d.private_goal?`<div><span style="color:#556">Meta</span> ${d.private_goal}</div>`:''}
    ${d.next_intent?`<div><span style="color:#556">Intencion</span> ${d.next_intent}</div>`:''}
    ${d.last_thought?`<div style="color:#778;margin-top:4px">${d.last_thought}</div>`:''}
  </div>`:'';
  document.getElementById('t0').innerHTML=`<div class="cd">
  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
    <span style="font-size:14px;color:#eef;font-weight:bold">${sx} ${d.name||'?'}</span>
    <span style="display:flex;gap:4px;align-items:center"><span style="font-size:9px;color:${kindColor};background:${kindColor}22;padding:2px 6px;border-radius:3px">${kind}</span></span>
  </div>
  <div style="display:grid;grid-template-columns:auto 1fr;gap:3px 12px;font-size:10px">
    <span style="color:#556">Generacion</span><span>${genLabel}</span>
    <span style="color:#556">Edad</span><span>${d.age?d.age.toFixed(1):'0'} a.</span>
    <span style="color:#556">Vida rest.</span><span>${d.life_left_years!==undefined?Number(d.life_left_years).toFixed(1)+' a.':'?'}</span>
    <span style="color:#556">Idioma</span><span>${d.language||'?'}</span>
    <span style="color:#556">Profesion</span><span>${d.profession||'?'}</span>
    <span style="color:#556">Visible</span><span>${traits}</span>
    <span style="color:#556">Humor</span><span>${d.mood||'?'}</span>
    ${energy}
    <span style="color:#556">Pareja</span><span style="color:#f8a">${pn}</span>
    <span style="color:#556">Intereses</span><span style="color:#faa">${rt}</span>
    <span style="color:#556">Rivales</span><span style="color:#aaa">${rv}</span>
    <span style="color:#556">Hijos</span><span>${d.children_count||0}</span>
    <span style="color:#556">Amigos</span><span style="color:#4e8">${fr}</span>
    <span style="color:#556">Saberes</span><span style="color:#fd0">${d.knowledge_count||0}</span>
    <span style="color:#556">Atractivo</span><span>${((d.attractiveness||0.5)*100).toFixed(0)}%</span>
  </div>
  <div style="margin-top:10px">
    <div style="display:flex;align-items:center;gap:6px;margin-bottom:6px"><span style="width:50px;font-size:9px;color:#556">Salud</span><div style="flex:1;height:5px;background:#16181f;border-radius:3px;overflow:hidden"><div style="width:${hp}%;height:100%;background:${hp>50?'#4e8':'#f44'};border-radius:3px;transition:width 1s"></div></div><span style="font-size:9px">${hp.toFixed(0)}</span></div>
    <div style="display:flex;align-items:center;gap:6px"><span style="width:50px;font-size:9px;color:#556">Felicidad</span><div style="flex:1;height:5px;background:#16181f;border-radius:3px;overflow:hidden"><div style="width:${hap}%;height:100%;background:#68f;border-radius:3px;transition:width 1s"></div></div><span style="font-size:9px">${hap.toFixed(0)}%</span></div>
  </div>${mind}
  <div style="margin-top:10px;border-top:1px solid #16181f;padding-top:8px">
    <div class="ct" style="color:#eef">Cronologia personal</div>
    <div style="font-size:10px;line-height:1.45">${renderIndividualTimeline(d)}</div>
  </div>
  <div style="margin-top:10px;border-top:1px solid #16181f;padding-top:8px">
    <div class="ct" style="color:#eef">Prompts</div>
    <div style="font-size:9px;color:#889;line-height:1.45">Los prompts individuales privados viven solo en el cliente controlador. El servidor y el dashboard no los muestran; solo reciben los actos, dialogos y cambios resultantes.</div>
  </div></div>`;
  ensureIndividualConversations(d);
}

function updConvLegacy(){
  document.getElementById('t1').innerHTML=convos.map(c=>{
    const icons=(c.conflict?'⚔️ ':'')+(c.romantic?'💕 ':'');
    let h=`<div class="cd"><div class="ct" style="color:#eef">${icons}${(c.participants||[]).join(' y ')}</div>`;
    (c.dialogue||[]).forEach(l=>h+=`<div class="dl">${l}</div>`);
    const th=c.thoughts||{};
    Object.entries(th).forEach(([n,t])=>{if(t&&t!=='null')h+=`<div class="thoughtText" style="font-size:9px;color:#556;font-style:italic;padding:2px 0 2px 8px">💭 ${n}: ${t}</div>`});
    if(c.outcome)h+=`<div class="out">${c.outcome}</div>`;
    if(c.knowledge_exchanged&&c.knowledge_exchanged!=='null'&&c.knowledge_exchanged!==null&&c.knowledge_exchanged!=='')h+=`<div class="kn">📚 ${c.knowledge_exchanged}</div>`;
    if(c.new_knowledge&&c.new_knowledge!=='null'&&c.new_knowledge!==null&&c.new_knowledge!=='')h+=`<div class="nk">🔬 ${c.new_knowledge}</div>`;
    return h+'</div>';
  }).join('')||'<div class="cd" style="color:#334;text-align:center;padding:20px">Esperando conversaciones...</div>';
}

function updConv(){
  document.getElementById('t1').innerHTML=convos.map(c=>{
    const icons=(c.conflict?'! ':'')+(c.romantic?'amor ':'');
    let h=`<div class="cd"><div class="ct" style="color:#eef">${icons}${esc((c.participants||[]).join(' y ')||'Encuentro')}</div><div style="font-size:9px;color:#556;margin-bottom:5px">Tick ${esc(c.tick||'?')}</div>`;
    const lines=conversationLinesForIndividual(c);
    if(lines.length){
      lines.forEach(line=>{h+=`<div class="dl">${esc(line.text)}</div>`});
    }else{
      h+='<div class="dl">No hubo palabras registradas.</div>';
    }
    conversationThoughtLines(c).forEach(({name,thought})=>{
      h+=`<div class="thoughtText" style="font-size:9px;color:#556;font-style:italic;padding:2px 0 2px 8px">pensamiento ${esc(name)}: ${esc(thought)}</div>`;
    });
    if(c.outcome)h+=`<div class="out">${esc(c.outcome)}</div>`;
    if(c.knowledge_exchanged&&c.knowledge_exchanged!=='null'&&c.knowledge_exchanged!==null&&c.knowledge_exchanged!=='')h+=`<div class="kn">${esc(c.knowledge_exchanged)}</div>`;
    if(c.new_knowledge&&c.new_knowledge!=='null'&&c.new_knowledge!==null&&c.new_knowledge!=='')h+=`<div class="nk">${esc(c.new_knowledge)}</div>`;
    return h+'</div>';
  }).join('')||'<div class="cd" style="color:#334;text-align:center;padding:20px">Esperando conversaciones...</div>';
}

function updGod(){
  const txt=x=>typeof x==='string'?x:JSON.stringify(x);
  const list=(title,items,color='#778')=>(items&&items.length)?`<div style="margin-top:6px"><div style="font-size:9px;color:#556">${title}</div>${items.map(x=>`<div style="font-size:9px;color:${color};margin-top:3px;line-height:1.35">${esc(txt(x))}</div>`).join('')}</div>`:'';
  const hist=stories.map((s,idx)=>{
    const counts=s.source_counts||{};
    const meta=`Tick ${s.tick||'?'} · ${(s.interaction_count||0)} eventos · conv ${counts.conversation||0} · nac ${counts.birth||0} · muertes ${counts.death||0} · cross ${counts['cross-civ']||0}`;
    return `<details class="cd" ${idx===0?'open':''}>
      <summary style="cursor:pointer;color:#35d0a2;font-weight:bold">${esc(s.title||'Cronica del mundo')}</summary>
      <div style="font-size:9px;color:#556;margin-top:5px">${meta}</div>
      <div style="font-size:10px;color:#aab;line-height:1.5;margin-top:6px">${esc(s.summary||'')}</div>
      ${list('Linea de tiempo',s.timeline,'#889')}
      ${list('Relaciones',s.relationship_changes,'#7cdbb4')}
      ${list('Patrones',s.emergent_patterns,'#9ab')}
      ${list('Conocimiento y cultura',s.knowledge_and_culture,'#ddc65a')}
      ${list('Familia / romance',s.romance_and_family,'#f8a')}
      ${list('Nacimientos / muertes',s.births_and_deaths,'#b9a')}
      ${list('Conflictos',s.conflicts,'#aaa')}
      ${list('Observar despues',s.next_watchlist,'#8ad')}
      ${s.divine_reflection?`<div style="font-size:9px;color:#667;margin-top:8px;font-style:italic">${esc(s.divine_reflection)}</div>`:''}
    </details>`;
  }).join('');
  const evs=gods.map(g=>`<div class="cd"><div class="ct" style="color:#f96">${esc(g.name||'Publicacion del Dios')}</div><div style="font-size:10px;color:#887;line-height:1.45">${esc(g.description||g.analysis||'')}</div><div style="font-size:9px;color:#443;margin-top:4px">Ciclo: ${esc(g.cycle||'?')} · Severidad: ${esc(g.severity??'?')}</div></div>`).join('');
  document.getElementById('t2').innerHTML=`<div class="cd"><div class="ct" style="color:#eef">Dios</div><div style="font-size:10px;color:#778">${stories.length} capitulos historicos · ${gods.length} publicaciones/intervenciones</div></div>`+(hist+evs||'<div class="cd" style="color:#334;text-align:center;padding:20px">Sin publicaciones del Dios</div>');
}

function updObserver(){
  const status=observerStatus||{};
  const wait=status.initialized===false?'Observador no inicializado: revisa que LM Studio/Ollama este activo al iniciar el servidor.':
    status.running?'El Observador esta escribiendo un informe ahora.':
    observerReports.length?'Informes disponibles.':
    `Aun sin informes. Primer informe temprano con ${status.first_report_min_social_events||'?'} eventos sociales; hay ${status.buffered_social_events||0}. Periodico en ${status.ticks_until_next_periodic??'?'} ticks.`;
  const items=observerReports.map((r,idx)=>{
    const title=r.report_title||r.title||`Informe ${r.period||idx+1}`;
    const text=r.report_text||r.executive_summary||r.summary||'';
    const txt=x=>typeof x==='string'?x:JSON.stringify(x);
    const conclusions=(r.conclusions||[]).map(x=>`<div style="font-size:9px;color:#9ab;margin-top:4px">${esc(txt(x))}</div>`).join('');
    const hypotheses=(r.hypotheses||r.predictions||[]).map(x=>`<div style="font-size:9px;color:#b9a;margin-top:4px">${esc(txt(x))}</div>`).join('');
    const patterns=(r.observed_patterns||r.patterns_detected||[]).map(x=>`<div style="font-size:9px;color:#7cdbb4;margin-top:4px">${esc(txt(x))}</div>`).join('');
    const uncertainties=(r.uncertainties||[]).map(x=>`<div style="font-size:9px;color:#889;margin-top:4px">${esc(txt(x))}</div>`).join('');
    const next=(r.next_observations||r.research_questions||[]).map(x=>`<div style="font-size:9px;color:#8ad;margin-top:4px">${esc(txt(x))}</div>`).join('');
    return `<details class="cd" ${idx===0?'open':''}>
      <summary style="cursor:pointer;color:#8ad;font-weight:bold">${esc(title)}</summary>
      <div style="font-size:9px;color:#556;margin-top:5px">Periodo ${r.period||'?'} · Tick ${r.tick||'?'} · ${r.period_scope||''}</div>
      <div style="font-size:10px;color:#aab;line-height:1.55;margin-top:7px">${esc(text)}</div>
      ${patterns?`<div style="margin-top:8px"><div class="ct" style="color:#eef">Patrones</div>${patterns}</div>`:''}
      ${conclusions?`<div style="margin-top:8px"><div class="ct" style="color:#eef">Conclusiones</div>${conclusions}</div>`:''}
      ${hypotheses?`<div style="margin-top:8px"><div class="ct" style="color:#eef">Hipotesis</div>${hypotheses}</div>`:''}
      ${uncertainties?`<div style="margin-top:8px"><div class="ct" style="color:#eef">Incertidumbres</div>${uncertainties}</div>`:''}
      ${next?`<div style="margin-top:8px"><div class="ct" style="color:#eef">Proximas observaciones</div>${next}</div>`:''}
    </details>`;
  }).join('');
  document.getElementById('t3').innerHTML=`<div class="cd"><div class="ct" style="color:#eef">Observador sociologico</div><div style="font-size:10px;color:#778">${observerReports.length} informes del servidor</div><div style="font-size:9px;color:#667;line-height:1.45;margin-top:5px">${esc(wait)}</div><button class="miniBtn" style="margin-top:8px" onclick="forceObserverReport()">Generar informe ahora</button></div>`+(items||'<div class="cd" style="color:#334;text-align:center;padding:20px">Sin informes del observador</div>');
}

async function forceObserverReport(){
  try{
    const r=await fetch(apiBase()+'/observer/run',{method:'POST'});
    const data=await r.json();
    observerStatus=data.status||observerStatus;
    if(data.scheduled)observerStatus.running=true;
    updObserver();
    setTimeout(loadObserverReports,2500);
  }catch(e){console.log('No se pudo pedir informe:',e)}
}

async function loadObserverReports(){
  try{
    const r=await fetch(apiBase()+'/observer/reports');
    const data=await r.json();
    observerStatus=data.status||observerStatus;
    const rows=Array.isArray(data)?data:(data.reports||[]);
    rows.forEach(row=>addObserverReport(row));
    updObserver();
  }catch(e){console.log('No observer reports:',e)}
}

async function loadGodDecisions(){
  try{
    const r=await fetch(apiBase()+'/god/decisions?limit=50');
    const data=await r.json();
    const rows=Array.isArray(data)?data:(data.decisions||[]);
    rows.forEach(row=>addGodEvent(row));
    updGod();
  }catch(e){console.log('No god decisions:',e)}
}

async function loadHistory(){
  try{
    const url=apiBase()+'/conversations?limit='+MAX_CONV;
    const r=await fetch(url);
    const rows=await r.json();
    if(Array.isArray(rows)){
      rows.reverse().forEach(row=>addConversation(row));
      updConv();
    }
    const sr=await fetch(apiBase()+'/history/summaries?limit=80');
    const ss=await sr.json();
    if(Array.isArray(ss)){
      ss.reverse().forEach(row=>{
        const raw=normalizeStorySummary(row);
        raw.id=row.id||raw.id;
        const key=storyKey(raw);
        if(!seenStories.has(key)){seenStories.add(key);stories.unshift(raw)}
      });
      if(stories.length>40)stories.length=40;
      updGod();
    }
    await loadGodDecisions();
    await loadObserverReports();
  }catch(e){console.log('No history:',e)}
}

function updSum(){
  const inds=world.individuals||[];
  const pops=world.populations||{};
  const deaths=world.recent_deaths||[];
  const births=world.recent_births||[];
  let civH='';
  for(const[k,v]of Object.entries(pops)){civH+=`<div style="display:flex;align-items:center;gap:6px;margin:3px 0"><div style="width:8px;height:8px;border-radius:50%;background:${cc(k)}"></div><span>${v.name}: ${v.count}</span></div>`}
  const deathH=deaths.slice(-6).reverse().map(d=>`<div style="font-size:9px;color:#887;margin:4px 0">${d.name||'?'}: ${d.cause||'muerte'} (${d.age?Number(d.age).toFixed(1):'?'} a.)</div>`).join('');
  const birthH=births.slice(-6).reverse().map(b=>`<div style="font-size:9px;color:#798;margin:4px 0">${b.name||'?'}: ${b.generation_label||('Generacion '+(b.generation||'?'))} (${b.type||'?'})</div>`).join('');
  document.getElementById('t4').innerHTML=`<div class="cd"><div class="ct" style="color:#eef">Mundo</div>
    <div style="font-size:10px">Tick: ${world.tick||0}<br>Fecha: ${world.date||'?'}<br>Clima: ${world.weather||'?'} ${world.temperature?world.temperature.toFixed(0)+'C':''}<br>Poblacion: ${inds.length}<br>Eventos activos: ${(world.active_events||[]).length}</div></div>
    <div class="cd"><div class="ct" style="color:#eef">Civilizaciones</div>${civH||'<span style="color:#334">Ninguna</span>'}</div>
    <div class="cd"><div class="ct" style="color:#eef">Conversaciones</div><div style="font-size:10px">${convos.length} registradas</div></div>
    <div class="cd"><div class="ct" style="color:#eef">Nacimientos recientes</div>${birthH||'<span style="color:#334">Ninguno</span>'}</div>
    <div class="cd"><div class="ct" style="color:#eef">Perdidas recientes</div>${deathH||'<span style="color:#334">Ninguna</span>'}</div>
    <div class="cd"><div class="ct" style="color:#eef">Cronicas del Dios</div><div style="font-size:10px">${stories.length} capitulos</div></div>
    <div class="cd"><div class="ct" style="color:#eef">Intervenciones del Dios</div><div style="font-size:10px">${gods.length} registradas</div></div>
    <div class="cd"><div class="ct" style="color:#eef">Informes del Observador</div><div style="font-size:10px">${observerReports.length} registrados</div></div>`;
}
</script></body></html>'''

if __name__=="__main__":
    with open("dashboard.html","w",encoding="utf-8") as f:f.write(DASHBOARD_HTML)
    print("dashboard.html generado")
