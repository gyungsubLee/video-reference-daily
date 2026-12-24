'use strict';
(() => {
  const field=document.querySelector('#search'), count=document.querySelector('#result-count'), cards=[...document.querySelectorAll('#reports [data-date]')];
  if(!field||!count)return;
  const filter=()=>{let visible=0;const query=field.value.trim().toLowerCase();for(const card of cards){card.hidden=!card.dataset.date.includes(query);if(!card.hidden)visible++;}count.textContent=visible+'개 리포트';};
  field.addEventListener('input',filter);filter();
})();
