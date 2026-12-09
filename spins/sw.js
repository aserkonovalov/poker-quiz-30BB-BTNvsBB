/* Spin & Go Trainer service worker: network first (always the latest version online), cached copy when offline. */
const CACHE="spin-trainer-v2";
const CORE=["./Spin_Trainer.html","./riviera-logo.png","./manifest.webmanifest","./icon-192.png","./icon-512.png","./apple-touch-icon.png","./memes/Q8.webp","./memes/T2.webp","./memes/QT.webp","./memes/Well_done.webp","./memes/Great_job.webp"];
self.addEventListener("install",e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll(CORE)).then(()=>self.skipWaiting()));});
self.addEventListener("activate",e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()));});
self.addEventListener("fetch",e=>{
  const r=e.request;
  if(r.method!=="GET"||new URL(r.url).origin!==self.location.origin)return;
  e.respondWith(fetch(r).then(res=>{
    if(res&&res.ok){const copy=res.clone();caches.open(CACHE).then(c=>c.put(r,copy));}
    return res;
  }).catch(()=>caches.match(r,{ignoreSearch:true}).then(m=>m||caches.match("./Spin_Trainer.html"))));
});
