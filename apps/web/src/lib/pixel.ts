// Pixel-art sprites as text grids: one char per pixel, '.' is transparent, other chars index a palette.
export type Sprite = { rows: string[]; pal: Record<string, string> };

export const INK = '#2b2118';

const LEAF_PAL = { k: '#1d4d2c', G: '#8ad65a', g: '#2f7a3a' };

export const SPRITES = {
	can: {
		rows: [
			'.......kkkkkk.....',
			'......k......k....',
			'......k......k....',
			'.....kkkkkkkkkk...',
			'.kk..kGGGGGGGGk...',
			'kGk..kgGggggssk...',
			'kGGk.kgGggggssk...',
			'.kGGkkgGggggssk...',
			'..kGGkgGggggssk...',
			'...kkkggggggssk...',
			'.....kssssssssk...',
			'......kkkkkkkk....'
		],
		pal: { k: '#1f4d3a', G: '#9be36b', g: '#3fbf6a', s: '#2a8a55' }
	},
	leaf: {
		rows: ['......kkk', '....kkGGk', '...kGGgGk', '..kGGgGk.', '.kGGgGGk.', '.kGgGGk..', 'kgkkkk...', 'k........'],
		pal: LEAF_PAL
	},
	sun: {
		rows: [
			'.....Y.....',
			'.Y.......Y.',
			'....yyy....',
			'...ywyyy...',
			'..yyyyyyy..',
			'Y.yyyyyyy.Y',
			'..yyyyyyy..',
			'...yyyyy...',
			'....yyy....',
			'.Y.......Y.',
			'.....Y.....'
		],
		pal: { y: '#ffc23d', Y: '#ff9a1f', w: '#fff2b3' }
	},
	cloud: {
		rows: ['......wwww......', '...wwwwwwwww....', '..wwwwwwwwwwww..', '.wwwwwwwwwwwwwww', 'wwwwwwwwwwwwwwww', '.bbbbbbbbbbbbbb.'],
		pal: { w: '#ffffff', b: '#d6e4f0' }
	},
	sparkle: {
		rows: ['..s..', '..s..', 'ssSss', '..s..', '..s..'],
		pal: { s: '#ffc23d', S: '#ffffff' }
	},
	seedling: {
		rows: ['GG...GG', 'GGG.GGG', '.GGgGG.', '...g...', '...g...'],
		pal: { G: '#8ad65a', g: '#2f7a3a' }
	},
	share: {
		rows: ['....k....', '...kkk...', '..k.k.k..', '....k....', 'kk..k..kk', 'k.......k', 'k.......k', 'k.......k', 'kkkkkkkkk'],
		pal: { k: INK }
	},
	heart: {
		rows: ['.rr.rr.', 'rRrrrrr', 'rrrrrrr', '.rrrrr.', '..rrr..', '...r...'],
		pal: { r: '#ff5d73', R: '#ffd1d8' }
	},
	// Footer links: simplified pixel glyphs of each site's mark, white on its colour.
	instagram: {
		rows: ['.PPPPPPP.', 'PPwwwwwPP', 'PwPPPwPwP', 'PwPPwPPwP', 'PwPwPwPwP', 'PwPPwPPwP', 'PwPPPPPwP', 'PPwwwwwPP', '.PPPPPPP.'],
		pal: { P: '#e1306c', w: '#ffffff' }
	},
	x: {
		rows: ['.KKKKKKK.', 'KwKKKKKwK', 'KKwKKKwKK', 'KKKwKwKKK', 'KKKKwKKKK', 'KKKwKwKKK', 'KKwKKKwKK', 'KwKKKKKwK', '.KKKKKKK.'],
		pal: { K: '#2b2118', w: '#ffffff' }
	},
	linkedin: {
		rows: ['.BBBBBBB.', 'BBBBBBBBB', 'BwBBBBBBB', 'BBBBBBBBB', 'BwBwwwBBB', 'BwBwBBwBB', 'BwBwBBwBB', 'BwBwBBwBB', '.BBBBBBB.'],
		pal: { B: '#0a66c2', w: '#ffffff' }
	},
	coffee: {
		rows: ['..s.s.....', '...s.s....', '..........', 'kkkkkkkk..', 'kYYYYYYkkk', 'kyyyyyyk.k', 'kyyyyyyk.k', 'kyyyyyykkk', '.kyyyyk...', '..kkkk....'],
		pal: { k: '#2b2118', Y: '#fff1a8', y: '#ffdd00', s: '#b9a98f' }
	}
} satisfies Record<string, Sprite>;

