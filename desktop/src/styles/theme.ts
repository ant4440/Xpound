const style = document.createElement("style");
style.textContent = `
@import url('https://fonts.googleapis.com/css2?family=Archivo:ital,wght@0,400;0,500;0,600;0,700;0,800;1,600;1,700;1,800&family=DM+Mono:wght@400;500&display=swap');
:root {
  --orange: #ff6a00;
  --orange-deep: #e35a00;
  --orange-soft: #ffe9d8;
  --ink: #17120e;
  --muted: #7b6f66;
  --paper: #fdf8f3;
  --card: #ffffff;
  --line: #ecd9c9;
  font-family: 'Archivo', sans-serif;
  color: var(--ink);
  background: var(--paper);
  font-synthesis: none;
  text-rendering: optimizeLegibility;
  -webkit-font-smoothing: antialiased;
}
* { box-sizing: border-box; }
body {
  margin: 0; min-width: 320px; min-height: 100vh;
  background:
    radial-gradient(ellipse 70% 55% at 92% -10%, #ffd9b8 0, transparent 60%),
    radial-gradient(ellipse 60% 45% at -5% 105%, #ffe6d2 0, transparent 55%),
    var(--paper);
}
button, textarea { font: inherit; }
.shell { max-width: 1180px; min-height: 100vh; margin: auto; padding: 0 6.5%; display: flex; flex-direction: column; }
.topbar { height: 84px; display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid var(--line); }
.brand { display: flex; align-items: center; gap: 12px; text-decoration: none; color: inherit; }
.logo-mark {
  width: 34px; height: 34px; border-radius: 9px;
  background: var(--orange); color: #fff;
  display: grid; place-items: center;
  font-size: 15px; font-weight: 800; font-style: italic; letter-spacing: -.06em;
  box-shadow: 0 8px 16px -8px rgba(255, 106, 0, .85);
}
.wordmark { font-size: 22px; font-weight: 800; font-style: italic; letter-spacing: -.045em; }
.wordmark span { color: var(--orange); }
.status, .eyebrow, .result-label, .input-footer, footer {
  font-family: 'DM Mono', monospace; font-size: 10px; letter-spacing: .08em; text-transform: uppercase;
}
.status { color: var(--muted); display: flex; align-items: center; gap: 8px; }
.status i { width: 7px; height: 7px; border-radius: 50%; background: var(--orange); box-shadow: 0 0 0 3px var(--orange-soft); }
.workspace { flex: 1; display: grid; grid-template-columns: minmax(220px, .8fr) minmax(360px, 1fr); gap: 8%; align-items: start; padding: 66px 0 72px; }
.eyebrow { color: var(--orange-deep); margin: 0 0 22px; }
h1 { font-size: clamp(44px, 5.4vw, 70px); line-height: .96; letter-spacing: -.045em; font-weight: 800; font-style: italic; margin: 0; }
h1 em { font-style: italic; color: var(--orange); }
.lede { color: var(--muted); line-height: 1.7; max-width: 280px; font-size: 14px; margin: 26px 0 0; }
.work-area { display: flex; flex-direction: column; gap: 18px; }
form { background: var(--card); border: 1px solid var(--line); border-radius: 18px; padding: 22px; box-shadow: 0 24px 50px -34px rgba(60, 30, 10, .45); }
label { display: block; font-size: 12px; font-weight: 700; letter-spacing: .02em; text-transform: uppercase; margin-bottom: 12px; }
textarea {
  display: block; width: 100%; resize: vertical; min-height: 150px;
  padding: 15px 16px; border: 1px solid var(--line); border-radius: 12px;
  background: #fffdfb; color: var(--ink); outline: none;
  font-size: 14px; line-height: 1.65;
  transition: border-color .15s ease, box-shadow .15s ease;
}
textarea::placeholder { color: #b3a498; }
textarea:focus { border-color: var(--orange); box-shadow: 0 0 0 3px rgba(255, 106, 0, .16); }
.input-footer { display: flex; justify-content: space-between; align-items: center; margin-top: 14px; color: var(--muted); }
button {
  border: 0; border-radius: 11px; padding: 12px 18px;
  background: var(--orange); color: #fff;
  font-size: 12.5px; font-weight: 700; letter-spacing: .02em; cursor: pointer;
  box-shadow: 0 10px 20px -12px rgba(255, 106, 0, .9);
  transition: background .15s ease, transform .15s ease;
}
button:hover:not(:disabled) { background: var(--orange-deep); transform: translateY(-1px); }
button:active:not(:disabled) { transform: translateY(0); }
button:disabled { opacity: .5; cursor: not-allowed; box-shadow: none; }
.result { background: var(--card); border: 1px solid var(--line); border-radius: 18px; padding: 22px; box-shadow: 0 24px 50px -38px rgba(60, 30, 10, .4); }
.result-label { color: var(--orange-deep); display: flex; align-items: center; gap: 8px; margin-bottom: 14px; }
.result-label::before { content: ''; width: 14px; height: 2px; border-radius: 2px; background: var(--orange); }
.result p { margin: 0; max-width: 54ch; font-size: 16px; line-height: 1.7; white-space: pre-wrap; }
.result .empty-result { color: #b3a498; font-style: italic; }
.error { margin: 0; padding: 11px 13px; border: 1px solid #ffd3b8; border-radius: 11px; background: #fff0e6; color: #b23a12; font-size: 12.5px; }
footer { color: var(--muted); display: flex; justify-content: space-between; padding: 20px 0 26px; border-top: 1px solid var(--line); }
@media (max-width: 780px) {
  .shell { padding: 0 5.5%; }
  .workspace { grid-template-columns: 1fr; gap: 30px; padding: 44px 0 52px; }
  .lede { max-width: 100%; }
  h1 { font-size: 46px; }
}
`;
document.head.append(style);

export {};
