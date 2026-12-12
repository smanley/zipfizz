const el = id => document.getElementById(id);
const response = await fetch('balance-data.json');
if (!response.ok) throw Error('Could not load the model measurements');
const models = await response.json();
const masses = Object.fromEntries(Object.entries(models).map(([k, v]) => [k, v.mass]));
let model, selected, edges;
const slots = el('slots');
const pattern = el('pattern');
const root2 = Math.SQRT1_2;

function supportEdges(poly) {
  return poly.map((p, i) => {
    const q = poly[(i + 1) % poly.length];
    const dx = q[0]-p[0], dy = q[1]-p[1], len = Math.hypot(dx,dy);
    const nx = -dy/len, ny = dx/len;
    const name = [ny > .25 ? 'front' : ny < -.25 ? 'rear' : '',
      nx > .25 ? 'left' : nx < -.25 ? 'right' : ''].filter(Boolean).join(' ');
    return {p, q, name, distance: c => nx*(c[0]-p[0]) + ny*(c[1]-p[1])};
  });
}

function loadModel() {
  const key = el('body').value;
  model = models[key];
  edges = supportEdges(model.footprint);
  el('mass').value = Number(masses[key].toFixed(2));
  selected = model.seatedCenters.map(() => true);
  const options = {full:'Full', empty:'Empty'};
  if (key === 'tower') Object.assign(options, {top:'Top tier', left:'Left column', worst:'Lowest tipping angle', custom:'Custom'});
  pattern.replaceChildren(...Object.entries(options).map(([value, label]) => new Option(label,value)));
  slots.replaceChildren();
  if (key === 'tower') {
    for (let row=7; row>=0; row--) {
      for (let col=0; col<3; col++) {
        const index = 3*row+col;
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = (row+1) + String.fromCharCode(65+col);
        button.setAttribute('aria-label','Tier '+(row+1)+', '+['left','center','right'][col]);
        button.dataset.slot = index;
        button.onclick = () => {
          selected[index] = !selected[index];
          pattern.value = 'custom';
          update();
        };
        slots.append(button);
      }
    }
  }
  update();
}

// For a given pivot, the load's distance / height is a weighted mean of
// individual ratios (weights are mass × height). A minimizing subset includes
// the tubes below its final ratio. Test each sorted prefix for every pivot.
function leastStable(centers, bodyMass, tubeMass) {
  let best = Infinity, chosen = [];
  for (const edge of edges) {
    const order = centers.map((p,i) => ({i,z:p[2],d:edge.distance(p)}))
      .sort((a,b) => a.d/a.z - b.d/b.z);
    let moment = bodyMass * edge.distance(model.center), rise = bodyMass * model.center[2];
    for (let n=0; n<=order.length; n++) {
      if (moment/rise < best) {
        best = moment/rise;
        chosen = order.slice(0,n).map(t => t.i);
      }
      if (n < order.length) {
        moment += tubeMass*order[n].d;
        rise += tubeMass*order[n].z;
      }
    }
  }
  return centers.map((_,i) => chosen.includes(i));
}

function plot(canvas, side, active, com, edge) {
  const box = canvas.getBoundingClientRect();
  const w = box.width, h = box.height, dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(w*dpr); canvas.height = Math.round(h*dpr);
  const ctx = canvas.getContext('2d');
  ctx.scale(dpr,dpr);
  const poly = side ? model.side : model.footprint;
  const segment = p => [[p[1]+45*root2,p[2]-45*root2],[p[1]-45*root2,p[2]+45*root2]];
  const center = side ? [com[1],com[2]] : com.slice(0,2);
  const points = [...poly, center, ...active.flatMap(p => side ? segment(p) : [p.slice(0,2)])];
  const x = points.map(p => p[0]), y = points.map(p => p[1]);
  const xmin=Math.min(...x), xmax=Math.max(...x), ymin=Math.min(...y), ymax=Math.max(...y);
  const scale = Math.min((w-24)/(xmax-xmin),(h-22)/(ymax-ymin));
  const xy = p => [(p[0]-(xmax+xmin)/2)*scale+w/2,h/2-(p[1]-(ymax+ymin)/2)*scale];
  function line(a,b,color,width) {
    ctx.beginPath();ctx.moveTo(...xy(a));ctx.lineTo(...xy(b));ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();
  }
  function dot(a,color,radius) {
    ctx.beginPath();ctx.arc(...xy(a),radius,0,2*Math.PI);ctx.fillStyle=color;ctx.fill();
  }
  ctx.beginPath();poly.forEach((p,i) => i ? ctx.lineTo(...xy(p)) : ctx.moveTo(...xy(p)));
  ctx.closePath();ctx.fillStyle='#c7d7d4';ctx.fill();ctx.strokeStyle='#70867e';ctx.lineWidth=1.2;ctx.stroke();
  if (side) {
    const support = model.footprint.map(p => p[1]);
    line([Math.min(...support),0],[Math.max(...support),0],'#54675e',3);
    const rows = new Map(active.map(p => [p[2],p]));
    for (const p of rows.values()) {
      const [a,b] = segment(p);
      line(a,b,'#8caac7',Math.max(1.5,Math.min(9,scale*3)));
      dot([p[1],p[2]],'#3c70b1',3);
    }
    ctx.setLineDash([3,3]);line(center,[center[0],0],'#186c5d',1.5);ctx.setLineDash([]);
  } else {
    line(edge.p,edge.q,'#b54823',3);
    active.forEach(p => dot(p,'#3c70b1',2.5));
  }
  dot(center,'white',6);dot(center,'#186c5d',4.6);
}

