// Renders static/og.png, the 1200x630 link-preview image, with the same canvas code as the share
// cards (renderPreview in src/lib/card.ts). Needs Chrome installed. Rerun after changing
// src/lib/site.ts or the art: npm run og
import { writeFile } from 'node:fs/promises';
import { chromium } from 'playwright-core';
import { createServer } from 'vite';

const server = await createServer({ server: { port: 5199 }, logLevel: 'error' });
await server.listen();
const browser = await chromium.launch({ channel: 'chrome' });
try {
	const page = await browser.newPage();
	await page.goto(server.resolvedUrls.local[0]);
	const b64 = await page.evaluate(async () => {
		const { renderPreview } = await import('/src/lib/card.ts');
		const bytes = new Uint8Array(await (await renderPreview()).arrayBuffer());
		let s = '';
		for (const b of bytes) s += String.fromCharCode(b);
		return btoa(s);
	});
	await writeFile(new URL('../static/og.png', import.meta.url), Buffer.from(b64, 'base64'));
	console.log('wrote static/og.png');
} finally {
	await browser.close();
	await server.close();
}
