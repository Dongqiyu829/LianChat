export const $=q=>document.querySelector(q)
export function el(tag,cls='',value='') {
  const n=document.createElement(tag)
  n.className=cls
  n.textContent=value
  return n
}
export function btn(title,fn,cls='') {
  const b=el('button',cls,title)
  b.onclick=guard(fn)
  return b
}
let timer
export function toast(text) {
  const host=document.querySelector('dialog[open]')||document.body
  host.append($('#toast'))
  $('#toast').textContent=text
  $('#toast').hidden=false
  clearTimeout(timer)
  timer=setTimeout(()=>$('#toast').hidden=true,3800)
}
export const guard=fn=>async (...args)=>{
  try {await fn(...args)}
  catch(e) {toast(e.name==='TypeError'||e.name==='AbortError'?'网络或数据异常，请稍后重试':e.message||'操作失败')}
}
const icons={
  chat:'M21 11a9 8 0 1 1-17 4l-1 5 5-2M3 11a9 8 0 0 1 18 0M8 11h.1M12 11h.1M16 11h.1',
  people:'M15 21v-2a6 5 0 0 0-12 0v2M9 3a4 4 0 1 0 .01 0M16 4q6 3 0 7M18 14q4 1 4 6',
  settings:'M9 4l1-2h4l1 2 2 1 2-.2 2.2 3.7L20 11v2l1.2 2.5L19 19l-2-.2-2 1-1 2h-4l-1-2-2-1-2 .2-2.2-3.5L4 13v-2L2.8 8.5 5 4.8 7 5zM12 8.5a3.5 3.5 0 1 0 .01 0',
  plus:'M12 4v16M4 12h16',search:'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0M16 16l5 5',
  back:'M15 5l-7 7 7 7',more:'M5 12h.3M12 12h.3M19 12h.3',close:'M6 6l12 12M6 18 18 6',
  phone:'M8 3H5Q2 3 3 8q3 11 14 13 4 .5 4-3v-3l-5-2-2 2q-4-2-5-5l2-2z',
  smile:'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 0 1 19 0M9 9v.6M15 9v.6M8 14q4 5 8 0',
  folder:'M2 7q0-3 2-3h6l2 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2Zm1 3h18',
  lock:'M7 10V8a5 5 0 0 1 10 0v2M6 10h12q2 0 2 2v7q0 2-2 2H6q-2 0-2-2v-7q0-2 2-2M12 14v3',
  send:'M3 10 21 3l-6 18-4-8zM11 13 21 3',
  file:'M6 2h8l5 5v15H5V2zM14 2v6h5M9 12h6M9 16h4',
  download:'M12 3v13M7 11l5 5 5-5M4 17v4h16v-4'
}
export function icon(name) {
  const ns='http://www.w3.org/2000/svg'
  const svg=document.createElementNS(ns,'svg'),path=document.createElementNS(ns,'path')
  svg.setAttribute('viewBox','0 0 24 24')
  path.setAttribute('d',icons[name])
  svg.append(path)
  return svg
}
for(const b of document.querySelectorAll('[data-icon]')) b.append(icon(b.dataset.icon))
export function avatar(name,kind='') {
  const n=el('span','avatar')
  if(kind==='assistant') {n.classList.add('assistant');n.append(icon('folder'))}
  else if(kind==='group') {n.classList.add('mountain');n.append(el('i'))}
  else {
    const styles={'林夏':'sun','周野':'sea','沈舟':'forest','陈默':'night'}
    const style=styles[name]
    if(style) {n.classList.add(style);n.append(el('i'))}
    else {n.classList.add('color'+(name.charCodeAt(0)%4));n.textContent=Array.from(name)[0]}
  }
  return n
}
export function modal(title,...children) {
  document.body.append($('#toast'))
  $('#modal b').textContent=title
  $('#content').replaceChildren(...children)
  if(!$('#modal').open) $('#modal').showModal()
  return $('#content')
}
export const close=()=>$('#modal').close()
$('#close').onclick=close
export function save(bytes,name) {
  const a=el('a')
  a.href=URL.createObjectURL(new Blob([bytes],{type:'application/octet-stream'}))
  a.download=name.replace(/[<>:"/\\|?*\u0000-\u001F\u202A-\u202E\u2066-\u2069]/g,'_').slice(0,150)||'download'
  document.body.append(a)
  a.click()
  a.remove()
  setTimeout(()=>URL.revokeObjectURL(a.href),60000)
}
export function switchServer(){
  const address=el('input')
  address.placeholder='https://chat.example.com'
  modal('连接其他服务器',el('p','','仅打开你信任的服务器。账号、密钥和消息不会随跳转传递。'),address,
    btn('打开独立站点',()=>{
      const url=new URL(address.value.trim())
      if(url.protocol!=='https:'||url.username||url.password||url.href!==url.origin+'/') throw Error('请填写完整 HTTPS 站点根地址')
      location.assign(url.origin)
    },'primary'))
}
