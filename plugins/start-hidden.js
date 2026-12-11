/**
 * start-hidden.js — Hide named map layers when they first appear.
 *
 * glen's hex plugin draws the layers an app lists in its options at start,
 * with no way to leave one switched off. This hides each layer in `layers`
 * (MapManager ids, such as "hex-sgcn-richness") once, as soon as it is added.
 * It clicks the layer's own checkbox on the View tab, so the checkbox and the
 * map agree and the reader switches it on there; with no checkbox it falls
 * back to MapManager.hideLayer.
 */
export default {
    name: 'start-hidden',
    async setup(ctx, options = {}) {
        const pending = new Set(options.layers || []);
        if (!pending.size || !ctx.map) return;
        await ctx.map.ready;
        const map = ctx.map.map;
        const check = () => {
            for (const id of [...pending]) {
                if (!ctx.map.layers?.has(id)) continue;
                const box = document.getElementById(`toggle-${id.replace(/[^A-Za-z0-9_-]/g, '-')}`);
                if (box) { if (box.checked) box.click(); }
                else ctx.map.hideLayer(id);
                pending.delete(id);
            }
            if (!pending.size) map.off('styledata', check);
        };
        map.on('styledata', check);
        check();
    },
};
