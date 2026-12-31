// Simple line symbols on a shared 24-unit grid.
const shapes = {
  home: 'M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-8H9v8H4a1 1 0 0 1-1-1Z',
  users: 'M14 21v-2a6 5 0 0 0-12 0v2M8 3a4 4 0 1 0 .01 0M16 4a3.5 3.5 0 0 1 0 7m1 4q5 .5 5 6',
  calendar: 'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM7 3v4m10-4v4M3 10h18M8 15h2m4 0h2',
  box: 'M12 2 2.8 7.3v10L12 22l9-4.7v-10ZM3 7l9 5 9-5M12 12v10m-5-17L16 10v3',
  bell: 'M5 10a7 7 0 1 1 14 0c0 6 2 6 2 8H3c0-2 2-2 2-8M10 21q2 2 4 0',
  refresh: 'M20 5v5h-5M4 19v-5h5M4.6 8a8 8 0 0 1 15-1l.4 3M4 14l.4 3a8 8 0 0 0 15-1',
  settings:
    'M3 6h3m5 0h10M3 12h10m5 0h3M3 18h3m5 0h10M8.5 3.5a2.5 2.5 0 1 0 .01 0m7 6a2.5 2.5 0 1 0 .01 0m-7 6a2.5 2.5 0 1 0 .01 0',
  right: 'm9 6 6 6-6 6',
  back: 'm14 5-7 7 7 7',
  arrow: 'M3 12h17m-6-6 6 6-6 6',
  search: 'M10 3a7 7 0 1 0 .01 0m5 12 6 6',
  close: 'M6 6l12 12M6 18 18 6',
  check: 'm4 12 5 5 11-11',
  clock: 'M12 2a10 10 0 1 0 .01 0M12 6v6l4 2',
  file: 'M5 3h10l4 4v14H5ZM14 3v6h5M9 13h6m-6 4h4',
  laser: 'M4 3h16M8 3v6l4 4 4-4V3m-4 11v4m-4-3-3 3m11-3 3 3M3 21h18',
  thread: 'M6 3h12M6 21h12M8 3v18M16 3v18M8 9l8-3m-8 8 8-3m-8 8 8-3',
  robot: 'M4 8h16v12H4ZM12 8V3H9M8 13v1m8-1v1m-6 3h4M2 12v4m20-4v4',
  logout: 'M10 4H4v16h6M9 12h12m-5-5 5 5-5 5',
  lock: 'M5 10h14v11H5ZM8 10V7a4 4 0 0 1 8 0v3m-4 4v3',
  offline:
    'M3 3l18 18M2 9a17 17 0 0 1 4-2m4-1a17 17 0 0 1 12 3m-17 4q3-2 5-2m6 0 3 2m-11 4q4-3 8 0m-4 3h.1',
  mail: 'M3 5h18v14H3ZM3 5l9 8 9-8',
  plus: 'M4 12h16M12 4v16',
}
export const icon = (key) =>
  `<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${shapes[key] || shapes.box}"/></svg>`

