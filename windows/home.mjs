const $=s=>document.querySelector(s)
const address=$('#address')
try {address.value=localStorage.getItem('recent')||''} catch {}
$('#connect').onsubmit=e=>{
  e.preventDefault()
  try {
    const url=new URL(address.value.trim())
    if((url.protocol!=='https:'&&url.origin!=='http://127.0.0.1:8818') ||
        url.href!==url.origin+'/'||url.hostname.endsWith('.invalid'))throw Error()
    try {localStorage.setItem('recent',url.origin)} catch {}
    location.replace(url.origin+'/')
  } catch {
    $('#error').textContent='请填写 HTTPS 站点根地址，不要包含路径、账号或参数。'
    $('#error').hidden=false
  }
}
$('#about').onclick=async()=>{
  $('#notice').showModal()
  $('#licenses').textContent=await (await fetch('/licenses.txt')).text()
}
$('#done').onclick=()=>$('#notice').close()