/** One flower species per rarity tier, in manifest.tiers order. */
export const FLOWERS: (Sprite & { name: string; color: string })[] = [
	{
		name: 'Daisy', color: '#3fbf6a',
		rows: ['..w..', '.wyw.', 'wyyyw', '.wyw.', '..w..'],
		pal: { w: '#ffffff', y: '#ffc23d' }
	},
	{
		name: 'Sunflower', color: '#f29a00',
		rows: ['o.o.o', '.obo.', 'obbbo', '.obo.', 'o.o.o'],
		pal: { o: '#ffb020', b: '#7a4a1e' }
	},
	{
		name: 'Tulip', color: '#ff4f73',
		rows: ['r.r.r', 'rrRrr', 'rpRrr', 'rrrrr', '.rrr.'],
		pal: { r: '#ff5a7a', R: '#c9304f', p: '#ffb3c2' }
	},
	{
		name: 'Lavender', color: '#8a5cff',
		rows: ['.p.', 'pPp', '.p.', 'pPp', '.p.', 'pPp'],
		pal: { p: '#a77bff', P: '#6b3fd6' }
	},
	{
		name: 'Star lily', color: '#2f8cff',
		rows: ['c...c', '.cCc.', '.CyC.', '.cCc.', 'c...c'],
		pal: { c: '#2f8cff', C: '#9fd4ff', y: '#ffffff' }
	},
	{
		name: 'Golden bloom', color: '#e8a400',
		rows: ['...Y...', '..YyY..', '.YyyyY.', 'YyywyyY', '.YyyyY.', '..YyY..', '...Y...'],
		pal: { Y: '#f5a300', y: '#ffd23f', w: '#ffffff' }
	}
];

export const size = (s: Sprite) => ({ w: s.rows[0].length, h: s.rows.length });

/** Horizontal runs of same-colour pixels: few rects for SVG, few fillRects for canvas. */
export function runs(s: Sprite): { x: number; y: number; w: number; c: string }[] {
	const out: { x: number; y: number; w: number; c: string }[] = [];
	s.rows.forEach((row, y) => {
		for (let x = 0; x < row.length; ) {
			const ch = row[x];
			let e = x + 1;
			while (e < row.length && row[e] === ch) e++;
			if (ch !== '.') out.push({ x, y, w: e - x, c: s.pal[ch as keyof typeof s.pal] });
			x = e;
		}
	});
	return out;
}

export function draw(ctx: CanvasRenderingContext2D, s: Sprite, x: number, y: number) {
	for (const r of runs(s)) {
		ctx.fillStyle = r.c;
		ctx.fillRect(x + r.x, y + r.y, r.w, 1);
	}
}

/**
 * Nearest-neighbour rotation at art resolution, so a tilted sprite stays honest pixel art.
 * `deg` < 0 tips the left side down. Returns the canvas and where `pin` (a source pixel) lands.
 */
