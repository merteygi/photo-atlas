const assert=require('node:assert/strict')
const cities=require('./web/world.json').cities
async function test(){
const search=await require('./web/city-search.js').create(cities)
for(const [term,expected,kind] of [
  ['Nessebar','Nesebar','alias'],['Несебър','Nesebar','alias'],
  ['Nesebar','Nesebar','exact'],['Bükreş','Bucharest','alias'],
  ['București','Bucharest','alias'],['İzmir','İzmir','exact'],
  ['Izmir','İzmir','exact'],['Amsterdm','Amsterdam','suggestion'],
  ['Amsteradm','Amsterdam','suggestion'],['Amsterdamm','Amsterdam','suggestion']
]){
  const result=search(term)
  assert.ok(result.some(x=>x.row[2]===expected&&x.kind===kind),term)
  assert.ok(result.length<=8)
}
assert.equal(search('Nesebar')[0].kind,'exact')
assert.equal(search('Amsterdam')[0].kind,'exact')
assert.deepEqual(search('Varna').filter(r=>r.kind==='exact').map(r=>r.row),cities.filter(r=>r[2]==='Varna'))
assert.equal(search('')[0],undefined)
assert.equal(search('zzz').some(x=>x.kind==='suggestion'),false)
assert.equal(search('Nesseb')[0].row[2],'Nesebar')
assert.ok(search('Xmsterdam').some(r=>r.row[2]==='Amsterdam'))
assert.ok(search('Amstrdam').some(r=>r.row[2]==='Amsterdam'))
assert.deepEqual(search('42.65, 27.73'),[])
}
test().catch(error=>{console.error(error);process.exitCode=1})
