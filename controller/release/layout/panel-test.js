const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const out = process.argv[2]
const html = fs.readFileSync(out + '/main/web/index.html', 'utf8')
const reports = fs.readFileSync(out + '/reports65', 'utf8').trim().split('\n').map(x => JSON.parse(x))
const panel = {}
const button = {}
const context = {document: {getElementById(id) {assert.equal(id, 'cardLayout'); return panel}}}
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => new vm.Script(m[1]))
assert.match(html, /onclick="inspectLinuxCard\(this\)"/)
scripts[0].runInNewContext(context)
async function display(data, expected) {
  context.fetch = async (url,options) => {
    assert.equal(url, '/api/linux-layout')
    assert.equal(options.cache, 'no-store')
    assert.equal(button.disabled, true)
    if (!data) throw new Error('Disconnected')
    return {ok:data.ok, json:async () => data}
  }
  await context.inspectLinuxCard(button)
  assert.equal(button.disabled, false)
  assert.match(panel.textContent, expected)
  if (!data?.start) assert.doesNotMatch(panel.textContent, /Proposed/)
}
async function test() {
  await display(reports[0], /Slot 1 +FAT32.*\n\n.*\nProposed slot 3 +sectors 16777216–50331647/)
  await display(reports[1], /Slot 3 already has/)
  await display(reports[2], /Largest usable gap +28222784 sectors/)
  await display({ok:false,msg:'busy'}, /Inspection failed. busy/)
  await display(null, /Disconnected/)
  console.log('PASS preview panel, occupied, fragmented, busy and disconnected')
}
test().catch(err => {console.error(err); process.exitCode = 1})
