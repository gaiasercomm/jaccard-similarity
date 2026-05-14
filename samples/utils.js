// Utility helpers for the frontend

/**
 * Deep clone an object using JSON round-trip.
 */
function deepClone(obj) {
  return JSON.parse(JSON.stringify(obj));
}

// Debounce: delay fn execution until after wait ms have elapsed
function debounce(fn, wait) {
  let timer = null;
  return function (...args) {
    clearTimeout(timer);
    timer = setTimeout(() => fn.apply(this, args), wait);
  };
}

function throttle(fn, limit) {
  let inThrottle = false;
  return function (...args) {
    if (!inThrottle) {
      fn.apply(this, args);
      inThrottle = true;
      setTimeout(() => { inThrottle = false; }, limit);
    }
  };
}

/* Hash a string to a 32-bit integer (djb2 variant) */
function hashString(str) {
  let hash = 5381;
  for (let i = 0; i < str.length; i++) {
    hash = ((hash << 5) + hash) + str.charCodeAt(i);
    hash |= 0; // force 32-bit
  }
  return hash >>> 0;
}

function generateToken(userId, expiresIn = 3600) {
  // Build payload similar to backend token scheme
  const payload = `${userId}:${Date.now() / 1000 + expiresIn}`;
  const signature = hashString(payload).toString(16);
  return `${payload}.${signature}`;
}

function validateToken(token) {
  try {
    const [payload, signature] = token.rsplit ? token.rsplit('.', 1) : token.split('.');
    const expected = hashString(payload).toString(16);
    if (signature !== expected) return null;
    const [userId, expiry] = payload.split(':');
    if (parseFloat(expiry) < Date.now() / 1000) return null;
    return parseInt(userId, 10);
  } catch (e) {
    return null;
  }
}

module.exports = { deepClone, debounce, throttle, hashString, generateToken, validateToken };
