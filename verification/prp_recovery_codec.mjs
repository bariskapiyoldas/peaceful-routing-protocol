// Independent Node.js implementation of the experimental recovery record.
// No Python imports, external modules, or network access.
import assert from 'node:assert/strict';
import { createHmac, timingSafeEqual } from 'node:crypto';
import { readFileSync } from 'node:fs';
const label = Buffer.from('PRP-RECOVERY-1\0', 'ascii');
const key = Buffer.from(Array.from({length: 32}, (_, i) => i));
const max = (1n << 64n) - 1n;
const validID = s => typeof s === 'string' && /^[A-Za-z0-9_.-]{1,64}$(?![\s\S])/.test(s);
function validate(m) {
  assert(Number.isInteger(m.kind) && m.kind >= 1 && m.kind <= 7);
  for (const n of [m.epoch, m.pairs, m.generation, m.barrier])
    assert(typeof n === 'bigint' && n >= 0n && n <= max);
  assert(m.epoch > 0n && m.generation > 0n);
  assert(m.kind === 1 ? m.barrier === 0n : m.barrier > 0n);
  for (const id of [m.domain, m.sender, m.receiver, m.flow]) assert(validID(id));
  assert(m.sender !== m.receiver);
  assert(/^[a-f0-9]{64}$(?![\s\S])/.test(m.digest));
  for (const nodes of [m.primary, m.target]) {
    assert(nodes.length >= 2 && nodes.length <= 16 && nodes.every(validID));
    assert(new Set(nodes).size === nodes.length);
  }
  assert(m.primary[0] === m.target[0] && m.primary.at(-1) === m.target.at(-1));
  const edgeSet = nodes => nodes.slice(1).map((v,i) => nodes[i] + ':' + v);
  assert(!edgeSet(m.primary).some(edge => edgeSet(m.target).includes(edge)));
}
function mac(body) {
  return createHmac('sha256',key).update(label).update(body).digest();
}
function encode(m) {
  validate(m);
  const values = [];
  const id = s => {values.push(Buffer.from([s.length]), Buffer.from(s,'ascii'));};
  for (const s of [m.domain,m.sender,m.receiver,m.flow]) id(s);
  for (const nodes of [m.primary,m.target]) {
    values.push(Buffer.from([nodes.length]));
    for (const n of nodes) id(n);
  }
  const payload = Buffer.concat(values);
  const header = Buffer.alloc(72);
  header.write('PRPR',0,'ascii');
  header[4] = 1;
  header[5] = m.kind;
  header.writeUInt16BE(payload.length,6);
  for (const [i,n] of [m.epoch,m.pairs,m.generation,m.barrier].entries())
    header.writeBigUInt64BE(n,8+8*i);
  Buffer.from(m.digest,'hex').copy(header,40);
  const body = Buffer.concat([header,payload]);
  assert(body.length+32 <= 4096);
  return Buffer.concat([body,mac(body)]);
}
function decode(frame) {
  assert(frame.length >= 104 && frame.length <= 4096);
  const data = frame.subarray(0,-32);
  assert(timingSafeEqual(mac(data), frame.subarray(-32)));
  assert(data.subarray(0,4).equals(Buffer.from('PRPR')) && data[4] === 1);
  assert(data.readUInt16BE(6) === data.length-72);
  let cursor = 72;
  const take = () => {
    assert(cursor < data.length);
    return data[cursor++];
  };
  const id = () => {
    const n = take();
    assert(n > 0 && n <= 64 && cursor+n <= data.length);
    // latin1 preserves high bits, which the identifier check then rejects.
    const s = data.subarray(cursor,cursor+n).toString('latin1');
    cursor += n;
    return s;
  };
  const path = () => {
    const n = take();
    assert(n >= 2 && n <= 16);
    return Array.from({length:n}, id);
  };
  const m = {kind:data[5], epoch:data.readBigUInt64BE(8),
             pairs:data.readBigUInt64BE(16), generation:data.readBigUInt64BE(24),
             barrier:data.readBigUInt64BE(32), digest:data.subarray(40,72).toString('hex'),
             domain:id(), sender:id(), receiver:id(), flow:id(), primary:path(), target:path()};
  assert(cursor === data.length);
  validate(m);
  return m;
}
const vector = {kind:4, epoch:2n, pairs:3n, generation:4n, barrier:5n, digest:'ab'.repeat(32),
                domain:'blue', sender:'delivery', receiver:'writer', flow:'x',
                primary:['a','b','d'], target:['a','e','d']};
const fixture = Buffer.from(readFileSync(new URL('./prp_recovery_vector.hex', import.meta.url),
                                      'utf8').replace(/\s/g,''),'hex');
assert.deepEqual(encode(vector),fixture);
assert.deepEqual(decode(fixture),vector);
for (let i=0;i<fixture.length;i++) {
  const damaged = Buffer.from(fixture); damaged[i] ^= 1;
  assert.throws(()=>decode(damaged));
}
// Cross-implementation vectors cover every message kind and the full uint64 range.
const grid = readFileSync(new URL('./prp_recovery_grid.hex', import.meta.url),'utf8').trim().split('\n');
assert.equal(grid.length,14);
for (let i=0;i<grid.length;i++) {
  const kind = i%7+1;
  const n = i<7 ? 1n : max;
  const expected = {...vector,kind,epoch:n,pairs:n,generation:n,barrier:kind===1?0n:n};
  const raw = Buffer.from(grid[i],'hex');
  assert.deepEqual(encode(expected),raw);
  assert.deepEqual(decode(raw),expected);
}
console.log('15 PRP recovery vectors match; all single-byte bit flips rejected');
