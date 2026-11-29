const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('../server');

test('server disables identifying headers and installs bounded body parsers', () => {
  assert.equal(app.disabled('x-powered-by'), true);
  const middlewareNames = (app._router || app.router).stack.map((entry) => entry.name);
  assert.ok(middlewareNames.includes('jsonParser'), 'JSON body parser is installed');
  assert.ok(middlewareNames.includes('urlencodedParser'), 'URL-encoded parser is installed');
});

test('reset payload requires a 64-character hex token and a 10–256 character password', () => {
  assert.equal(app.validateResetPayload('a'.repeat(64), 'LongPassword!123'), null);
  assert.equal(app.validateResetPayload('invalid', 'LongPassword!123'), 'Invalid reset request');
  assert.equal(app.validateResetPayload('a'.repeat(64), 'short'), 'Password must be between 10 and 256 characters');
  assert.equal(app.validateResetPayload('a'.repeat(64), 'x'.repeat(257)), 'Password must be between 10 and 256 characters');
  assert.equal(app.validateResetPayload(null, 'LongPassword!123'), 'Invalid reset request');
});

test('reset endpoint is rate-limited by remote address', () => {
  let nextCalls = 0;
  const req = { socket: { remoteAddress: '192.0.2.10' } };
  for (let attempt = 0; attempt < 20; attempt += 1) {
    const res = { status() { return this; }, json() { return this; } };
    app.limitResetAttempts(req, res, () => { nextCalls += 1; });
  }
  let blockedStatus;
  const blockedRes = {
    status(status) { blockedStatus = status; return this; },
    json() { return this; },
  };
  app.limitResetAttempts(req, blockedRes, () => { nextCalls += 1; });
  assert.equal(nextCalls, 20);
  assert.equal(blockedStatus, 429);
});
