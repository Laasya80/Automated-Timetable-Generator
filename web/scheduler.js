export const days = ['Monday','Tuesday','Wednesday','Thursday','Friday'];
export const times = ['09:00–10:00','10:00–11:00','11:15–12:15','13:00–14:00','14:00–15:00','15:15–16:15'];

export function schedule(data) {
  const {faculty, sections, subjects, rooms, allocations, blocked} = data;
  const find = (list,id) => list.find(row => row.id === id);
  const fail = message => { throw new Error(message); };
  if (!allocations.length) fail('Add a teaching allocation first.');
  const tasks = allocations.map(a => {
    const subject = find(subjects,a.subject);
    const section = find(sections,a.section);
    const options = rooms.filter(r => r.type === subject.type && r.capacity >= section.size);
    if (!options.length) fail('No suitable room for '+subject.name+' with '+section.size+' students. Check room type and capacity.');
    return {...a, teacher:find(faculty,a.teacher), subject, section, options, left:a.count, dates:new Set()};
  });
  const load = jobs => jobs.reduce((n,t)=>n+t.left*t.subject.length,0);
  for (const f of faculty) {
    const total = load(tasks.filter(t=>t.teacher===f));
    if(total>Math.min(f.weekly,5*f.daily,30-blocked.filter(b=>b.teacher===f.id).length))
      fail(f.name+' needs '+total+' periods. Check workload and availability.');
  }
  for (const s of sections) if(load(tasks.filter(t=>t.section===s))>30)
    fail(s.course+' · '+s.name+' needs more than 30 periods.');

  const busy = new Set(blocked.map(b=>'f'+b.teacher+':'+(6*b.day+b.period)));
  const result = [], daily = new Map(), end = performance.now()+4000;
  const hours = (obj,d) => daily.get(obj)?.[d] || 0;
  for(const obj of [...faculty,...sections]) daily.set(obj,[0,0,0,0,0]);
  function search() {
    let job, choices;
    for(const t of tasks) {
      if(!t.left) continue;
      if(performance.now()>end) fail('Search took too long. Try adding a room or relaxing faculty limits.');
      const possible=[], dates=new Set(), f=t.teacher, s=t.section, len=t.subject.length;
      for(let d=0;d<5;d++) {
        if(t.dates.has(d) || hours(f,d)+len>f.daily) continue;
        for(const p of len===2?[0,3]:[0,1,2,3,4,5]) {
          for(const room of t.options) {
            const keys=[];
            for(let i=0;i<len;i++) {
              const slot=':'+(6*d+p+i);
              keys.push('f'+f.id+slot,'s'+s.id+slot,'r'+room.id+slot);
            }
            if(keys.some(k=>busy.has(k))) continue;
            dates.add(d);
            possible.push({d,p,room:room.id,keys,score:4*hours(s,d)+2*hours(f,d)+p/10});
          }
        }
      }
      if(dates.size<t.left) return false;
      if(!job || possible.length<choices.length) { job=t; choices=possible; }
    }
    if(!job) return true;
    for(const {d,p,room,keys} of choices.sort((a,b)=>a.score-b.score)) {
      job.left--;
      job.dates.add(d);
      keys.forEach(k=>busy.add(k));
      for(const obj of [job.teacher,job.section]) daily.get(obj)[d]+=job.subject.length;
      result.push({id:job.id,d,p,room});
      if(search()) return true;
      result.pop();
      for(const obj of [job.teacher,job.section]) daily.get(obj)[d]-=job.subject.length;
      keys.forEach(k=>busy.delete(k));
      job.dates.delete(d);
      job.left++;
    }
    return false;
  }
  if(!search()) fail('No schedule fits. Check faculty availability, rooms and weekly sessions. Each allocation meets at most once per day.');
  return result;
}
