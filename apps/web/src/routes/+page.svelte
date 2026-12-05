<script lang="ts">
	import '@fontsource-variable/pixelify-sans';
	import '@fontsource/silkscreen';
	import '@fontsource/instrument-serif/400-italic.css';
	import '@fontsource-variable/inter';
	import { onMount } from 'svelte';
	import { Tween } from 'svelte/motion';
	import { cubicOut } from 'svelte/easing';
	import { find } from '#lib/find.ts';
	import { sig } from '#lib/format.ts';
	import { renderCard } from '#lib/card.ts';
	import { createGarden, type Garden } from '#lib/garden.ts';
	import { COUNTRIES, TIERS, type Country, type Result } from '#lib/lookup.ts';
	import type { FirstName } from '#lib/normalize.ts';
	import { EDGES, FLOWERS, SPRITES, spriteUrl } from '#lib/pixel.ts';
	import { SITE_URL } from '#lib/site.ts';
	import Sprite from '#lib/Sprite.svelte';

	const LINES = [
		'A whole meadow of you. Great company.',
		'Easy to spot, hard to forget.',
		'You don’t bump into yourself very often.',
		'A rare patch. Most gardens never grow one.',
		'Botanists would travel to see this.',
		'Fewer than five of you. Possibly just you.'
	];
	// World never names its countries on the page, only how many (docs/methodology.md lists them).
	const PLACE: Record<Country, string> = { in: 'in India', world: `across ${COUNTRIES.world.countries} countries` };
	const SOURCE: Record<Country, string> = {
		in: 'Indian voter rolls (2017, via naampy) & UN population data',
		world: 'official birth & voter records & UN population data'
	};
	const SOCIALS = [
		{ label: 'Instagram', icon: 'instagram', href: 'https://www.instagram.com/abhiruchi___/' },
		{ label: 'X', icon: 'x', href: 'https://x.com/comfortcrowd8' },
		{ label: 'LinkedIn', icon: 'linkedin', href: 'https://in.linkedin.com/in/abhiruchi-patil-bhagat' }
	] as const;
	const SAVED = 'namesake:country';
	const META = {
		title: 'Namesake · How rare is your name?',
		description: `Type your first name and grow a pixel garden of everyone who shares it, in India or across ${COUNTRIES.world.countries} countries. Free, and your name never leaves your device.`,
		alt: 'Namesake: How many people share your name? A pixel garden of flowers and a watering can.'
	};

	let canvas = $state<HTMLCanvasElement>();
	let garden: Garden;
	let value = $state('');
	let error = $state('');
	let busy = $state(false);
	let country = $state<Country>('in');
	let found = $state<{ name: FirstName; result: Result; perFlower: number; country: Country } | null>(null);
	let shown = $state(false);
	const tally = new Tween(0, { easing: cubicOut }); // counts the odds up from 0 on reveal
	let bubble = $state('psst… plant a name');
	let card = $state<{ file: File; url: string } | null>(null);
	let cardFailed = $state(false);
	let run = 0;
	const CARD_FLOWERS = 150;

	// Storage can be blocked (privacy settings): remembering the country is a nicety, never a blocker.
	function remember(c?: Country): string | null {
		try {
			if (c) localStorage.setItem(SAVED, c);
			return localStorage.getItem(SAVED);
		} catch {
			return null;
		}
	}

	onMount(() => {
		garden = createGarden(canvas!);
		const saved = remember();
		if (saved && Object.hasOwn(COUNTRIES, saved)) country = saved as Country;
		return () => {
			garden.destroy();
			if (card) URL.revokeObjectURL(card.url);
		};
	});

	function pick(c: Country) {
		if (c === country) return;
		country = c;
		remember(c);
		if (found && value.trim()) plant(); // same name, new country
	}

	function submit(e: SubmitEvent) {
		e.preventDefault();
		plant();
	}

	async function plant() {
		if (busy) return;
		error = '';
		busy = true;
		try {
			const c = country;
			const { name, result } = await find(value, c);
			const cap = garden.capacity();
			const n = Math.max(1, Math.round(Math.min(result.count, cap)));
			shown = false;
			found = { name, result, perFlower: result.count > cap ? result.count / cap : 1, country: c };
			bubble = 'glug glug…';
			await garden.plant(n, result.tier);
			bubble = `${TIERS[result.tier]}!`;
			tally.set(0, { duration: 0 });
			shown = true;
			tally.set(population(c) / result.count, { duration: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 1400 });
			makeCard(name, result, c);
		} catch (err) {
			error = (err as Error).message;
		} finally {
			busy = false;
		}
	}

	function odds(n: number) {
		return n >= 1e6 ? `${Number((n / 1e6).toPrecision(2))} million` : sig(n);
	}
	const each = (per: number, tier: number) => {
		const f = FLOWERS[tier].name.toLowerCase();
		return per > 1 ? `Each ${f} = ~${sig(per)} people` : `Each ${f} is one of them`;
	};

	const population = (c: Country) => COUNTRIES[c].population;
	const compact = new Intl.NumberFormat('en-US', { notation: 'compact', maximumSignificantDigits: 2 }).format;
	const SURE = { low: 'a rough guess from sparse data', medium: 'a fair estimate', high: 'counted from full birth records' };

	async function makeCard(name: FirstName, result: Result, c: Country) {
		const id = ++run;
		if (card) URL.revokeObjectURL(card.url);
		[card, cardFailed] = [null, false];
		let blob: Blob;
		try {
			blob = await renderCard({
			name: name.display,
			odds: odds(population(c) / result.count),
			place: PLACE[c],
			count: sig(result.count),
			tier: result.tier,
			tierName: TIERS[result.tier],
			line: LINES[result.tier],
			rarer: Math.round(result.rarerThan * 100),
			rank: result.rank ? `#${result.rank.toLocaleString('en-US')}` : '',
			flowers: Math.max(1, Math.round(Math.min(result.count, CARD_FLOWERS))),
			perFlower: each(result.count > CARD_FLOWERS ? result.count / CARD_FLOWERS : 1, result.tier)
			});
		} catch {
			if (id === run) cardFailed = true;
			return;
		}
		if (id !== run) return;
		card = { file: new File([blob], `namesake-${name.key}.png`, { type: 'image/png' }), url: URL.createObjectURL(blob) };
	}

	function shareText() {
		const { name, result } = found!;
		const flowers = `${sig(result.count)} flower${result.count < 1.5 ? '' : 's'}`;
		return `grew a garden of every ${name.display.toLowerCase()} alive.\n${flowers} 🌷\n\nwanna know how rare you are?\n\ntry ${SITE_URL}`;
	}
	// Web Share with files: the phone's share sheet, where Instagram and X take the image directly.
	const canShare = $derived(!!card && typeof navigator.canShare === 'function' && navigator.canShare({ files: [card.file] }));

	async function share() {
		try {
			await navigator.share({ files: [card!.file], text: shareText() });
		} catch (err) {
			if ((err as Error).name !== 'AbortError') download();
		}
	}
	function download() {
		const a = Object.assign(document.createElement('a'), { href: card!.url, download: card!.file.name });
		a.click();
	}
	const flower = $derived(found ? FLOWERS[found.result.tier] : FLOWERS[2]);
