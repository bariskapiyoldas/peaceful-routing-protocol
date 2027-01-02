// Minimal lab peer for two fixed identities, one external adjacency and synthetic routes.
import {createHash, createHmac, timingSafeEqual} from 'node:crypto';
import {createInterface} from 'node:readline';
import assert from 'node:assert/strict';

const version = Number(process.argv[2]);
assert([2, 3].includes(version));
const boot = BigInt(process.argv[3] ?? '1');
assert(boot > 0n && boot < (1n << 32n));
const session = 9000n + boot;
let tx = boot << 32n, rx = -1n, full = false, ack = 0n, learned = false;
const tag = data => createHmac('sha256', Buffer.alloc(32, 90)).update(data).digest().subarray(0, 16);

function packet(type, body) {
  const h = Buffer.alloc(24);
  h.write('PRPc');
  h[4] = version;
  h[5] = type;
  h.writeUInt16BE(body.length, 6);
  h.writeUInt32BE(2, 8);
  h.writeUInt32BE(65002, 12);
  h.writeBigUInt64BE(++tx, 16);
  const data = Buffer.concat([h, body]);
  return Buffer.concat([data, tag(data)]).toString('hex');
}

function initialHello() {
  const hello = Buffer.alloc(46);
  hello.writeUInt32BE(1, 0);
  hello.writeBigUInt64BE(session, 24);
  return packet(1, hello);
}

function receive(hex) {
  const p = Buffer.from(hex, 'hex');
  assert(p.length >= 40 && timingSafeEqual(tag(p.subarray(0, -16)), p.subarray(-16)));
  assert.equal(p.toString('ascii', 0, 4), 'PRPc');
  if (p[4] !== version) return [];
  assert.equal(p.readUInt32BE(8), 1);
  assert.equal(p.readUInt32BE(12), 65001);
  const b = p.subarray(24, -16);
  assert.equal(b.length, p.readUInt16BE(6));
  const seq = p.readBigUInt64BE(16);
  if (seq <= rx) return [];
  rx = seq;
  if (p[5] === 1) {
    assert.equal(b.readUInt32BE(0), 1);
    assert.equal(b.length, 46 + 4 * b.readUInt16BE(44));
    full = b.length === 50 && b.readUInt32BE(46) === 2 && b.readBigUInt64BE(32) === session;
    const reply = Buffer.alloc(50);
    reply.writeUInt32BE(1, 0);
    reply.writeBigUInt64BE(b.readBigUInt64BE(4), 12);
    reply.writeBigUInt64BE(session, 24);
    reply.writeBigUInt64BE(b.readBigUInt64BE(24), 32);
    reply.writeUInt32BE(Number(tx & 0xffffffffn), 40);
    reply.writeUInt16BE(1, 44);
    reply.writeUInt32BE(1, 46);
    return [packet(1, reply)];
  }
  assert(full);
  if (p[5] === 5) {
    assert.equal(b.length, 12);
    assert.equal(b.readUInt32BE(0), 0);
    ack = b.readBigUInt64BE(4);
    return [];
  }
  assert.equal(p[5], 4);
  assert.equal(b.length, 27);
  assert.equal(b.readUInt32BE(0), 1);
  assert.equal(b.readUInt32BE(12), 0xc0000200);
  assert.equal(b[16], 24);
  assert.equal(b[22], 1);
  assert.equal(b.readUInt32BE(23), 65001);
  learned = true;
  const reply = Buffer.alloc(12);
  reply.writeBigUInt64BE(b.readBigUInt64BE(4), 4);
  return [packet(5, reply)];
}

function snapshot(count, revision) {
  assert(full);
  const body = Buffer.alloc(12 + count * 15);
  body.writeUInt32BE(count);
  body.writeBigUInt64BE(BigInt(revision), 4);
  for (let i = 0; i < count; ++i) {
    const pos = 12 + 15 * i;
    body.writeUInt32BE(0x0a000000 + 256 * i, pos);
    body[pos + 4] = 24;
    body[pos + 10] = 1;
    body.writeUInt32BE(65002, pos + 11);
  }
  if (version === 2 || body.length <= 1100) return [packet(4, body)];
  const digest = createHash('sha256').update(body).digest();
  const parts = [];
  for (let i = 0; i * 1100 < body.length; ++i) {
    const header = Buffer.alloc(39);
    header[0] = 4;
    header.writeUInt32BE(body.length, 1);
    header.writeUInt16BE(i, 5);
    digest.copy(header, 7);
    parts.push(packet(6, Buffer.concat([header, body.subarray(i * 1100, (i + 1) * 1100)])));
  }
  return parts;
}

for await (const line of createInterface({input: process.stdin})) {
  const cmd = JSON.parse(line);
  const packets = cmd.start ? [initialHello()] : cmd.rx ? cmd.rx.flatMap(receive) : snapshot(cmd.count, cmd.revision);
  console.log(JSON.stringify({packets, full, learned, ack: Number(ack)}));
}
