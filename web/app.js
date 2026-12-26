
const $=id=>document.getElementById(id),fmt=n=>n.toLocaleString('en'),norm=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replaceAll('ı','i')
let items=[],countries=[],cities=[],geo=[],shown=[],mode='places',scope=null,current=0,pos=0,wall,lastMonth,timer,ready=false
let fav=new Set(JSON.parse(localStorage.getItem('atlas-favourites')||'[]'))
const map=L.map('map',{zoomControl:false,preferCanvas:true,minZoom:2,maxZoom:17,zoomSnap:.25,worldCopyJump:false,zoomAnimation:false,maxBounds:[[-85,-180],[85,180]]}).setView([15,0],2)
map.attributionControl.setPrefix('<a href="credits" target="_blank">Leaflet · Natural Earth · GeoNames</a>')
const pins=L.layerGroup().addTo(map),labels=L.layerGroup().addTo(map)
function add(p,tag,cls,t){let a=document.createElement(tag);a.className=cls||'';if(t)a.textContent=t;p.append(a);return a}
let librarySize=0
function coverage(){
 const n=shown.length, gps=shown.filter(p=>p.gps).length, manual=shown.filter(p=>p.manual).length
 const available=shown.filter(p=>p.estimate).length, active=geo.length-gps-manual
 const percent=v=>n?Math.round(v*100/n)+'%':''
 $('libraryTotal').textContent=fmt(librarySize)+' unique photos'
 $('selection').hidden=n===librarySize
 $('selection').textContent=fmt(n)+' match your filters'
 $('onMap').textContent=fmt(geo.length)+(n?' · '+percent(geo.length):'')
 $('offMap').textContent=fmt(n-geo.length)+(n?' · '+(100-Math.round(geo.length*100/n))+'%':'')
 $('gpsBar').style.width=(n?100*gps/n:0)+'%'
 $('manualBar').style.width=(n?100*manual/n:0)+'%'
 $('estimatedBar').style.width=(n?100*active/n:0)+'%'
 $('breakdown').textContent=fmt(gps)+' GPS · '+fmt(manual)+' manual · '+fmt(active)+' estimated'
 $('estimateOption').hidden=!available
 $('estimateLabel').textContent='Include '+fmt(available)+' estimate'+(available===1?'':'s')+' (≈)'
}
$('estimates').onchange=()=>show('places',true)
function markPin(node,count,estimates){
 node.classList.toggle('estimated',estimates>0)
 node.title=fmt(count)+' photos'+(estimates?' · '+fmt(estimates)+' estimated':'')+' · Open place'
}
function fit(a){if(a.length)map.fitBounds(a.map(x=>[x.lat,x.lon]),{paddingTopLeft:[64,185],paddingBottomRight:[65,95],maxZoom:12})}
function draw(){
 if(globeOn||!ready||mode!='places')return;
 labels.clearLayers();pins.clearLayers()
 let bounds=map.getBounds(),sz=map.getSize(),groups=[],occupied=[],zoom=map.getZoom()
 for(let p of geo){
  if(!bounds.contains([p.lat,p.lon]))continue
  let v=map.latLngToContainerPoint([p.lat,p.lon])
  let g=groups.find(g=>Math.abs(g.x-v.x)<84&&Math.abs(g.y-v.y)<86)
  if(g){g.a.push(p);continue}
  groups.push({a:[p],x:v.x,y:v.y})
 }
 for(let g of groups){
  let a=g.a,lead=a[0],node=document.createElement('button');node.className='pin'
  markPin(node,a.length,a.filter(p=>p.estimated).length)
  let img=add(node,'img');img.alt='Photo';let attempt=0;img.onerror=()=>{if(++attempt<Math.min(5,a.length))img.src='img/180/'+a[attempt].i};img.src='img/180/'+lead.i;add(node,'b','',fmt(a.length))
  L.DomEvent.disableClickPropagation(node);node.onclick=()=>{scope=a;show('area')}
  L.marker([lead.lat,lead.lon],{keyboard:false,icon:L.divIcon({className:'marker',html:node,iconSize:[70,70],iconAnchor:[35,74]})}).addTo(pins)
  occupied.push([g.x-40,g.y-80,80,89])
 }
 const top=document.querySelector('header').getBoundingClientRect().bottom+7
 const density=Number($('density').value),line=17
 const maxLabels=Math.max(24,Math.round(sz.x*sz.y*density/11000))
 let added=0
 function place(lat,lon,name,cls,offsets){
  let p=map.latLngToContainerPoint([lat,lon]),w=Math.round(name.length*(cls==='country'?8.9:7.1)+16)
  for(let offset of offsets){
   let [dx,dy]=offset(w),x=p.x+dx,y=p.y+dy
   if(x<4||x+w>sz.x-5||y<top||y+line>sz.y-18)continue
   if(occupied.some(([a,b,c,h])=>x<a+c+5&&x+w>a-5&&y<b+h+3&&y+line>b-3))continue
   let node=document.createElement('span');node.textContent=name
   L.marker([lat,lon],{interactive:false,keyboard:false,zIndexOffset:-5000,icon:L.divIcon({className:cls+(dx<-w*.75?' left':''),html:node,iconSize:[w,line],iconAnchor:[-dx,-dy]})}).addTo(labels)
   occupied.push([x,y,w,line]);added++;return
  }
 }
 if(zoom<=7)for(let [lat,lon,name,area] of countries){
  if(area*Math.pow(256*2**zoom/360,2)<4400||!bounds.contains([lat,lon]))continue
  place(lat,lon,name,'country',[w=>[-w/2,-8],w=>[-w/2,13],w=>[-w/2,-32]])
 }
 let threshold=zoom<3?1400000:zoom<4?500000:zoom<5?130000:zoom<6?50000:zoom<7?18000:zoom<8?6500:zoom<9?2500:0
 for(let [lat,lon,name,pop] of cities){
  if(pop<threshold/density||added>=maxLabels)break
  if(lat<bounds.getSouth()||lat>bounds.getNorth()||lon<bounds.getWest()||lon>bounds.getEast())continue
  place(lat,lon,name,pop>500000?'city major':'city',[w=>[-3,-8],w=>[-w+3,-8],w=>[-3,0],w=>[-w+3,0]])
 }
 $('total').textContent=fmt(groups.reduce((a,g)=>a+g.a.length,0))+' photos in view'
 $('empty').hidden=groups.length>0
 $('empty').textContent=geo.length?'No photos here. Use ⌖ to fit all places.':shown.length?'No GPS for these photos. Open Library to view them.':'No matches. Try clearing filters.'
}
map.on('moveend',draw);$('density').onchange=draw
const chosen=new Set(),tagNames=new Map()
function loadTags(){
 for(let p of items){
  p.tagIDs=[...new Set(p.tags.split(',').map(t=>t.trim()).filter(Boolean).map(t=>{
   let id=t.toLowerCase();if(!tagNames.has(id))tagNames.set(id,t);return id
  }))]
 }
}
function matchesContext(p,terms,y){
 const src=$('source').value
 return (!src||p.source===src)&&(!y||p.year===y)&&terms.every(options=>options.some(t=>p.key.includes(t)))&&(mode!='faves'||fav.has(p.h))&&(!scope||scope.has(p.i))
}
function selectedTags(p){for(let id of chosen)if(!p.tagIDs.includes(id))return false;return true}
function tagOptions(){
 const list=$('options'),needle=norm($('findTag').value.trim()),stats=new Map()
 for(let p of shown)for(let id of p.tagIDs)stats.set(id,(stats.get(id)||0)+1)
 const options=[...tagNames].filter(([id,t])=>norm(t).includes(needle)).sort(([a],[b])=>Number(chosen.has(b))-Number(chosen.has(a))||Number(stats.has(b))-Number(stats.has(a))||a.localeCompare(b))
 list.replaceChildren()
 for(let [id,t] of options){
  let active=chosen.has(id),row=add(list,'button','tagline')
  row.setAttribute('aria-pressed',String(active));row.disabled=!active&&!stats.get(id)
  add(row,'span','tick',active?'✓':'');add(row,'span','name',t);add(row,'span','number',fmt(stats.get(id)||0))
  row.onclick=()=>{let scroll=list.scrollTop;if(active)chosen.delete(id);else chosen.add(id);show(mode,true);list.scrollTop=scroll}
 }
 if(!options.length)add(list,'div','noTags','No tags found')
 $('matchCount').textContent=fmt(shown.length)+' photos · '+fmt(geo.length)+' mapped'
 $('resetTags').disabled=!chosen.size
}
function syncTags(){
 $('tagButton').textContent=chosen.size?'Tags · '+chosen.size+' ▾':'Tags ▾'
 $('tagButton').classList.toggle('selected',chosen.size>0)
 $('tagButton').title=[...chosen].map(t=>tagNames.get(t)).join(', ')||'Browse all tags'
 if(!$('picker').hidden)tagOptions()
}
function toggleTags(open){
 $('picker').hidden=!open;$('tagButton').setAttribute('aria-expanded',String(open))
 if(open){
  $('findTag').value='';tagOptions();$('options').scrollTop=0;$('findTag').focus()
 }
}
$('tagButton').onclick=()=>toggleTags($('picker').hidden)
$('doneTags').onclick=()=>toggleTags(false)
$('resetTags').onclick=()=>{chosen.clear();$('findTag').value='';show(mode,true)}
$('findTag').oninput=()=>{tagOptions();$('options').scrollTop=0}
document.addEventListener('pointerdown',e=>{if(!$('picker').hidden&&!$('picker').contains(e.target)&&!$('tagButton').contains(e.target))toggleTags(false)})
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('picker').hidden)toggleTags(false)})