function update() {
  const bodyMass = el('mass').valueAsNumber, tubeMass = el('tube-mass').valueAsNumber;
  const depth = el('depth').valueAsNumber;
  el('depth-val').textContent = depth+' mm';
  if (!(Number.isFinite(bodyMass) && bodyMass >= .1 && Number.isFinite(tubeMass) && tubeMass >= .1)) {
    el('result').textContent='Enter both masses in grams';
    for (const id of ['height','margin','angle','force','total','payload']) el(id).textContent='–';
    el('summary').textContent=''; el('push-note').textContent=''; el('criterion').textContent='';
    for (const id of ['side','plan']) el(id).getContext('2d').clearRect(0,0,el(id).width,el(id).height);
    return;
  }
  masses[el('body').value] = bodyMass;
  const shift = (50-depth)*root2;
  const centers = model.seatedCenters.map(([x,y,z]) => [x,y-shift,z+shift]);
  switch (pattern.value) {
    case 'full': selected = centers.map(()=>true); break;
    case 'empty': selected = centers.map(()=>false); break;
    case 'top': selected = centers.map((_,i)=>i>=21); break;
    case 'left': selected = centers.map((_,i)=>i%3===0); break;
    case 'worst': selected = leastStable(centers,bodyMass,tubeMass); break;
  }
  for (const btn of slots.children) btn.setAttribute('aria-pressed',selected[btn.dataset.slot]);
  const active=centers.filter((_,i)=>selected[i]);
  const payload=tubeMass*active.length, total=bodyMass+payload;
  const com=model.center.map((v,j)=>(v*bodyMass+tubeMass*active.reduce((a,p)=>a+p[j],0))/total);
  const edge=edges.reduce((a,b)=>a.distance(com)<b.distance(com)?a:b);
  const margin=edge.distance(com), tilt=Math.max(0,Math.atan2(margin,com[2])*180/Math.PI);
  const pushHeight=Math.max(...model.side.map(p=>p[1]));
  const push=total/1000*9.80665*Math.max(0,margin)/pushHeight;
  const stable=margin>0;
  el('result').textContent=stable?'Balanced on level ground':margin<0?'Tips toward the '+edge.name:'At the tipping point';
  el('summary').textContent=active.length+' of '+centers.length+' tubes seated. The gravity line falls '+Math.abs(margin).toFixed(1)+' mm '+(stable?'inside':'outside')+' the '+edge.name+' contact edge.';
  el('total').textContent=total.toFixed(1)+' g';el('payload').textContent=payload.toFixed(1)+' g';
  el('height').textContent=com[2].toFixed(1)+' mm';el('margin').textContent=margin.toFixed(1)+' mm';
  el('angle').textContent=tilt.toFixed(1)+'°';el('force').textContent=push.toFixed(2)+' N';
  el('push-note').textContent='¹ Horizontal force at the top of the print ('+pushHeight.toFixed(1)+' mm), directed toward the '+edge.name+' edge, assuming the base grips the surface.';
  if (el('body').value === 'fixture') {
    const limits = edges.filter(e => e.distance(centers[0]) < 0)
      .map(e => -bodyMass*e.distance(model.center)/e.distance(centers[0]));
    el('criterion').textContent = limits.length
      ? 'At this insertion depth, a tube weighing '+Math.min(...limits).toFixed(1)+' g brings the fixture to its tipping point on a level surface.'
      : 'At this insertion depth, the tube midpoint projects inside the base.';
  } else {
    const inside = centers.every(p => edges.every(e => e.distance(p)>0));
    el('criterion').textContent = inside
      ? 'Every tube midpoint projects inside the tower base at this depth. Any combination of occupied sockets balances under gravity on level ground.'
      : 'At this depth some tube midpoints project beyond the base. The occupied sockets and their masses determine whether the tower balances.';
  }
  plot(el('side'),true,active,com,edge);plot(el('plan'),false,active,com,edge);
}
el('body').value = new URLSearchParams(location.search).get('part') === 'tower' ? 'tower':'fixture';
el('body').onchange=loadModel;
for(const id of ['pattern','mass','tube-mass','depth']) el(id).oninput=update;
loadModel();
new ResizeObserver(update).observe(el('side').parentElement);
