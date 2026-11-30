import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readApiResponse } from '../src/services/response.ts';

test('empty Vite proxy failure explains how to start the backend', async () => {
  await assert.rejects(readApiResponse(new Response('', {status:500})), /Start the FastAPI server on port 8000/);
});
test('HTML gateway error does not leak a JSON syntax error', async () => {
  await assert.rejects(readApiResponse(new Response('<html>Bad gateway</html>', {status:502})), /backend is unavailable/);
});
test('business errors retain their useful message', async () => {
  await assert.rejects(readApiResponse(new Response(JSON.stringify({error:{message:'Not enough stock.'}}), {status:409})), /Not enough stock/);
});
test('successful envelopes return data, malformed successes fail clearly', async () => {
  assert.deepEqual(await readApiResponse(new Response(JSON.stringify({data:{items:[]}}))), {items:[]});
  await assert.rejects(readApiResponse(new Response('')), /empty or invalid response/);
  await assert.rejects(readApiResponse(new Response('{}')), /unexpected response/);
});
