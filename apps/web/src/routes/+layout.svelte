<script lang="ts">
	let { children } = $props();
</script>

{@render children()}

<style>
	:global(*, *::before, *::after) {
		box-sizing: border-box;
	}
	:global(body) {
		margin: 0;
		-webkit-font-smoothing: antialiased;
	}
</style>
