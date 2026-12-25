export const desktop=!!globalThis.document?.querySelector('meta[name=lian-windows]')
export const offline=desktop&&['https://demo.lianchat.invalid','https://local.lianchat.invalid'].includes(location.origin)
export const errors={
  account_exists:'名称已被使用',wrong_server:'服务器身份已改变',invalid_invite:'邀请口令错误',
  unauthorized:'账号凭证已失效',rate_limited:'操作过于频繁，请稍后再试',quota:'已达到 256 MiB 文件配额',
  invalid_request:'请求格式有误',not_member:'你不是该会话成员',too_large:'内容过大',
  storage_unavailable:'服务器存储暂不可用',duplicate:'消息已提交',not_found:'没有找到该内容'
}
export async function api(path,account,body) {
  if(offline)return (await import('./local.mjs')).localApi(path,account,body)
  const headers={}
  if(account) headers.Authorization='Bearer '+account.token
  if(body) headers['Content-Type']='application/json'
  const ctrl=new AbortController(), timeout=setTimeout(()=>ctrl.abort(),body?.file?90000:15000)
  try {
    const r=await fetch('/v1/'+path,{method:body?'POST':'GET',redirect:'error',credentials:'omit',
      headers,body:body?JSON.stringify(body):undefined,signal:ctrl.signal})
    if(r.ok && path.startsWith('files/')) return r.arrayBuffer()
    const j=await r.json()
    if(!r.ok) throw Error(errors[j.error]||'请求失败，请稍后再试')
    return j
  } finally {clearTimeout(timeout)}
}
export function register(server,a,invite) {
  return api('register',null,{server,id:a.id,name:a.name,pub:a.pub,token:a.token,invite})
}
