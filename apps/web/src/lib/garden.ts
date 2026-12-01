// Pixel garden on a low-res canvas scaled up crisp. A watering can sweeps the plot and
// one flower sprouts behind it per namesake (or per N namesakes, past `capacity`).
import { FLOWERS, INK, SPRITES, draw, rotate, size, type Sprite } from './pixel.ts';

type Flower = { fx: number; y: number; h: number; leaf: -1 | 0 | 1; start: number; phase: number };
type Drop = { x: number; y: number; vy: number; land: number; c: string };

export type Garden = {
	capacity: () => number;
	plant: (n: number, species: number) => Promise<void>;
	destroy: () => void;
};

export const H = 64, GRASS = 32, SOIL = 38;
const LIFT = 450, SWEEP = 1800, BACK = 650, GROW = 45, BUD = 140;
const ANGLES = [0, -10, -20, -30, -35];
const BUTTERFLY: Sprite[] = [
	{ rows: ['pp.pp', 'pPkPp', '.p.p.'], pal: { p: '#ff9ecf', P: '#ff5a7a', k: INK } },
	{ rows: ['.....', '.pkp.', '.....'], pal: { p: '#ff9ecf', k: INK } }
];

export const hash = (x: number, y: number) => {
	let h = (x * 374761393 + y * 668265263) | 0;
	h = Math.imul(h ^ (h >>> 13), 1274126177);
	return (h ^ (h >>> 16)) >>> 0;
};
const ease = (t: number) => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t));

/** Grass band over speckled soil, W art pixels wide and H tall. */
export function paintGround(g: CanvasRenderingContext2D, W: number) {
	for (let x = 0; x < W; x++) {
		const top = GRASS - (hash(x, 1) % 5 === 0 ? 1 : 0) - (hash(x, 2) % 13 === 0 ? 1 : 0);
		g.fillStyle = '#9be36b';
		g.fillRect(x, top, 1, 1);
		g.fillStyle = '#5cb247';
		g.fillRect(x, top + 1, 1, SOIL - top - 2);
		g.fillStyle = '#3f8f3a';
		g.fillRect(x, SOIL - 1, 1, 1);
		for (let y = SOIL; y < H; y++) {
			const h = hash(x, y);
			g.fillStyle = h % 17 === 0 ? '#8a5a2e' : h % 23 === 0 ? '#c99a62' : y === SOIL ? '#9a6638' : '#b07a45';
			g.fillRect(x, y, 1, 1);
		}
	}
}

/** A grown flower of `species` rooted at (x, y): stem `stem` px, optional leaf, head nudged by `sway`. */
export function bloom(ctx: CanvasRenderingContext2D, x: number, y: number, stem: number, leaf: number, species: number, sway = 0) {
	ctx.fillStyle = '#2f8f4e';
	ctx.fillRect(x, y - stem, 1, stem - (sway ? 1 : 0));
	if (sway) ctx.fillRect(x + sway, y - stem, 1, 1);
	if (leaf) {
		ctx.fillStyle = '#7fd35b';
		ctx.fillRect(x + leaf, y - Math.floor(stem / 2), 1, 1);
	}
	const fl = FLOWERS[species], { w, h } = size(fl);
	draw(ctx, fl, x + sway - (w >> 1), y - stem - h);
}

