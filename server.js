const express = require('express');
const cors = require('cors');
const path = require('path');
const net = require('net');
const fs = require('fs');
const crypto = require('crypto');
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
  'http://localhost:5000',
  'http://localhost:5173'
];
const resetAttempts = new Map();
const RESET_WINDOW_MS = 15 * 60 * 1000;
const RESET_MAX_ATTEMPTS = 20;

const SYNC_STORE_FILE = process.env.SYNC_STORE_FILE || path.join(__dirname, 'sync_store.json');

function loadSyncStore() {
  try {
    if (!fs.existsSync(SYNC_STORE_FILE)) return {};
    const parsed = JSON.parse(fs.readFileSync(SYNC_STORE_FILE, 'utf8'));
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch (err) {
    return {};
  }
}

function saveSyncStore(data) {
  const tmpPath = `${SYNC_STORE_FILE}.tmp`;
  fs.writeFileSync(tmpPath, JSON.stringify(data), 'utf8');
  fs.renameSync(tmpPath, SYNC_STORE_FILE);
}

function hashSyncKey(rawKey) {
  const key = String(rawKey || '').trim();
  if (key.length < 16 || key.length > 128) return null;
  return crypto.createHash('sha256').update(key, 'utf8').digest('hex');
}

const ANALYTICS_FILE = process.env.ANALYTICS_FILE || path.join(__dirname, 'analytics_usage.json');

function loadAnalytics() {
  try {
    if (!fs.existsSync(ANALYTICS_FILE)) return {};
    const parsed = JSON.parse(fs.readFileSync(ANALYTICS_FILE, 'utf8'));
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch (err) {
    return {};
  }
}

function saveAnalytics(data) {
  const tmpPath = `${ANALYTICS_FILE}.tmp`;
  fs.writeFileSync(tmpPath, JSON.stringify(data, null, 2), 'utf8');
  fs.renameSync(tmpPath, ANALYTICS_FILE);
}

function currentMonthKey() {
  return new Date().toISOString().slice(0, 7);
}

function recentMonthKeys(count = 12) {
  const keys = [];
  const now = new Date();
  for (let i = count - 1; i >= 0; i -= 1) {
    const d = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - i, 1));
    keys.push(d.toISOString().slice(0, 7));
  }
  return keys;
}

const REDEEM_USAGE_FILE = process.env.REDEEM_USAGE_FILE || path.join(__dirname, 'redeem_usage.json');
const PROMO_CODES = {
  // SHA-256 of "NEW2027" — global cap of 500 unique redemptions.
  '501bfbe4297ae7cdf30c62d49e68a7e92695344c9e9fb3085d1da85ef1f49519': {
    label: 'Premium Student (NEW2027)',
    maxUses: 500
  }
};

