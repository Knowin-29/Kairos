"use strict";
const $ = id => document.getElementById(id);
const source = window.KAIROS_REPORT;
const url = new URL(location.href);
let zh = url.searchParams.get('lang') === 'zh';
if (!url.searchParams.has('lang')) {
  try { zh = localStorage.getItem('kairos-lang') === 'zh'; } catch {}
}
const t = (en, cn) => zh ? cn : en;
const elements = document.querySelectorAll('[data-zh]');
elements.forEach(node => node.dataset.en = node.textContent);
let h='h5', suite='both';
const views=[120,140,160,164,170,178,194,218,260];
const notes=[
 ['The carton is in the gripper. The robot is still carrying it to the basket.','夹爪握住橙汁盒，正在向篮子移动。'],
 ['The carton approaches the basket. The gripper is still closed.','盒子接近篮子，夹爪仍闭合。'],
 ['Query 15 supplies ten commands. It is the last prediction in this replay.','第 15 次调用给出十步动作。这是本次回放的最后一次预测。'],
 ['Four closed commands have run. The next command opens the gripper.','四步合爪动作已执行。下一步开始张爪。'],
 ['The block ends. The fingers still touch the carton. No further policy calls are made.','动作段结束。手指仍接触盒子。从这里到终点不再调用模型。'],
 ['The carton is in the basket and clear of the fingers. At step 180 it still spans 13.3 mm over five steps.','盒子已落进篮子并脱离手指。第 180 步读数显示，过去五步的位置变化仍达 13.3 毫米。'],
 ['The hand stays open while the simulation continues.','夹爪持续张开，仿真继续运行。'],
 ['The carton remains inside the basket. The next strict reading is at step 220.','盒子留在篮子里，下一次严格判定在第 220 步。'],
 ['The placement passes all seven checks at the final step. This example comes from the Room fitting split.','终点的七项判定全部通过。这段示例来自 Room 拟合组。']
];
function frame(){
 const i=+$('frame').value;
 for(const a of ['wrist','main']){
   $(''+a).src='assets/placement/'+i+'-'+a+'.png';
   $(a).alt=(a==='main'?t('Scene','外部视角'):t('Wrist','腕部视角'))+' · '+views[i];
 }
 $('step').textContent=t('Step ','第 ')+views[i]+t(' / 260',' / 260 步');
 $('moment').textContent=t(...notes[i]);
 $('back').disabled=i===0;$('next').disabled=i===views.length-1;
 $('frame').setAttribute('aria-valuetext',$('step').textContent);
}
function select(){
 for(const id of ['schedule','suite']) {
  $(id).querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.value===(id==='suite'?suite:h))));
 }
 const q=source[h][suite], d=q.data, n=q.n;
 const names=[
  ['full','Uninterrupted','全程控制'],['simple','Calibrated fixed rule','校准选出的固定规则'],
  ['open0','Open at first release','首次松爪后张爪保持'],['rise0','Open and lift','张爪并上抬'],
  ['hold30','30-step retention head','30 步保持预测'],['forest','Randomized trees','随机树集成'],
  ['single_gate','One opportunity','单次决策'],['only_now','Myopic decision','忽略后续机会'],['paired','Sequential handoff','序贯退出'],
  ['ensemble','Temporal ensemble','时序集成'],['ensembleEnd','Ensemble at first release','时序集成后首次松爪退出']
 ];
 $('rows').replaceChildren();
 for(const [key,en,cn]of names){
   if(!d[key])continue;
   const r=d[key];const tr=document.createElement('tr');
   if(key==='rise0')tr.className='focus';
   for(const text of [t(en,cn),r.s+'/'+n,r.c.toFixed(2),r.g,r.l]){
     const td=document.createElement('td');td.textContent=text;tr.append(td);
   }
   $('rows').append(tr);
 }
 const r=d.rise0;
 const pct=(100*(1-r.c/d.full.c)).toFixed(1);
 const z=q.process;
 const effect=q.motion;
 $('takeaway').textContent=t(
  'At the same query count, a short lift after release changed '+d.open0.s+' stable placements to '+r.s+' across '+n+' starts. It rescued '+effect.gained+' and lost '+effect.lost+' relative to opening in place.',
  '模型调用次数相同，在 '+n+' 个起点上，张爪后短暂上抬使严格放稳数从 '+d.open0.s+' 变为 '+r.s+'。与原地张爪相比，挽回 '+effect.gained+' 次，损失 '+effect.lost+' 次。');
 const pp=(100*(r.s-d.full.s)/n).toFixed(2);
 const ci=r.interval.map(x=>x.toFixed(2)).join(', ');
 $('breakdown').textContent=t('Lift vs uninterrupted control  ·  '+pp+' percentage points  ·  '+pct+'% fewer calls  ·  95% task interval ['+ci+']','首次松爪上抬相对全程控制变化 '+pp+' 个百分点，调用减少 '+pct+'%。按任务重采样的 95% 区间为 ['+ci+']。');
 $('cuts').replaceChildren();
 for(const [a,en,cn] of [['hold0','Latch final gripper command','保持最后夹爪指令'],['open0','Open in place','原地张爪'],['rise0','Open and lift','张爪并上抬']]){
   const div=document.createElement('div'), span=document.createElement('span'), b=document.createElement('b');
   span.textContent=t(en,cn);b.textContent=q.cuts[a]+' / '+n;div.append(span,b);$('cuts').append(div);
 }
 $('cost').textContent=t('Each rule averaged '+r.c.toFixed(2)+' calls across these '+n+' starts. Native goal counts for open and lift are '+q.native[0]+' and '+q.native[1]+'.','三种收尾动作的平均调用次数均为 '+r.c.toFixed(2)+'。按原生目标计算，原地张爪和上抬分别成功 '+q.native[0]+' 次和 '+q.native[1]+' 次。');
}
function refresh(){
 document.documentElement.lang=t('en','zh-Hans');
 document.title=t('Kairos · The last policy query and the last arm motion','Kairos · 最后一次预测与最后一步动作');
 elements.forEach(e=>e.textContent=zh?e.dataset.zh:e.dataset.en);
 $('language').textContent=t('中文','English');
 $('language').lang=t('zh-Hans','en');
 for(const id of ['archive','legacy'])$(id).href='archive.html?lang='+t('en','zh');
 for(const [id,en,cn]of [['back','Previous frame','上一帧'],['frame','Recorded frame','仿真画面'],['next','Next frame','下一帧']])$(id).setAttribute('aria-label',t(en,cn));
 frame();select();
}
for(const id of ['schedule','suite'])$(id).querySelectorAll('button').forEach(b=>b.onclick=()=>{if(id==='suite')suite=b.value;else h=b.value;select()});
$('back').onclick=()=>{$('frame').stepDown();frame()};
$('next').onclick=()=>{$('frame').stepUp();frame()};
$('frame').oninput=frame;
$('language').onclick=()=>{zh=!zh;try{localStorage.setItem('kairos-lang',t('en','zh'))}catch{}
 if(location.protocol!=='file:'){url.searchParams.set('lang',t('en','zh'));history.replaceState(null,'',url)}
 refresh();};
refresh();
