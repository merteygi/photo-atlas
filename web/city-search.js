// Names are normalized once. Keep the original display name and coordinates.
const CitySearch=(()=>{
const groups = [
  ['nesebar','nessebar','nessebur','несебър'],
  ['bucharest','bucuresti','bukres'],
  ['izmir','smyrna'], ['istanbul','constantinople'],
  ['amsterdam'], ['the hague','den haag','lahey'],
  ['antwerp','antwerpen','anvers'], ['brussels','bruxelles','brussel','bruksel'],
  ['cologne','koln','koeln'], ['munich','munchen','muenchen','munih'],
  ['vienna','wien','viyana'], ['prague','praha','prag'],
  ['athens','athina','atina'], ['warsaw','warszawa','varsova'],
  ['rome','roma'], ['venice','venezia','venedik'], ['florence','firenze','floransa'],
  ['lisbon','lisboa','lizbon'], ['sofia','sofya','софия'], ['varna','варна'],
  ['brasov'], ['transylvania','transilvania','transilvanya'], ['romania','romanya']
]
function oneEdit(a,b){
  if(Math.abs(a.length-b.length)>1)return false
  if(a.length>b.length)return oneEdit(b,a)
  let i=0
  while(i<a.length&&a[i]===b[i])i++
  if(a.length!==b.length)return a.slice(i)===b.slice(i+1)
  if(i===a.length)return false
  return a.slice(i+1)===b.slice(i+1)||
    (a[i]===b[i+1]&&a[i+1]===b[i]&&a.slice(i+2)===b.slice(i+2))
}
const fold=s=>s.trim().toLowerCase().normalize('NFD').replace(/\p{M}/gu,'').replaceAll('ı','i').replace(/\s+/g,' ')
const aliases=new Map(groups.flatMap(group=>group.map(name=>[name,group])))
function alternatives(term){return aliases.get(term)||[term]}
async function create(rows){
  const starts=new Map(),ends=new Map(),initials=new Map()
  function append(index,key,item){
    if(!index.has(key))index.set(key,[])
    index.get(key).push(item)
  }
  let start=performance.now(),count=0
  for(const row of rows){
    if(++count%512===0&&performance.now()-start>8){
      await new Promise(resolve=>setTimeout(resolve,0))
      start=performance.now()
    }
    const name=fold(row[2]),item={row,name}
    append(starts,name.slice(0,2),item)
    if((initials.get(name[0])||[]).length<8)append(initials,name[0],item)
    append(ends,name.slice(-2),item)
  }
  return input=>{
    const term=fold(input)
    if(!term||term.length>100)return []
    const results=[],seen=new Set()
    function add(item,kind){
      if(seen.has(item.row)||results.length>=8)return
      seen.add(item.row)
      results.push({row:item.row,kind})
    }
    const prefix=term.length===1 ? initials.get(term)||[] : starts.get(term.slice(0,2))||[]
    for(const item of prefix)if(item.name===term)add(item,'exact')
    for(const alias of alternatives(term)){
      if(alias===term)continue
      for(const item of starts.get(alias.slice(0,2))||[])if(item.name===alias)add(item,'alias')
    }
    if(term.length>=3&&!aliases.has(term)){
      for(const group of groups){
        if(!group.some(name=>name.startsWith(term)))continue
        for(const name of group){
          if(name.startsWith(term))continue
          for(const item of starts.get(name.slice(0,2))||[])if(item.name===name)add(item,'alias')
        }
      }
    }
    for(const item of prefix){
      if(results.length===8)break
      if(item.name.startsWith(term))add(item,'prefix')
    }
    if(term.length>=5&&results.length<8&&!results.some(x=>x.kind==='exact'||x.kind==='alias')){
      const near=[]
      // One edit in a five-character word leaves its first or last pair intact.
      for(const bucket of [prefix,ends.get(term.slice(-2))||[]]){
        for(const item of bucket)if(oneEdit(term,item.name))near.push(item)
      }
      near.sort((a,b)=>b.row[3]-a.row[3])
      for(const item of near)add(item,'suggestion')
    }
    return results
  }
}
return {create,alternatives}
})()
if(typeof module!=='undefined')module.exports=CitySearch
