'use strict';(() => {
const dialog=document.querySelector('#review-dialog'), title=dialog.querySelector('#review-dialog-title'), content=dialog.querySelector('.review-dialog-content');
let opener=null;
document.addEventListener('click',event=>{const target=event.target.closest('button[data-detail]');if(!target)return;const tmpl=document.getElementById(target.dataset.detail);if(!tmpl)return;const copy=tmpl.content.cloneNode(true);title.textContent=copy.querySelector('[data-title]')?.dataset.title||'상세 정보';content.replaceChildren(copy);opener=target;dialog.showModal();dialog.querySelector('.review-dialog-layout').scrollTop=0});
dialog.querySelector('.review-close').addEventListener('click',()=>dialog.close());
dialog.addEventListener('click',event=>{if(event.target===dialog)dialog.close()});
dialog.addEventListener('close',()=>{opener?.focus();opener=null});
document.querySelectorAll('.review-cover img').forEach(img=>{const fallback=img.parentElement.querySelector('.review-cover-fallback');const onFailure=()=>{img.hidden=true; if(fallback)fallback.hidden=false};img.addEventListener('error',onFailure,{once:true});if(img.complete&&!img.naturalWidth)onFailure();});
})();