function filter(){
 let terms=norm($('q').value).trim().split(/\s+/).map(CitySearch.alternatives),year=$('year').value
 shown=items.filter(p=>matchesContext(p,terms,year)&&selectedTags(p))
 if(mode!=='albums'&&mode!=='album'){
  const unique=new Map()
  for(const p of shown){
   const previous=unique.get(p.h)
   if(!previous||(!previous.manual&&p.manual))unique.set(p.h,p)
  }
  shown=[...unique.values()]
 }
 geo=[]
 for(const p of shown){
  if(p.lat!==null)geo.push(p)
  else if(p.estimate&&$('estimates').checked)geo.push({...p,...p.estimate,estimated:true})
 }
 if(mode==='places')coverage()
}
const picked=new Set(),tiles=[],byHash=new Map()
let anchor=-1,selecting=false,editBatch=null
function selectionMode(on){
 for(const i of picked)tiles[i]?.setAttribute('aria-pressed','false')
 picked.clear()
 anchor=-1
 selecting=on
 $('grid').classList.toggle('selecting',on)
 $('selectionBar').hidden=!on
 $('selectPhotos').textContent=on?'Done':'Select photos'
 $('albumLocation').hidden=on||mode!=='album'||!items.some(p=>p.aid===albumKey&&!p.gps)
 if(on)selectionCount()
}
function selectionCount(){
 $('pickedCount').textContent=picked.size?fmt(picked.size)+' selected':'Click photos or Shift-click a range'
 $('batchLocation').disabled=!picked.size
}
function pick(i,e){
 if(!selecting&&!e.ctrlKey&&!e.metaKey&&!e.shiftKey){view(i);return}
 if(!selecting)selectionMode(true)
 const range=e.shiftKey&&anchor>=0
 const first=range?Math.min(anchor,i):i,last=range?Math.max(anchor,i):i
 const on=range||!picked.has(i)
 for(let j=first;j<=last;j++){
  if(picked.has(j)===on)continue
  if(on)picked.add(j);else picked.delete(j)
  tiles[j].setAttribute('aria-pressed',String(on))
 }
 if(!range)anchor=i
 selectionCount()
}
function locationBadge(tile,p){
 tile.querySelector('.estimateBadge')?.remove()
 if(p.manual)add(tile,'small','estimateBadge manualBadge',p.origin)
 else if(isEstimated(p))add(tile,'small','estimateBadge','≈ Estimated')
}
$('selectPhotos').onclick=()=>selectionMode(!selecting)
$('cancelSelection').onclick=()=>selectionMode(false)
$('batchLocation').onclick=()=>{
 const targets=new Set()
 let gps=0
 for(const i of picked){
  const p=shown[i]
  if(p.gps)gps++
  else targets.add(pinKey(p))
 }
 if(!targets.size){$('pickedCount').textContent='All selected photos have GPS';return}
 if(targets.size>50000){$('pickedCount').textContent='Select up to 50,000 unique photos';return}
 const ids=[...targets]
 const existing=ids.filter(id=>stored.pins[id]).length
 editLocation(false,{ids,gps,existing,selected:picked.size})
}
function applyBatch(batch,reply){
 stored.revision=reply.revision
 for(const id of batch.ids){
  if(reply.pin)stored.pins[id]=reply.pin
  else delete stored.pins[id]
  for(const p of byHash.get(id.slice(6))){
   applyOnePin(p,stored)
   if(p.tileIndex!==undefined&&shown[p.tileIndex]===p&&tiles[p.tileIndex])locationBadge(tiles[p.tileIndex],p)
  }
 }
 selectionMode(false)
 if($('q').value.trim())show(mode)
}

