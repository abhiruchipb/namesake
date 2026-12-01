// Canvas-drawn images in the garden's pixel style: the 1080x1350 (4:5) share card, which posts
// cleanly to X and Instagram, and the 1200x630 link-preview image (npm run og -> static/og.png).
import { bloom, GRASS, H, hash, paintGround } from './garden.ts';
import { EDGES, FLOWERS, INK, SPRITES, runs, size, type Sprite } from './pixel.ts';
import { SITE } from './site.ts';

export type CardData = {
	name: string;
	odds: string; // "2.7 million"
	place: string; // "in India", "across 4 countries"
	count: string; // "130"
	tier: number;
	tierName: string;
	line: string;
	rarer: number; // whole percent
	rank: string; // "#74", or empty when unlisted
	flowers: number;
	perFlower: string; // caption under the garden
};

const PX = '"Pixelify Sans Variable"', SILK = 'Silkscreen', SERIF = '"Instrument Serif"', SANS = '"Inter Variable"';
const MUTED = '#7a6a52';

function sprite(ctx: CanvasRenderingContext2D, s: Sprite, x: number, y: number, k: number) {
	for (const r of runs(s)) {
		ctx.fillStyle = r.c;
		ctx.fillRect(x + r.x * k, y + r.y * k, r.w * k, k);
	}
}

/** Notched pixel box with a hard offset shadow, like `.px` on the page. */
function box(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, fill: string, shadow: string, b = 8) {
	ctx.fillStyle = shadow;
	ctx.fillRect(x + 2 * b, y + 2 * b, w, h);
	ctx.fillStyle = INK;
	ctx.fillRect(x - b, y, w + 2 * b, h);
	ctx.fillRect(x, y - b, w, h + 2 * b);
	ctx.fillStyle = fill;
	ctx.fillRect(x, y, w, h);
}

/** Set the largest font (down from `px`) that fits `text` in `max` width. */
function fit(ctx: CanvasRenderingContext2D, text: string, font: (px: number) => string, px: number, max: number) {
	do ctx.font = font(px);
	while (ctx.measureText(text).width > max && (px -= 2) > 10);
}

/** The site address in an ink pixel box, right-aligned at `right`, text baseline at `y`. */
function link(ctx: CanvasRenderingContext2D, right: number, y: number, px: number, shadow: string) {
	const text = SITE.toUpperCase();
	ctx.font = `400 ${px}px ${SILK}`;
	const w = ctx.measureText(text).width + px * 1.2, h = px * 1.7;
	box(ctx, right - w, y - px * 1.25, w, h, INK, shadow, 5);
	ctx.fillStyle = '#fff';
	ctx.textAlign = 'right';
	ctx.fillText(text, right - px * 0.6, y);
	ctx.textAlign = 'left';
}

/** Beige paper, dot grid, vine along the top and meadow along the bottom (`k` px per art pixel). */
function paper(ctx: CanvasRenderingContext2D, w: number, h: number, k: number) {
	ctx.imageSmoothingEnabled = false;
	ctx.fillStyle = '#f4ecd8';
	ctx.fillRect(0, 0, w, h);
	ctx.fillStyle = '#e2d3b1';
	for (let y = 60; y < h - 40; y += 40) for (let x = 20; x < w; x += 40) ctx.fillRect(x, y, 6, 6);
	const top = size(EDGES.top), bottom = size(EDGES.bottom);
	for (let x = 0; x < w; x += top.w * k) sprite(ctx, EDGES.top, x, 0, k);
	for (let x = 0; x < w; x += bottom.w * k) sprite(ctx, EDGES.bottom, x, h - bottom.h * k, k);
}

