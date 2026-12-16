"""Weboberfläche im Design der übrigen Dashboards (eine Seite, eingebettet)."""

PAGE = r"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Wallbox">
<meta name="theme-color" content="#0b0e11">
<title>Huawei Wallbox</title>
<link rel="icon" type="image/png" href="favicon.png">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<style>
:root{
  --bg:#0b0e11;--bg2:#11161b;--panel:#151b21;--panel2:#1b232b;--line:#26313b;--line2:#33414d;
  --txt:#d9e1e8;--dim:#8796a3;--mute:#5d6b77;
  --amber:#f5a524;--amber2:#ffc463;--teal:#2dd4bf;--teal2:#5eead4;
  --red:#f26d6d;--green:#4ade80;--blue:#60a5fa;--violet:#a78bfa;
  --mono:ui-monospace,"SF Mono","Cascadia Mono",Consolas,"Roboto Mono",monospace;
  --sans:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
}
*{box-sizing:border-box}
html,body{margin:0;background:var(--bg);color:var(--txt);font-family:var(--sans);font-size:14px}
body{background-image:linear-gradient(rgba(45,212,191,.025) 1px,transparent 1px),
  linear-gradient(90deg,rgba(45,212,191,.025) 1px,transparent 1px);background-size:32px 32px;min-height:100vh}
a{color:var(--teal);text-decoration:none}
button,input,select{font:inherit;color:var(--txt)}
.top{position:sticky;top:0;z-index:20;display:flex;align-items:center;gap:14px;padding:12px 20px;
  padding-top:max(12px,env(safe-area-inset-top));
  background:rgba(11,14,17,.92);backdrop-filter:blur(8px);border-bottom:1px solid var(--line);flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:12px;min-width:0}
