export const current='v0.1.0-beta.3'
// Only compare published x.y.z and x.y.z-beta.N tags. Never render release text or URLs.
export function parseTag(tag){
  if(typeof tag!=='string'||tag.length>44)return null
  const m=/^v(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})(?:-beta\.([1-9]\d{0,5}))?$/.exec(tag)
  return m?[+m[1],+m[2],+m[3],m[4]?+m[4]:Infinity]:null
}
function greater(tag,current){
  const next=parseTag(tag),base=parseTag(current)
  if(!next||!base)return false
  for(let i=0;i<4;i++)if(next[i]!==base[i])return next[i]>base[i]
  return false
}
export function newer(tag,current){
  return greater(tag,current)&&(current.includes('-beta.')||!tag.includes('-beta.'))
}
export function latest(items,current){
  if(!Array.isArray(items))throw Error('Invalid response')
  let result=''
  for(const item of items){
    const tag=item?.tag_name
    if(item?.draft!==false||!item.published_at||!parseTag(tag))continue
    if(item.prerelease===true&&!tag.includes('-beta.'))continue
    if(newer(tag,current)&&(!result||greater(tag,result)))result=tag
  }
  return result
}