export function createGarden(canvas: HTMLCanvasElement): Garden {
	const ctx = canvas.getContext('2d')!;
	const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
	const can = size(SPRITES.can);
	const tilts = ANGLES.map((a) => rotate(SPRITES.can, a, [0, 5]));
	const ground = document.createElement('canvas');
	let W = 0, raf = 0, t0 = 0, species = 0, sparkles: [number, number, number][] = [];
	let flowers: Flower[] = [];
	let drops: Drop[] = [];
	let done: (() => void) | null = null, doneAt = 0;

	const lo = 3, hi = () => W - can.w - 10; // keep the can's resting spot clear
	const rest = () => ({ x: W - 4 - can.w / 2, y: GRASS + 1 - can.h / 2 });

	function layout() {
		const css = canvas.parentElement!.clientWidth;
		const s = css < 640 ? 3 : 4;
		W = Math.floor(css / s);
		canvas.width = W;
		canvas.height = H;
		canvas.style.width = `${W * s}px`;
		canvas.style.height = `${H * s}px`;
		ground.width = W;
		ground.height = H;
		paintGround(ground.getContext('2d')!, W);
	}

	/** Where the can is and how tipped, `t` ms into a planting. */
	function canAt(t: number) {
		const r = rest(), up = 10, end = 12;
		if (!done || still) return { x: r.x, y: r.y, a: 0, pouring: false };
		if (t < LIFT) {
			const p = ease(t / LIFT);
			return { x: r.x, y: r.y + (up - r.y) * p, a: ANGLES.at(-1)! * p, pouring: false };
		}
		if (t < LIFT + SWEEP) {
			const p = (t - LIFT) / SWEEP;
			return { x: r.x + (end - r.x) * p, y: up + Math.sin(p * Math.PI * 6), a: ANGLES.at(-1)!, pouring: true };
		}
		const p = ease((t - LIFT - SWEEP) / BACK);
		return { x: end + (r.x - end) * p, y: up + (r.y - up) * p, a: ANGLES.at(-1)! * (1 - p), pouring: false };
	}

	function plant(n: number, sp: number): Promise<void> {
		done?.();
		species = sp;
		drops = [];
		const now = performance.now();
		t0 = now;
		const few = n <= 12;
		const rx = rest().x;
		flowers = Array.from({ length: n }, (_, i) => {
			const fx = few ? (i + 0.5) / n + (Math.random() - 0.5) * (0.5 / n) : (i + Math.random()) / n;
			// the sweep runs right to left; each flower waits for the spout (~8px ahead of the can) to reach it
			const p = Math.min(1, Math.max(0, (rx - 8 - (lo + fx * (hi() - lo))) / (rx - 12)));
			const reach = LIFT + SWEEP * p + 200;
			return {
				fx,
				y: few ? 46 + Math.floor(Math.random() * 8) : SOIL + 2 + Math.floor(Math.random() * (H - SOIL - 4)),
				h: few ? 9 + Math.floor(Math.random() * 4) : 4 + Math.floor(Math.random() * 5),
				leaf: (Math.floor(Math.random() * 3) - 1) as Flower['leaf'],
				start: still ? now - 1e5 : now + reach + Math.random() * 250,
				phase: Math.random() * 6.28
			};
		}).sort((a, b) => a.y - b.y);
		sparkles = sp >= 3 ? Array.from({ length: few ? 10 : 18 }, () => [Math.random(), 8 + Math.random() * 30, Math.random() * 6.28]) : [];
		const last = Math.max(LIFT + SWEEP + BACK, ...flowers.map((f) => f.start - now + f.h * GROW + BUD));
		doneAt = still ? now : now + last;
		return new Promise((res) => (done = res));
	}

	function drawFlower(f: Flower, now: number) {
		const age = now - f.start;
		if (age < 0) return;
		const x = Math.round(lo + f.fx * (hi() - lo));
		const stem = Math.min(f.h, Math.floor(age / GROW));
		if (age > f.h * GROW + BUD)
			return bloom(ctx, x, f.y, f.h, f.leaf, species, Math.round(Math.sin(now * 0.0016 + f.phase + x * 0.08) * 0.7));
		ctx.fillStyle = '#2f8f4e';
		ctx.fillRect(x, f.y - stem, 1, stem);
		if (f.leaf && stem > f.h / 2) {
			ctx.fillStyle = '#7fd35b';
			ctx.fillRect(x + f.leaf, f.y - Math.floor(f.h / 2), 1, 1);
		}
		if (stem < f.h) return;
		ctx.fillStyle = FLOWERS[species].color; // bud
		ctx.fillRect(x - 1, f.y - f.h - 2, 3, 2);
	}

	function frame(now: number) {
		const t = now - t0;
		ctx.clearRect(0, 0, W, H);
		ctx.drawImage(ground, 0, 0);

		// butterfly
		const bx = Math.round(W * 0.35 + Math.sin(now * 0.00045) * W * 0.25), by = Math.round(13 + Math.sin(now * 0.0013) * 6);
		draw(ctx, BUTTERFLY[Math.floor(now / 160) % 2], bx, by);

		for (const f of flowers) drawFlower(f, now);

		for (const [fx, y, ph] of sparkles) {
			const s = Math.sin(now * 0.004 + ph);
			if (s < 0.3) continue;
			const x = Math.round(lo + fx * (hi() - lo)), yy = Math.round(y);
			ctx.fillStyle = s > 0.8 ? '#ffffff' : '#ffd23f';
			ctx.fillRect(x, yy, 1, 1);
			if (s > 0.7) {
				ctx.fillRect(x - 1, yy, 3, 1);
				ctx.fillRect(x, yy - 1, 1, 3);
			}
		}

		const c = canAt(t);
		const i = ANGLES.reduce((b, a, j) => (Math.abs(a - c.a) < Math.abs(ANGLES[b] - c.a) ? j : b), 0);
		const tl = tilts[i], left = Math.round(c.x - tl.d / 2), top = Math.round(c.y - tl.d / 2);
		if (c.pouring)
			for (let k = 0; k < 2; k++)
				drops.push({
					x: left + tl.pin[0] - Math.random() * 2, y: top + tl.pin[1], vy: 0.3 + Math.random() * 0.4,
					land: SOIL + 1 + Math.random() * (H - SOIL - 4), c: k ? '#5aa9ff' : '#bfe3ff'
				});
		drops = drops.filter((d) => {
			d.vy += 0.07;
			d.y += d.vy;
			d.x -= 0.15;
			ctx.fillStyle = d.c;
			ctx.fillRect(Math.round(d.x), Math.round(d.y), 1, 2);
			return d.y < d.land;
		});
		ctx.drawImage(tl.img, left, top);

		if (done && now >= doneAt) {
			const d = done;
			done = null;
			d();
		}
		raf = requestAnimationFrame(frame);
	}

	const ro = new ResizeObserver(layout);
	ro.observe(canvas.parentElement!);
	layout();
	raf = requestAnimationFrame(frame);

	return {
		capacity: () => Math.max(40, Math.min(260, Math.floor((W - can.w - 13) * 0.9))),
		plant,
		destroy() {
			cancelAnimationFrame(raf);
			ro.disconnect();
			done?.();
		}
	};
}