.logo{width:28px;height:28px;border:1.5px solid var(--amber);display:grid;place-items:center;transform:rotate(45deg);flex:none}
.logo i{width:9px;height:9px;background:var(--amber);display:block}
.brand h1{margin:0;font-size:14px;letter-spacing:.18em;text-transform:uppercase;font-weight:600}
.brand .sub{font-family:var(--mono);font-size:11px;color:var(--dim);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ver{font-family:var(--mono);font-size:10px;color:var(--amber);border:1px solid rgba(245,165,36,.4);padding:2px 6px;letter-spacing:.08em}
.spacer{flex:1}
.chips{display:flex;gap:8px;flex-wrap:wrap}
.chip{display:flex;align-items:center;gap:7px;font-family:var(--mono);font-size:11px;color:var(--dim);
  border:1px solid var(--line);background:var(--bg2);padding:5px 9px;text-transform:uppercase;letter-spacing:.08em}
.dot{width:7px;height:7px;border-radius:50%;background:var(--mute)}
.dot.ok{background:var(--green);box-shadow:0 0 8px rgba(74,222,128,.6)}
.dot.err{background:var(--red);box-shadow:0 0 8px rgba(242,109,109,.6)}
.dot.off{background:var(--mute)}
.tabs{display:flex;gap:2px}
.tab{background:transparent;border:1px solid transparent;border-bottom:2px solid transparent;color:var(--dim);
  padding:7px 12px;cursor:pointer;font-size:12px;letter-spacing:.12em;text-transform:uppercase}
.tab:hover{color:var(--txt)}
.tab.on{color:var(--amber);border-bottom-color:var(--amber)}
main{padding:18px 20px 40px;max-width:1500px;margin:0 auto}
.view{display:none}.view.on{display:block}
.grid{display:grid;gap:14px}
.kpis{grid-template-columns:repeat(auto-fill,minmax(170px,1fr))}
.panel{background:var(--panel);border:1px solid var(--line);position:relative}
.panel::before{content:"";position:absolute;left:-1px;top:-1px;width:10px;height:10px;border-left:2px solid var(--amber);border-top:2px solid var(--amber)}
.ph{display:flex;align-items:center;gap:10px;padding:10px 14px;border-bottom:1px solid var(--line);
  font-size:11px;letter-spacing:.16em;text-transform:uppercase;color:var(--dim)}
.ph b{color:var(--txt);font-weight:600}
.ph .r{margin-left:auto;font-family:var(--mono);letter-spacing:.04em;text-transform:none}
.pb{padding:14px}
.kpi{padding:12px 14px}
.kpi .l{font-size:10.5px;letter-spacing:.16em;text-transform:uppercase;color:var(--dim);display:flex;align-items:center;gap:7px}
.kpi .l i{width:8px;height:8px;display:inline-block}
.kpi .v{font-family:var(--mono);font-size:26px;margin-top:6px;white-space:nowrap}
.kpi .v small{font-size:13px;color:var(--dim);margin-left:4px}
.kpi .s{font-family:var(--mono);font-size:11px;color:var(--dim);margin-top:4px;min-height:14px}
.main2{grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);margin-top:14px}
.cols3{grid-template-columns:repeat(auto-fit,minmax(300px,1fr));margin-top:14px}
@media (max-width:900px){.main2{grid-template-columns:1fr}}
.kv{display:grid;grid-template-columns:auto 1fr;gap:6px 14px;font-size:12.5px;align-items:baseline}
.kv dt{color:var(--dim)}
.kv dd{margin:0;font-family:var(--mono);text-align:right;white-space:nowrap}
.tbl{width:100%;border-collapse:collapse;font-size:12.5px}
.tbl th{font-size:10px;letter-spacing:.14em;text-transform:uppercase;color:var(--mute);font-weight:500;text-align:right;padding:6px 8px;border-bottom:1px solid var(--line)}
.tbl th:first-child,.tbl td:first-child{text-align:left}
.tbl td{padding:7px 8px;border-bottom:1px solid rgba(38,49,59,.6);font-family:var(--mono);text-align:right;white-space:nowrap}
.tbl td.t{font-family:var(--sans);color:var(--dim);text-align:left}
.bar{height:4px;background:var(--bg2);margin-top:4px;position:relative;overflow:hidden}
.bar i{position:absolute;left:0;top:0;bottom:0;background:var(--amber)}
.badge{font-family:var(--mono);font-size:11px;padding:2px 7px;border:1px solid var(--line2);color:var(--dim)}
.badge.ok{color:var(--green);border-color:rgba(74,222,128,.35)}
.badge.warn{color:var(--amber);border-color:rgba(245,165,36,.4)}
.badge.err{color:var(--red);border-color:rgba(242,109,109,.4)}
.chartwrap{position:relative;height:300px}
canvas{display:block;width:100%;height:100%}
.rng{display:flex;gap:4px;margin-left:auto}
.rng button,.btn{background:var(--bg2);border:1px solid var(--line2);color:var(--dim);padding:5px 10px;cursor:pointer;
  font-family:var(--mono);font-size:11px;letter-spacing:.06em}
