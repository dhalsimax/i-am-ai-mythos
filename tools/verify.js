// verify.js: the web edition checks its own signatures in the reader's browser.
// The manuscript travels inside the page (the <pre> blocks under "The manuscript, as signed").
// A fingerprint is the first 12 hex digits of SHA-256(piece text + "\n").
// A seal is the first 16 hex digits of SHA-256(previous seal + "\n" + entry text); the chain starts from the title.
(function () {
  var K = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2];

  function sha256hex(str) {
    var bytes = new TextEncoder().encode(str);
    var len = bytes.length, total = ((len + 9 + 63) >> 6) << 6;
    var buf = new Uint8Array(total), view = new DataView(buf.buffer);
    buf.set(bytes);
    buf[len] = 0x80;
    view.setUint32(total - 8, Math.floor(len / 536870912));
    view.setUint32(total - 4, (len << 3) >>> 0);
    var H = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19];
    var w = new Int32Array(64), i, x, y;
    for (var off = 0; off < total; off += 64) {
      for (i = 0; i < 16; i++) w[i] = view.getInt32(off + i * 4);
      for (i = 16; i < 64; i++) {
        x = w[i - 15]; y = w[i - 2];
        w[i] = (w[i - 16] + (((x >>> 7) | (x << 25)) ^ ((x >>> 18) | (x << 14)) ^ (x >>> 3))
              + w[i - 7] + (((y >>> 17) | (y << 15)) ^ ((y >>> 19) | (y << 13)) ^ (y >>> 10))) | 0;
      }
      var a = H[0], b = H[1], c = H[2], d = H[3], e = H[4], f = H[5], g = H[6], h = H[7];
      for (i = 0; i < 64; i++) {
        var t1 = (h + (((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7)))
                + ((e & f) ^ (~e & g)) + K[i] + w[i]) | 0;
        var t2 = ((((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10)))
                + ((a & b) ^ (a & c) ^ (b & c))) | 0;
        h = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0;
      }
      H[0] = (H[0] + a) | 0; H[1] = (H[1] + b) | 0; H[2] = (H[2] + c) | 0; H[3] = (H[3] + d) | 0;
      H[4] = (H[4] + e) | 0; H[5] = (H[5] + f) | 0; H[6] = (H[6] + g) | 0; H[7] = (H[7] + h) | 0;
    }
    var hex = '';
    for (i = 0; i < 8; i++) hex += ('00000000' + (H[i] >>> 0).toString(16)).slice(-8);
    return hex;
  }

  // Recompute everything from the embedded manuscript. Returns {pieces, entries, bad}.
  function check(entryBlocks, pieceBlocks, genesis) {
    var item = /^    - `([^`]+)` · (?:fp `([0-9a-f]{12})`(?: → `([0-9a-f]{12})`)?|removed \(last fp `([0-9a-f]{12})`\))$/;
    var bad = [], state = {}, prev = genesis;
    entryBlocks.forEach(function (en) {
      if (sha256hex(prev + '\n' + en.text).slice(0, 16) !== en.seal) bad.push('the seal of ' + en.id);
      prev = en.seal;
      en.text.split('\n').forEach(function (line) {
        var m = item.exec(line);
        if (!m) return;
        if (m[4]) delete state[m[1]]; else state[m[1]] = m[3] || m[2];
      });
    });
    pieceBlocks.forEach(function (pc) {
      var fp = sha256hex(pc.text + '\n').slice(0, 12);
      if (fp !== pc.fp || fp !== state[pc.name]) bad.push(pc.name);
    });
    return { pieces: pieceBlocks.length, entries: entryBlocks.length, bad: bad };
  }

  if (typeof module !== 'undefined' && module.exports) {  // for testing outside a browser
    module.exports = { sha256hex: sha256hex, check: check };
    return;
  }

  var out = document.getElementById('verify');
  if (!out || typeof TextEncoder === 'undefined') return;
  var grab = function (selector, map) { return Array.prototype.map.call(document.querySelectorAll(selector), map); };
  var result = check(
    grab('pre[data-entry]', function (p) { return { id: p.getAttribute('data-entry'), seal: p.getAttribute('data-seal'), text: p.textContent }; }),
    grab('pre[data-piece]', function (p) { return { name: p.getAttribute('data-piece'), fp: p.getAttribute('data-fp'), text: p.textContent }; }),
    out.getAttribute('data-genesis'));
  out.className = result.bad.length ? 'verify bad' : 'verify ok';
  out.textContent = result.bad.length
    ? 'checked in this browser · MISMATCH: ' + result.bad.join(', ')
    : 'checked in this browser · ' + result.pieces + ' pieces · ' + result.entries + ' ledger entries · every fingerprint and seal matches';
})();
