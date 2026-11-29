const express = require('express');
const cors = require('cors');
const path = require('path');
const net = require('net');
require('dotenv').config();

const app = express();
const PORT = process.env.PORT || 5000;
app.disable('x-powered-by');

app.use((req, res, next) => {
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Referrer-Policy', 'no-referrer');
  res.setHeader('Permissions-Policy', 'camera=(), microphone=(), geolocation=()');
  res.setHeader('Cache-Control', 'no-store');
  next();
});

const allowedOrigins = [
  'https://budgetwiseai-staff-intranet.netlify.app',
  'http://localhost:3000',
  'http://localhost:5173'
];
const resetAttempts = new Map();
const RESET_WINDOW_MS = 15 * 60 * 1000;
const RESET_MAX_ATTEMPTS = 20;

function validateResetPayload(token, newPassword) {
  if (typeof token !== 'string' || !/^[a-f0-9]{64}$/i.test(token)) return 'Invalid reset request';
  if (typeof newPassword !== 'string' || newPassword.length < 10 || newPassword.length > 256) {
    return 'Password must be between 10 and 256 characters';
  }
  return null;
}

function limitResetAttempts(req, res, next) {
  const now = Date.now();
  const key = req.socket.remoteAddress || 'unknown';
  const recent = (resetAttempts.get(key) || []).filter((time) => now - time < RESET_WINDOW_MS);
  if (!resetAttempts.has(key) && resetAttempts.size >= 1000) {
    for (const [address, times] of resetAttempts) {
      if (times.every((time) => now - time >= RESET_WINDOW_MS)) resetAttempts.delete(address);
    }
    if (resetAttempts.size >= 1000) {
      return res.status(429).json({ status: 'FAILED', message: 'Reset service is busy. Try again later.' });
    }
  }
  if (recent.length >= RESET_MAX_ATTEMPTS) {
    return res.status(429).json({ status: 'FAILED', message: 'Too many reset attempts. Try again later.' });
  }
  recent.push(now);
  resetAttempts.set(key, recent);
  if (resetAttempts.size > 1000) {
    for (const [address, times] of resetAttempts) {
      if (times.every((time) => now - time >= RESET_WINDOW_MS)) resetAttempts.delete(address);
    }
  }
  next();
}

app.use(cors({
  origin: (origin, callback) => {
    if (!origin || allowedOrigins.includes(origin)) {
      return callback(null, true);
    }
    return callback(new Error('CORS policy violation'));
  },
  credentials: false
}));

app.use(express.json({ limit: '16kb', strict: true }));
app.use(express.urlencoded({ extended: false, limit: '16kb', parameterLimit: 20 }));

app.use(express.static(path.join(__dirname, 'public')));

app.get('/api/health', (req, res) => {
  res.status(200).json({ status: 'OK', timestamp: new Date().toISOString() });
});

// Relay endpoint: Connects Netlify Intranet requests to the Python Socket IDI Server on Port 9999
app.post('/api/verify-reset', limitResetAttempts, (req, res) => {
  const { token, new_password } = req.body;

  const validationError = validateResetPayload(token, new_password);
  if (validationError) {
    return res.status(400).json({ status: 'FAILED', message: validationError });
  }

  const client = new net.Socket();
  client.setTimeout(5000);
  let responseText = '';
  let settled = false;
  const finish = (status, body) => {
    if (settled) return;
    settled = true;
    client.destroy();
    res.status(status).json(body);
  };

  client.connect(9999, '127.0.0.1', () => {
    const payload = JSON.stringify({
      action: 'VERIFY_AND_RESET',
      token: token,
      new_password: new_password
    });
    client.write(`${payload}\n`);
  });

  client.on('data', (data) => {
    responseText += data.toString('utf8');
    if (responseText.length > 4096) {
      finish(502, { status: 'ERROR', message: 'Invalid response from reset service' });
    }
  });

  client.on('end', () => {
    try {
      finish(200, JSON.parse(responseText));
    } catch (e) {
      finish(502, { status: 'ERROR', message: 'Invalid response from reset service' });
    }
  });

  client.on('timeout', () => {
    client.destroy();
    return finish(504, { status: 'FAILED', message: 'Reset service timed out' });
  });

  client.on('error', (err) => {
    client.destroy();
    return finish(503, { status: 'OFFLINE', message: 'Password reset service is offline' });
  });
});

app.use('/api/{*splat}', (req, res) => {
  res.status(404).json({ error: 'API route not found' });
});

app.get('{*splat}', (req, res) => {
  res.sendFile(path.join(__dirname, 'public', 'index.html'), (err) => {
    if (err) {
      res.status(404).send('Resource not found');
    }
  });
});

app.use((err, req, res, next) => {
  const status = err.status === 413 ? 413 : (err.status === 400 ? 400 : 500);
  if (res.headersSent) return next(err);
  res.status(status).json({ error: status === 413 ? 'Request body is too large' : 'Request could not be processed' });
});

if (require.main === module) {
  app.listen(PORT, () => {
    console.log(`Server running on port ${PORT}`);
  });
}

module.exports = app;
module.exports.validateResetPayload = validateResetPayload;
module.exports.limitResetAttempts = limitResetAttempts;