function loadRedeemUsage() {
  try {
    if (!fs.existsSync(REDEEM_USAGE_FILE)) return {};
    const parsed = JSON.parse(fs.readFileSync(REDEEM_USAGE_FILE, 'utf8'));
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch (err) {
    return {};
  }
}

function saveRedeemUsage(data) {
  const tmpPath = `${REDEEM_USAGE_FILE}.tmp`;
  fs.writeFileSync(tmpPath, JSON.stringify(data, null, 2), 'utf8');
  fs.renameSync(tmpPath, REDEEM_USAGE_FILE);
}

function findPromoByCode(rawCode) {
  const normalized = String(rawCode || '').trim().toUpperCase();
  if (!normalized || normalized.length > 64) return null;
  const digest = crypto.createHash('sha256').update(normalized, 'utf8').digest('hex');
  const digestBuf = Buffer.from(digest, 'hex');
  for (const [expectedHex, meta] of Object.entries(PROMO_CODES)) {
    const expectedBuf = Buffer.from(expectedHex, 'hex');
    if (digestBuf.length === expectedBuf.length && crypto.timingSafeEqual(digestBuf, expectedBuf)) {
      return { digest, ...meta };
    }
  }
  return null;
}

const STRIPE_PLAN_CONFIG = {
  pro_yearly: {
    label: 'Premium Student (Yearly — $1.99/yr)',
    mode: 'subscription',
    priceEnv: 'STRIPE_PRICE_PRO_YEARLY'
  },
  lifetime: {
    label: 'Lifetime Supporter ($5.00 once)',
    mode: 'payment',
    priceEnv: 'STRIPE_PRICE_LIFETIME'
  }
};

function getStripeClient() {
  const secretKey = process.env.STRIPE_SECRET_KEY;
  if (!secretKey) return null;
  try {
    const Stripe = require('stripe');
    return new Stripe(secretKey);
  } catch (err) {
    return null;
  }
}

function getConfiguredPlans() {
  const configured = {};
  for (const [key, cfg] of Object.entries(STRIPE_PLAN_CONFIG)) {
    configured[key] = Boolean(process.env[cfg.priceEnv]);
  }
  return configured;
}

function getPublicBaseUrl(req) {
  const configured = (process.env.PUBLIC_BASE_URL || '').replace(/\/+$/, '');
  if (configured) return configured;
  const host = req.get('host') || `localhost:${PORT}`;
  const proto = req.protocol === 'https' ? 'https' : 'http';
  return `${proto}://${host}`;
}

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

// Stripe webhook must receive the untouched raw JSON body for signature verification.
app.post('/api/webhook/stripe', express.raw({ type: 'application/json', limit: '256kb' }), (req, res) => {
  const stripe = getStripeClient();
  const webhookSecret = process.env.STRIPE_WEBHOOK_SECRET;
  if (!stripe || !webhookSecret) {
    return res.status(503).json({ error: 'Stripe webhook is not configured.' });
  }
  const signature = req.headers['stripe-signature'];
  let event;
  try {
    event = stripe.webhooks.constructEvent(req.body, signature, webhookSecret);
  } catch (err) {
    return res.status(400).json({ error: 'Invalid Stripe webhook signature.' });
  }

  switch (event.type) {
    case 'checkout.session.completed': {
      const session = event.data.object;
      console.log(`[Stripe] Checkout completed: session=${session.id} plan=${session.metadata?.plan || 'unknown'}`);
      break;
    }
    case 'customer.subscription.deleted': {
      const sub = event.data.object;
      console.log(`[Stripe] Subscription canceled: id=${sub.id}`);
      break;
    }
    case 'invoice.payment_failed': {
      const invoice = event.data.object;
      console.log(`[Stripe] Payment failed: invoice=${invoice.id}`);
      break;
    }
    default:
      break;
  }

  return res.status(200).json({ received: true });
});

app.use(express.json({ limit: '512kb', strict: true }));
app.use(express.urlencoded({ extended: false, limit: '16kb', parameterLimit: 20 }));

app.use(express.static(path.join(__dirname, 'plans')));

app.put('/api/sync/push', limitResetAttempts, (req, res) => {
  const { sync_key: syncKey, payload } = req.body || {};
  const hashed = hashSyncKey(syncKey);
  if (!hashed) {
    return res.status(400).json({ status: 'FAILED', message: 'Sync key must be between 16 and 128 characters.' });
  }
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
    return res.status(400).json({ status: 'FAILED', message: 'Sync payload must be a JSON object.' });
  }
  const encoded = JSON.stringify(payload);
  if (encoded.length > 256 * 1024) {
    return res.status(413).json({ status: 'FAILED', message: 'Sync payload exceeds 256 KB limit.' });
  }

  const store = loadSyncStore();
  const updatedAt = new Date().toISOString();
  store[hashed] = { payload, updated_at: updatedAt };
  try {
    saveSyncStore(store);
  } catch (err) {
    return res.status(500).json({ status: 'ERROR', message: 'Could not save sync snapshot.' });
  }
  return res.status(200).json({ status: 'OK', updated_at: updatedAt });
});