function show(m,reset=false){
 if(selecting)selectionMode(false)
 tiles.length=0
 $('selectPhotos').hidden=m==='places'||m==='albums' 
 mode=m
 if(m!='area'&&m!='album')scope=null;else if(Array.isArray(scope))scope=new Set(scope.map(x=>x.i))
 filter();syncTags()
 for(let k of ['places','library','albums','faves'])$(k).classList.toggle('active',k===m)
 for(let k of ['count','tools','map','detailLevel'])$(k).hidden=m!='places'
 $('grid').hidden=m==='places';$('empty').hidden=true
 if(globeMode(m,reset))return
 if(m==='places'){map.invalidateSize();if(reset)fit(geo);draw();return}
 $('back').textContent=m==='album'?'All albums':'Back to map'
 $('headingText').textContent=m==='album'?selectedAlbum:m==='albums'?'Albums':m==='area'?'Selected place':m==='library'?'Library':'Favourites'
 $('detail').textContent=fmt(shown.length)+' photos'
 $('albumLocation').hidden=m!=='album'||!items.some(p=>p.aid===albumKey&&!p.gps)
 $('albumLocation').textContent=stored.pins[albumKey]?'Edit album location':'Set album location'
 $('closer').hidden=m!=='area'||!geo.length
 $('grid').scrollTop=0;document.querySelector('main').replaceChildren();lastMonth=null;pos=0
 if(m==='albums'){albumGrid();return}
 more()
}
let selectedAlbum=''
function albumGrid(){
 let buckets=new Map()
 for(const p of shown){
  const folder=p.source+'/'+p.path.split('/').slice(0,-1).join('/')
  if(!buckets.has(folder))buckets.set(folder,[])
  buckets.get(folder).push(p)
 }
 $('detail').textContent=fmt(buckets.size)+' folders · '+fmt(shown.length)+' photos'
 const grid=add(document.querySelector('main'),'div','albumwall')
 for(const [folder,pics] of buckets){
  let card=add(grid,'button','albumcard'),im=add(card,'img')
  im.loading='lazy'; im.alt=folder; im.src='img/480/'+pics[0].i
  let name=folder.split('/').pop()||pics[0].source
  add(card,'b','',name.includes(' - ')?name.split(' - ').slice(1).join(' - '):name)
  add(card,'small','',pics[0].source+' · '+(name.includes(' - ')?name.slice(0,7)+' · ':'')+fmt(pics.length)+' photos')
  card.title=folder
  card.onclick=()=>{scope=pics;albumKey=pics[0].aid;selectedAlbum=name;show('album')}
 }
}
function more(){
 let end=Math.min(pos+120,shown.length),main=document.querySelector('main')
 if(!shown.length){add(main,'p','',mode==='faves'?'Use the heart in the viewer to save favourites in this browser.':'No matching photos.');return}
 for(;pos<end;pos++){
  const i=pos,p=shown[i],m=p.month||p.dt.slice(0,7)||'Unsorted'
  if(lastMonth!==m){lastMonth=m;add(main,'h2','',m==='Unsorted'?m:new Date(m+'-01T12:00:00').toLocaleString('en',{month:'long',year:'numeric'}));wall=add(main,'div','wall')}
  let tile=add(wall,'button','tile'),im=add(tile,'img');tile.title=p.source+' · '+p.path;im.loading='lazy';im.alt=p.path.split('/').pop();im.src='img/480/'+p.i
  locationBadge(tile,p)
  tiles[i]=tile;p.tileIndex=i;im.draggable=false
  tile.setAttribute('aria-pressed','false')
  add(tile,'span','',fav.has(p.h)?'♥':'');tile.onclick=e=>pick(i,e)
 }
}
$('grid').onscroll=()=>{let e=$('grid');if(mode!='albums'&&pos<shown.length&&e.scrollHeight-e.scrollTop-e.clientHeight<700)more()}
function star(){let yes=fav.has(shown[current].h);$('star').textContent=yes?'♥':'♡';$('star').classList.toggle('on',yes)}
function isEstimated(p){return p.estimate&&$('estimates').checked}
function view(n){
 current=(n+shown.length)%shown.length;let p=shown[current]
 $('viewer').hidden=false;$('title').textContent=(current+1)+' / '+fmt(shown.length)+'   ·   '+(p.dt||p.month||'Unknown date')
 $('photoLocation').hidden=p.gps
 $('photoLocation').textContent=stored.pins[pinKey(p)]?'Edit location':'Set location'
 $('meta').textContent=[p.manual?p.origin+' · '+(p.manual.name||[p.lat.toFixed(4),p.lon.toFixed(4)].join(', ')):'',isEstimated(p)?'≈ Estimated location · nearby GPS photos, no GPS in this file':'',p.source,p.path,p.cam,p.tags,p.note,p.copies].filter(Boolean).join('   ·   ')
 $('locate').hidden=p.lat===null&&!isEstimated(p)
 $('locate').title=isEstimated(p)?'Show estimated location':'Show on map';star()
 let im=$('large');im.className='';im.hidden=true;$('loading').textContent='Loading…'
 im.onload=()=>{im.hidden=false;$('loading').textContent=''};im.onerror=()=>{$('loading').textContent='Preview unavailable. Check the original file in the selected folder.'}
 im.src='img/2560/'+p.i
}
$('large').onclick=()=>$('large').classList.toggle('zoom')
$('star').onclick=()=>{let p=shown[current];if(fav.has(p.h))fav.delete(p.h);else fav.add(p.h);localStorage.setItem('atlas-favourites',JSON.stringify([...fav]));star();let t=document.querySelectorAll('.tile span')[current];if(t)t.textContent=fav.has(p.h)?'♥':''}
$('close').onclick=()=>{$('viewer').hidden=true;$('large').removeAttribute('src');if(mode==='faves')show('faves')}
$('prev').onclick=()=>view(current-1);$('next').onclick=()=>view(current+1)
$('full').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen()
$('locate').onclick=()=>{let p=shown[current];setFlat();$('close').click();show('places');map.setView([p.lat??p.estimate.lat,p.lon??p.estimate.lon],11)}
$('closer').onclick=()=>{let list=geo;setFlat();show('places');fit(list)}
$('back').onclick=()=>show(mode==='album'?'albums':'places')
for(let k of ['places','library','albums','faves'])$(k).onclick=()=>show(k,k==='places')
$('year').onchange=()=>show(mode==='area'?'library':mode==='album'?'albums':mode,true)
$('q').oninput=()=>{clearTimeout(timer);timer=setTimeout(()=>show(mode==='area'?'library':mode==='album'?'albums':mode,true),230)}
$('plus').onclick=()=>globeOn?scaleEarth(1.35):map.zoomIn();$('minus').onclick=()=>globeOn?scaleEarth(1/1.35):map.zoomOut();$('fit').onclick=()=>globeOn?homeEarth():fit(geo)
document.onkeydown=e=>{
 if(selecting&&!$('locationDialog').open&&e.key==='Escape'){selectionMode(false);return}
 if($('viewer').hidden||$('locationDialog').open)return
 let id={ArrowLeft:'prev',ArrowRight:'next',Escape:'close',f:'star'}[e.key];if(id){e.preventDefault();$(id).click()}
}
const earth=$('earth'),rad=Math.PI/180
let globeOn=localStorage.getItem('atlas-view')!=='map',gl,renderEarth
let lon=0,lat=15*rad,scale=1,radius,cx,cy,clusters=[],drag=null,hover=false,waitUntil=0,frame=0,lastTime=0
let spinning=localStorage.getItem('atlas-spin')==='yes'||(!localStorage.getItem('atlas-spin')&&!matchMedia('(prefers-reduced-motion: reduce)').matches)
function initEarth(){
 gl=earth.getContext('webgl',{alpha:true,antialias:false,premultipliedAlpha:false})
 if(!gl)throw Error('WebGL unavailable')
 const program=gl.createProgram()
 function attach(type,code){
  const shader=gl.createShader(type);gl.shaderSource(shader,code);gl.compileShader(shader)
  if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader))
  gl.attachShader(program,shader)
 }
 attach(gl.VERTEX_SHADER,'attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}')
 attach(gl.FRAGMENT_SHADER,`precision highp float;
 uniform sampler2D tex;uniform vec3 sphere;uniform vec2 rot;
 void main(){
 vec2 xy=(gl_FragCoord.xy-sphere.xy)/sphere.z;
 float d=length(xy);
 if(d>1.){
 gl_FragColor=vec4(.19,.57,1.,.51*exp(-65.*(d-1.))+.16*exp(-11.*(d-1.)));return;}
 float z=sqrt(max(0.,1.-d*d));
 vec3 n=vec3(xy,z);
 float a=xy.y*cos(rot.y)+z*sin(rot.y);
 float b=z*cos(rot.y)-xy.y*sin(rot.y);
 vec2 uv=vec2(fract(.5+(atan(xy.x,b)+rot.x)/6.2831853),.5-asin(clamp(a,-1.,1.))/3.14159265);
 vec3 c=texture2D(tex,uv).rgb;
 float l=dot(n,normalize(vec3(-.64,.52,.78)));
 float rim=pow(1.-z,3.);
 c=pow(c,vec3(.86))*vec3(1.05,1.14,1.23)+vec3(.006,.045,.089);
 c*=.23+.98*smoothstep(-.4,.84,l);
 c+=vec3(.13,.5,1.)*(rim*.84+.065)*(1.+l*.42);
 c+=vec3(.49,.78,1.)*pow(1.-z,13.);
 gl_FragColor=vec4(c,1.);
 }`)
 gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error('Globe shader unavailable')
 gl.useProgram(program)
 gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW)
 const p=gl.getAttribLocation(program,'p');gl.enableVertexAttribArray(p);gl.vertexAttribPointer(p,2,gl.FLOAT,false,0,0)
 const sphere=gl.getUniformLocation(program,'sphere'),rot=gl.getUniformLocation(program,'rot')
 const img=new Image()
 img.onerror=failGlobe
 img.onload=()=>{
  const tex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,tex)
  const atlas=document.createElement('canvas');atlas.width=Math.min(4096,gl.getParameter(gl.MAX_TEXTURE_SIZE));atlas.height=atlas.width/2
  atlas.getContext('2d').drawImage(img,0,0,atlas.width,atlas.height)
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGB,gl.RGB,gl.UNSIGNED_BYTE,atlas)
  gl.generateMipmap(gl.TEXTURE_2D);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR)
  if(gl.getError()!==gl.NO_ERROR)return failGlobe()
  renderEarth=()=>{
   const k=earth.width/innerWidth
   gl.viewport(0,0,earth.width,earth.height)
   gl.uniform3f(sphere,cx*k,earth.height-cy*k,radius*k)
   gl.uniform2f(rot,lon,lat);gl.drawArrays(gl.TRIANGLES,0,3)
  }
  repaint()
 }
 img.src='earth.jpg'
}
function failGlobe(){
 globeOn=false;$('sphere').disabled=true;$('sphere').title='Enable WebGL to use Globe'
 if(ready&&mode==='places')show('places',true)
}
function resizeSky(){
 const top=document.querySelector('header').getBoundingClientRect().bottom
 cx=innerWidth/2;cy=(innerHeight+top-75)/2
 radius=Math.max(65,Math.min(innerWidth*.448,(innerHeight-top-95)*.49))*scale
 const w=innerWidth,h=innerHeight,k=Math.min(1.5,devicePixelRatio,2100/w)
 earth.width=Math.round(w*k);earth.height=Math.round(h*k)
 let sky=$('stars');sky.width=w;sky.height=h
 let ctx=sky.getContext('2d'),seed=81,rand=()=>((seed=seed*16807%2147483647)/2147483647)
 for(let i=0;i<w*h/1650;i++){
  ctx.fillStyle='rgba(194,222,255,'+(.12+rand()**3*.62)+')'
  ctx.beginPath();ctx.arc(w*rand(),h*rand(),.22+rand()**4*1.04,0,7);ctx.fill()
 }
 groupEarth();repaint()
}
function groupEarth(){
 const targets=$('orbits');targets.replaceChildren();clusters=[];hover=false
 const threshold=2*Math.sin(Math.min(1,36/radius))**2*2
 for(const photo of geo){
  const a=photo.lat*rad,b=photo.lon*rad,x=Math.cos(a)*Math.sin(b),y=Math.sin(a),z=Math.cos(a)*Math.cos(b)
  let g=clusters.find(t=>(t.x-x)**2+(t.y-y)**2+(t.z-z)**2<threshold)
  if(g)g.photos.push(photo)
  else clusters.push({x,y,z,photos:[photo]})
 }
 clusters.sort((a,b)=>b.photos.length-a.photos.length)
 for(const g of clusters){
  g.estimates=g.photos.filter(p=>p.estimated).length
  let btn=g.node=add(targets,'button','pin'),img=add(btn,'img')
  btn.hidden=true;img.alt='';g.img=img
  let i=0;img.onerror=()=>{if(++i<Math.min(5,g.photos.length))img.src='img/180/'+g.photos[i].i}
  g.badge=add(btn,'b','',fmt(g.photos.length))
  btn.onpointerenter=()=>hover=true
  btn.onpointerleave=()=>hover=false
  btn.onclick=()=>{scope=g.visible;show('area')}
 }
}
function repaint(){
 if(!globeOn||!ready||mode!=='places'||!renderEarth)return
 renderEarth()
 const c=Math.cos(lon),s=Math.sin(lon),u=Math.sin(lat),v=Math.cos(lat),placed=[]
 let count=0
 for(const g of clusters){
  const depth=g.x*s+g.z*c,z=depth*v+g.y*u
  const x=cx+radius*(g.x*c-g.z*s),y=cy-radius*(g.y*v-depth*u)
  let btn=g.node
  if(z<.045||x<27||x>innerWidth-27||y<60||y>innerHeight-5){btn.hidden=true;continue}
  count+=g.photos.length
  const near=placed.find(a=>Math.abs(a.px-x)<61&&Math.abs(a.py-y)<63)
  if(near){btn.hidden=true;near.visible=near.visible.concat(g.photos);near.approx+=g.estimates;continue}
  g.px=x;g.py=y;placed.push(g);g.visible=g.photos;g.approx=g.estimates
  if(!g.img.src)g.img.src='img/180/'+g.photos[0].i
  btn.hidden=false;btn.style.transform='translate3d('+Math.round(x-29)+'px,'+Math.round(y-61)+'px,0)'
 }
 for(let g of placed)if(g.n!==g.visible.length||g.lastApprox!==g.approx){
  g.n=g.visible.length;g.badge.textContent=fmt(g.n);g.lastApprox=g.approx;markPin(g.node,g.n,g.approx)
 }
 $('total').textContent=fmt(count)+' photos in view'
}
function loop(t){
 frame=0
 if(!globeOn||mode!=='places'||!spinning||document.hidden)return
 if(t-lastTime>=39){
  if(!hover&&!drag&&t>waitUntil&&$('picker').hidden&&scale<=1.5){
   lon+=Math.min(80,t-lastTime)*.0000105;repaint()
  }
  lastTime=t
 }
 if(scale<=1.5)frame=requestAnimationFrame(loop)
}
function resume(){if(!frame&&spinning&&globeOn&&mode==='places')frame=requestAnimationFrame(loop)}
function homeEarth(){
 scale=1;lon=0;lat=15*rad
 if(geo.length){
  let x=0,y=0,z=0
  for(const p of geo){let a=p.lat*rad,b=p.lon*rad;x+=Math.cos(a)*Math.sin(b);z+=Math.cos(a)*Math.cos(b);y+=Math.sin(a)}
  lon=Math.atan2(x,z);lat=Math.atan2(y,Math.hypot(x,z))*.78
 }
 resizeSky();resume()
}
function scaleEarth(f,px=cx,py=cy){
 const dx=(px-cx)/radius,dy=(cy-py)/radius
 const distance=Math.hypot(dx,dy)

 const old=scale;scale=Math.max(.68,Math.min(12,scale*f))
 if(old===scale&&scale===12&&f>1){toMap();return}
 if(scale>old&&distance<.98){
  const z=Math.sqrt(1-distance*distance)
  const a=dy*Math.cos(lat)+z*Math.sin(lat)
  const b=z*Math.cos(lat)-dy*Math.sin(lat)
  const x=dx*old/scale,y=dy*old/scale
  const depth=Math.sqrt(1-x*x-y*y)
  const angle=Math.asin(Math.max(-1,Math.min(1,a/Math.hypot(depth,y))))-Math.atan2(y,depth)
  if(b>0&&Math.abs(angle)<1.56){
   lon+=Math.atan2(dx,b)-Math.atan2(x,depth*Math.cos(angle)-y*Math.sin(angle))
   lat=angle
  }
 }
 radius*=scale/old;waitUntil=performance.now()+5000;groupEarth();repaint();resume()
}
$('space').onwheel=e=>{e.preventDefault();scaleEarth(Math.exp(-Math.max(-180,Math.min(180,e.deltaY))*.0016),e.clientX,e.clientY)}
earth.onpointerdown=e=>{earth.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,lon,lat]}
earth.onpointermove=e=>{
 if(!drag)return
 lon=drag[2]-(e.clientX-drag[0])/radius
 lat=Math.min(1.56,Math.max(-1.56,drag[3]+(e.clientY-drag[1])/radius))
 repaint()
}
earth.onlostpointercapture=()=>{drag=null;waitUntil=performance.now()+5000}
earth.ondblclick=e=>scaleEarth(1.7,e.clientX,e.clientY)
function setFlat(){globeOn=false;localStorage.setItem('atlas-view','map')}
function toMap(){
 if(!globeOn)return
 setFlat();show('places')
 map.setView([lat/rad,((lon/rad%360+540)%360)-180],Math.max(2,Math.log2(radius*2*Math.PI/256)))
}
$('flat').onclick=toMap
$('sphere').onclick=()=>{
 if(globeOn)return
 const center=map.getCenter();lon=center.lng*rad;lat=center.lat*rad;scale=1
 globeOn=true;localStorage.setItem('atlas-view','globe');show('places')
}
function spinLabel(){
 $('spin').textContent=spinning?'Ⅱ':'▶'
 $('spin').title=spinning?'Pause rotation':'Start rotation'
}
$('spin').onclick=()=>{
 spinning=!spinning;localStorage.setItem('atlas-spin',spinning?'yes':'no');spinLabel()
 if(spinning){waitUntil=0;if(scale>1.5)scaleEarth(1/scale);waitUntil=0;resume()}
}
function globeMode(m,reset){
 const on=m==='places'&&globeOn
 document.body.classList.toggle('dark',on)
 $('space').hidden=!on;$('switcher').hidden=m!=='places';$('spin').hidden=!on
 $('sphere').classList.toggle('active',on);$('flat').classList.toggle('active',!on)
 if(!on)return false
 $('map').hidden=true;$('detailLevel').hidden=true
 $('empty').hidden=!!geo.length;$('empty').textContent=shown.length?'No GPS for these photos. Open Library to view them.':'No matching photos'
 if(reset)homeEarth();else resizeSky()
 resume();return true
}
window.addEventListener('resize',()=>{if(globeOn&&mode==='places')resizeSky()})
document.addEventListener('visibilitychange',resume)
earth.addEventListener('webglcontextlost',failGlobe)
spinLabel()
try{initEarth()}catch(error){console.warn(error);failGlobe()}

