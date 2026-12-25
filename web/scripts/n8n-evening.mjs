// Запускает вечернюю ветку процесса n8n сразу, не дожидаясь 18:00: реестр и платёжки должны появиться в папке out.
const base = process.argv[2] || 'http://127.0.0.1:5679';
const post = (u, d, c) =>
  fetch(base + u, {
    method: 'POST',
    headers: { 'content-type': 'application/json', 'browser-id': 's2p', ...(c && { cookie: c }) },
    body: JSON.stringify(d),
  });
const r = await post('/rest/login', { emailOrLdapLoginId: 'owner@example.com', password: process.env.N8N_PASS });
const cookie = r.headers
  .getSetCookie()
  .map((x) => x.split(';')[0])
  .join('; ');
const wf = (
  await (await fetch(`${base}/rest/workflows/s2pDocuments0001`, { headers: { cookie, 'browser-id': 's2p' } })).json()
).data;
const x = await post(
  '/rest/workflows/s2pDocuments0001/run?partialExecutionVersion=2',
  { workflowData: wf, triggerToStartFrom: { name: 'Каждый день в 18:00' } },
  cookie,
);
const j = await x.json();
console.log(x.status, JSON.stringify(j).slice(0, 300));
for (let i = 0; i < 20 && j.data?.executionId; i += 1) {
  const e = (
    await (
      await fetch(`${base}/rest/executions/${j.data.executionId}`, { headers: { cookie, 'browser-id': 's2p' } })
    ).json()
  ).data;
  if (e.status !== 'running' && e.status !== 'new') {
    console.log('запуск', e.id, e.status);
    break;
  }
  await new Promise((q) => {
    setTimeout(q, 500);
  });
}