app.get('/api/sync/pull', limitResetAttempts, (req, res) => {
  const hashed = hashSyncKey(req.headers['x-sync-key']);
  if (!hashed) {
    return res.status(400).json({ status: 'FAILED', message: 'Missing or invalid x-sync-key header.' });
  }
  const store = loadSyncStore();
  const record = store[hashed];
  if (!record) {
    return res.status(404).json({ status: 'NOT_FOUND', message: 'No synced data found for that key yet.' });
  }
  return res.status(200).json({ status: 'OK', payload: record.payload, updated_at: record.updated_at });
});

app.get('/api/health', (req, res) => {
  res.status(200).json({ status: 'OK', timestamp: new Date().toISOString() });
});

app.post('/api/analytics/ping', limitResetAttempts, (req, res) => {
  const { install_id: installId } = req.body || {};
  if (typeof installId !== 'string' || installId.length < 8 || installId.length > 64) {
    return res.status(400).json({ status: 'FAILED', message: 'Invalid install_id' });
  }
  const hashed = crypto.createHash('sha256').update(installId.trim()).digest('hex').slice(0, 32);
  const month = currentMonthKey();
  const data = loadAnalytics();
  const list = Array.isArray(data[month]) ? data[month] : [];
  if (!list.includes(hashed)) {
    list.push(hashed);
    data[month] = list;
    try {
      saveAnalytics(data);
    } catch (err) {
      return res.status(500).json({ status: 'ERROR', message: 'Could not save analytics.' });
    }
  }
  return res.status(200).json({ status: 'OK', month });
});

function requireAnalyticsAdmin(req, res, next) {
  const expectedKey = process.env.ANALYTICS_ADMIN_KEY || '';
  if (!expectedKey || expectedKey.length < 16) {
    return res.status(503).json({ error: 'Private analytics dashboard is not configured (set ANALYTICS_ADMIN_KEY).' });
  }
  const authHeader = String(req.headers.authorization || '');
  const bearer = authHeader.startsWith('Bearer ') ? authHeader.slice(7).trim() : '';
  const provided = String(req.headers['x-admin-key'] || bearer || '').trim();
  const a = Buffer.from(crypto.createHash('sha256').update(provided, 'utf8').digest('hex'), 'hex');
  const b = Buffer.from(crypto.createHash('sha256').update(expectedKey, 'utf8').digest('hex'), 'hex');
  if (!provided || a.length !== b.length || !crypto.timingSafeEqual(a, b)) {
    return res.status(401).json({ error: 'Unauthorized' });
  }
  return next();
}

app.get('/admin/analytics', (req, res) => {
  res.setHeader('X-Robots-Tag', 'noindex, nofollow');
  return res.sendFile(path.join(__dirname, 'private', 'analytics.html'));
});

app.get('/api/analytics/monthly', requireAnalyticsAdmin, (req, res) => {
  const data = loadAnalytics();
  const keys = recentMonthKeys(12);
  const allUnique = new Set();
  for (const ids of Object.values(data)) {
    if (Array.isArray(ids)) ids.forEach((id) => allUnique.add(id));
  }
  const months = keys.map((month) => ({
    month,
    unique_users: Array.isArray(data[month]) ? data[month].length : 0
  }));
  return res.status(200).json({
    months,
    current_month_users: months[months.length - 1]?.unique_users || 0,
    total_unique_all_time: allUnique.size
  });
});

app.get('/api/payments/config', (req, res) => {
  const plans = getConfiguredPlans();
  const hasAnyPlan = Object.values(plans).some(Boolean);
  const configured = Boolean(getStripeClient()) && hasAnyPlan;
  res.status(200).json({ configured, plans });
});

