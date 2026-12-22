const $=id=>document.getElementById(id),key='tutor-ledger.session.v1';
const format=d=>[d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');
const newItem=topic=>({topic,interval:0,reps:0,ease:2.5,next_review:format(new Date())});
const sample=()=>['矩阵的秩','货币的时间价值','条件概率','现金流折现'].map(newItem);
let list=JSON.parse(sessionStorage.getItem(key)||'null')||sample(),index=0;
function score(t,q){
 if(q<3){t.reps=0;t.interval=1}
 else if(++t.reps===1)t.interval=1;
 else if(t.reps===2)t.interval=6;
 else{
  t.ease=Math.max(1.3,t.ease+.1-(5-q)*(.08+(5-q)*.02));
  const v=t.interval*t.ease;
  t.interval=Math.min(36500,Math.max(1,v%1===.5?2*Math.round(v/2):Math.round(v)))
 }
 const d=new Date();d.setDate(d.getDate()+t.interval);
 t.next_review=format(d);t.last_result=q;t.active=q>=3
}
function draw(){
 const t=list[index];sessionStorage.setItem(key,JSON.stringify(list));
 $('active').textContent=t.topic;$('count').textContent=(index+1)+' / '+list.length;
 $('history').textContent='连续答对 '+t.reps+' 次 · 难度系数 '+t.ease.toFixed(2);
 $('fill').style.width=(list.filter(x=>x.interval).length/list.length*100)+'%';
 $('total').textContent=list.filter(x=>x.next_review<=format(new Date())).length+' 项到期';
 $('next').replaceChildren();$('next').dataset.reviewed=t.interval?'yes':'no';
 let line=document.createElement('strong');line.textContent=t.interval?'下次复习 · '+t.next_review:'从一次自测开始';
 $('next').append(line,t.interval?'本次 '+t.last_result+' 分，间隔 '+t.interval+' 天。'+(t.active?'':'建议重新学习一次。'):'连续评分可以模拟多轮复习，观察间隔如何变化。');
 $('items').replaceChildren(...list.map((item,i)=>{
 const b=document.createElement('button'),l=document.createElement('span'),r=document.createElement('small');
 b.setAttribute('aria-pressed',i===index);l.textContent=item.topic;r.textContent=item.interval?item.next_review:'待自测';b.append(l,r);
 b.onclick=()=>{index=i;draw()};return b
 }))
}
$('ratings').onclick=e=>{if(e.target.dataset.q!==undefined){score(list[index],Number(e.target.dataset.q));draw()}};
$('add').form.onsubmit=e=>{e.preventDefault();const title=$('topic').value.trim();if(!title)return;
 index=list.findIndex(t=>t.topic===title);if(index<0)index=list.push(newItem(title))-1;
 $('topic').value='';$('message').textContent='已选中「'+title+'」';draw();$('items').lastChild.scrollIntoView({block:'nearest'})};
$('reset').onclick=()=>{list=sample();index=0;$('message').textContent='';draw()};draw();