.rng button.on{color:var(--amber);border-color:var(--amber)}
.btn:hover,.rng button:hover{color:var(--txt);border-color:var(--dim)}
.btn.pri{color:#111;background:var(--amber);border-color:var(--amber);font-weight:600}
.btn.pri:hover{background:var(--amber2)}
.legend{display:flex;gap:14px;flex-wrap:wrap;font-family:var(--mono);font-size:11px;color:var(--dim);padding:0 14px 10px}
.legend i{display:inline-block;width:12px;height:3px;margin-right:6px;vertical-align:middle}
.lgsw span{cursor:pointer;user-select:none;padding:2px 6px;border:1px solid transparent;transition:opacity .15s}
.lgsw span:hover{border-color:var(--line2)}
.lgsw span.off{opacity:.35;text-decoration:line-through}
.tip{position:absolute;pointer-events:none;background:rgba(11,14,17,.95);border:1px solid var(--line2);padding:8px 10px;
  font-family:var(--mono);font-size:11px;display:none;white-space:nowrap;z-index:5}
.form{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px 16px}
.f label{display:block;font-size:10.5px;letter-spacing:.14em;text-transform:uppercase;color:var(--dim);margin-bottom:5px}
.f input[type=text],.f input[type=number],.f input[type=password]{width:100%;background:var(--bg2);border:1px solid var(--line2);
  padding:8px 10px;font-family:var(--mono);font-size:13px;outline:none}
.f input:focus{border-color:var(--teal)}
.f .h{font-size:11px;color:var(--mute);margin-top:4px}
.chk{display:flex;align-items:center;gap:8px;font-size:13px;cursor:pointer;margin-top:22px}
.chk input{accent-color:var(--amber);width:16px;height:16px}
.acts{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:16px}
.msg{font-family:var(--mono);font-size:12px;color:var(--dim)}
.msg.ok{color:var(--green)}.msg.err{color:var(--red)}
.log{font-family:var(--mono);font-size:11.5px;color:var(--dim);max-height:260px;overflow:auto;white-space:pre-wrap;line-height:1.55}
.search{background:var(--bg2);border:1px solid var(--line2);padding:6px 10px;font-family:var(--mono);font-size:12px;width:220px;outline:none}
.topic{color:var(--teal);font-size:11.5px}
.empty{color:var(--mute);font-family:var(--mono);font-size:12px;padding:6px 0}
.banner{border:1px solid rgba(242,109,109,.4);background:rgba(242,109,109,.07);color:var(--red);padding:10px 14px;
  font-family:var(--mono);font-size:12px;margin-bottom:14px;display:none}
.kpis{grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}
.gauge{display:grid;place-items:center;padding:8px 0}
.ring{position:relative;width:220px;height:220px}
.ring svg{width:220px;height:220px;transform:rotate(-90deg)}
.ring .c{position:absolute;inset:0;display:grid;place-items:center;text-align:center}
.ring .c b{font-family:var(--mono);font-size:44px;font-weight:500}
.ring .c span{display:block;font-size:11px;color:var(--dim);letter-spacing:.16em;text-transform:uppercase}
.state{font-family:var(--mono);text-align:center;font-size:15px;color:var(--teal);margin-top:6px}
.hint{font-size:12px;color:var(--mute);line-height:1.55;margin:10px 0 0}
.wrap{overflow-x:auto}
select{background:var(--bg2);border:1px solid var(--line2);padding:8px 10px;font-family:var(--mono);font-size:13px;width:100%}
.main2>.panel,.grid>.panel{min-width:0}
input[type=checkbox]{accent-color:var(--amber);width:16px;height:16px}
tr.old td{opacity:.4}
.set{margin-bottom:14px}
@media (max-width:600px){main{padding:12px 10px 30px}.top{padding-left:10px;padding-right:10px}.kpi .v{font-size:21px}.ph{flex-wrap:wrap}.rng button{padding:5px 7px}.tabs{width:100%;justify-content:space-between}.tab{padding:7px 3px;font-size:10.5px;letter-spacing:.06em}.hide-s{display:none}}
.tbl tr.mqoff td{opacity:.45}
</style>
</head>
<body>
<div class="top">
  <div class="brand"><div class="logo"><i></i></div><div><h1>Huawei Wallbox</h1><div class="sub" id="sub">&nbsp;</div></div><span class="ver">V__VERSION__</span></div>
  <nav class="tabs">
    <button class="tab on" data-v="ueber">Übersicht</button><button class="tab" data-v="werte">Werte</button>
    <button class="tab" data-v="einst">Einstellungen</button><button class="tab" data-v="diag">Diagnose</button>
  </nav>
  <div class="spacer"></div>
  <div class="chips">
    <div class="chip"><span class="dot" id="d_mb"></span>Modbus</div>
    <div class="chip"><span class="dot" id="d_oc"></span>OCPP</div>
    <div class="chip"><span class="dot" id="d_mq"></span>MQTT</div>
  </div>
</div>
<main>
<div class="banner" id="banner"></div>

<section class="view on" id="v_ueber">
  <div class="grid kpis" id="kpis"></div>
  <div class="grid main2">
    <div class="panel"><div class="ph"><b>Ladevorgang</b><span class="r" id="maxkw"></span></div><div class="pb">
      <div class="gauge"><div class="ring"><svg viewBox="0 0 150 150"><circle cx="75" cy="75" r="64" fill="none" stroke="#26313b" stroke-width="9"/><circle id="arc" cx="75" cy="75" r="64" fill="none" stroke="#2dd4bf" stroke-width="9" stroke-dasharray="0 403"/></svg><div class="c"><div><b id="g_kw">–</b><span>kW</span></div></div></div></div>
      <div class="state" id="g_st">–</div>
    </div></div>
    <div class="panel"><div class="ph"><b>Phasen</b></div><div class="pb wrap">
      <table class="tbl"><thead><tr><th>Phase</th><th>Spannung</th><th>Strom</th></tr></thead><tbody id="phasen"></tbody></table>
      <dl class="kv" id="info" style="margin-top:14px"></dl>
    </div></div>
  </div>
  <div class="panel" style="margin-top:14px"><div class="ph"><b>Ladeleistung</b><div class="rng" id="rng">
      <button data-h="1">1h</button><button data-h="6">6h</button><button data-h="12">12h</button><button data-h="24" class="on">24h</button><button data-h="48">48h</button><button data-h="72">72h</button></div></div>
    <div class="pb"><div class="chartwrap"><canvas id="chart"></canvas></div></div></div>
</section>

<section class="view" id="v_werte">
  <div class="panel"><div class="ph"><b>Alle Werte</b><span class="r"><input class="search" id="q" placeholder="suchen"></span></div>
    <div class="pb wrap"><label class="hint"><input type="checkbox" id="leer"> auch Werte ohne Daten zeigen</label>
    <table class="tbl" style="margin-top:8px"><thead><tr><th>Wert</th><th>Stand</th><th>MQTT-Topic</th><th class="hide-s">Quelle</th><th>Senden</th></tr></thead><tbody id="alle"></tbody></table></div></div>
</section>

<section class="view" id="v_einst">
  <div class="panel set"><div class="ph"><b>Wallbox · Modbus TCP</b></div><div class="pb"><div class="form">
    <div class="f"><label>IP-Adresse</label><input type="text" id="wallbox.host" placeholder="192.168.200.x"><div class="h">Wallbox, EMMA oder Dongle. Leer = Modbus aus.</div></div>
    <div class="f"><label>Port</label><input type="number" id="wallbox.port"></div>
    <div class="f"><label>Profil</label><select id="wallbox.profil"><option value="auto">automatisch erkennen</option><option value="smarthems">SmartHEMS / EMMA (30000er)</option><option value="direkt">Direkt (4096er, unbestätigt)</option></select></div>
    <div class="f"><label>Unit-ID Ladestation</label><input type="number" id="wallbox.unit_station"><div class="h">-1 = automatisch</div></div>
    <div class="f"><label>Unit-ID Ladeanschluss</label><input type="number" id="wallbox.unit_stecker"><div class="h">-1 = automatisch</div></div>
    <div class="f"><label>Abfrage alle (s)</label><input type="number" id="wallbox.intervall_s"></div>
    <div class="f"><label>Timeout (s)</label><input type="number" id="wallbox.timeout_s"></div>
    <div class="f"><label>Max. Leistung (kW)</label><input type="text" id="wallbox.max_kw"><div class="h">nur für die Anzeige</div></div>
  </div></div></div>
  <div class="panel set"><div class="ph"><b>OCPP 1.6 (Wallbox meldet sich selbst)</b></div><div class="pb"><div class="form">
    <label class="chk"><input type="checkbox" id="ocpp.aktiv"> OCPP-Empfang aktiv</label>
    <div class="f"><label>Port</label><input type="number" id="ocpp.port"></div>
    <div class="f"><label>Nur diese IP zulassen</label><input type="text" id="ocpp.erlaubte_ip"><div class="h">IP der Wallbox (empfohlen)</div></div>
    <div class="f"><label>Messwerte alle (s)</label><input type="number" id="ocpp.intervall_s"></div>
    <label class="chk"><input type="checkbox" id="ocpp.freigeben"> Ladungen/Karten freigeben</label>
    <label class="chk"><input type="checkbox" id="ocpp.messwerte_einstellen"> Messwert-Versand in der Wallbox einstellen</label>
  </div><p class="hint">Server-Adresse in der Wallbox: <span class="topic" id="ocurl"></span><br>Ohne „freigeben“ lehnt das Programm Ladeanfragen ab, die die Wallbox hier nachfragt.</p></div></div>
  <div class="panel set"><div class="ph"><b>MQTT</b></div><div class="pb"><div class="form">
    <label class="chk"><input type="checkbox" id="mqtt.aktiv"> MQTT aktiv</label>
    <div class="f"><label>Broker</label><input type="text" id="mqtt.host"></div>
    <div class="f"><label>Port</label><input type="number" id="mqtt.port"></div>
    <div class="f"><label>Benutzer</label><input type="text" id="mqtt.benutzer" autocomplete="off"></div>
    <div class="f"><label>Passwort</label><input type="password" id="mqtt.passwort" autocomplete="new-password"><div class="h" id="pwh"></div></div>
    <div class="f"><label>Basis-Topic</label><input type="text" id="mqtt.basis_topic"></div>
    <div class="f"><label>Client-ID</label><input type="text" id="mqtt.client_id"></div>
    <label class="chk"><input type="checkbox" id="mqtt.retain"> Retain</label>
    <label class="chk"><input type="checkbox" id="mqtt.nur_aenderungen"> nur Änderungen senden</label>
    <div class="f"><label>spätestens erneut (s)</label><input type="number" id="mqtt.erzwingen_s"></div>
  </div></div></div>
  <div class="panel set"><div class="ph"><b>Webseite</b></div><div class="pb"><div class="form">
    <div class="f"><label>Port</label><input type="number" id="web.port"><div class="h">wirkt nach Neustart</div></div></div>
    <div class="acts"><button class="btn pri" id="save">Speichern</button><span class="msg" id="smsg"></span></div></div></div>
</section>

<section class="view" id="v_diag">
  <div class="panel set"><div class="ph"><b>Diagnose</b></div><div class="pb">
    <p class="hint" style="margin-top:0">Fragt alle bekannten Register bei mehreren Unit-IDs ab (nur lesend, kann eine Minute dauern) und speichert das Ergebnis als Textdatei. Sie enthält auch die Seriennummer.</p>
    <div class="acts"><a class="btn" href="api/diagnose.txt" download>Diagnosebericht erstellen</a></div></div></div>
  <div class="panel"><div class="ph"><b>Protokoll</b></div><div class="pb"><div class="log" id="log"></div></div></div>
</section>
</main>
<script>
'use strict';
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let D=null,H=[],hours=24,view='ueber',cfg=null;
const fmt=(v,u)=>{if(v===null||v===undefined)return '–';if(v===true)return 'ja';if(v===false)return 'nein';
  if(typeof v==='number'){const d=u==='kW'?2:u==='kWh'?2:(u==='V'||u==='A'||u==='°C')?1:Number.isInteger(v)?0:2;return v.toFixed(d).replace('.',',')}return String(v)};
const W=k=>D.werte.find(r=>r.key===k);
const val=k=>{const r=W(k);return !r||r.alt?null:r.wert};
const txt=(k)=>{const r=W(k),v=val(k);return fmt(v,r.einheit)+(v!==null&&r.einheit?' '+r.einheit:'')};

function kpi(label,key,color){const r=W(key),v=val(key);
  return `<div class="panel kpi"><div class="l"><i style="background:${color}"></i>${label}</div><div class="v">${esc(fmt(v,r.einheit))}<small>${v===null?'':esc(r.einheit)}</small></div></div>`}
function dot(id,on,ok){$(id).className='dot '+(!on?'off':ok?'ok':'err')}

function render(){
  const s=D.status,o=D.ocpp,m=D.mqtt;
  dot('d_mb',!!(cfg&&cfg.wallbox.host),s.verbunden);dot('d_oc',o.aktiv,o.verbunden);dot('d_mq',!!(cfg&&cfg.mqtt.aktiv),m.verbunden);
  const err=[];
  if(!D.eingerichtet)err.push('Noch nicht eingerichtet: unter Einstellungen die IP-Adresse eintragen oder OCPP aktivieren.');
  if(s.fehler)err.push('Modbus: '+s.fehler); if(o.fehler)err.push('OCPP: '+o.fehler); if(m.fehler)err.push('MQTT: '+m.fehler);
  $('banner').style.display=err.length?'block':'none';$('banner').textContent=err.join('  ·  ');
  $('sub').textContent=[val('modell'),s.profil&&('Profil '+s.profil)].filter(Boolean).join(' · ')||'11 kW Ladestation';
  $('kpis').innerHTML=kpi('Ladeleistung','leistung_kw','#2dd4bf')+kpi('Diese Ladung','energie_sitzung_kwh','#f5a524')+
    kpi('Heute','energie_heute_kwh','#60a5fa')+kpi('Zähler gesamt','energie_gesamt_kwh','#a78bfa')+kpi('Temperatur','temperatur','#f26d6d');
  const p=val('leistung_kw');$('g_kw').textContent=fmt(p,'kW');
  $('arc').setAttribute('stroke-dasharray',(Math.max(0,Math.min(1,(p||0)/D.max_kw))*402).toFixed(1)+' 403');
  $('g_st').textContent=val('status')||'keine Daten';$('maxkw').textContent='max. '+fmt(D.max_kw,'kW')+' kW';
  $('phasen').innerHTML=[1,2,3].map(i=>`<tr><td class="t">L${i}</td><td>${esc(txt('spannung_l'+i))}</td><td>${esc(txt('strom_l'+i))}</td></tr>`).join('');
  const inf=['fahrzeug_verbunden','wartegrund','arbeitsmodus','max_strom_a','dynamische_grenze_kw','verriegelung','wlan_dbm','software'];
  $('info').innerHTML=inf.filter(k=>val(k)!==null).map(k=>`<dt>${esc(W(k).name)}</dt><dd>${esc(txt(k))}</dd>`).join('');
  if(view==='werte')renderAll();
}
function renderAll(){
  const q=$('q').value.toLowerCase(),all=$('leer').checked;
  $('alle').innerHTML=D.werte.filter(r=>(all||r.wert!==null)&&(r.name+' '+r.topic).toLowerCase().includes(q)).map(r=>
   `<tr class="${r.alt?'old':''} ${r.mqtt?'':'mqoff'}"><td class="t">${esc(r.name)}</td><td>${esc(fmt(r.wert,r.einheit))} ${r.wert===null?'':esc(r.einheit)}</td><td class="topic">${esc(D.basis+'/'+r.topic)}</td><td class="hide-s">${esc(r.quelle)}</td><td><input type="checkbox" data-k="${r.key}" ${r.mqtt?'checked':''}></td></tr>`).join('')
   ||'<tr><td colspan="5" class="t">Noch keine Werte.</td></tr>';
}
$('alle').addEventListener('change',async e=>{const k=e.target.dataset.k;if(!k)return;
  const off=new Set(D.werte.filter(r=>!r.mqtt).map(r=>r.key));e.target.checked?off.delete(k):off.add(k);
  W(k).mqtt=e.target.checked;await post({mqtt:{ausgeschlossen:[...off]}});renderAll()});
$('q').oninput=renderAll;$('leer').onchange=renderAll;

async function get(u){const r=await fetch(u);return r.json()}
async function post(body){try{const r=await fetch('api/config',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});return await r.json()}catch(e){return{ok:false,fehler:'Keine Verbindung'}}}
async function loadCfg(){cfg=await get('api/config');
  for(const [sec,o] of Object.entries(cfg))for(const [k,v] of Object.entries(o)){const el=$(sec+'.'+k);if(!el)continue;el.type==='checkbox'?el.checked=v:el.value=v}
  $('pwh').textContent=cfg.mqtt.passwort_gesetzt?'gespeichert – leer lassen = unverändert':'';
  $('ocurl').textContent='ws://'+location.hostname+':'+cfg.ocpp.port+'/'}