Promise.all(['photos','world','locations'].map(k=>fetch(k).then(r=>r.json()))).then(([data,world,state])=>{
 landData=world.land
 cities=world.cities;countries=world.countries
 L.geoJSON(world.land,{interactive:false,style:{color:'#becbbf',weight:.9,fillOpacity:1,fillColor:'#f6f5eb',smoothFactor:.6}}).addTo(map)
 items=data.map((p,i)=>({...p,i,year:(p.month||p.dt).slice(0,4)}))
 for(const p of items){p.gps=p.lat!==null;p.originalLat=p.lat;p.originalLon=p.lon}
 applyPins(state)
 const sources=[...new Set(items.map(p=>p.source))].sort()
 if(sources.length>1){
  $('source').hidden=false
  for(const name of sources)add($('source'),'option','',name).value=name
  $('source').onchange=$('year').onchange
 }

 for(const p of items){
  if(!byHash.has(p.h))byHash.set(p.h,[])
  byHash.get(p.h).push(p)
 }
 librarySize=byHash.size
 for(const group of byHash.values())if(group.length>1){
  const summary=group.length+' copies · '+[...new Set(group.map(p=>p.source))].join(', ')
  for(const p of group)p.copies=summary
 }
 for(let y of [...new Set(items.map(x=>x.year).filter(Boolean))].sort().reverse())add($('year'),'option','',y)
 loadTags();ready=true;show('places',true)
}).catch(e=>{$('total').textContent='Unable to open the catalogue';console.error(e)})

