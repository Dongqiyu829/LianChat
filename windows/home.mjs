const $=s=>document.querySelector(s)
const address=$('#address'), auto=$('#auto'), error=$('#error')
const primary=document.querySelector('meta[name=xindao-primary]').content
const startupKey='startup:'+primary
const recentKey=primary?'recent:'+primary:'recent'

function origin(raw){
  const value=raw.trim()
  if(value==='http://127.0.0.1:8818'||value==='http://127.0.0.1:8818/')return 'http://127.0.0.1:8818'
  if(!/^https:\/\/[a-zA-Z0-9.-]{1,253}(:[1-9]\d{0,4})?\/?$/.test(value))return ''
  try {
    const url=new URL(value)
    if(!url.hostname.includes('.')||url.hostname.endsWith('.invalid')||
       url.hostname.split('.').some(s=>!/^[a-z\d]([a-z\d-]{0,61}[a-z\d])?$/.test(s)))return ''
    return url.origin
  } catch {return ''}
}
function restore(key){
  try {return localStorage.getItem(key)} catch {return null}
}
function remember(key,value){
  try {localStorage.setItem(key,value);return true} catch {return false}
}
function showError(message){
  error.textContent=message
  error.hidden=false
}
let startup=origin(restore(startupKey)??primary)
function reflect(){
  const current=origin(address.value)
  auto.checked=!!current&&current===startup
  $('#restore').hidden=!primary||current===primary
  error.hidden=true
}

// Only the native cold-start URL is eligible. Returning from login, settings or
// Ctrl+Shift+H must always show the picker, even if the saved site is offline.
if(location.pathname==='/start'&&startup){
  location.replace(startup+'/')
}else{
  address.value=startup||origin(restore(recentKey)||'')||primary
  reflect()
  $('#welcome').hidden=false
}
address.oninput=reflect
$('#restore').onclick=()=>{
  address.value=primary
  reflect()
  address.focus()
}
auto.onchange=()=>{
  const target=origin(address.value)
  if(!target){
    auto.checked=false
    showError('请先输入可信的 HTTPS 根地址。')
    address.focus()
    return
  }
  const next=auto.checked?target:''
  if(!remember(startupKey,next)){
    reflect()
    showError('未能保存启动偏好，仍可手动连接。')
    return
  }
  startup=next
  remember(recentKey,target)
  reflect()
}
$('#connect').onsubmit=e=>{
  e.preventDefault()
  const target=origin(address.value)
  if(!target){
    showError('请填写 HTTPS 根地址，不要包含路径、账号或参数。')
    return
  }
  remember(recentKey,target)
  location.replace(target+'/')
}
$('#about').onclick=async()=>{
  $('#notice').showModal()
  $('#licenses').textContent=await (await fetch('/licenses.txt')).text()
}
$('#done').onclick=()=>$('#notice').close()
