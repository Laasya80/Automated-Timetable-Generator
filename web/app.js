import {days,times,schedule} from './scheduler.js';
const $ = id => document.getElementById(id);
const types=['Classroom','Laboratory'];
const forms={
 faculty:[['name','Faculty name'],['daily','Max periods per day',6],['weekly','Max periods per week',30]],
 sections:[['course','Class / department'],['year','Year of study',6],['name','Section'],['size','Students',1000]],
 rooms:[['name','Room name'],['type','Room type',types],['capacity','Capacity',1000]],
 subjects:[['name','Subject name'],['code','Subject code'],['type','Room type',types],['length','Periods per session',2]],
 allocations:[['section','Class & section','sections'],['subject','Subject','subjects'],['teacher','Faculty','faculty'],['count','Sessions per week',5]],
 blocked:[['teacher','Faculty','faculty'],['day','Unavailable day',days],['period','Unavailable period',times]]
};
const titles={home:'Overview',week:'Weekly timetable',faculty:'Faculty',sections:'Classes & sections',rooms:'Rooms & labs',subjects:'Subjects',allocations:'Teaching allocations',blocked:'Faculty availability'};
const key='timetable-studio-v1';
const esc=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const empty=()=>Object.fromEntries([...Object.keys(forms),'entries'].map(k=>[k,[]]));
let data=empty(), route, view='sections', selected;
function message(text){$('notice').hidden=!text;$('notice').textContent=text}
try {data=JSON.parse(localStorage.getItem(key))||empty()} catch {message('Browser storage is unavailable. Enable site storage before entering data.')}
function save(next){
 try {localStorage.setItem(key,JSON.stringify(next));data=next;return true}
 catch {message('Could not save. Check browser storage permissions and available space.');return false}
}
const get=(k,id)=>data[k].find(r=>r.id===id);
const label=(k,r)=>k==='sections'?r.course+' · Year '+r.year+' · '+r.name:k==='subjects'?r.code+' · '+r.name:r.name;
const value=(ref,v)=>typeof ref==='string'?label(ref,get(ref,v)):Array.isArray(ref)?ref[v]:v;
const links=k=>'<a href="#'+k+'">'+titles[k]+' →</a>';
function render(){
 route=location.hash.slice(1);
 if(!Object.hasOwn(titles,route)) route='home';
 $('title').textContent=titles[route];
 $('menu').innerHTML=Object.entries(titles).map(([k,t])=>'<a class="'+(route===k?'active':'')+'" href="#'+k+'">'+t+'</a>').join('');
 if(route==='home') home(); else if(route==='week') week(); else manage();
}
window.onhashchange=()=>{message('');render()};
function home(){
 const steps=Object.keys(forms);
 $('page').innerHTML='<div class="hero"><small>WEEKLY SCHEDULE</small><h2>Plan your teaching week</h2><p>Monday to Friday · Six periods a day</p>'+
 (data.entries.length?'<b>'+data.entries.length+' sessions scheduled</b> &nbsp; '+links('week'):'<p>Add faculty, classes, rooms and subjects. Then assign teachers and set any unavailable periods before generating.</p>')+'</div>'+
 '<h2>Academic data</h2><div class="cards">'+steps.map(k=>'<a href="#'+k+'"><strong>'+data[k].length+'</strong>'+titles[k]+' ↗</a>').join('')+'</div>'+
 '<h2>Faculty workload</h2>'+ (data.faculty.map(f=>'<p class="row">'+esc(f.name)+'<b>'+data.allocations.filter(a=>a.teacher===f.id).reduce((n,a)=>n+a.count*get("subjects",a.subject).length,0)+' / '+f.weekly+' periods</b></p>').join('')||links('faculty'));
}
function manage(edit){
 const fields=forms[route], records=data[route];
 const missing=fields.filter(([, ,t])=>typeof t==='string'&&!data[t].length);
 const inputs=fields.map(([k,title,t])=>{
   let options;
   if(typeof t==='string') options=data[t].map(r=>[r.id,label(t,r)]);
   if(Array.isArray(t)) options=t.map((v,i)=>[i,v]);
   const input=options?'<select name="'+k+'" required><option value="">Choose…</option>'+options.map(([id,v])=>'<option value="'+id+'" '+(edit?.[k]===id?'selected':'')+'>'+esc(v)+'</option>').join('')+'</select>':
    '<input required maxlength="100" name="'+k+'" value="'+esc(edit?.[k]??'')+'" '+(t?'type="number" min="1" max="'+t+'"':'')+'>';
   return '<label>'+title+input+'</label>';
 }).join('');
 $('page').innerHTML='<p>'+(route==='blocked'?'Mark one unavailable teaching period per record. ':route==='allocations'?'Sessions for each subject meet on separate days. ':'')+'Changing records clears the generated timetable.</p>'+
 (missing.length?'<p>Add these records first: '+missing.map(([, ,t])=>links(t)).join(' · ')+'</p>':'<form id="editor">'+inputs+'<button>'+(edit?'Save changes':'+ Add record')+'</button>'+(edit?'<button type="button" id="cancel">Cancel</button>':'')+'</form>')+
 '<div class="scroll"><table><thead><tr>'+fields.map(f=>'<th>'+f[1]+'</th>').join('')+'<th>Actions</th></tr></thead><tbody>'+records.map(r=>'<tr>'+fields.map(([k,,t])=>'<td>'+esc(value(t,r[k]))+'</td>').join('')+'<td><button class="light" data-edit="'+r.id+'">Edit</button> <button class="light" data-del="'+r.id+'">Delete</button></td></tr>').join('')+'</tbody></table></div>'+(!records.length?'<p>No records yet.</p>':'');
 if($('cancel')) $('cancel').onclick=render;
 if($('editor')) $('editor').onsubmit=e=>{
  e.preventDefault();
  const fd=new FormData(e.target), r={id:edit?.id||crypto.randomUUID()};
  for(const [k,title,t] of fields){
    const raw=fd.get(k).trim();
    if(!raw)return message('Enter '+title.toLowerCase()+'.');
    r[k]=typeof t==='number'||Array.isArray(t)?Number(raw):raw;
  }
  const keys={sections:['course','year','name'],allocations:['section','subject'],blocked:['teacher','day','period'],subjects:['code']}[route]||['name'];
  if(records.some(x=>x.id!==r.id&&keys.every(k=>String(x[k]).toLowerCase()===String(r[k]).toLowerCase())))return message('This record already exists.');
  if(save({...data,entries:[],[route]:edit?records.map(x=>x.id===r.id?r:x):[...records,r]})){message('Record saved.');render()}
 };
}
$('page').onclick=e=>{
 const {edit,del}=e.target.dataset;
 if(edit){message('');manage(get(route,edit));return}
 if(!del)return;
 if([...data.allocations,...data.blocked].some(r=>Object.values(r).includes(del)))return message('Remove related teaching allocations and availability records first.');
 if(confirm('Delete this record and clear the generated timetable?')&&save({...data,entries:[],[route]:data[route].filter(r=>r.id!==del)})){message('Record deleted.');render()}
};
$('generate').onclick=async()=>{
 const btn=$('generate');btn.disabled=true;btn.textContent='Scheduling…';
 await new Promise(resolve=>setTimeout(resolve,30));
 try{
  const entries=schedule(data);
  if(save({...data,entries})){
   view='sections';selected=get('allocations',entries[0].id).section;
   if(route==='week'){message('');week()}else location.hash='week';
  }
 }catch(err){message(err.message)}
 finally{btn.disabled=false;btn.textContent='Generate timetable →'}
};
function week(){
 if(!data.entries.length){$('page').innerHTML='<p>Complete your teaching allocations and choose Generate timetable.</p>'+links('allocations');return}
 selected=get(view,selected)?.id||data[view][0].id;
 const rows=data.entries.map(e=>{
  const a=get('allocations',e.id);
  return {...e,sections:a.section,faculty:a.teacher,rooms:e.room,subject:get('subjects',a.subject)};
 }).filter(e=>e[view]===selected).sort((a,b)=>a.d-b.d||a.p-b.p);
 const name=(k,e)=>label(k,get(k,e[k]));
 const grid=times.map((time,p)=>(p===3?'<tr><th colspan="6">Lunch · 12:15–13:00</th></tr>':'')+'<tr><th>'+time+'</th>'+days.map((_,d)=>{
  const e=rows.find(r=>r.d===d&&r.p<=p&&p<r.p+r.subject.length);
  return e?'<td><article><b>'+esc(e.subject.code)+' · '+esc(e.subject.name)+'</b><br>'+['faculty','rooms','sections'].map(k=>esc(name(k,e))).join('<br>')+'</article></td>':'<td>—</td>';
 }).join('')+'</tr>').join('');
 $('page').innerHTML='<div class="tools"><select aria-label="View by" id="view">'+['sections','faculty','rooms'].map(k=>'<option value="'+k+'" '+(view===k?'selected':'')+'>'+titles[k]+'</option>').join('')+'</select><select aria-label="Select record" id="pick">'+data[view].map(r=>'<option value="'+r.id+'" '+(selected===r.id?'selected':'')+'>'+esc(label(view,r))+'</option>').join('')+'</select><button id="csv">Export CSV</button><button id="print">Print / PDF</button></div><h2>'+esc(label(view,get(view,selected)))+' · '+rows.length+' sessions</h2><div class="scroll"><table><thead><tr><th>Time</th>'+days.map(d=>'<th>'+d+'</th>').join('')+'</tr></thead><tbody>'+grid+'</tbody></table></div>';
 $('view').onchange=e=>{view=e.target.value;selected=null;week()};
 $('pick').onchange=e=>{selected=e.target.value;week()};
 $('print').onclick=()=>window.print();
 $('csv').onclick=()=>{
  const lines=[['Day','First period','Duration','Code','Subject','Section','Faculty','Room'],...rows.map(e=>[days[e.d],e.p+1,e.subject.length,e.subject.code,e.subject.name,name('sections',e),name('faculty',e),name('rooms',e)])];
  const quote=v=>'"'+(/^[=+@-]/.test(v)?"'":'')+String(v).replaceAll('"','""')+'"';
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob(['\uFEFF'+lines.map(row=>row.map(quote).join(',')).join('\r\n')],{type:'text/csv'}));
  a.download='timetable.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
 };
}
render();