new ResizeObserver(()=>{
 let top=document.querySelector('header').getBoundingClientRect().bottom+15
 $('grid').style.paddingTop=top+'px'
 $('picker').style.top=top+'px'
 $('picker').style.maxHeight='calc(100vh - '+(top+14)+'px)'
}).observe(document.querySelector('header'))

$('refresh').onclick=async function(){
 this.disabled=true
 this.textContent='Scanning…'
 const status=add(document.body,'div','scanProgress','Preparing folders…')
 const poll=setInterval(async()=>{
  try{
   const r=await fetch('progress')
   if(r.ok) status.textContent=await r.text()
  }catch{}
 },1000)
 try{
  const result=await fetch('refresh',{method:'POST',headers:{'X-Atlas':'refresh'}})
  if(!result.ok)throw Error()
  location.reload()
 }catch{
  this.disabled=false
  this.textContent='Retry refresh'
  alert('Could not refresh the library. Check that the selected folders are available.')
 }finally{clearInterval(poll);status.remove()}
}
$('choose').onclick=async function(){
 if(!confirm('Review your folder selection next time Photo Atlas opens? Your photos will stay in place.'))return
 try{
  const result=await fetch('choose',{method:'POST',headers:{'X-Atlas':'refresh'}})
  if(!result.ok)throw Error()
  $('refresh').disabled=true
  this.disabled=true
  alert('Close Photo Atlas and relaunch the app to change your folders.')
 }catch{alert('Could not save your choice. Let any active scan finish and try again.')}
}

