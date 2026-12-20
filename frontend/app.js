const $ = s => document.querySelector(s);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const groups = [
  {id:'practice-1', name:'Practice 1', title:'Image & Color Processing', desc:'Explore color conversion, image transforms and JPEG encoding.', icon:'image'},
  {id:'practice-2', name:'Practice 2', title:'Video Encoding & Codecs', desc:'Convert video codecs and generate adaptive encoding ladders.', icon:'video'},
  {id:'seminar-2', name:'Seminar 2', title:'FFmpeg Pipelines', desc:'Inspect streams and run video processing pipelines.', icon:'layers'}
];
const paths = {
  'practice-1':['/color/rgb-to-yuv','/image/resize','/image/chroma','/jpeg/encode','/battle'],
  'practice-2':['/video/convert','/video/encoding-ladder','/video/hls'],
  'seminar-2':['/video/big-buck-bunny/resize','/video/chroma-subsampling','/video/macroblocks-motion-vectors','/video/yuv-histogram','/video/gop-explorer','/video/info','/video/tracks','/video/big-buck-bunny/multitrack']
};
const icons = {
  home:'<path d="M3 10 12 3l9 7v11h-7v-7h-4v7H3z"/>',
  image:'<rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="8" cy="9" r="1.5"/><path d="m4 18 6-6 4 4 3-3 4 5"/>',
  video:'<rect x="3" y="5" width="14" height="14" rx="3"/><path d="m17 10 4-3v10l-4-3z"/>',
  chart:'<path d="M4 20V4m0 16h17M8 16v-5m5 5V7m5 9V4"/>',
  layers:'<path d="m3 8 9-5 9 5-9 5zM3 12l9 5 9-5M3 16l9 5 9-5"/>',
  upload:'<path d="M12 16V4m-5 5 5-5 5 5M4 16v4h16v-4"/>'
};
const icon = name => '<svg viewBox="0 0 24 24" aria-hidden="true">'+icons[name]+'</svg>';
let base = localStorage.getItem('monster-api-base') || 'http://localhost:8000';
let spec = null, selected = '', file = null, urls = [], requestId = 0;
let activePlayer = null;
function disposePlayer(){if(activePlayer){activePlayer.destroy();activePlayer=null;}}
const objectURL = blob => {const u=URL.createObjectURL(blob); urls.push(u); return u;};
function clearURLs(){urls.forEach(URL.revokeObjectURL); urls=[];}
function resolve(s){return s && s.$ref ? resolve(s.$ref.split('/').slice(1).reduce((a,k)=>a?.[k],spec)) : (s || {});}
function fieldSchema(s){
  const resolved=resolve(s);
  const variant=resolved.anyOf?.map(resolve).find(x=>x.type!=='null');
  return variant?{...resolved,...variant}:resolved;
}
function nav(active){
  $('#nav').innerHTML = [['home','Overview','home',''],...groups.map(g=>[g.id,g.name,g.icon,g.title])].map(([id,name,ic,sub])=>
    `<a href="#${id}" class="nav-item ${active===id?'active':''}">${icon(ic)}<span>${esc(name)}${sub?'<small>'+esc(sub)+'</small>':''}</span></a>`).join('');
}
function setStatus(online, text){
  $('#status').className='status '+(online?'online':'offline');
  $('#status').textContent=text;
  $('#dot').className='dot '+(online?'online':'offline');
}
async function connect(){
  const id=++requestId;
  $('#server-label').textContent=base.replace(/^https?:\/\//,'');
  $('#status').textContent='Connecting'; $('#status').className='status';
  try{
    const r=await fetch(base+'/openapi.json',{signal:AbortSignal.timeout(8000)});
    if(!r.ok) throw Error('HTTP '+r.status);
    const data=await r.json(); if(id!==requestId)return;
    spec=data; setStatus(true,'● API online');
  }catch(e){if(id!==requestId)return; spec=null; setStatus(false,'● API offline');}
  render();
}
function render(){
  disposePlayer();
  clearURLs(); file=null;
  const route=location.hash.slice(1)||'home';
  const [section,...rest]=route.split('/');
  const group=groups.find(g=>g.id===section);
  nav(group?group.id:'home');
  $('#crumb').textContent=group?group.name:'Overview';
  if(!group){
    const count=groups.reduce((n,g)=>n+paths[g.id].length,0);
    $('#content').innerHTML=`<section class="hero"><div class="eyebrow">Media engineering workspace</div><h1>Monster API</h1><p>Explore, process and inspect images and video from one technical workbench. Choose a workspace to configure a request and inspect its output.</p><span class="badge">● FastAPI workbench</span></section>
    <div class="stats"><div class="card stat"><span>Workspaces</span><strong>${groups.length}</strong></div><div class="card stat"><span>Endpoints</span><strong>${count}</strong></div><div class="card stat"><span>Transport</span><strong>HTTP</strong></div><div class="card stat"><span>Connection</span><strong style="font-size:19px">${spec?'Online':'Offline'}</strong></div></div>
    <div class="section-head"><h2>Workspaces</h2><span class="path">SELECT A SECTION</span></div>
    <div class="cards">${groups.map(g=>`<a class="card section-card" href="#${g.id}"><div class="section-icon">${icon(g.icon)}</div><div class="eyebrow">${g.name}</div><h3>${g.title}</h3><p>${g.desc}</p><div class="card-foot"><span>${paths[g.id].length} endpoints</span><span>Open →</span></div></a>`).join('')}</div>
    ${!spec?'<div class="banner">Backend unavailable. Start the API and check the connection settings.</div>':''}`;
    return;
  }
  const available=paths[group.id];
  const requested=decodeURIComponent(rest.join('/'));
  selected=available.includes(requested)?requested:available[0];
  const op=spec?.paths?.[selected]?.post;
  $('#content').innerHTML=`<div class="eyebrow">${group.name} workspace</div><h1>${group.title}</h1><p>${group.desc}</p>
  <div class="workspace"><div><div class="nav-label">ENDPOINTS</div><div class="endpoint-list">${available.map(p=>{
    const title=spec?.paths?.[p]?.post?.summary || p.split('/').pop().replaceAll('-',' ');
    return `<a class="endpoint ${p===selected?'active':''}" href="#${group.id}/${p}"><b>${esc(title)}</b><small><span class="method">POST</span>${esc(p)}</small></a>`;
  }).join('')}</div></div><section class="panel" id="work-panel"></section></div>`;
  if(!op){$('#work-panel').innerHTML='<div class="banner">Endpoint schema unavailable. Check the backend connection.</div>';return;}
  formFor(op);
}
function formFor(op){
  const body=op.requestBody?.content || {};
  const mime=Object.keys(body)[0];
  const schema=resolve(body[mime]?.schema);
  const fields=[
    ...(op.parameters||[]).filter(p=>p.in==='query').map(p=>({...p, location:'query', schema:resolve(p.schema)})),
    ...Object.entries(schema.properties||{}).map(([name,s])=>({name,location:'body',schema:resolve(s),required:(schema.required||[]).includes(name)}))
  ];
  const panel=$('#work-panel');
  panel.innerHTML=`<div class="description"><div class="eyebrow">Request builder</div><h2>${esc(op.summary)}</h2><div class="path"><span class="method">POST</span>${esc(selected)}</div><p style="margin-top:10px">${esc(op.description||op.summary)}</p></div><form id="request-form"></form><div id="output"></div>`;
  const form=$('#request-form');
  fields.forEach((f,i)=>{
    const s=fieldSchema(f.schema), id='field-'+i;
    if(s.format==='binary'){
      const accept=selected.startsWith('/image')||selected==='/battle'||selected==='/jpeg/encode'?'image/*':'video/*';
      const wrap=document.createElement('div');
      wrap.innerHTML=`<div class="field-label">Source file · required</div><input hidden type="file" id="${id}" accept="${accept}"><button type="button" class="drop">${icon('upload')}<strong>Drop a file here</strong><span>or <b>browse files</b> · ${accept==='image/*'?'Image':'Video'}</span></button><div class="preview"></div>`;
      form.append(wrap);
      const input=wrap.querySelector('input'), drop=wrap.querySelector('button'), preview=wrap.querySelector('.preview');
      const choose=chosen=>{
        file=chosen||null; preview.replaceChildren();
        if(!file)return;
        const media=document.createElement(file.type.startsWith('image/')?'img':'video');
        media.src=objectURL(file); if(media.tagName==='VIDEO')media.controls=true;
        preview.append(media);
        const row=document.createElement('div');row.className='file-info';
        row.innerHTML=`<span class="path">${esc(file.name)} · ${(file.size/1048576).toFixed(2)} MB</span><button type="button" class="secondary">Remove</button>`;
        row.querySelector('button').onclick=()=>{input.value='';choose(null);};preview.append(row);
      };
      drop.onclick=()=>input.click(); input.onchange=()=>choose(input.files[0]);
      ['dragenter','dragover'].forEach(e=>drop.addEventListener(e,ev=>{ev.preventDefault();drop.classList.add('drag');}));
      ['dragleave','drop'].forEach(e=>drop.addEventListener(e,ev=>{ev.preventDefault();drop.classList.remove('drag');}));
      drop.ondrop=e=>choose(e.dataTransfer.files[0]);
      f.file=true; return;
    }
    const label=document.createElement('label');label.className='field';
    const options=s.enum || s.anyOf?.map(resolve).find(x=>x.enum)?.enum;
    const numeric=['integer','number'].includes(s.type);
    label.innerHTML=`<span class="field-label">${esc(f.name)} ${f.required?'· required':'· optional'}</span>`+
      (options?`<select id="${id}">${!f.required?'<option value="">Default</option>':''}${options.map(v=>`<option value="${esc(v)}">${esc(v)}</option>`).join('')}</select>`:
      `<input id="${id}" type="${numeric?'number':'text'}" ${numeric?'step="'+(s.type==='integer'?'1':'any')+'"':''} ${s.minimum!=null?'min="'+s.minimum+'"':''} ${s.maximum!=null?'max="'+s.maximum+'"':''} ${s.exclusiveMinimum!=null?'min="'+(s.exclusiveMinimum+(s.type==='integer'?1:0.000001))+'"':''}>`)+
      `<small>${esc(f.description||s.description||'')}${s.minimum!=null?' · min '+s.minimum:''}${s.maximum!=null?' · max '+s.maximum:''}</small>`;
    form.append(label);
    const input=label.querySelector('input,select');
    input.required=!!f.required;
    if(s.default!=null)input.value=s.default;
    if(selected==='/color/rgb-to-yuv')input.value=128;
  });
  form.insertAdjacentHTML('beforeend','<button class="primary submit" type="submit">Run request →</button>');
  form.onsubmit=async e=>{
    e.preventDefault();
    const out=$('#output'), button=form.querySelector('button[type=submit]');
    const query=new URLSearchParams(), fd=new FormData(), json={};
    for(let i=0;i<fields.length;i++){
      const f=fields[i];
      if(f.file){if(!file){out.innerHTML='<div class="banner">Select a source file first.</div>';return;}fd.append(f.name,file);continue;}
      const val=$('#field-'+i).value;
      if(val==='')continue;
      if(f.location==='query')query.set(f.name,val);
      else if(mime==='application/json')json[f.name]=['integer','number'].includes(f.schema.type)?Number(val):val;
      else fd.append(f.name,val);
    }
    button.disabled=true;button.innerHTML='<span class="spinner"></span> Processing…';out.innerHTML='';
    try{
      const options={method:'POST'};
      if(mime==='application/json'){options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(json);}
      else if(mime)options.body=fd;
      const r=await fetch(base+selected+(query.size?'?'+query:''),options);
      if(!r.ok){const t=await r.text();let msg=t;try{msg=JSON.stringify(JSON.parse(t).detail,null,2);}catch{}throw Error('HTTP '+r.status+' · '+msg);}
      const type=r.headers.get('content-type')||'';
      out.innerHTML='<section class="result"><div class="eyebrow">Response · 200 OK</div><h2>Result</h2><div class="result-body"></div></section>';
      const dest=out.querySelector('.result-body');
      if(type.includes('json')){
        const data=await r.json();
        if(selected==='/video/hls')await renderPlayer(dest,data.playlist_url);
        else renderJSON(dest,data);
      }
      else{
        const blob=await r.blob(), url=objectURL(blob);
        if(type.startsWith('image/')||type.startsWith('video/')){
          const el=document.createElement(type.startsWith('image/')?'img':'video');el.src=url;if(el.tagName==='VIDEO')el.controls=true;dest.append(el);
        }
        const a=document.createElement('a');a.className='primary';a.href=url;
        const name=r.headers.get('content-disposition')?.match(/filename="?([^";]+)"?/i)?.[1];
        a.download=name||('result.'+(type.includes('png')?'png':type.includes('webm')?'webm':type.includes('zip')?'zip':'mp4'));
        a.textContent='Download result ↓';dest.append(a);
      }
    }catch(err){out.innerHTML='<div class="banner">'+esc(err.message||'Request failed')+'</div>';}
    finally{button.disabled=false;button.textContent='Run request →';}
  };
}
let hlsLoader;
function loadHls(){
  if(window.Hls)return Promise.resolve(window.Hls);
  if(!hlsLoader)hlsLoader=new Promise((resolve,reject)=>{
    const script=document.createElement('script');
    script.src='https://cdn.jsdelivr.net/npm/hls.js@1.6.13/dist/hls.min.js';
    script.onload=()=>resolve(window.Hls);
    script.onerror=()=>{hlsLoader=null;reject(Error('Could not load the HLS player library.'));};
    document.head.append(script);
  });
  return hlsLoader;
}
async function renderPlayer(dest,path){
  disposePlayer();
  dest.innerHTML='<video controls playsinline></video><label class="field">Playback quality<select class="quality-select"><option value="-1">Auto</option></select></label><p class="play-status">Loading stream…</p>';
  const video=dest.querySelector('video'), select=dest.querySelector('select'), status=dest.querySelector('.play-status');
  const source=base+path;
  if(video.canPlayType('application/vnd.apple.mpegurl')){
    // Prefer hls.js when available for manual level control.
  }
  try{
    const Hls=await loadHls();
    if(!dest.isConnected)return;
    if(!Hls?.isSupported())throw Error('HLS.js is unsupported in this browser.');
    const player=new Hls();activePlayer=player;
    player.loadSource(source);player.attachMedia(video);
    player.on(Hls.Events.MANIFEST_PARSED,()=>{
      player.levels.forEach((level,index)=>select.add(new Option(level.height+'p',index)));
      status.textContent='Ready · Auto';
    });
    select.onchange=()=>{player.currentLevel=Number(select.value);};
    player.on(Hls.Events.LEVEL_SWITCHED,(_,event)=>{
      status.textContent='Playing at '+(player.levels[event.level]?.height||'?')+'p'+(select.value==='-1'?' · Auto':'');
    });
    player.on(Hls.Events.ERROR,(_,event)=>{if(event.fatal)status.textContent='Playback failed. Generate a new stream or check the API connection.';});
  }catch(error){
    if(video.canPlayType('application/vnd.apple.mpegurl')){
      video.src=source;select.disabled=true;status.textContent='Native HLS · automatic quality';
    }else{status.textContent=error.message;select.disabled=true;}
  }
}
function renderJSON(dest,data){
  const labels={y:'Luma · Y',u:'Chroma · Cb',v:'Chroma · Cr',original_size_bytes:'Original size',encoded_size_bytes:'Encoded size',psnr_db:'PSNR',ssim:'SSIM',target_size_bytes:'Target size',container_format:'Container',duration_seconds:'Duration',size_bytes:'File size',bitrate_bps:'Bitrate',video_codec:'Video codec',audio_codec:'Audio codec',width:'Width',height:'Height',fps:'Frame rate',pixel_format:'Pixel format',profile:'Profile',track_count:'Track count',total_frames:'Frames',total_size_bytes:'Frame data',g:'GOP size',bf:'B-frames'};
  const format=(key,value)=>{
    if(value==null)return '—';
    if(key.endsWith('_bytes'))return (Number(value)/1024).toLocaleString(undefined,{maximumFractionDigits:2})+' KiB';
    if(key==='bitrate_bps')return (value/1000).toLocaleString()+' kbps';
    if(key==='duration_seconds')return value+' s';
    if(key==='fps')return value+' fps';
    if(key==='width'||key==='height')return value+' px';
    return typeof value==='number'?value.toLocaleString(undefined,{maximumFractionDigits:3}):String(value);
  };
  const cards=(obj,keys)=>'<div class="metric-grid">'+keys.filter(k=>obj?.[k]!=null).map(k=>
    `<div class="metric-tile"><span>${esc(labels[k]||k)}</span><strong>${esc(format(k,obj[k]))}</strong></div>`).join('')+'</div>';
  let html='';
  if(selected==='/color/rgb-to-yuv')html=cards(data,['y','u','v']);
  else if(selected==='/jpeg/encode')html=cards(data,['original_size_bytes','encoded_size_bytes','psnr_db']);
  else if(selected==='/battle'){
    html=cards(data,['target_size_bytes']);
    html+='<div class="table-wrap"><table class="metrics-table"><thead><tr><th>Codec</th><th>Size</th><th>PSNR (dB)</th><th>SSIM</th></tr></thead><tbody>'+
      ['jpeg','jpeg2000'].filter(k=>data[k]).map(k=>`<tr><th>${k==='jpeg'?'JPEG':'JPEG 2000'}</th><td>${esc(format('size_bytes',data[k].size_bytes))}</td><td>${esc(format('',data[k].psnr_db?.average))}</td><td>${esc(format('',data[k].ssim?.all))}</td></tr>`).join('')+'</tbody></table></div>';
    if(data.winner)html+='<p class="metric-note">PSNR winner · '+esc(data.winner.psnr)+' &nbsp; / &nbsp; SSIM winner · '+esc(data.winner.ssim)+'</p>';
  }else if(selected==='/video/info'){
    html=cards(data,['video_codec','width','height','duration_seconds','size_bytes','bitrate_bps','fps','audio_codec','container_format','pixel_format']);
  }else if(selected==='/video/tracks'){
    html=cards(data,['track_count'])+'<div class="table-wrap"><table class="metrics-table"><thead><tr><th>Stream</th><th>Type</th><th>Codec</th></tr></thead><tbody>'+
      (data.tracks||[]).map(t=>'<tr><th>'+esc(t.index)+'</th><td>'+esc(t.type)+'</td><td>'+esc(t.codec)+'</td></tr>').join('')+'</tbody></table></div>';
  }else if(selected==='/video/gop-explorer'){
    html=cards({...data,...data.summary},['g','bf','total_frames','total_size_bytes']);
    html+='<div class="table-wrap"><table class="metrics-table"><thead><tr><th>Frame type</th><th>Count</th><th>Average size (bytes)</th></tr></thead><tbody>'+
      ['I','P','B'].map(k=>'<tr><th>'+k+'</th><td>'+esc(data.summary?.counts?.[k]??0)+'</td><td>'+esc(format('',data.summary?.average_size_bytes?.[k]))+'</td></tr>').join('')+'</tbody></table></div>';
  }
  dest.innerHTML=html+'<details><summary>View raw JSON</summary><pre>'+esc(JSON.stringify(data,null,2))+'</pre></details>';
}
$('#settings').onclick=()=>{$('#base-url').value=base;$('#config').showModal();};
$('#cancel').onclick=()=>$('#config').close();
$('#config-form').onsubmit=e=>{
  e.preventDefault();
  const url=new URL($('#base-url').value);
  if(!['http:','https:'].includes(url.protocol))return;
  base=url.href.replace(/\/$/,'');localStorage.setItem('monster-api-base',base);$('#config').close();connect();
};
window.addEventListener('hashchange',render);
render();connect();