// First specific match wins. No external icon service or title transmission.
Object.assign(shapes,{
  printer:'M3 21V4h18v17H3ZM4 8h16M9 8v4l3 2 3-2V8M7 18h10M10 16h4',
  mill:'M4 3h16M8 3v7h8V3M11 10v6l2 2v-8M3 21h18M5 18h3m8 0h3',
  vinyl:'M4 3h16v9H4ZM2 9h20M8 6h2M6 12v9h12v-9M9 18l3-4 3 4',
  pc:'M3 4h18v13H3ZM12 17v4M8 21h8M7 8l3 2-3 2m5 0h4',
  ai:'M10 3Q9 11 2 12q7 1 8 9 1-8 8-9-7-1-8-9ZM19 2v6m-3-3h6m-4 12v5m-2-2h4',
  game:'M8 6h8q4 0 5 7l1 5q-1 4-6-2H8q-5 6-6 2l1-5q1-7 5-7ZM6 11h4m-2-2v4m7-1h.1m2-2h.1',
  vr:'M3 6h18l1 9q0 3-4 3h-2l-4-4-4 4H6q-4 0-4-3ZM7 10v2m10-2v2',
  camera:'M3 7h4l2-3h6l2 3h4v13H3ZM12 9a4 4 0 1 0 .01 0',
  heat:'M3 15h18v5H3ZM7 12c4-4-4-5 0-9m5 9c4-4-4-5 0-9m5 9c4-4-4-5 0-9',
})
Object.assign(shapes,{
  gear: gearPath(12,12,7.8,10.3,8)+' M12 8.6a3.4 3.4 0 1 0 0 6.8 3.4 3.4 0 1 0 0-6.8Z',
  dice:'M7 3h10q4 0 4 4v10q0 4-4 4H7q-4 0-4-4V7q0-4 4-4ZM7.5 7.5h.2m8.6 0h.2M12 12h.2m-4.7 4.5h.2m8.6 0h.2',
  tablet:'M11 5H4q-2 0-2 2v11q0 2 2 2h15q2 0 2-2v-6M6 5v15M9 15l1-4 9-9 3 3-9 9ZM17 4l3 3',
  arrival:'M13 3h7v18h-7M3 12h12m-5-5 5 5-5 5',
  visitor:'M9 3a4 4 0 1 0 .01 0M2 21v-2q0-5 7-5t7 5v2m0-12h6m-3-3v6',
  warning:'M12 3 2 21h20ZM12 10v4m0 3v.2',
  invoice:'M5 3l3 2 4-2 4 2 3-2v18l-3-2-4 2-4-2-3 2ZM9 10h6m-6 4h3',
  resin:'M4 20V6q0-3 3-3h10q3 0 3 3v14ZM5 16h14M9 7h6m-3 0v2l-2 3h4l-2-3M8 19h2',
  stitch:'M3 12a9 8 0 1 0 18 0 9 8 0 1 0-18 0M10 4V2h4v2M7 14l3-4 3 4 4-6',
  press:'M3 21h18v-3H3ZM5 18V7h9v5M9 12h11v3H9ZM11 7l5-5h5',
  mold:'M3 17h4l2-6h6l2 6h4v4H3ZM7 3v5m5-5v5m5-5v5',
  chip:'M6 6h12v12H6ZM10 10h4v4h-4ZM9 3v3m6-3v3M9 18v3m6-3v3M3 9h3m-3 6h3m12-6h3m-3 6h3',
  solder:'M10 11l8-8 3 3-8 8ZM11 13l-6 6M2 21h10M4 4q4 1 2 5m-4 0 2 3',
  code:'M7 7l-5 5 5 5m10-10 5 5-5 5M14 4l-4 16',
  model:'M4 7l8-5 8 5v10l-8 5-8-5ZM4 7l8 5 8-5m-8 5v10M8 5l8 5v4',
  tools:'M14 5a5 5 0 0 0-5 7l-6 6a2 2 0 0 0 3 3l6-6a5 5 0 0 0 7-6l-4 3-3-3 3-4Z',
  studio:'M3 21V10l9-7 9 7v11ZM8 21v-6h8v6M12 9v2'
})
// A circular root and equal angular pitch at both icon and illustration sizes.
export function gearPath(cx,cy,root,tip,teeth){
  const point=(i,r)=>{
    const a=2*Math.PI*i/teeth
    return (cx+r*Math.sin(a)).toFixed(2)+' '+(cy-r*Math.cos(a)).toFixed(2)
  }
  let d='M'+point(-.28,root)
  for(let i=0;i<teeth;i++){
    d+='L'+point(i-.17,tip)+'A'+tip+' '+tip+' 0 0 1 '+point(i+.17,tip)
    d+='L'+point(i+.28,root)+'A'+root+' '+root+' 0 0 1 '+point(i+.72,root)
  }
  return d+'Z'
}
const families=[
  [/easy ?press|auto ?press|mug ?press|marquages? a chaud|\bpresses? (?:a |pour )?(?:chaud|thermiques?|textiles?|badges?)\b/,'press','amber'],
  [/vinyl|vinil|plotter|cricut|silhouette|cameo|scan n cut|scanncut|portrait [234]/,'vinyl','purple'],
  [/laser|lazer|gravure uv|xtool|x tool|beamo|flux hexa|glowforge|trotec/,'laser','amber'],
  [/\bcnc\b|fraisage|fraiseuse|usinage|defonceuse|snapmaker|carve/,'mill'],
  [/camera|webcam|photogrammetr|photograph|\bphoto\b|scan(?:ner)? 3d/,'camera'],
  [/\b(sla|msla|dlp|resine|formlabs|elegoo)\b|form [234]|form studio/,'resin','purple'],
  [/thermo ?form|mayku|formbox/,'mold','amber'],
  [/sublim|sawgrass/,'heat','amber'],
  [/\bpresses?\b/,'press','amber'],
  [/\b(krita|wacom|huion|procreate|cintiq|intuos|stylets?)\b|xp ?pen|tablettes? graphiques?|dessins? numeriques?/,'tablet','purple'],
  [/brod|xe ?1\b/,'stitch','purple'],
  [/couture|coudre|surjet|textile|f ?560|brother/,'thread','purple'],
  [/modeli[sz]|conception 3 ?d|\bcao\b|blender|tinkercad|fusion ?360|sketchup|freecad/,'model'],
  [/impress\w* 3 ?d|imprim\w* 3 ?d|\b(fdm|fff|pla|petg|bambu|prusa|prusa3d|prusaslicer|ultimaker|ender|mk[34]\w*)\b|core ?one/,'printer'],
  [/soud|brasure|brasage/,'solder','amber'],
  [/robot|lego spike|mindstorms|thymio/,'robot','green'],
  [/electroni|circuit|arduino|raspberry|micro ?bit|esp32|capteur/,'chip','green'],
  [/\b(vr|xr|casque virtuel)\b|realite virtuelle|oculus|meta quest/,'vr','purple'],
  [/\b(lan|gaming|gamer|esport)\b|jeux? video/,'game','purple'],
  [/\b(ia|ai|chatgpt)\b|intelligence artificielle/,'ai','purple'],
  [/programm|python|scratch|codage|javascript|codes? (?:source|informatique)/,'code','green'],
  [/informatique|linux|ordinateur|bureautique|\bpc\b/,'pc','green'],
  [/bricol|repar|menuiser|outillage|perceuse/,'tools']
]
export function activityIcon(title,description='',fallback='calendar'){
  const fold=s=>(s||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,' ')
  const name=fold(title), detail=fold(description)
  const subject=text=>{
    if(/\b(escape ?(?:games?|box(?:es)?|rooms?)|enigmes?|jeux? (?:de )?(?:societe|plateau|cartes)|puzzles?)\b/.test(text))return ['dice','purple']
    if(/\billustrations?\b/.test(text))return ['tablet','purple']
    if(/\bbadges?\b/.test(text))return ['press','amber']
  }
  // An explicit technique in either field wins over a generic project name.
  const match=families.find(([rule])=>rule.test(name)) || families.find(([rule])=>rule.test(detail))
  if(match)return match.slice(1)
  const topic=subject(name)||subject(detail)
  if(topic)return topic
  if(/\bcode\b/.test(name+' '+detail))return ['code','green']
  if(/gravure|decoupe|dessous (de )?(tasse|verre)/.test(name+' '+detail))return ['laser','amber']
  return [fallback,'neutral']
}
