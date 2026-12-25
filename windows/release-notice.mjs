import {current,newer} from './release-version.mjs'
const source='https://notices.lianchat.invalid'
const repo='https://github.com/Dongqiyu829/LianChat/releases'
const home=location.origin==='https://home.lianchat.invalid'
const local=['https://local.lianchat.invalid','https://demo.lianchat.invalid'].includes(location.origin)
const $=s=>document.querySelector(s)
const status=$('#version-status'), manual=$('#check-version')
const key='release:'+current
const remember=(k,v)=>{try{localStorage.setItem(k,v)}catch{}}
const read=k=>{try{return localStorage.getItem(k)}catch{return null}}
let pending=false,nextCheck
function schedule(delay){
  clearTimeout(nextCheck)
  nextCheck=setTimeout(()=>{if(!document.hidden)check()},delay)
}
function display(tag){
  if(!newer(tag,current)||read('dismissed')===tag||$('#release-note'))return
  const note=document.createElement('section')
  note.id='release-note'
  note.dataset.tag=tag
  note.setAttribute('role','status')
  const link=document.createElement('a')
  link.href=repo
  link.target='_blank'
  link.rel='noopener noreferrer'
  link.textContent='新版 '+tag+' · 去 GitHub\u00a0↗'
  link.title='前往信道发布页，手动下载新版'
  const close=document.createElement('button')
  close.type='button'
  close.title='不再提醒此版本'
  close.setAttribute('aria-label',close.title)
  close.textContent='×'
  close.onclick=()=>{remember('dismissed',tag);note.remove()}
  note.append(link,close)
  document.body.append(note)
  if(!home&&$('#host')){
    const gate=$('#gate')
    if(gate.hidden)$('#host').before(note)
    else {
      const observer=new MutationObserver(()=>{
        if(!note.isConnected||gate.hidden)observer.disconnect()
        if(note.isConnected&&gate.hidden)$('#host').before(note)
      })
      observer.observe(gate,{attributes:true,attributeFilter:['hidden']})
    }
  }
}
function check(force=false){
  if(pending)return
  if(!force){
    const now=Date.now(),until=Number(read(key))
    if(until>now&&until-now<=86400000){
      display(read(key+':version'))
      schedule(until-now)
      return
    }
  }
  pending=true
  if(manual)manual.disabled=true
  if(status)status.textContent='正在查询 GitHub 发布信息…'
  const frame=document.createElement('iframe')
  frame.hidden=true
  frame.referrerPolicy='no-referrer'
  frame.src=source+'/release-check.html'
  const timer=setTimeout(()=>finish(null),8500)
  function finish(tag){
    clearTimeout(timer)
    window.removeEventListener('message',receive)
    frame.remove()
    pending=false
    if(manual)manual.disabled=false
    if(tag!==''&&!newer(tag,current)){
      if(status)status.textContent='暂时无法查询版本，仍可正常使用。'
      remember(key+':version','')
      remember(key,String(Date.now()+3600000))
      schedule(3600000)
      return
    }
    remember(key+':version',tag)
    remember(key,String(Date.now()+86400000))
    schedule(86400000)
    if(status)status.textContent=tag?'可前往 GitHub 查看信道 '+tag+'。':'没有检测到更新版本。'
    if($('#release-note')?.dataset.tag!==tag)$('#release-note')?.remove()
    display(tag)
  }
  function receive(e){
    if(e.source===frame.contentWindow&&e.origin===source)finish(e.data?.xindaoRelease)
  }
  window.addEventListener('message',receive)
  document.body.append(frame)
}
if(manual)manual.onclick=()=>check(true)
if(!local&&(!home||!$('#welcome').hidden)){
  // No background requests while minimized. Recheck the cache after resuming.
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)schedule(2400)})
  schedule(2400)
}
