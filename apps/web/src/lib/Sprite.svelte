<script lang="ts">
	import { runs, size, type Sprite } from './pixel.ts';

	let { sprite, scale = 4, class: cls = '' }: { sprite: Sprite; scale?: number; class?: string } = $props();
	const dim = $derived(size(sprite));
</script>

<svg class={cls} width={dim.w * scale} height={dim.h * scale} viewBox="0 0 {dim.w} {dim.h}"
	shape-rendering="crispEdges" aria-hidden="true">
	{#each runs(sprite) as r}<rect x={r.x} y={r.y} width={r.w} height="1" fill={r.c} />{/each}
</svg>