app.post('/api/redeem-code', limitResetAttempts, (req, res) => {
  const { code, client_id: clientId } = req.body || {};
  const promo = findPromoByCode(code);
  if (!promo) {
    return res.status(400).json({ status: 'FAILED', message: 'Invalid promo code.' });
  }
  const safeClient = typeof clientId === 'string' && /^[a-f0-9]{16,64}$/i.test(clientId)
    ? clientId.toLowerCase()
    : crypto.createHash('sha256').update(String(req.socket.remoteAddress || 'unknown')).digest('hex').slice(0, 32);

  const usage = loadRedeemUsage();
  const entry = usage[promo.digest] || { count: 0, clients: [] };
  if (!Array.isArray(entry.clients)) entry.clients = [];

  if (entry.clients.includes(safeClient)) {
    return res.status(200).json({
      status: 'SUCCESS',
      plan: promo.label,
      remaining: Math.max(0, promo.maxUses - entry.count),
      limit: promo.maxUses,
      already_claimed_by_device: true
    });
  }

  if (entry.count >= promo.maxUses) {
    return res.status(410).json({
      status: 'EXHAUSTED',
      message: `This promo code has reached its ${promo.maxUses}-user limit.`
    });
  }

  entry.count += 1;
  entry.clients.push(safeClient);
  usage[promo.digest] = entry;
  try {
    saveRedeemUsage(usage);
  } catch (err) {
    return res.status(500).json({ status: 'ERROR', message: 'Could not persist promo redemption.' });
  }

  return res.status(200).json({
    status: 'SUCCESS',
    plan: promo.label,
    remaining: Math.max(0, promo.maxUses - entry.count),
    limit: promo.maxUses
  });
});

app.post('/api/create-checkout-session', async (req, res) => {
  const { plan, customer_email: customerEmail } = req.body || {};
  const planCfg = STRIPE_PLAN_CONFIG[plan];
  if (!planCfg) {
    return res.status(400).json({ message: 'Invalid plan selected.' });
  }
  if (customerEmail !== undefined) {
    if (typeof customerEmail !== 'string' || customerEmail.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(customerEmail)) {
      return res.status(400).json({ message: 'Please provide a valid email address.' });
    }
  }

  const stripe = getStripeClient();
  const priceId = process.env[planCfg.priceEnv];
  if (!stripe || !priceId) {
    return res.status(503).json({
      message: 'Stripe is not configured yet. Install the stripe package and set STRIPE_SECRET_KEY + Price IDs in .env.'
    });
  }

  try {
    const baseUrl = getPublicBaseUrl(req);
    const sessionParams = {
      mode: planCfg.mode,
      line_items: [{ price: priceId, quantity: 1 }],
      allow_promotion_codes: true,
      metadata: { plan, plan_label: planCfg.label },
      success_url: `${baseUrl}/success.html?session_id={CHECKOUT_SESSION_ID}`,
      cancel_url: `${baseUrl}/cancel.html`
    };
    if (customerEmail) {
      sessionParams.customer_email = customerEmail;
    }
    const session = await stripe.checkout.sessions.create(sessionParams);
    return res.status(200).json({ url: session.url, id: session.id });
  } catch (err) {
    console.error('[Stripe] Checkout session error:', err.message);
    return res.status(502).json({ message: 'Could not create Stripe Checkout session.' });
  }
});

app.get('/api/checkout-session/:id', async (req, res) => {
  const sessionId = String(req.params.id || '');
  if (!/^cs_(test|live)_[A-Za-z0-9_]+$/.test(sessionId)) {
    return res.status(400).json({ message: 'Invalid checkout session ID.' });
  }
  const stripe = getStripeClient();
  if (!stripe) {
    return res.status(503).json({ message: 'Stripe is not configured.' });
  }
  try {
    const session = await stripe.checkout.sessions.retrieve(sessionId);
    return res.status(200).json({
      plan: session.metadata?.plan_label || 'BudgetWise AI',
      payment_status: session.payment_status,
      amount_total: session.amount_total,
      currency: session.currency,
      customer_email: session.customer_details?.email || session.customer_email || null
    });
  } catch (err) {
    return res.status(404).json({ message: 'Checkout session not found.' });
  }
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
  res.sendFile(path.join(__dirname, 'plans', 'index.html'), (err) => {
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
