import { chromium } from '../frontend/node_modules/playwright/index.mjs';
import fs from 'node:fs/promises';
const browser = await chromium.launch({ executablePath: '/home/chanuka/.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux64/chrome-headless-shell' });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
const text = (x,y,value,size=32,color='#dce8ef',weight=400) => `<text x="${x}" y="${y}" fill="${color}" font-size="${size}" font-weight="${weight}" font-family="DejaVu Sans, sans-serif">${value}</text>`;
const line = (x1,y1,x2,y2) => `<path d="M${x1} ${y1} L${x2} ${y2}" stroke="#56cbb2" stroke-width="3" fill="none" marker-end="url(#arrow)"/>`;
const box = (x,y,w,h,title,detail) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="16" fill="#142934" stroke="#365263" stroke-width="2"/>${text(x+28,y+48,title,30,'#dce8ef',600)}${text(x+28,y+88,detail,21,'#94afbd')}`;
function svg(content,section) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080"><defs>
    <radialGradient id="bg"><stop stop-color="#15313a"/><stop offset="1" stop-color="#0a121c"/></radialGradient>
    <pattern id="grid" width="60" height="60" patternUnits="userSpaceOnUse"><path d="M60 0H0V60" fill="none" stroke="#426577" stroke-opacity=".08"/></pattern>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse"><path d="M0 0L10 5L0 10" fill="#56cbb2"/></marker></defs>
    <rect width="1920" height="1080" fill="url(#bg)"/><rect width="1920" height="1080" fill="url(#grid)"/>
    <rect x="96" y="90" width="64" height="5" rx="2" fill="#56dcc0"/>${text(180,104,'SWARMRESCUE',24,'#82d7c3',600)}
    ${text(96,1005,'SOFTWARE SIMULATION  /  ACADEMIC PRESENTATION',19,'#7895a7')}${text(1480,1005,section,19,'#7895a7')}${content}</svg>`;
}
const title = svg(`${text(96,370,'SWARM',108,'#e4eef3',700)}${text(550,370,'RESCUE',108,'#5bd9b9',700)}
  ${text(102,460,'Cooperative Multi-Agent Search',46)}${text(102,522,'and Rescue Simulator',46)}
  ${text(104,640,'Autonomous agents. Negotiated tasks. Observable recovery.',29,'#9bb5c4')}
  <rect x="104" y="726" width="686" height="60" rx="10" fill="#193c33" stroke="#3c7461"/>
  ${text(130,765,'Decentralized search in a partially observed world',24,'#94e3cd')}`, 'INTRODUCTION');
let cells='';
for (let panel=0;panel<2;panel++) for (let y=0;y<6;y++) for(let x=0;x<8;x++) {
  const observed=panel===0 ? x<4&&y>1 : (x<3&&y<3)||(x>4&&y>1)||(x<5&&y>3);
  cells+=`<rect x="${156+panel*900+x*70}" y="${365+y*70}" width="62" height="62" rx="4" fill="${observed?'#245d50':'#192936'}" stroke="#365260"/>`;
}
const problem=svg(`${text(96,220,'Searching with limited information',53,'#e1edf3',600)}
 ${text(96,280,'How can autonomous agents distribute work and recover when a member fails?',29,'#a4bdca')}
 ${cells}${text(156,855,'Overlapping effort',32)}${text(1056,855,'Negotiated search responsibilities',32)}
 ${text(156,905,'Conceptual diagram',20,'#7f9bab')}${text(1056,905,'Conceptual diagram',20,'#7f9bab')}
 <circle cx="270" cy="640" r="18" fill="#5bd9b9"/><circle cx="310" cy="655" r="18" fill="#81a9ef"/><circle cx="350" cy="640" r="18" fill="#bea0e7"/>
 <circle cx="1120" cy="435" r="18" fill="#5bd9b9"/><circle cx="1490" cy="655" r="18" fill="#81a9ef"/><circle cx="1220" cy="715" r="18" fill="#bea0e7"/>`, 'THE SEARCH PROBLEM');
const architecture=svg(`${text(96,205,'Architecture and agent responsibilities',50,'#e1edf3',600)}
 ${box(120,280,580,120,'React + TypeScript dashboard','Map · inspector · actual message trace')}
 ${box(1220,280,580,120,'FastAPI + WebSockets','Commands and real-time snapshots')}
 ${line(720,338,1190,338)}${text(780,308,'HTTP / WebSocket',23,'#92bdc8')}
 ${box(650,480,620,120,'Pure Python simulation engine','Tick scheduling · sensing · movement rules')}
 ${line(1505,410,1287,500)}
 ${box(120,720,470,120,'Drone agents','Private beliefs · utility · exploration')}
 ${box(725,720,470,120,'Message bus','Typed messages · explicit delivery')}
 ${box(1330,720,470,120,'Sector agents','Calls · proposals · task awards')}
 ${line(610,780,700,780)}${line(1210,780,1305,780)}${line(960,615,960,700)}
 ${text(120,910,'Architecture diagram · the environment validates actions; agents choose bids and routes.',24,'#9bb8c6')}`, 'SYSTEM ARCHITECTURE');
const closing=svg(`${text(96,260,'A society of cooperating software agents',54,'#e1edf3',600)}
 ${['Autonomy','Communication','Coordination','Negotiation','Failure recovery'].map((v,i)=>`${text(120,390+i*82,'0'+(i+1),23,'#57d7b6')}${text(190,390+i*82,v,37)}`).join('')}
 ${text(1120,520,'Thank you',76,'#62dcc0',600)}${text(1126,590,'SwarmRescue',35)}
 ${text(1126,660,'Private knowledge.',28,'#94afbd')}${text(1126,704,'Shared observations.',28,'#94afbd')}${text(1126,748,'Measurable outcomes.',28,'#94afbd')}`, 'CONCLUSION');
for (const [name,content] of Object.entries({title,problem,architecture,closing})) {
  await fs.writeFile(`video_work/cards/${name}.svg`, content);
  await page.setContent(`<html><body style="margin:0;background:#0a121c">${content}</body></html>`);
  await page.screenshot({ path: `video_work/cards/${name}.png` });
}
await browser.close();
