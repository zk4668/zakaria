"use strict";
const $ = id => document.getElementById(id);
if (sessionStorage.getItem("token")) location.replace("/app");

async function post(url, body) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(Array.isArray(d.detail) ? d.detail.map(x => x.loc.slice(1).join(".") + ": " + x.msg).join("\n") : d.detail || "Request failed");
  return d;
}
$("togglePassword").onclick = () => $("password").type = $("password").type === "password" ? "text" : "password";
$("loginForm").onsubmit = async e => {
  e.preventDefault();
  $("loginMessage").textContent = "";
  try {
    const d = await post("/auth/login", { login_id: $("username").value.trim(), password: $("password").value });
    sessionStorage.setItem("token", d.access_token);
    location.href = "/app";
  } catch (err) { $("loginMessage").textContent = err.message; }
};
$("forgot").onclick = e => { e.preventDefault(); $("loginMessage").textContent = "Ask the system administrator to reset your password."; };
const show = signup => { $("loginForm").hidden = signup; $("signupForm").hidden = !signup; };
$("toSignup").onclick = e => { e.preventDefault(); show(true); };
$("toLogin").onclick = e => { e.preventDefault(); show(false); };
$("signupForm").onsubmit = async e => {
  e.preventDefault();
  $("signupMessage").textContent = "";
  try {
    const data = Object.fromEntries(new FormData(e.target));
    await post("/auth/signup", data);
    $("username").value = data.login_id;
    e.target.reset(); show(false);
    $("loginMessage").textContent = "Account created. You can log in now.";
  } catch (err) { $("signupMessage").textContent = err.message; }
};
requestAnimationFrame(() => document.querySelector(".login-page").classList.add("page-enter-active"));