let editorMap,editorPin,landData,stored,editKey,point,albumKey,saving=false
function pinKey(p){return 'photo:'+p.h}
function applyPins(state){
 stored=state
 for(const p of items)applyOnePin(p,state)
}
function applyOnePin(p,state){
  const own=state.pins[pinKey(p)],album=state.pins[p.aid]
  p.manual=p.gps?null:own||album
  p.origin=p.gps?'GPS':own?'Photo pin':album?'Album pin':''
  p.lat=p.manual?.lat??p.originalLat
  p.lon=p.manual?.lon??p.originalLon
  p.estimate=p.lat===null&&p.suggestion?{lat:p.suggestion[0],lon:p.suggestion[1]}:null
  p.key=norm([p.source,p.path,p.tags,p.cam,p.dt,p.note,p.manual?.name,p.origin].join(' '))
}
function setPoint(lat,lon,name='',zoom=false){
 if(!Number.isFinite(lat)||!Number.isFinite(lon)||Math.abs(lat)>85||Math.abs(lon)>180)return
 point={lat,lon}
 if(editorPin)editorPin.remove()
 editorPin=L.circleMarker([lat,lon],{radius:9,color:'white',weight:3,fillColor:'#086cd7',fillOpacity:1}).addTo(editorMap)
 if(zoom)editorMap.setView([lat,lon],9,{animate:false})
 $('placeName').value=name
 $('coords').textContent=lat.toFixed(5)+', '+lon.toFixed(5)
 $('saveLocation').disabled=false
}
function editLocation(album,batch=null){
 editBatch=batch
 const p=album||batch?null:shown[current]
 editKey=batch?null:album?albumKey:pinKey(p)
 const saved=stored.pins[editKey], inherited=p&&stored.pins[p.aid]
 const members=album?items.filter(x=>x.aid===editKey):[]
 const affected=members.filter(x=>!x.gps&&!stored.pins[pinKey(x)]).length
 $('locationTitle').textContent=batch?'Location for '+fmt(batch.ids.length)+(batch.ids.length===1?' unique photo':' unique photos'):album?'Album location':'Photo location'
 $('locationInfo').textContent=batch?
  fmt(batch.selected)+' selected · '+'Protected by GPS: '+fmt(batch.gps)+' · Existing photo pins: '+fmt(batch.existing)+'. Applies to exact copies. Album defaults stay unchanged.':album?
  selectedAlbum+' · Applies to '+fmt(affected)+' of '+fmt(members.length)+' files across the full album, plus future additions without GPS. GPS and photo pins stay unchanged.':
  p.path.split('/').pop()+' · Applies to exact copies. '+(inherited?'Overrides the album location. Removing this pin restores it.':'Your original file stays unchanged.')
 $('removeLocation').hidden=batch?!batch.existing:!saved
 $('removeLocation').textContent=batch?'Remove '+fmt(batch.existing)+' photo pins':'Remove pin'
 $('saveLocation').textContent=batch?'Save for '+fmt(batch.ids.length):'Save pin'
 $('locationError').textContent=''
 $('citySearch').value='';$('cityList').replaceChildren()
 $('placeName').value='';$('coords').textContent='Choose a point'
 $('saveLocation').disabled=true
 point=null
 $('locationDialog').showModal()
 if(!editorMap){
  editorMap=L.map('placeMap',{attributionControl:false,minZoom:1,maxZoom:16,maxBounds:[[-85,-180],[85,180]],zoomAnimation:false})
  L.geoJSON(landData,{interactive:false,style:{color:'#a7bac2',weight:1,fillColor:'#faf8ec',fillOpacity:1}}).addTo(editorMap)
  const names=L.layerGroup().addTo(editorMap)
  editorMap.on('moveend',()=>{
   names.clearLayers()
   const bounds=editorMap.getBounds(),used=[]
   for(const [lat,lon,city] of cities){
    if(!bounds.contains([lat,lon]))continue
    const pt=editorMap.latLngToContainerPoint([lat,lon])
    if(used.some(v=>Math.abs(v.x-pt.x)<95&&Math.abs(v.y-pt.y)<24))continue
    used.push(pt)
    const el=document.createElement('span');el.textContent=city
    L.marker([lat,lon],{interactive:false,keyboard:false,icon:L.divIcon({className:'city',html:el,iconSize:[95,18],iconAnchor:[0,9]})}).addTo(names)
    if(used.length>=50)break
   }
  })
  editorMap.on('click',e=>setPoint(e.latlng.lat,e.latlng.lng))
 }
 editorMap.invalidateSize()
 if(editorPin)editorPin.remove()
 const center=saved||inherited||members.find(x=>x.gps)||(batch&&[...picked].map(i=>shown[i]).find(x=>x.lat!==null))
 editorMap.setView(center?[center.lat,center.lon]:[25,10],center?8:1,{animate:false})
 if(saved)setPoint(saved.lat,saved.lon,saved.name)
 $('citySearch').focus()
 findCities??=CitySearch.create(cities)
}
let findCities,searchRequest=0
$('citySearch').oninput=async()=>{
 const request=++searchRequest
 const list=$('cityList'),query=norm($('citySearch').value.trim())
 list.replaceChildren()
 if(!query)return
 function offer(a,b,name,kind){
  const btn=add(list,'button','', (kind==='suggestion'?'Similar spelling · ':kind==='alias'?'Alternate name · ':'')+(name||'Coordinates')+' · '+a.toFixed(4)+', '+b.toFixed(4))
  btn.onclick=()=>{setPoint(a,b,name,true);list.replaceChildren();$('citySearch').value=''}
 }
 const pair=query.match(/^(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)$/)
 if(pair&&Math.abs(+pair[1])<=85&&Math.abs(+pair[2])<=180)offer(+pair[1],+pair[2],'')
 else{
  const search=await findCities
  if(request!==searchRequest||!$('locationDialog').open||query!==norm($('citySearch').value.trim()))return
  for(const {row:[a,b,name],kind} of search(query))offer(a,b,name,kind)
 }
 if(!list.children.length)add(list,'p','placeHint','No match. Click the map or enter decimal coordinates.')
}
$('albumLocation').onclick=()=>editLocation(true)
$('photoLocation').onclick=()=>editLocation(false)
$('cancelLocation').onclick=()=>{if(!saving)$('locationDialog').close()}
$('locationDialog').oncancel=e=>{if(saving)e.preventDefault()}
async function savePlace(remove){
 if(saving||(!remove&&!point))return
 const batch=editBatch
 const album=!batch&&editKey.startsWith('album:')
 if(batch&&batch.existing&&!remove&&!confirm('Replace '+fmt(batch.existing)+' existing photo pins?'))return
 if(remove&&!confirm(batch?'Remove '+fmt(batch.existing)+' photo pins from the selection and restore any album defaults?':album?'Remove this album default? Individual pins and GPS will stay.':'Remove this photo pin from all exact copies?'))return
 saving=true
 const photo=shown[current],scroll=$('grid').scrollTop,limit=pos
 try{
  const response=await fetch('location',{method:'POST',headers:{'X-Atlas':'location','Content-Type':'application/json'},
   body:JSON.stringify({revision:stored.revision,...(batch?{ids:batch.ids}:{id:editKey}),pin:remove?null:{...point,name:$('placeName').value.trim()}})})
  if(response.status===409){
   $('locationError').textContent='The library changed. Reload the page before editing again.'
   return
  }
  if(!response.ok)throw Error()
  const reply=await response.json()
  if(batch){
   applyBatch(batch,reply)
   $('locationDialog').close()
   return
  }
  applyPins(reply)
  $('locationDialog').close()
  show(mode)
  while(pos<limit&&pos<shown.length)more()
  $('grid').scrollTop=scroll
  if(!album){
   const index=shown.indexOf(photo)
   if(index>=0)view(index);else $('close').click()
  }
 }catch{$('locationError').textContent='Could not confirm the update. Reload the library and check the pin.'}
 finally{saving=false}
}
$('saveLocation').onclick=()=>savePlace(false)
$('removeLocation').onclick=()=>savePlace(true)