$('save').onclick=async()=>{const body={};
  document.querySelectorAll('#v_einst [id*="."]').forEach(el=>{const[s,k]=el.id.split('.');(body[s]=body[s]||{})[k]=el.type==='checkbox'?el.checked:el.value});
  const r=await post(body);$('smsg').className='msg '+(r.ok?'ok':'err');$('smsg').textContent=r.ok?'Gespeichert':r.fehler;if(r.ok)loadCfg()};

function draw(){
  const c=$('chart'),w=c.clientWidth,h=c.clientHeight,r=devicePixelRatio||1;if(!w)return;c.width=w*r;c.height=h*r;
  const g=c.getContext('2d');g.scale(r,r);const L=44,B=22,T=8,now=Date.now()/1000,t0=now-hours*3600;
  const pts=H.filter(p=>p[0]>=t0),max=Math.max((D&&D.max_kw)||11,...pts.map(p=>p[1]));
  const X=t=>L+(t-t0)/(now-t0)*(w-L-6),Y=v=>T+(1-v/max)*(h-T-B);
  g.font='10px monospace';g.strokeStyle='#26313b';g.fillStyle='#8796a3';g.lineWidth=1;
  for(let i=0;i<=4;i++){const v=max*i/4,y=Y(v);g.beginPath();g.moveTo(L,y);g.lineTo(w-6,y);g.stroke();g.fillText(v.toFixed(1),8,y+3)}
  const n=w<500?3:6;for(let i=0;i<=n;i++){const t=t0+(now-t0)*i/n,d=new Date(t*1000);g.textAlign=i===0?'left':i===n?'right':'center';
    g.fillText(d.toLocaleTimeString('de-DE',{hour:'2-digit',minute:'2-digit'}),X(t),h-6)}
  g.textAlign='left';if(!pts.length){g.fillText('Noch keine Verlaufsdaten',L+12,h/2);return}
  let seg=[];const flush=()=>{if(!seg.length)return;g.beginPath();seg.forEach((p,i)=>i?g.lineTo(X(p[0]),Y(p[1])):g.moveTo(X(p[0]),Y(p[1])));
    g.strokeStyle='#2dd4bf';g.lineWidth=2;g.stroke();g.lineTo(X(seg[seg.length-1][0]),Y(0));g.lineTo(X(seg[0][0]),Y(0));g.fillStyle='rgba(45,212,191,.12)';g.fill();seg=[]};
  for(const p of pts){if(seg.length&&p[0]-seg[seg.length-1][0]>180)flush();seg.push(p)}flush();
}
$('rng').onclick=e=>{const h=+e.target.dataset.h;if(!h)return;hours=h;document.querySelectorAll('#rng button').forEach(b=>b.classList.toggle('on',b===e.target));draw()};
document.querySelectorAll('.tab').forEach(b=>b.onclick=()=>{view=b.dataset.v;
  document.querySelectorAll('.tab').forEach(x=>x.classList.toggle('on',x===b));
  document.querySelectorAll('.view').forEach(x=>x.classList.toggle('on',x.id==='v_'+view));
  if(view==='einst')loadCfg();tick();draw()});
addEventListener('resize',draw);
let n=0;
async function tick(){try{D=await get('api/werte');if(n%5===0){H=await get('api/verlauf');if(view!=='einst')cfg=await get('api/config')}n++;render();draw();
  if(view==='diag')$('log').textContent=(await get('api/protokoll')).slice().reverse().join('\n')}
  catch(e){$('banner').style.display='block';$('banner').textContent='Keine Verbindung zum Programm'}}
loadCfg().then(tick);setInterval(tick,3000);
</script>
</body>
</html>
"""
