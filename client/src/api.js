let base = 'http://127.0.0.1:8000';
let token = null;
let onExpired = () => {};

export const setBase = url => { base = url.trim().replace(/\/+$/, ''); };
export const setToken = t => { token = t; };
export const onSessionExpired = fn => { onExpired = fn; };

function errorText(d) {
  if (typeof d === 'string') return d;
  if (Array.isArray(d)) return d.map(x => x.loc.slice(1).join('.') + ': ' + x.msg).join('\n');
  return (d && d.message) || 'Request failed';
}

export async function api(path, method = 'GET', body) {
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = 'Bearer ' + token;
  let r;
  try {
    r = await fetch(base + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
  } catch {
    throw new Error('Cannot reach the server at ' + base);
  }
  const data = await r.json().catch(() => ({}));
  if (r.status === 401 && token) onExpired();
  if (!r.ok) {
    const e = new Error(errorText(data.detail));
    e.detail = data.detail;
    throw e;
  }
  return data;
}