/** A grown garden `art` pixels wide: `n` flowers, species per flower from `tierOf`, laid out from `seed`. */
function garden(art: number, n: number, seed: string, tierOf: (i: number) => number, sparkles: boolean): HTMLCanvasElement {
	const c = document.createElement('canvas');
	c.width = art;
	c.height = H;
	const g = c.getContext('2d')!;
	paintGround(g, art);
	const s = [...seed].reduce((a, ch) => a * 31 + ch.charCodeAt(0), 7) | 0;
	const rnd = (i: number, k: number) => hash(i + s, k) / 2 ** 32;
	const few = n <= 12, lo = 4, hi = art - 30;
	const fl = Array.from({ length: n }, (_, i) => ({
		x: Math.round(lo + ((i + (few ? 0.5 : rnd(i, 1))) / n) * (hi - lo)),
		y: few ? 46 + Math.floor(rnd(i, 2) * 8) : 40 + Math.floor(rnd(i, 2) * 20),
		h: few ? 9 + Math.floor(rnd(i, 3) * 4) : 4 + Math.floor(rnd(i, 3) * 5),
		leaf: Math.floor(rnd(i, 4) * 3) - 1,
		tier: tierOf(i)
	})).sort((a, b) => a.y - b.y);
	for (const f of fl) bloom(g, f.x, f.y, f.h, f.leaf, f.tier);
	if (sparkles)
		for (let i = 0; i < 14; i++) {
			const x = Math.round(lo + rnd(i, 5) * (hi - lo)), y = 6 + Math.round(rnd(i, 6) * 24);
			g.fillStyle = i % 2 ? '#ffffff' : '#ffd23f';
			g.fillRect(x - 1, y, 3, 1);
			g.fillRect(x, y - 1, 1, 3);
		}
	const can = size(SPRITES.can);
	sprite(g, SPRITES.can, art - can.w - 4, GRASS + 1 - can.h, 1);
	return c;
}

const fonts = () =>
	Promise.all(
		[`700 40px ${PX}`, `400 40px ${SILK}`, `italic 400 40px ${SERIF}`, `400 40px ${SANS}`, `700 40px ${SANS}`].map((f) =>
			document.fonts.load(f)
		)
	);

const png = (c: HTMLCanvasElement) =>
	new Promise<Blob>((res, rej) => c.toBlob((b) => (b ? res(b) : rej(new Error('Couldn’t draw your card.'))), 'image/png'));

export async function renderCard(d: CardData): Promise<Blob> {
	await fonts();
	const CW = 1080, CH = 1350, M = 80, W = CW - 2 * M;
	const c = Object.assign(document.createElement('canvas'), { width: CW, height: CH });
	const ctx = c.getContext('2d')!;
	const accent = FLOWERS[d.tier].color;
	paper(ctx, CW, CH, 6);

	// header + sky
	sprite(ctx, SPRITES.leaf, M, 92, 6);
	ctx.fillStyle = INK;
	ctx.font = `700 56px ${PX}`;
	ctx.fillText('namesake', M + 74, 136);
	sprite(ctx, SPRITES.sun, 880, 80, 9);
	sprite(ctx, SPRITES.cloud, 600, 120, 7);
	sprite(ctx, SPRITES.sparkle, 800, 250, 6);

	// headline
	const who = `${(d.name.length > 24 ? d.name.slice(0, 23) + '…' : d.name).toUpperCase()}, YOU'RE`;
	ctx.fillStyle = MUTED;
	fit(ctx, who, (p) => `400 ${p}px ${SILK}`, 56, W - 200);
	ctx.fillText(who, M, 285);
	ctx.fillStyle = INK;
	ctx.font = `italic 400 100px ${SERIF}`;
	ctx.fillText('one in', M, 390);
	const odds = d.odds.toUpperCase();
	fit(ctx, odds, (p) => `400 ${p}px ${SILK}`, 150, W - 12);
	ctx.fillStyle = INK;
	ctx.fillText(odds, M + 10, 550);
	ctx.fillStyle = accent;
	ctx.fillText(odds, M, 540);

	// "About 130 people ... share this name." with the count in bold
	const rest = d.count === '1' ? ` person alive ${d.place} has this name.` : ` people alive ${d.place} share this name.`;
	const parts = [['400', 'About '], ['700', d.count], ['400', rest]];
	const width = parts.reduce((w, [wt, t]) => ((ctx.font = `${wt} 36px ${SANS}`), w + ctx.measureText(t).width), 0);
	const px = Math.min(36, Math.floor((36 * W) / width));
	let x = M;
	ctx.fillStyle = INK;
	for (const [wt, t] of parts) {
		ctx.font = `${wt} ${px}px ${SANS}`;
		ctx.fillText(t, x, 625);
		x += ctx.measureText(t).width;
	}

	// garden (230 art pixels x 4 = 920 wide)
	ctx.drawImage(garden(230, d.flowers, d.name, () => d.tier, d.tier >= 3), M, 660, W, H * 4);
	ctx.fillStyle = MUTED;
	ctx.font = `400 22px ${SILK}`;
	ctx.textAlign = 'center';
	ctx.fillText(d.perFlower.toUpperCase(), CW / 2, 955);
	ctx.textAlign = 'left';

	// tier panel
	const by = 1000, bh = 210;
	box(ctx, M, by, W, bh, '#fffaf0', accent);
	for (let i = 0; i < 10; i++) {
		ctx.fillStyle = i % 2 ? '#fffaf0' : '#f6ecd4';
		ctx.fillRect(M + i * 21, by, 21, bh);
	}
	ctx.fillStyle = INK;
	ctx.fillRect(M + 210, by, 8, bh);
	const fl = FLOWERS[d.tier], fs = size(fl), k = Math.floor(130 / Math.max(fs.w, fs.h));
	sprite(ctx, fl, M + 105 - (fs.w * k) / 2, by + bh / 2 - (fs.h * k) / 2, k);
	const tx = M + 250, tw = W - 280;
	fit(ctx, d.tierName, (p) => `700 ${p}px ${PX}`, 64, tw);
	ctx.fillStyle = INK;
	ctx.fillText(d.tierName, tx + 4, by + 80);
	ctx.fillStyle = accent;
	ctx.fillText(d.tierName, tx, by + 76);
	ctx.fillStyle = INK;
	fit(ctx, d.line, (p) => `italic 400 ${p}px ${SERIF}`, 40, tw);
	ctx.fillText(d.line, tx, by + 130);
	ctx.font = `400 28px ${SANS}`;
	ctx.fillStyle = MUTED;
	ctx.fillText(`Rarer than ${d.rarer}% of people${d.rank ? ` · Rank ${d.rank}` : ''}`, tx, by + 180);

	// footer: the question, and where to answer it
	ctx.fillStyle = INK;
	ctx.font = `700 40px ${PX}`;
	ctx.fillText('How rare is yours?', M, 1266);
	link(ctx, CW - M, 1264, 26, accent);

	return png(c);
}