</script>

<svelte:head>
	<title>{META.title}</title>
	<meta name="description" content={META.description} />
	<link rel="canonical" href="{SITE_URL}/" />
	<meta property="og:type" content="website" />
	<meta property="og:site_name" content="Namesake" />
	<meta property="og:url" content="{SITE_URL}/" />
	<meta property="og:title" content={META.title} />
	<meta property="og:description" content={META.description} />
	<meta property="og:image" content="{SITE_URL}/og.png" />
	<meta property="og:image:width" content="1200" />
	<meta property="og:image:height" content="630" />
	<meta property="og:image:alt" content={META.alt} />
	<meta name="twitter:card" content="summary_large_image" />
	<meta name="twitter:title" content={META.title} />
	<meta name="twitter:description" content={META.description} />
	<meta name="twitter:image" content="{SITE_URL}/og.png" />
	<meta name="twitter:image:alt" content={META.alt} />
</svelte:head>

<div class="page" style="--tier: {flower.color}; --vine: {spriteUrl(EDGES.top)}; --meadow: {spriteUrl(EDGES.bottom)}">
	<div class="edge top" aria-hidden="true"></div>

	<header>
		<span class="logo"><Sprite sprite={SPRITES.leaf} scale={3} />namesake</span>
	</header>

	<div class="sky" aria-hidden="true">
		<Sprite sprite={SPRITES.sun} scale={6} class="sun" />
		<Sprite sprite={SPRITES.cloud} scale={5} class="cloud c1" />
		<Sprite sprite={SPRITES.cloud} scale={4} class="cloud c2" />
		<Sprite sprite={SPRITES.cloud} scale={3} class="cloud c3" />
		<Sprite sprite={SPRITES.sparkle} scale={3} class="spark s1" />
		<Sprite sprite={SPRITES.sparkle} scale={2} class="spark s2" />
	</div>

	<main>
		<div class="top">
		<section class="hero" aria-live="polite">
			<!-- Intro and result share one grid cell, so the hero keeps the taller one's height and nothing below moves. -->
			<div class="swap">
			<div class:off={found && shown}>
				<p class="kicker">The name garden</p>
				<h1>How many people<br />share your <em>name?</em></h1>
				<p class="sub">Plant your first name. We’ll grow one flower for everyone {PLACE[country]} who shares it.</p>
			</div>
			{#if found}
			<div class:off={!shown}>
				<p class="kicker who">{found.name.display}, you’re</p>
				<h1 class="odds" style="--n: {odds(population(found.country) / found.result.count).length + 1}"><span>1</span> <em>in</em> <span aria-hidden="true">{odds(Math.round(tally.current))}</span><span class="sr">{odds(population(found.country) / found.result.count)}</span></h1>
				<p class="sub">
					About <b>{sig(found.result.count)}</b> {found.result.count < 1.5 ? 'person' : 'people'} alive {PLACE[found.country]}
					{found.result.count < 1.5 ? 'is' : 'are'} named {found.name.display}.					{#if found.name.skippedInitial}<br /><small>We skipped the initial and used your first full name.</small>{/if}
				</p>
			</div>
			{/if}
			</div>

			<div class="where" role="radiogroup" aria-label="Country">
				{#each Object.entries(COUNTRIES) as [c, { label }]}
					<button type="button" role="radio" aria-checked={c === country} class:on={c === country}
						disabled={busy} onclick={() => pick(c as Country)}>{label}</button>
				{/each}
			</div>

			<form onsubmit={submit}>
				<label class="sr" for="name">Your first name</label>
				<div class="field px">
					<input id="name" bind:value placeholder={found ? 'Try another name' : 'Your first name'}
						autocomplete="given-name" autocapitalize="words" spellcheck="false" enterkeyhint="go" maxlength="100" />
				</div>
				<button class="px plant" disabled={busy}>
					<Sprite sprite={SPRITES.seedling} scale={3} />{busy ? 'Growing…' : 'Plant it'}
				</button>
			</form>
			{#if error}<p class="error" role="alert">{error}</p>{/if}
		</section>
		<aside class="peek" class:off={!(found && shown)}>
				<button class="thumb px" onclick={canShare ? share : download} disabled={!card}
					aria-label={canShare ? 'Share your card' : 'Download your card'}>
					{#if card}<img src={card.url} alt="" />{/if}
				</button>
				<p class="flaunt">
					<Sprite sprite={SPRITES.share} scale={2} />
					<span>Flaunt your name<small>{canShare ? 'tap to share' : 'tap to save'} · made for IG &amp; X</small></span>
				</p>
			</aside>
		</div>

		<section class="plot">
			<p class="bubble px" aria-hidden="true">{bubble}</p>
			<canvas bind:this={canvas} aria-hidden="true"></canvas>
			<p class="caption">
				{#if found && shown}
					{each(found.perFlower, found.result.tier)}
				{:else}&nbsp;{/if}
			</p>
		</section>

		{#if found}
			<section class="cards" class:shown>
				<div class="packet-stack">
					<div class="packet px">
						<p class="band">Seed packet · No. {found.result.tier + 1} of {TIERS.length}</p>
						<div class="art"><Sprite sprite={flower} scale={11} /></div>
						<p class="tier">{TIERS[found.result.tier]}</p>
						<p class="line">{LINES[found.result.tier]}</p>
						<p class="rarer">Rarer than <b>{Math.round(found.result.rarerThan * 100)}%</b> of people</p>
					</div>
				</div>
				<div class="stat px">
					<p class="band">Rank</p>
					<b>{found.result.rank ? `#${found.result.rank.toLocaleString('en-US')}` : 'Unlisted'}</b>
					<p>{found.result.rank ? `most common name ${PLACE[found.country]}` : 'too rare for the official lists'}</p>
				</div>
				<div class="stat px">
					<p class="band">Range</p>
					<b>{compact(found.result.low)}–{compact(found.result.high)}</b>
					<p>people, low to high estimate</p>
				</div>
				<div class="stat px">
					<p class="band">Confidence</p>
					<b>{found.result.confidence}</b>
					<p>{SURE[found.result.confidence]}</p>
				</div>
			</section>
		{/if}

		{#if found && shown}
			<section class="share" aria-label="Share your card">
				<div class="preview px">
					{#if card}
						<img src={card.url} width="1080" height="1350"
							alt="Namesake card: {found.name.display} is one in {odds(population(found.country) / found.result.count)} {PLACE[found.country]}, a {TIERS[found.result.tier]}." />
					{:else if cardFailed}
						<button class="btn" onclick={() => makeCard(found!.name, found!.result, found!.country)}>Couldn’t draw it. Retry</button>
					{:else}<p>Drawing your card…</p>{/if}
				</div>
				<div>
					<p class="kicker">Your card</p>
					<h2>Show off your <em>garden.</em></h2>
					<p class="sub">
						{canShare
							? 'Send it straight to Instagram, X, WhatsApp, or anything else on your phone.'
							: 'Download it and post it anywhere. On your phone, Share sends it straight to Instagram or X.'}
					</p>
					<div class="actions">
						{#if canShare}<button class="px plant" onclick={share} disabled={!card}>Share card</button>{/if}
						<button class="px btn" onclick={download} disabled={!card}>Download</button>
					</div>
				</div>
			</section>
		{/if}

		<p class="fine">Your name never leaves this device · estimates from {SOURCE[found?.country ?? country]}</p>
	</main>

	<footer>
		<p class="credit">
			made with <Sprite sprite={SPRITES.heart} scale={2} /><span class="sr">love</span> by
			<a href="https://x.com/comfortcrowd8" target="_blank" rel="noopener">abhiruchi</a>
		</p>
		<nav class="socials" aria-label="Abhiruchi elsewhere">
			{#each SOCIALS as s}
				<a href={s.href} target="_blank" rel="noopener" title={s.label} aria-label={s.label}>
					<Sprite sprite={SPRITES[s.icon]} scale={3} />
				</a>
			{/each}
			<a class="px coffee" href="https://buymeacoffee.com/abhiruchi" target="_blank" rel="noopener">
				<Sprite sprite={SPRITES.coffee} scale={2} />Buy me a coffee
			</a>
		</nav>
	</footer>

	<div class="edge bottom" aria-hidden="true"></div>
</div>

<style>
	.page {
		--ink: #2b2118;
		--beige: #f4ecd8;
		--px: 'Pixelify Sans Variable', 'Silkscreen', monospace;
		--num: 'Silkscreen', monospace;
		position: relative;
		min-height: 100dvh;
		display: flex;
		flex-direction: column;
		color: var(--ink);
		font-family: 'Inter Variable', system-ui, sans-serif;
		background: var(--beige)
			url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='22' height='22'%3E%3Crect width='3' height='3' fill='%23e2d3b1'/%3E%3C/svg%3E");
		overflow-x: hidden;
	}
	.edge {
		flex: none;
		position: relative;
		z-index: 2;
	}
	.edge.top {
		height: 36px;
		background: var(--vine) 0 0 / 192px 36px repeat-x;
	}
	.edge.bottom {
		height: 40px;
		background: var(--meadow) 0 0 / 160px 40px repeat-x;
	}

	/* pixel box: notched corners from four outline shadows, plus a hard drop shadow */
	.px {
		--b: 4px;
		--sh: var(--ink);
		background: #fff;
		box-shadow: 0 calc(-1 * var(--b)) 0 0 var(--ink), 0 var(--b) 0 0 var(--ink), calc(-1 * var(--b)) 0 0 0 var(--ink),
			var(--b) 0 0 0 var(--ink), calc(2 * var(--b)) calc(2 * var(--b)) 0 0 var(--sh);
	}

	header {
		position: relative;
		z-index: 2;
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 10px clamp(18px, 4vw, 48px);
	}
	.logo {
		display: flex;
		align-items: center;
		gap: 8px;
		font: 700 1.35rem/1 var(--px);
	}

	.sky {
		position: absolute;
		inset: 0 0 auto;
		height: 320px;
		pointer-events: none;
	}
	.sky :global(.sun) {
		position: absolute;
		top: 60px;
		right: clamp(16px, 9vw, 140px);
		animation: spin 24s steps(24) infinite;
	}
	.sky :global(.cloud) {
		position: absolute;
		animation: drift linear infinite;
	}
	.sky :global(.c1) { top: 110px; animation-duration: 70s; animation-delay: -20s; }
	.sky :global(.c2) { top: 50px; animation-duration: 95s; animation-delay: -60s; }
	.sky :global(.c3) { top: 190px; animation-duration: 120s; animation-delay: -5s; }
	.sky :global(.spark) {
		position: absolute;
		animation: twinkle 1.6s steps(2) infinite;
	}
	.sky :global(.s1) { top: 80px; left: 54%; }
	.sky :global(.s2) { top: 170px; left: 88%; animation-delay: -0.8s; }
	@keyframes drift {
		from { transform: translateX(-120px); }
		to { transform: translateX(110vw); }
	}
	@keyframes spin {
		to { transform: rotate(360deg); }
	}
	@keyframes twinkle {
		50% { opacity: 0; }
	}

	main {
		position: relative;
		z-index: 1;
		flex: 1;
		width: min(100%, 1120px);
		margin: 0 auto;
		padding: 0 clamp(18px, 4vw, 48px) 32px;
	}
	.hero {
		padding: clamp(8px, 2vh, 24px) 0 16px;
		max-width: 46rem;
	}
	.swap {
		display: grid;
	}
	.swap > * {
		grid-area: 1 / 1;
	}
	.off {
		visibility: hidden;
	}
	.top {
		display: grid;
		grid-template-columns: minmax(0, 46rem) auto;
		justify-content: space-between;
		gap: 32px;
	}
	.peek {
		align-self: end;
		display: grid;
		justify-items: center;
		gap: 16px;
		margin: 0 24px 72px 0;
	}
	.flaunt {
		display: flex;
		align-items: center;
		gap: 10px;
		margin: 0;
		font: 700 1.05rem/1.1 var(--px);
	}
	.flaunt small {
		display: block;
		margin-top: 4px;
		font: 400 0.65rem/1 'Silkscreen', monospace;
		text-transform: uppercase;
		color: #7a6a52;
	}
	.thumb {
		--sh: var(--tier);
		width: 140px;
		aspect-ratio: 4 / 5;
		padding: 0;
		border: 0;
		background: #fffaf0;
		cursor: pointer;
		transform: rotate(4deg);
		transition: transform 200ms steps(3);
	}
	.thumb:hover,
	.thumb:focus-visible {
		transform: rotate(0) scale(1.05);
	}
	.thumb img {
		display: block;
		width: 100%;
		height: 100%;
	}
	.kicker {
		margin: 0 0 8px;
		font: 400 0.8rem/1 'Silkscreen', monospace;
		letter-spacing: 0.06em;
		text-transform: uppercase;
		color: #7a6a52;
	}
	.kicker.who {
		font-size: 1.1rem;
		line-height: 1.15;
		overflow-wrap: anywhere;
	}
	h1 {
		margin: 0;
		font: 700 clamp(2.25rem, 5vw, 3.75rem) / 1 var(--px);
		letter-spacing: -0.01em;
		text-shadow: 4px 4px 0 #ff9ecf;
	}
	h1 em {
		font: italic 400 1.08em/1 'Instrument Serif', Georgia, serif;
		color: #1f6f5c;
		text-shadow: none;
	}
	h1.odds {
		container-type: inline-size;
		display: flex;
		align-items: baseline;
		white-space: nowrap;
		column-gap: 0.25em;
	}
	h1.odds em {
		font: 500 0.5em/1 'Inter Variable', system-ui, sans-serif;
		color: var(--ink);
	}
	h1.odds span {
		color: var(--tier);
		text-shadow: 4px 4px 0 var(--ink);
		font: 400 min(1.6em, (100cqi - 4rem) / (var(--n) * 0.62)) / 1 var(--num); /* fit the final number on one line */
	}
	.sub {
		margin: 10px 0 0;
		max-width: 34rem;
		font-size: 1rem;
		line-height: 1.5;
	}
	.sub small {
		color: #7a6a52;
	}

	.where {
		display: flex;
		gap: 14px;
		margin-top: 16px;
	}
	.where button {
		padding: 8px 14px;
		border: 0;
		background: #fff;
		color: var(--ink);
		font: 400 0.8rem/1 'Silkscreen', monospace;
		text-transform: uppercase;
		cursor: pointer;
		box-shadow: 0 -3px 0 0 var(--ink), 0 3px 0 0 var(--ink), -3px 0 0 0 var(--ink), 3px 0 0 0 var(--ink);
	}
	.where button.on {
		background: var(--ink);
		color: #fff;
	}
	.where button:disabled {
		cursor: progress;
	}
	form {
		display: flex;
		gap: 22px;
		margin-top: 14px;
		max-width: 34rem;
	}
	.field {
		flex: 1;
		min-width: 0;
		display: flex;
	}
	.field:focus-within {
		--sh: var(--tier);
	}
	input {
		flex: 1;
		min-width: 0;
		padding: 8px 14px;
		border: 0;
		outline: 0;
		background: none;
		color: var(--ink);
		font: 500 1.4rem/1.2 var(--px);
	}
	input::placeholder {
		color: #b8a98a;
	}
	.plant {
		--sh: var(--ink);
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 0 18px;
		background: #ff6b4a;
		color: #fff;
		border: 0;
		font: 700 1.1rem/1 var(--px);
		cursor: pointer;
		transition: transform 80ms steps(2);
	}
	.plant:hover {
		transform: translate(-2px, -2px);
	}
	.plant:active {
		transform: translate(4px, 4px);
		--b: 4px;
		box-shadow: 0 -4px 0 0 var(--ink), 0 4px 0 0 var(--ink), -4px 0 0 0 var(--ink), 4px 0 0 0 var(--ink);
	}
	.plant:disabled {
		background: #e9a08f;
		cursor: progress;
	}
	.error {
		margin: 18px 0 0;
		color: #c9304f;
		font-weight: 600;
	}

	.plot {
		position: relative;
		display: flex;
		flex-direction: column;
		align-items: center;
	}
	canvas {
		display: block;
		image-rendering: pixelated;
	}
	.bubble {
		position: absolute;
		top: 8px;
		right: clamp(60px, 9vw, 96px);
		z-index: 1;
		margin: 0;
		padding: 8px 12px;
		font: 600 0.95rem/1 var(--px);
		white-space: nowrap;
	}
	.bubble::after {
		content: '';
		position: absolute;
		right: 10px;
		bottom: -12px;
		width: 8px;
		height: 8px;
		background: var(--ink);
		box-shadow: 4px -4px 0 #fff, 8px -4px 0 var(--ink);
	}
	.caption {
		margin: 10px 0 0;
		font: 400 0.75rem/1 'Silkscreen', monospace;
		text-transform: uppercase;
		color: #7a6a52;
	}

	.cards {
		display: grid;
		grid-template-columns: repeat(4, minmax(0, 1fr));
		gap: 32px;
		align-items: start;
		margin-top: 32px;
		opacity: 0;
		transform: translateY(24px);
		transition: opacity 400ms steps(4), transform 400ms steps(4);
	}
	.cards.shown {
		opacity: 1;
		transform: none;
	}
	.packet-stack {
		position: relative;
		margin: 0 16px 16px 0;
	}
	.packet-stack::before,
	.packet-stack::after {
		content: '';
		position: absolute;
		inset: 0;
		border: 4px solid var(--ink);
	}
	.packet-stack::before {
		background: #ffc23d;
		transform: rotate(5deg) translate(10px, 6px);
	}
	.packet-stack::after {
		background: #ff9ecf;
		transform: rotate(2.5deg) translate(5px, 3px);
	}
	.packet {
		position: relative;
		z-index: 1;
		--sh: transparent;
		background: #fffaf0;
		text-align: center;
		transform: rotate(-1.5deg);
		transition: transform 200ms steps(3);
	}
	.packet:hover {
		transform: rotate(0);
	}
	.band {
		margin: 0;
		padding: 10px;
		background: var(--tier);
		color: #fff;
		font: 400 0.72rem/1 'Silkscreen', monospace;
		text-transform: uppercase;
	}
	.art {
		display: grid;
		place-items: center;
		height: 120px;
		background: repeating-linear-gradient(90deg, #f6ecd4 0 12px, #fffaf0 0 24px);
		border-bottom: 4px solid var(--ink);
	}
	.tier {
		margin: 12px 0 0;
		font: 700 1.6rem/1 var(--px);
		color: var(--tier);
		text-shadow: 2px 2px 0 var(--ink);
	}
	.line {
		margin: 8px 18px 0;
		font: italic 400 1.2rem/1.25 'Instrument Serif', Georgia, serif;
	}
	.rarer {
		margin: 14px 0 0;
		padding: 12px;
		border-top: 4px dashed #e2d3b1;
		font-size: 0.9rem;
	}

	.stat {
		align-self: stretch;
		margin-bottom: 16px;
		display: flex;
		flex-direction: column;
		background: #fffaf0;
		text-align: center;
	}
	.stat b {
		margin: auto 12px 0;
		padding-top: 18px;
		font: 400 1.9rem/1.1 var(--num);
		color: var(--tier);
		text-shadow: 2px 2px 0 var(--ink);
		text-transform: capitalize;
		overflow-wrap: anywhere;
	}
	.stat p:last-child {
		margin: 8px 14px auto;
		padding-bottom: 18px;
		font-size: 0.85rem;
		color: #7a6a52;
	}

	.share {
		display: grid;
		grid-template-columns: minmax(0, 15rem) minmax(0, 1fr);
		gap: 40px;
		align-items: center;
		margin-top: 48px;
	}
	.preview {
		--sh: var(--tier);
		aspect-ratio: 4 / 5;
		display: grid;
		place-items: center;
		background: #fffaf0;
		transform: rotate(-2deg);
		font: 400 0.75rem/1 'Silkscreen', monospace;
		color: #7a6a52;
	}
	.preview img {
		display: block;
		width: 100%;
		height: 100%;
	}
	h2 {
		margin: 0;
		font: 700 clamp(1.75rem, 3.5vw, 2.5rem) / 1 var(--px);
		text-shadow: 3px 3px 0 #ff9ecf;
	}
	h2 em {
		font: italic 400 1.1em/1 'Instrument Serif', Georgia, serif;
		color: #1f6f5c;
		text-shadow: none;
	}
	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 22px;
		margin-top: 20px;
	}
	.actions button {
		min-height: 46px;
	}
	.btn {
		padding: 0 20px;
		border: 0;
		color: var(--ink);
		font: 700 1.15rem/1 var(--px);
		cursor: pointer;
		transition: transform 80ms steps(2);
	}
	.btn:hover {
		transform: translate(-2px, -2px);
	}
	.btn:active {
		transform: translate(4px, 4px);
	}
	.btn:disabled {
		opacity: 0.5;
		cursor: progress;
	}

	.fine {
		margin: 36px 0 0;
		text-align: center;
		font-size: 0.78rem;
		color: #7a6a52;
	}

	footer {
		position: relative;
		z-index: 1;
		width: min(100%, 1120px);
		margin: 0 auto;
		padding: 0 clamp(18px, 4vw, 48px) 18px;
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 16px 24px;
	}
	.credit {
		margin: 0;
		display: flex;
		align-items: center;
		gap: 6px;
		font: 500 1rem/1 var(--px);
	}
	.credit a {
		color: var(--ink);
		font-weight: 700;
		text-decoration: underline 2px;
		text-underline-offset: 3px;
	}
	.credit a:hover {
		color: #e1306c;
	}
	.socials {
		display: flex;
		align-items: center;
		gap: 14px;
	}
	.socials a {
		display: flex;
		transition: transform 80ms steps(2);
	}
	.socials a:hover {
		transform: translate(-2px, -2px);
	}
	.coffee {
		--sh: #ffdd00;
		display: flex;
		gap: 8px;
		align-items: center;
		margin-left: 6px;
		padding: 8px 12px;
		color: var(--ink);
		font: 700 0.95rem/1 var(--px);
		text-decoration: none;
	}
	@media (max-width: 640px) {
		footer {
			justify-content: center;
		}
	}
	.sr {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip-path: inset(50%);
	}
	:global(:focus-visible) {
		outline: 3px dashed var(--tier, #2b2118);
		outline-offset: 6px;
	}
	/* Pixelify's "fi" ligature looks like an "A" ("Your first name" read "Your Arst name"). !important
	   because every `font:` shorthand on the page resets ligatures to normal. */
	:global(*),
	:global(*::placeholder) {
		font-variant-ligatures: none !important;
	}

	@media (max-width: 760px) {
		form {
			gap: 16px;
		}
		.plant {
			padding: 0 14px;
		}
		.cards {
			grid-template-columns: minmax(0, 1fr);
			gap: 40px;
		}
		.top {
			grid-template-columns: minmax(0, 1fr);
			gap: 0;
		}
		.peek {
			grid-auto-flow: column;
			justify-content: start;
			align-items: center;
			gap: 20px;
			margin: 24px 0 32px;
		}
		.thumb {
			width: 56px;
		}
		.share {
			grid-template-columns: minmax(0, 1fr);
			gap: 40px;
		}
		.preview {
			width: min(100%, 17rem);
			margin: 0 auto;
		}
		.bubble {
			top: 0;
			font-size: 0.8rem;
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.sky :global(*) {
			animation: none !important;
		}
		.cards {
			transition: none;
		}
	}
</style>
