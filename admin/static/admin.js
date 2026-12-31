document.querySelectorAll('[data-open]').forEach(b=>b.addEventListener('click',()=>document.getElementById(b.dataset.open).showModal()));
document.querySelectorAll('[data-close]').forEach(b=>b.addEventListener('click',()=>b.closest('dialog').close()));
document.querySelectorAll('.edit-entry').forEach(b=>b.addEventListener('click',()=>{const d=JSON.parse(b.dataset.row),m=document.getElementById('entry-modal'),f=m.querySelector('form');f.reset();Object.entries(d).forEach(([k,v])=>{if(f.elements[k])f.elements[k].value=v??''});m.showModal()}));
document.querySelectorAll('dialog').forEach(d=>d.addEventListener('click',e=>{if(e.target===d)d.close()}));


document.querySelectorAll('form[data-confirm]').forEach(f=>f.addEventListener('submit',e=>{if(!confirm(f.dataset.confirm))e.preventDefault()}));
document.querySelectorAll('[data-open="entry-modal"]').forEach(b=>b.addEventListener('click',()=>{const f=document.querySelector('#entry-modal form');f.reset();f.elements.entry_id.value=''}));

;(()=>{const sidebar=document.querySelector('.sidebar'),toggle=document.getElementById('admin-nav-toggle');if(!sidebar||!toggle)return;const mobile=window.matchMedia('(max-width:720px)');const set=collapsed=>{sidebar.dataset.navCollapsed=String(collapsed);toggle.setAttribute('aria-expanded',String(!collapsed));toggle.textContent=collapsed?'Menüyü aç':'Menüyü kapat'};set(mobile.matches);toggle.addEventListener('click',()=>set(sidebar.dataset.navCollapsed!=='true'));mobile.addEventListener('change',e=>set(e.matches))})();