/** The 1200x630 image link previews show (og:image). Static: generated once by `npm run og`. */
export async function renderPreview(): Promise<Blob> {
	await fonts();
	const CW = 1200, CH = 630, M = 70;
	const c = Object.assign(document.createElement('canvas'), { width: CW, height: CH });
	const ctx = c.getContext('2d')!;
	paper(ctx, CW, CH, 5);

	sprite(ctx, SPRITES.leaf, M, 78, 5);
	ctx.fillStyle = INK;
	ctx.font = `700 46px ${PX}`;
	ctx.fillText('namesake', M + 62, 116);
	link(ctx, CW - M, 112, 24, '#ff9ecf');
	sprite(ctx, SPRITES.sun, 1010, 160, 8);
	sprite(ctx, SPRITES.cloud, 760, 170, 6);

	// headline, as on the page: pixel type with a pink offset shadow, "name?" in italic serif
	const line = (text: string, y: number) => {
		ctx.font = `700 80px ${PX}`;
		ctx.fillStyle = '#ff9ecf';
		ctx.fillText(text, M + 5, y + 5);
		ctx.fillStyle = INK;
		ctx.fillText(text, M, y);
		return ctx.measureText(text).width;
	};
	line('How many people', 245);
	const w = line('share your ', 335);
	ctx.font = `italic 400 96px ${SERIF}`;
	ctx.fillStyle = '#1f6f5c';
	ctx.fillText('name?', M + w, 335);
	ctx.font = `400 30px ${SANS}`;
	ctx.fillStyle = INK;
	ctx.fillText('Plant your first name. Grow a garden of your namesakes.', M, 392);

	// a meadow of every species (353 art pixels x 3 = 1059 wide)
	const mix = [0, 0, 0, 1, 1, 2, 2, 3, 4, 5];
	ctx.drawImage(garden(353, 90, 'namesake', (i) => mix[i % mix.length], true), M, 380, 353 * 3, H * 3);
	return png(c);
}