export function rotate(s: Sprite, deg: number, pin: [number, number]) {
	const { w, h } = size(s);
	const d = Math.ceil(Math.hypot(w, h));
	const c = document.createElement('canvas');
	c.width = c.height = d;
	const ctx = c.getContext('2d')!;
	const a = (deg * Math.PI) / 180, cos = Math.cos(a), sin = Math.sin(a);
	for (let y = 0; y < d; y++)
		for (let x = 0; x < d; x++) {
			const dx = x + 0.5 - d / 2, dy = y + 0.5 - d / 2;
			const sx = Math.floor(cos * dx + sin * dy + w / 2), sy = Math.floor(-sin * dx + cos * dy + h / 2);
			const ch = s.rows[sy]?.[sx];
			if (!ch || ch === '.') continue;
			ctx.fillStyle = s.pal[ch as keyof typeof s.pal];
			ctx.fillRect(x, y, 1, 1);
		}
	const px = pin[0] + 0.5 - w / 2, py = pin[1] + 0.5 - h / 2;
	return { img: c, d, pin: [Math.round(cos * px - sin * py + d / 2), Math.round(sin * px + cos * py + d / 2)] as [number, number] };
}

// Page and card edges, generated so they tile seamlessly.
const EDGE_PAL = {
	g: '#3f8f3a', L: '#8ad65a', G: '#5cb247', s: '#b07a45', S: '#8a5a2e', w: '#fff6d8',
	a: '#ff6b8a', b: '#5aa9ff', c: '#ff9a1f', d: '#a77bff'
};

function grid(w: number, h: number) {
	const g = Array.from({ length: h }, () => Array<string>(w).fill('.'));
	const set = (x: number, y: number, c: string) => y >= 0 && y < h && (g[y][(x + w) % w] = c);
	const bloom = (x: number, y: number, c: string) => {
		for (const [dx, dy] of [[0, -1], [-1, 0], [1, 0], [0, 1]]) set(x + dx, y + dy, c);
		set(x, y, 'w');
	};
	return { set, bloom, sprite: (): Sprite => ({ rows: g.map((r) => r.join('')), pal: EDGE_PAL }) };
}

/** A climbing vine: two waves per tile, leaves and four colours of flower. */
function vine(): Sprite {
	const w = 48, { set, bloom, sprite } = grid(w, 9);
	const y = (x: number) => 4 + Math.round(Math.sin((x / w) * Math.PI * 4) * 1.5);
	for (let x = 0; x < w; x++) set(x, y(x), 'g');
	[3, 15, 27, 39].forEach((x, i) => {
		const dy = i % 2 ? 1 : -1;
		set(x, y(x) + dy, 'L');
		set(x + 1, y(x) + dy, 'L');
	});
	[[9, 'a'], [21, 'c'], [33, 'b'], [45, 'd']].forEach(([x, c]) => bloom(+x, y(+x), c as string));
	return sprite();
}

/** Grass tufts on a strip of soil, with a few flowers poking up. */
function meadow(): Sprite {
	const w = 40, h = 10, { set, bloom, sprite } = grid(w, h);
	for (let x = 0; x < w; x++) {
		const tuft = (x * 7) % 5 === 0 ? 2 : x % 3 === 0 ? 1 : 0;
		for (let k = 1; k <= tuft; k++) set(x, 7 - k, k === tuft ? 'L' : 'G');
		set(x, 7, 'G');
		set(x, 8, (x * 3) % 7 === 0 ? 'S' : 's');
		set(x, 9, (x * 5) % 11 === 0 ? 'S' : 's');
	}
	[[6, 'a'], [19, 'c'], [31, 'b']].forEach(([x, c]) => {
		for (let yy = 3; yy < 7; yy++) set(+x, yy, 'g');
		bloom(+x, 2, c as string);
	});
	return sprite();
}

export const EDGES = { top: vine(), bottom: meadow() };

/** A sprite as an SVG data URL, for tiling as a CSS background. */
export function spriteUrl(s: Sprite) {
	const { w, h } = size(s);
	const rects = runs(s).map((r) => `<rect x="${r.x}" y="${r.y}" width="${r.w}" height="1" fill="${r.c}"/>`).join('');
	const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" shape-rendering="crispEdges">${rects}</svg>`;
	return `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
}
